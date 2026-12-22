"""Refresh the marked sections of README.md, and its cards, from the GitHub API.

Uses only the Python standard library. If any request fails, the script
stops before writing, so the README is never left half updated.
"""
import html
import json
import os
import re
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import cards

ROOT = Path(__file__).resolve().parent.parent
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TIMEZONE = ZoneInfo("Australia/Sydney")
MAX_UPDATES = 6       # lines in "Latest updates"
MAX_PER_REPO = 3      # so one busy project can't fill the list
REPOS_TO_CHECK = 6    # most recently pushed public repos
MAX_LANGUAGES = 5

STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar { totalContributions } }
    opened: pullRequests { totalCount }
    merged: pullRequests(states: MERGED) { totalCount }
    issues { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
  }
}
"""


def get(path, body=None):
    """GET a path, or POST it when there is a body. Returns the parsed JSON."""
    request = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Accept": "application/vnd.github+json"},
    )
    if TOKEN:
        request.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def clean(text):
    """Make a commit title safe to put inside a markdown link."""
    text = html.escape(text.strip(), quote=False)
    text = re.sub(r"([\\`*_\[\]|~@])", r"\\\1", text)
    return text if len(text) <= 100 else text[:97].rstrip("\\ ") + "..."


def commits(repo, owner):
    """Recent commits, without merges, bots or other people's work."""
    found = []
    for item in get(f"/repos/{repo}/commits?per_page=30"):
        author = item.get("author") or {}
        login = author.get("login", owner)
        if len(item["parents"]) > 1 or author.get("type") == "Bot":
            continue
        if login.lower() != owner.lower():
            continue
        when = datetime.fromisoformat(
            item["commit"]["committer"]["date"].replace("Z", "+00:00")
        )
        found.append({
            "repo": repo,
            "title": clean(item["commit"]["message"].splitlines()[0]),
            "url": item["html_url"],
            "when": when.astimezone(TIMEZONE),
        })
    return found


def day(when):
    return f"{when.day} {when:%b %Y}"


def picture(name, alt, width):
    """README markup that picks the light or dark version of a card."""
    return (
        '<picture><source media="(prefers-color-scheme: dark)" '
        f'srcset="assets/cards/{name}-dark.svg">'
        f'<img src="assets/cards/{name}-light.svg" width="{width}" '
        f'alt="{html.escape(alt)}"></picture>'
    )


def public_repos(config):
    """Every public, non-empty repo that isn't a fork, newest push first."""
    repos = []
    for account in [config["owner"], *config["extra_owners"]]:
        repos += get(f"/users/{account}/repos?sort=pushed&per_page=100")
    repos = [r for r in repos if not r["private"] and not r["fork"] and r["size"] > 0]
    return sorted(repos, key=lambda repo: repo["pushed_at"], reverse=True)


def projects_section(featured, files):
    links = []
    for index, project in enumerate(featured, 1):
        footer = project.get("footer")
        if not footer:
            pushed = get(f"/repos/{project['repo']}")["pushed_at"]
            when = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
            footer = f"Last push {day(when.astimezone(TIMEZONE))}"
        name = f"project-{index}"
        for mode in cards.THEMES:
            files[f"{name}-{mode}"] = cards.project_card(project, footer, mode)
        alt = (
            f"{project['name']}: {project['about']} "
            f"Built with {', '.join(project['tools'])}. {footer}."
        )
        links.append(
            f'<a href="https://github.com/{project["repo"]}">{picture(name, alt, 405)}</a>'
        )
    return "\n".join(links)


def stats_section(config, repos, files):
    counts = {}
    for repo in repos:
        for language in get(f"/repos/{repo['full_name']}/languages"):
            if language not in config["hide_languages"]:
                counts[language] = counts.get(language, 0) + 1
    if not counts:
        raise SystemExit("GitHub returned no languages")
    rows = sorted(counts.items(), key=lambda row: (-row[1], row[0]))[:MAX_LANGUAGES]

    answer = get("/graphql", {"query": STATS_QUERY, "variables": {"login": config["owner"]}})
    if answer.get("errors"):
        raise SystemExit(f"GitHub could not return the stats: {answer['errors']}")
    user = answer["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    stats = {
        "contributions": calendar["totalContributions"],
        "opened": user["opened"]["totalCount"],
        "merged": user["merged"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
    }

    for mode in cards.THEMES:
        files[f"languages-{mode}"] = cards.languages_card(rows, len(repos), mode)
        files[f"stats-{mode}"] = cards.stats_card("Orem", stats, mode)
    languages = "Top languages by number of repos: " + ", ".join(
        f"{cards.NAMES.get(name, name)} {count}" for name, count in rows
    )
    summary = (
        f"GitHub stats: {stats['contributions']} contributions in the past year, "
        f"{stats['opened']} pull requests opened, {stats['merged']} merged, "
        f"{stats['issues']} issues opened, {stats['repos']} public repositories"
    )
    return picture("languages", languages, 330) + "\n" + picture("stats", summary, 480)


def updates_section(config, repos):
    hidden = {name.lower() for name in config["hide_from_updates"]}
    names = {project["repo"]: project["name"] for project in config["featured"]}
    repos = [repo for repo in repos if repo["full_name"].lower() not in hidden]

    updates = []
    for repo in repos[:REPOS_TO_CHECK]:
        updates += commits(repo["full_name"], config["owner"])[:MAX_PER_REPO]
    updates.sort(key=lambda update: update["when"], reverse=True)

    return "\n".join(
        f"- **{names.get(u['repo'], u['repo'].split('/')[1])}:** "
        f"[{u['title']}]({u['url']}) ({day(u['when'])})"
        for u in updates[:MAX_UPDATES]
    ) or "No public updates yet."


def replace(readme, name, content):
    pattern = re.compile(rf"(<!-- {name} starts -->\n).*?(<!-- {name} ends -->)", re.S)
    readme, count = pattern.subn(lambda m: f"{m[1]}{content}\n{m[2]}", readme)
    if count != 1:
        raise SystemExit(f"Expected one '{name}' section in README.md, found {count}")
    return readme


def main():
    config = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
    path = ROOT / "README.md"
    readme = path.read_text(encoding="utf-8")
    repos = public_repos(config)
    files = {}

    readme = replace(readme, "projects", projects_section(config["featured"], files))
    readme = replace(readme, "stats", stats_section(config, repos, files))
    readme = replace(readme, "updates", updates_section(config, repos))

    folder = ROOT / "assets" / "cards"
    folder.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (folder / f"{name}.svg").write_text(svg, encoding="utf-8")
    path.write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
