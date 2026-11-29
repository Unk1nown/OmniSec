from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import re
import socket
import requests
from requests.adapters import HTTPAdapter
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.text import Text

console = Console()

PROXY_REGEX = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

GITHUB_PROXY_SOURCES = [
    ("Unk1nown-FreeProxyList", "https://raw.githubusercontent.com/Unk1nown/ProxyLists/refs/heads/main/free-proxy-list.txt"),
    ("proxifly-All", "https://raw.githubusercontent.com/proxifly/free-proxy-list/refs/heads/main/proxies/all/data.txt"),
    ("TheSpeedX-SOCKS5", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/refs/heads/master/socks5.txt"),
    ("clarketm-Raw", "https://raw.githubusercontent.com/clarketm/proxy-list/refs/heads/master/proxy-list-raw.txt"),
]

TEST_URL = "http://httpbin.org/ip"


def build_session(pool_size: int = 128) -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size, max_retries=0)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def gradient_text(
    text: str,
    start_rgb: tuple[int, int, int] = (255, 20, 20),
    end_rgb: tuple[int, int, int] = (18, 18, 18),
    bold: bool = True,
) -> Text:
    out = Text()
    length = max(len(text) - 1, 1)
    for idx, ch in enumerate(text):
        ratio = idx / length
        r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * ratio)
        g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * ratio)
        b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * ratio)
        out.append(ch, style=f"{'bold ' if bold else ''}rgb({r},{g},{b})")
    return out


def show_banner():
    console.clear()
    title = gradient_text(
        f"=== OmniSec-Proxy [{len(GITHUB_PROXY_SOURCES)} GitHub Sources] ===",
        start_rgb=(255, 25, 25),
        end_rgb=(25, 25, 25),
    )
    subtitle = gradient_text(
        "Public GitHub Proxy Scraper & Live Checker CLI",
        start_rgb=(220, 35, 35),
        end_rgb=(45, 45, 45),
        bold=False,
    )
    body = Text()
    body.append_text(title)
    body.append("\n")
    body.append_text(subtitle)
    console.print(Panel.fit(body, border_style="rgb(180,20,20)"))


def print_gradient_header(message: str):
    line = Text("\n")
    line.append_text(gradient_text(message, start_rgb=(255, 25, 25), end_rgb=(35, 35, 35)))
    line.append("\n")
    console.print(line)


def is_valid_proxy(proxy: str) -> bool:
    try:
        ip_part, port_part = proxy.split(":", 1)
        port = int(port_part)
        if not (1 <= port <= 65535):
            return False
        octets = [int(o) for o in ip_part.split(".")]
        return len(octets) == 4 and all(0 <= o <= 255 for o in octets)
    except ValueError:
        return False


def fetch_source(session: requests.Session, name: str, url: str) -> set[str]:
    found: set[str] = set()
    try:
        resp = session.get(url, timeout=6)
        if resp.status_code == 200:
            matches = PROXY_REGEX.findall(resp.text)
            for item in matches:
                if is_valid_proxy(item):
                    found.add(item.strip())
    except requests.RequestException:
        pass
    return found


def scrape_all_sources(workers: int = 8) -> list[str]:
    print_gradient_header(f"[*] Scraping {len(GITHUB_PROXY_SOURCES)} public GitHub sources...")
    collected: set[str] = set()
    session = build_session(pool_size=workers * 2)

    try:
        with console.status("[bold red]Fetching raw proxy lists from GitHub...[/bold red]"):
            with ThreadPoolExecutor(max_workers=workers) as executor:
                future_to_source = {
                    executor.submit(fetch_source, session, name, url): (name, url)
                    for name, url in GITHUB_PROXY_SOURCES
                }
                for future in as_completed(future_to_source):
                    name, url = future_to_source[future]
                    proxies = future.result()
                    if proxies:
                        collected.update(proxies)
                        console.print(f"[bold green][+]found={url}[/bold green] [dim]({len(proxies)} proxies)[/dim]")
                    else:
                        console.print(f"[bold red][-]not found[/bold red] [dim]({name})[/dim]")
    finally:
        session.close()

    unique_list = sorted(collected)
    console.print(f"\n[bold red][*] Total unique scraped proxies:[/bold red] {len(unique_list)}")
    return unique_list


