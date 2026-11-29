from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
from datetime import datetime
from urllib.parse import urljoin

import requests
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text

console = Console()

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

NOT_FOUND_MARKERS = (
    "page not found",
    "user not found",
    "profile not found",
    "doesn't exist",
    "does not exist",
    "account suspended",
    "sorry, nobody on reddit goes by that name",
    "404 not found",
    "this user has not",
    "no user found",
)

PLATFORMS = [
    ("GitHub", "https://github.com/{username}"),
    ("GitLab", "https://gitlab.com/{username}"),
    ("Bitbucket", "https://bitbucket.org/{username}"),
    ("CodePen", "https://codepen.io/{username}"),
    ("Replit", "https://replit.com/@{username}"),
    ("HuggingFace", "https://huggingface.co/{username}"),
    ("Kaggle", "https://www.kaggle.com/{username}"),
    ("SourceForge", "https://sourceforge.net/u/{username}/profile/"),
    ("HackerNews", "https://news.ycombinator.com/user?id={username}"),
    ("Dev.to", "https://dev.to/{username}"),
    ("Hashnode", "https://hashnode.com/@{username}"),
    ("Medium", "https://medium.com/@{username}"),
    ("Substack", "https://{username}.substack.com"),
    ("Reddit", "https://www.reddit.com/user/{username}"),
    ("Keybase", "https://keybase.io/{username}"),
    ("Linktree", "https://linktr.ee/{username}"),
    ("About.me", "https://about.me/{username}"),
    ("Bento.me", "https://bento.me/{username}"),
    ("Carrd", "https://{username}.carrd.co"),
    ("Gravatar", "https://en.gravatar.com/{username}"),
    ("Pinterest", "https://www.pinterest.com/{username}/"),
    ("Tumblr", "https://{username}.tumblr.com"),
    ("Flickr", "https://www.flickr.com/people/{username}/"),
    ("500px", "https://500px.com/{username}"),
    ("Behance", "https://www.behance.net/{username}"),
    ("Dribbble", "https://dribbble.com/{username}"),
    ("ArtStation", "https://www.artstation.com/{username}"),
    ("DeviantArt", "https://www.deviantart.com/{username}"),
    ("Vimeo", "https://vimeo.com/{username}"),
    ("SoundCloud", "https://soundcloud.com/{username}"),
    ("Bandcamp", "https://{username}.bandcamp.com"),
    ("Mixcloud", "https://www.mixcloud.com/{username}/"),
    ("Last.fm", "https://www.last.fm/user/{username}"),
    ("Spotify", "https://open.spotify.com/user/{username}"),
    ("Twitch", "https://www.twitch.tv/{username}"),
    ("Steam", "https://steamcommunity.com/id/{username}"),
    ("Roblox", "https://www.roblox.com/user.aspx?username={username}"),
    ("Chess.com", "https://www.chess.com/member/{username}"),
    ("Lichess", "https://lichess.org/@/{username}"),
    ("TryHackMe", "https://tryhackme.com/p/{username}"),
    ("HackTheBox", "https://app.hackthebox.com/users/{username}"),
    ("LeetCode", "https://leetcode.com/u/{username}/"),
    ("Codeforces", "https://codeforces.com/profile/{username}"),
    ("GeeksforGeeks", "https://www.geeksforgeeks.org/user/{username}/"),
    ("DockerHub", "https://hub.docker.com/u/{username}"),
    ("PyPI", "https://pypi.org/user/{username}/"),
    ("npm", "https://www.npmjs.com/~{username}"),
    ("RubyGems", "https://rubygems.org/profiles/{username}"),
    ("Packagist", "https://packagist.org/users/{username}/"),
    ("NuGet", "https://www.nuget.org/profiles/{username}"),
    ("Launchpad", "https://launchpad.net/~{username}"),
    ("Archive.org", "https://archive.org/details/@{username}"),
    ("Patreon", "https://www.patreon.com/{username}"),
    ("Ko-fi", "https://ko-fi.com/{username}"),
    ("BuyMeACoffee", "https://www.buymeacoffee.com/{username}"),
    ("Gumroad", "https://{username}.gumroad.com"),
    ("itch.io", "https://{username}.itch.io"),
    ("Goodreads", "https://www.goodreads.com/{username}"),
    ("Letterboxd", "https://letterboxd.com/{username}/"),
    ("MyAnimeList", "https://myanimelist.net/profile/{username}"),
    ("AniList", "https://anilist.co/user/{username}/"),
    ("Trakt", "https://trakt.tv/users/{username}"),
    ("Wattpad", "https://www.wattpad.com/user/{username}"),
    ("Slideshare", "https://www.slideshare.net/{username}"),
    ("SpeakerDeck", "https://speakerdeck.com/{username}"),
    ("ProductHunt", "https://www.producthunt.com/@{username}"),
    ("Flipboard", "https://flipboard.com/@{username}"),
    ("Telegram", "https://t.me/{username}"),
    ("VK", "https://vk.com/{username}"),
    ("Weebly", "https://{username}.weebly.com"),
    ("WordPress", "https://{username}.wordpress.com"),
    ("Blogspot", "https://{username}.blogspot.com"),
    ("Wix", "https://{username}.wixsite.com/{username}"),
    ("Strava", "https://www.strava.com/athletes/{username}"),
    ("Instructables", "https://www.instructables.com/member/{username}/"),
]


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
        f"=== OmniSec-Finder [{len(PLATFORMS)} Platforms] ===",
        start_rgb=(255, 25, 25),
        end_rgb=(25, 25, 25),
    )
    subtitle = gradient_text(
        "Discover your target account",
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


def extract_emails(text: str) -> set[str]:
    matches = set(EMAIL_REGEX.findall(text))
    return {
        email.lower()
        for email in matches
        if not email.lower().endswith(
            (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")
        )
    }


def check_single_platform(platform: str, url_template: str, email: str, username: str) -> dict:
    url = url_template.format(username=username)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=7, allow_redirects=True)
        body_lower = resp.text.lower()

        if resp.status_code == 200 and not any(marker in body_lower for marker in NOT_FOUND_MARKERS):
            email_exposed = email in body_lower
            user_mentioned = username.lower() in body_lower
            if email_exposed or user_mentioned:
                return {
                    "platform": platform,
                    "url": url,
                    "status": "found",
                    "email_exposed": email_exposed,
                }

        return {
            "platform": platform,
            "url": url,
            "status": "not found",
            "email_exposed": False,
        }
    except requests.RequestException:
        return {
            "platform": platform,
            "url": url,
            "status": "not found",
            "email_exposed": False,
        }


def search_email_footprint(email: str, workers: int = 16) -> list[dict]:
    email = email.strip().lower()
    username = email.split("@")[0]

    print_gradient_header(f"[*] Searching {len(PLATFORMS)} public platforms for: {email}")

    results = []
    found_count = 0

    with console.status("[bold red]Running concurrent checks...[/bold red]"):
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(check_single_platform, platform, template, email, username)
                for platform, template in PLATFORMS
            ]
            for future in as_completed(futures):
                res = future.result()
                results.append(res)
                if res["status"] == "found":
                    found_count += 1
                    extra = " [bold yellow](email exposed)[/bold yellow]" if res["email_exposed"] else ""
                    console.print(f"[bold green][+]found={res['url']}[/bold green]{extra}")
                else:
                    console.print(f"[bold red][-]not found[/bold red] [dim]({res['platform']})[/dim]")

    console.print(
        f"\n[bold red][*] Completed:[/bold red] [bold green]{found_count}[/bold green] found / "
        f"[bold red]{len(PLATFORMS) - found_count}[/bold red] not found"
    )
    return results


