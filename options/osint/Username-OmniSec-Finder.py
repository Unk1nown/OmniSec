#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Username-OmniSec-Finder
OSINT tool: search a username across 120+ public platforms (Sherlock-style).
"""

import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import requests
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text

console = Console()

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
    "account not found",
    "doesn't exist",
    "does not exist",
    "account suspended",
    "sorry, nobody on reddit goes by that name",
    "404 not found",
    "this user has not",
    "no user found",
    "user does not exist",
    "profile doesn't exist",
    "username not found",
    "that user does not exist",
)

PLATFORMS = [
    ('GitHub', 'https://github.com/{username}'),
    ('GitLab', 'https://gitlab.com/{username}'),
    ('Bitbucket', 'https://bitbucket.org/{username}'),
    ('CodePen', 'https://codepen.io/{username}'),
    ('Replit', 'https://replit.com/@{username}'),
    ('HuggingFace', 'https://huggingface.co/{username}'),
    ('Kaggle', 'https://www.kaggle.com/{username}'),
    ('SourceForge', 'https://sourceforge.net/u/{username}/profile/'),
    ('HackerNews', 'https://news.ycombinator.com/user?id={username}'),
    ('Dev.to', 'https://dev.to/{username}'),
    ('Hashnode', 'https://hashnode.com/@{username}'),
    ('Medium', 'https://medium.com/@{username}'),
    ('Substack', 'https://{username}.substack.com'),
    ('Reddit', 'https://www.reddit.com/user/{username}'),
    ('Keybase', 'https://keybase.io/{username}'),
    ('Linktree', 'https://linktr.ee/{username}'),
    ('About.me', 'https://about.me/{username}'),
    ('Bento.me', 'https://bento.me/{username}'),
    ('Carrd', 'https://{username}.carrd.co'),
    ('Gravatar', 'https://en.gravatar.com/{username}'),
    ('Pinterest', 'https://www.pinterest.com/{username}/'),
    ('Tumblr', 'https://{username}.tumblr.com'),
    ('Flickr', 'https://www.flickr.com/people/{username}/'),
    ('500px', 'https://500px.com/{username}'),
    ('Behance', 'https://www.behance.net/{username}'),
    ('Dribbble', 'https://dribbble.com/{username}'),
    ('ArtStation', 'https://www.artstation.com/{username}'),
    ('DeviantArt', 'https://www.deviantart.com/{username}'),
    ('Vimeo', 'https://vimeo.com/{username}'),
    ('SoundCloud', 'https://soundcloud.com/{username}'),
    ('Bandcamp', 'https://{username}.bandcamp.com'),
    ('Mixcloud', 'https://www.mixcloud.com/{username}/'),
    ('Last.fm', 'https://www.last.fm/user/{username}'),
    ('Spotify', 'https://open.spotify.com/user/{username}'),
    ('Twitch', 'https://www.twitch.tv/{username}'),
    ('Steam', 'https://steamcommunity.com/id/{username}'),
    ('Roblox', 'https://www.roblox.com/user.aspx?username={username}'),
    ('Chess.com', 'https://www.chess.com/member/{username}'),
    ('Lichess', 'https://lichess.org/@/{username}'),
    ('TryHackMe', 'https://tryhackme.com/p/{username}'),
    ('HackTheBox', 'https://app.hackthebox.com/users/{username}'),
    ('LeetCode', 'https://leetcode.com/u/{username}/'),
    ('Codeforces', 'https://codeforces.com/profile/{username}'),
    ('GeeksforGeeks', 'https://www.geeksforgeeks.org/user/{username}/'),
    ('DockerHub', 'https://hub.docker.com/u/{username}'),
    ('PyPI', 'https://pypi.org/user/{username}/'),
    ('npm', 'https://www.npmjs.com/~{username}'),
    ('RubyGems', 'https://rubygems.org/profiles/{username}'),
    ('Packagist', 'https://packagist.org/users/{username}/'),
    ('NuGet', 'https://www.nuget.org/profiles/{username}'),
    ('Launchpad', 'https://launchpad.net/~{username}'),
    ('Archive.org', 'https://archive.org/details/@{username}'),
    ('Patreon', 'https://www.patreon.com/{username}'),
    ('Ko-fi', 'https://ko-fi.com/{username}'),
    ('BuyMeACoffee', 'https://www.buymeacoffee.com/{username}'),
    ('Gumroad', 'https://{username}.gumroad.com'),
    ('itch.io', 'https://{username}.itch.io'),
    ('Goodreads', 'https://www.goodreads.com/{username}'),
    ('Letterboxd', 'https://letterboxd.com/{username}/'),
    ('MyAnimeList', 'https://myanimelist.net/profile/{username}'),
    ('AniList', 'https://anilist.co/user/{username}/'),
    ('Trakt', 'https://trakt.tv/users/{username}'),
    ('Wattpad', 'https://www.wattpad.com/user/{username}'),
    ('Slideshare', 'https://www.slideshare.net/{username}'),
    ('SpeakerDeck', 'https://speakerdeck.com/{username}'),
    ('ProductHunt', 'https://www.producthunt.com/@{username}'),
    ('Flipboard', 'https://flipboard.com/@{username}'),
    ('Telegram', 'https://t.me/{username}'),
    ('VK', 'https://vk.com/{username}'),
    ('Weebly', 'https://{username}.weebly.com'),
    ('WordPress', 'https://{username}.wordpress.com'),
    ('Blogspot', 'https://{username}.blogspot.com'),
    ('Wix', 'https://{username}.wixsite.com/{username}'),
    ('Strava', 'https://www.strava.com/athletes/{username}'),
    ('Instructables', 'https://www.instructables.com/member/{username}/'),
    ('Instagram', 'https://www.instagram.com/{username}/'),
    ('Twitter/X', 'https://x.com/{username}'),
    ('Facebook', 'https://www.facebook.com/{username}'),
    ('TikTok', 'https://www.tiktok.com/@{username}'),
    ('YouTube', 'https://www.youtube.com/@{username}'),
    ('Snapchat', 'https://www.snapchat.com/add/{username}'),
    ('LinkedIn', 'https://www.linkedin.com/in/{username}'),
    ('Quora', 'https://www.quora.com/profile/{username}'),
    ('StackOverflow', 'https://stackoverflow.com/users/{username}'),
    ('Wikipedia', 'https://en.wikipedia.org/wiki/User:{username}'),
    ('GitBook', 'https://gitbook.com/@{username}'),
    ('Figma', 'https://www.figma.com/@{username}'),
    ('Mastodon', 'https://mastodon.social/@{username}'),
    ('Bluesky', 'https://bsky.app/profile/{username}'),
    ('Threads', 'https://www.threads.net/@{username}'),
    ('OnlyFans', 'https://onlyfans.com/{username}'),
    ('CashApp', 'https://cash.app/${username}'),
    ('Venmo', 'https://venmo.com/{username}'),
    ('PayPal', 'https://www.paypal.com/paypalme/{username}'),
    ('Beacons', 'https://beacons.ai/{username}'),
    ('Bio.link', 'https://bio.link/{username}'),
    ('Solo.to', 'https://solo.to/{username}'),
    ('Hoo.be', 'https://hoo.be/{username}'),
    ('Stan.store', 'https://stan.store/{username}'),
    ('CodeSandbox', 'https://codesandbox.io/u/{username}'),
    ('Glitch', 'https://glitch.com/@{username}'),
    ('Observable', 'https://observablehq.com/@{username}'),
    ('ObservableHQ', 'https://observablehq.com/user/@{username}'),
    ('Colab', 'https://colab.research.google.com/github/{username}'),
    ('Kaggle2', 'https://www.kaggle.com/{username}/code'),
    ('Gitea', 'https://gitea.com/{username}'),
    ('Gogs', 'https://gogs.io/{username}'),
    ('Forgejo', 'https://codeberg.org/{username}'),
    ('Sourcehut', 'https://sr.ht/~{username}'),
    ('Debian', 'https://qa.debian.org/developer.php?login={username}'),
    ('Fedora', 'https://fedoraproject.org/wiki/User:{username}'),
    ('Arch', 'https://archlinux.org/packages/?packager={username}'),
    ('Gentoo', 'https://packages.gentoo.org/maintainer/{username}'),
    ('NixOS', 'https://search.nixos.org/packages?channel=unstable&from=0&size=50&sort=relevance&type=packages&query={username}'),
    ('Homebrew', 'https://formulae.brew.sh/formula/{username}'),
    ('Chocolatey', 'https://community.chocolatey.org/profiles/{username}'),
    ('Flatpak', 'https://flathub.org/apps/search?q={username}'),
    ('Snapcraft', 'https://snapcraft.io/search?q={username}'),
    ('Quay', 'https://quay.io/user/{username}'),
    ('Bower', 'https://bower.io/search/?q={username}'),
    ('Maven', 'https://search.maven.org/search?q=g:{username}'),
    ('Gradle', 'https://plugins.gradle.org/u/{username}'),
    ('Cargo', 'https://crates.io/users/{username}'),
    ('GoModules', 'https://pkg.go.dev/search?q={username}'),
    ('CPAN', 'https://metacpan.org/author/{username}'),
    ('LuaRocks', 'https://luarocks.org/modules/{username}'),
    ('Hex', 'https://hex.pm/users/{username}'),
    ('Pub', 'https://pub.dev/publishers/{username}'),
    ('CocoaPods', 'https://cocoapods.org/owners/{username}'),
    ('Conan', 'https://conan.io/center/search?q={username}'),
    ('Msys2', 'https://packages.msys2.org/search?q={username}'),
    ('MacPorts', 'https://ports.macports.org/search/?q={username}'),
    ('Conda', 'https://anaconda.org/{username}'),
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
        f"=== Username-OmniSec-Finder [{len(PLATFORMS)} Platforms] ===",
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


def check_platform(name: str, url_template: str, username: str):
    url = url_template.format(username=username)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=8, allow_redirects=True)
        body_lower = (resp.text or "").lower()
        if resp.status_code in (404, 410):
            return name, url, False
        if resp.status_code != 200:
            return name, url, False
        if any(marker in body_lower for marker in NOT_FOUND_MARKERS):
            return name, url, False
        return name, url, True
    except requests.RequestException:
        return name, url, False


def search_username(username: str, workers: int = 20) -> list[str]:
    username = username.strip()
    print_gradient_header(f"[*] Searching {len(PLATFORMS)} public platforms for: {username}")

    found = []
    total = len(PLATFORMS)

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(check_platform, name, template, username): name
            for name, template in PLATFORMS
        }
        done = 0
        for future in as_completed(futures):
            name, url, is_found = future.result()
            done += 1
            if is_found:
                found.append(url)
                console.print(f"[bold green][+]Founded:{url}[/bold green]")
            else:
                console.print(f"[bold red][-]not found[/bold red] [dim]({name})[/dim]")

    console.print()
    console.print(
        f"\n[bold red][*] Completed:[/bold red] [bold green]{len(found)}[/bold green] found / "
        f"[bold red]{total - len(found)}[/bold red] not found"
    )
    return found


def save_links(found: list[str]):
    if not found:
        console.print("[yellow][!] No links to save.[/yellow]")
        return
    default_name = f"found_links_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    filename = Prompt.ask("Output .txt filename", default=default_name)
    if not filename.endswith(".txt"):
        filename += ".txt"
    with open(filename, "w", encoding="utf-8") as f:
        for link in found:
            f.write(link + "\n")
    console.print(f"[bold green][+] Saved to: {os.path.abspath(filename)}[/bold green]")


def main():
    while True:
        show_banner()
        console.print("[bold]1.[/bold] Search username across platforms")
        console.print("[bold]0.[/bold] Exit\n")
        choice = Prompt.ask("Select an option", choices=["1", "0"], default="1")
        if choice == "1":
            username = Prompt.ask("\nEnter target username")
            if not username:
                console.print("[bold red][!] Empty username.[/bold red]")
                continue
            found = search_username(username)
            ans = Prompt.ask("\nSave found links to a .txt file? (y/n)", choices=["y", "n"], default="y")
            if ans.lower() == "y":
                save_links(found)
            Prompt.ask("\nPress Enter to return to the menu")
        elif choice == "0":
            console.print("\n[bold red]Exiting Username-OmniSec-Finder...[/bold red]")
            break


if __name__ == "__main__":
    if len(sys.argv) > 1:
        username = sys.argv[1]
        show_banner()
        found = search_username(username)
        ans = Prompt.ask("\nSave found links to a .txt file? (y/n)", choices=["y", "n"], default="y")
        if ans.lower() == "y":
            save_links(found)
    else:
        main()