def tcp_port_open(proxy: str, tcp_timeout: float = 1.2) -> bool:
    ip_part, port_part = proxy.split(":", 1)
    port = int(port_part)
    try:
        with socket.create_connection((ip_part, port), timeout=tcp_timeout):
            return True
    except OSError:
        return False


def check_single_proxy(
    session: requests.Session,
    proxy: str,
    tcp_timeout: float = 1.2,
    http_timeout: float = 2.5,
) -> tuple[str, bool]:
    if not tcp_port_open(proxy, tcp_timeout=tcp_timeout):
        return proxy, False

    proxies_cfg = {
        "http": f"http://{proxy}",
        "https": f"http://{proxy}",
    }
    try:
        resp = session.get(TEST_URL, proxies=proxies_cfg, timeout=http_timeout)
        if resp.status_code == 200:
            return proxy, True
    except requests.RequestException:
        pass
    return proxy, False


def verify_proxies(
    proxies: list[str],
    workers: int = 120,
    tcp_timeout: float = 1.2,
    http_timeout: float = 2.5,
) -> list[str]:
    if not proxies:
        console.print("\n[bold red][-]not found[/bold red] [dim](no proxies to verify)[/dim]")
        return []

    print_gradient_header(f"[*] Testing {len(proxies)} proxies against {TEST_URL}...")
    working: list[str] = []
    session = build_session(pool_size=workers + 16)

    try:
        with console.status("[bold red]Checking live proxies concurrently...[/bold red]"):
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [
                    executor.submit(check_single_proxy, session, p, tcp_timeout, http_timeout)
                    for p in proxies
                ]
                for future in as_completed(futures):
                    proxy, alive = future.result()
                    if alive:
                        working.append(proxy)
                        console.print(f"[bold green][+]found={proxy}[/bold green]")
                    else:
                        console.print(f"[bold red][-]not found[/bold red] [dim]({proxy})[/dim]")
    finally:
        session.close()

    working = sorted(working)
    console.print(
        f"\n[bold red][*] Verification finished:[/bold red] "
        f"[bold green]{len(working)} working[/bold green] / "
        f"[bold red]{len(proxies) - len(working)} dead[/bold red]"
    )
    return working


def save_proxies_txt(proxies: list[str]) -> str:
    filename = f"working_proxies_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        for proxy in proxies:
            f.write(f"{proxy}\n")
    return filename


def main():
    while True:
        show_banner()
        console.print("[bold]1.[/bold] Scrape all GitHub sources & verify working proxies")
        console.print("[bold]2.[/bold] Scrape all GitHub sources only (no live check)")
        console.print("[bold]0.[/bold] Exit\n")

        choice = Prompt.ask("Select an option", choices=["1", "2", "0"], default="1")

        if choice == "1":
            scraped = scrape_all_sources()
            alive_proxies = verify_proxies(scraped)

            if alive_proxies:
                if Confirm.ask("\nsave proxys [+] in a .txt?", default=True):
                    saved_file = save_proxies_txt(alive_proxies)
                    console.print(f"[bold green][+]found={saved_file}[/bold green]")
            else:
                console.print("\n[bold red][-]not found[/bold red] [dim](no working proxies to save)[/dim]")

            Prompt.ask("\nPress Enter to return to the menu")

        elif choice == "2":
            scraped = scrape_all_sources()
            if scraped:
                if Confirm.ask("\nsave proxys [+] in a .txt?", default=False):
                    saved_file = save_proxies_txt(scraped)
                    console.print(f"[bold green][+]found={saved_file}[/bold green]")
            Prompt.ask("\nPress Enter to return to the menu")

        elif choice == "0":
            console.print("\n[bold red]Exiting OmniSec-Proxy...[/bold red]")
            break


if __name__ == "__main__":
    main()
