"""Draw the profile cards as SVG. No data fetching happens here."""
import html

THEMES = {
    "light": {"bg": "#eef4f1", "title": "#0b7a5b", "text": "#12332b", "muted": "#48665d",
              "track": "#cfdfd8", "icon": "#a86400", "accent": "#0b7a5b"},
    "dark": {"bg": "#10211d", "title": "#43c59e", "text": "#e8f3ee", "muted": "#9dbab0",
             "track": "#2b453e", "icon": "#e9b04a", "accent": "#43c59e"},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"

# Friendlier labels for GitHub's language names.
NAMES = {"HCL": "Terraform", "Dockerfile": "Docker"}

# Small line icons on a 16 x 16 grid.
ICONS = {
    "pulse": "M1 8h3l2-5 4 10 2-5h3",
    "pull": "M4 6v8M4 2a2 2 0 1 0 .01 0M12 14a2 2 0 1 0-.01 0M12 10V6a2 2 0 0 0-2-2H8m2-2L8 4l2 2",
    "merge": "M4 6v8M4 2a2 2 0 1 0 .01 0M12 7a2 2 0 1 0 .01 0M4 6c0 3 3 3 6 3",
    "issue": "M8 1.500a6.500 6.500 0 1 0 .01 0M8 5v4M8 11.500v.01",
    "repo": "M3 13V3a1.500 1.500 0 0 1 1.500-1.500H13v13H4.500A1.500 1.500 0 0 1 3 13a1.500 1.500 0 0 1 1.500-1.500H13",
}


def icon(name, x, y, colour, size=18):
    return (
        f'<path transform="translate({x} {y}) scale({size / 16})" d="{ICONS[name]}" '
        f'fill="none" stroke="{colour}" stroke-width="1.6" stroke-linecap="round" '
        f'stroke-linejoin="round"/>'
    )


def text(x, y, value, size, colour, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'text-anchor="{anchor}" fill="{colour}">{html.escape(str(value))}</text>'
    )


def frame(width, height, theme, parts):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'font-family="{FONT}">\n'
        f'<rect width="{width}" height="{height}" rx="10" fill="{theme["bg"]}"/>\n'
        + "\n".join(parts) + "\n</svg>\n"
    )


def wrap(value, limit):
    lines = [""]
    for word in value.split():
        if len(lines[-1]) + len(word) + 1 > limit and lines[-1]:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def languages_card(rows, total, mode):
    """rows is a list of (language, number of repos that use it)."""
    theme = THEMES[mode]
    parts = [text(24, 38, "Top languages", 20, theme["title"], 700)]
    for index, (name, count) in enumerate(rows):
        y = 70 + 37 * index
        label = f"{count} repo" if count == 1 else f"{count} repos"
        parts += [
            text(24, y, NAMES.get(name, name), 15, theme["text"], 600),
            text(306, y, label, 14, theme["muted"], anchor="end"),
            f'<rect x="24" y="{y + 6}" width="282" height="6" rx="3" fill="{theme["track"]}"/>',
            f'<rect x="24" y="{y + 6}" width="{282 * count / total:.1f}" height="6" rx="3" '
            f'fill="{theme["accent"]}"/>',
        ]
    return frame(330, 240, theme, parts)


def stats_card(name, stats, mode):
    theme = THEMES[mode]
    rows = [
        ("pulse", "Contributions, past year", stats["contributions"]),
        ("pull", "Pull requests opened", stats["opened"]),
        ("merge", "Pull requests merged", stats["merged"]),
        ("issue", "Issues opened", stats["issues"]),
        ("repo", "Public repositories", stats["repos"]),
    ]
    parts = [text(24, 38, f"{name}'s GitHub stats", 20, theme["title"], 700)]
    for index, (symbol, label, value) in enumerate(rows):
        y = 78 + 33 * index
        parts += [
            icon(symbol, 24, y - 14, theme["icon"]),
            text(54, y, label, 16, theme["text"], 600),
            text(300, y, f"{value:,}", 16, theme["text"], 700, "end"),
        ]
    share = stats["merged"] / stats["opened"] if stats["opened"] else 0
    around = 2 * 3.14159 * 50
    parts += [
        f'<circle cx="396" cy="134" r="50" fill="none" stroke="{theme["track"]}" stroke-width="9"/>',
        f'<circle cx="396" cy="134" r="50" fill="none" stroke="{theme["accent"]}" '
        f'stroke-width="9" stroke-linecap="round" transform="rotate(-90 396 134)" '
        f'stroke-dasharray="{around * share:.1f} {around:.1f}"/>',
        text(396, 139, f"{share:.0%}", 27, theme["text"], 700, "middle"),
        text(396, 158, "PRs merged", 12.5, theme["muted"], anchor="middle"),
    ]
    return frame(480, 240, theme, parts)


def project_card(project, footer, mode):
    theme = THEMES[mode]
    parts = [
        icon("repo", 22, 22, theme["icon"], 20),
        text(52, 39, project["name"], 20, theme["title"], 700),
    ]
    for index, line in enumerate(wrap(project["about"], 44)[:4]):
        parts.append(text(24, 68 + 21 * index, line, 15, theme["text"]))
    parts += [
        text(24, 160, " · ".join(project["tools"]), 14, theme["title"], 600),
        text(24, 181, footer, 13, theme["muted"]),
    ]
    return frame(400, 200, theme, parts)