def scan_domain(domain: str) -> list[dict]:
    domain = domain.replace("https://", "").replace("http://", "").strip("/")
    base_url = f"https://{domain}"
    paths = [
        "/",
        "/contact",
        "/contact-us",
        "/about",
        "/about-us",
        "/team",
        "/staff",
        "/support",
        "/help",
        "/legal",
        "/privacy",
        "/imprint",
    ]

    results = []
    print_gradient_header(f"[*] Scanning public paths on {domain}...")

    for path in paths:
        url = urljoin(base_url, path)
        try:
            resp = requests.get(url, headers=HEADERS, timeout=7, allow_redirects=True)
            if resp.status_code == 200:
                emails = sorted(extract_emails(resp.text))
                if emails:
                    for email in emails:
                        console.print(f"[bold green][+]found={url} -> {email}[/bold green]")
                    results.append({"url": url, "status": "found", "emails": emails})
                else:
                    console.print(f"[bold red][-]not found[/bold red] [dim]({url})[/dim]")
                    results.append({"url": url, "status": "not found", "emails": []})
            else:
                console.print(
                    f"[bold red][-]not found[/bold red] [dim]({url} - HTTP {resp.status_code})[/dim]"
                )
                results.append({"url": url, "status": "not found", "emails": []})
        except requests.RequestException:
            console.print(f"[bold red][-]not found[/bold red] [dim]({url} - connection error)[/dim]")
            results.append({"url": url, "status": "not found", "emails": []})

    return results


def export_json(data: list[dict], prefix: str = "omnisec_finder"):
    filename = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    console.print(f"\n[bold red][*] Report saved to:[/bold red] {filename}")


def main():
    last_report = []

    while True:
        show_banner()
        console.print("[bold]1.[/bold] Search email / username across 75+ public platforms")
        console.print("[bold]2.[/bold] Extract emails from a public domain")
        console.print("[bold]3.[/bold] Save last result to JSON")
        console.print("[bold]0.[/bold] Exit\n")

        choice = Prompt.ask("Select an option", choices=["1", "2", "3", "0"], default="1")

        if choice == "1":
            email = Prompt.ask("\nEnter target email (e.g. user@example.com)")
            if "@" not in email or "." not in email.split("@")[-1]:
                console.print("[bold red][!] Invalid email format.[/bold red]")
            else:
                last_report = search_email_footprint(email)
            Prompt.ask("\nPress Enter to return to the menu")

        elif choice == "2":
            domain = Prompt.ask("\nEnter target domain (e.g. example.com)")
            last_report = scan_domain(domain)
            Prompt.ask("\nPress Enter to return to the menu")

        elif choice == "3":
            if not last_report:
                console.print("\n[yellow][!] No recent results to save.[/yellow]")
            else:
                export_json(last_report)
            Prompt.ask("\nPress Enter to return to the menu")

        elif choice == "0":
            console.print("\n[bold red]Exiting OmniSec-Finder...[/bold red]")
            break


if __name__ == "__main__":
    main()
