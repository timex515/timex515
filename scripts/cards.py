"""Draws radar.svg, languages.svg and stats.svg from skills.json and public GitHub data.

Usage: GH_TOKEN=... python scripts/cards.py <user> <output folder>
"""
import json
import math
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

BG, PANEL, LINE = "#0D0B2B", "#14113D", "#2C2A6B"
SKY, ICE, GOLD, MUTED = "#5AA9E6", "#E6ECFF", "#E0A93B", "#8C90C8"
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
STYLE = (
    f"text{{font-family:{FONT};fill:{ICE}}}.m{{fill:{MUTED}}}.s{{fill:{SKY}}}"
    ".up{animation:up .7s both}@keyframes up{from{opacity:0;transform:translateY(8px)}}"
    ".gw{animation:gw 1.2s both}@keyframes gw{from{transform:scaleX(0)}}"
    ".br{animation:br 4s ease-in-out infinite}@keyframes br{50%{opacity:.55}}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
)
QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        name
        homepageUrl
        languages(first: 20) { edges { size node { name color } } }
      }
    }
    contributionsCollection { contributionCalendar { totalContributions } }
  }
}
"""


def fetch(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


def card(width, height, title, label, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(label, quote=True)}"><style>{STYLE}</style>'
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="{BG}" '
        f'stroke="{LINE}" stroke-width="2"/>'
        f'<text class="s" x="24" y="36" font-size="17">{escape(title)}</text>'
        f'<path d="M1 54H{width - 1}" stroke="{LINE}"/>{body}</svg>'
    )


def radar(skills):
    cx, cy, radius, count = 240, 238, 122, len(skills)

    def point(index, value):
        angle = 2 * math.pi * index / count - math.pi / 2
        return cx + value * math.cos(angle), cy + value * math.sin(angle)

    def polygon(values):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(i, v) for i, v in enumerate(values)))

    body = "".join(
        f'<polygon points="{polygon([radius * r / 5] * count)}" fill="{PANEL if r == 5 else "none"}" stroke="{LINE}"/>'
        for r in range(5, 0, -1)
    )
    for i in range(count):
        x, y = point(i, radius)
        body += f'<path d="M{cx} {cy}L{x:.1f} {y:.1f}" stroke="{LINE}"/>'
    values = [radius * v / 5 for v in skills.values()]
    body += (
        f'<polygon class="br" points="{polygon(values)}" fill="{SKY}" fill-opacity=".3"/>'
        f'<polygon points="{polygon(values)}" fill="none" stroke="{SKY}" stroke-width="2.5" stroke-linejoin="round"/>'
    )
    for i, (name, value) in enumerate(zip(skills, values)):
        x, y = point(i, value)
        body += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{GOLD}"/>'
        x, y = point(i, radius + 17)
        anchor = "middle" if abs(x - cx) < 12 else "start" if x > cx else "end"
        body += f'<text x="{x:.1f}" y="{y + 5:.1f}" font-size="15" text-anchor="{anchor}">{escape(name)}</text>'
    return card(480, 400, "skill.radar", "Self-rated skills: " + ", ".join(skills), body)


def languages(user):
    totals, colors = {}, {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            totals[name] = totals.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or MUTED
    grand = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda item: -item[1])[:6]
    widest = top[0][1] if top else 1
    body = ""
    for i, (name, size) in enumerate(top):
        y = 92 + i * 51
        share = 100 * size / grand
        body += (
            f'<g class="up" style="animation-delay:{i * 0.12:.2f}s"><text x="24" y="{y}" font-size="16">{escape(name)}</text>'
            f'<text class="m" x="456" y="{y}" font-size="15" text-anchor="end">{share:.1f}%</text>'
            f'<rect x="24" y="{y + 10}" width="432" height="8" rx="4" fill="{LINE}"/>'
            f'<rect class="gw" style="transform-origin:24px 0;animation-delay:{i * 0.12:.2f}s" x="24" y="{y + 10}" '
            f'width="{max(8, 432 * size / widest):.0f}" height="8" rx="4" fill="{colors[name]}"/></g>'
        )
    label = "Most used languages: " + ", ".join(name for name, _ in top)
    return card(480, 400, "languages.live", label, body), len(totals)


def stats(user, language_count):
    repos = user["repositories"]
    items = [
        (repos["totalCount"], "public repos"),
        (user["contributionsCollection"]["contributionCalendar"]["totalContributions"], "contributions / year"),
        (language_count, "languages used"),
        (sum(bool(repo["homepageUrl"]) for repo in repos["nodes"]), "live sites"),
    ]
    body = ""
    for i, (value, name) in enumerate(items):
        x = 125 + i * 250
        body += (
            f'<g class="up" style="animation-delay:{i * 0.15:.2f}s"><text x="{x}" y="112" font-size="42" '
            f'font-weight="700" text-anchor="middle" style="fill:{GOLD}">{value:,}</text>'
            f'<text class="m" x="{x}" y="144" font-size="16" text-anchor="middle">{name}</text></g>'
        )
    label = ", ".join(f"{value} {name}" for value, name in items)
    return card(1000, 172, "numbers.live", label, body)


def main():
    login, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    skills = json.loads((Path(__file__).parent / "skills.json").read_text(encoding="utf-8"))["skills"]
    user = fetch(login)
    language_card, language_count = languages(user)
    (out / "radar.svg").write_text(radar(skills), encoding="utf-8")
    (out / "languages.svg").write_text(language_card, encoding="utf-8")
    (out / "stats.svg").write_text(stats(user, language_count), encoding="utf-8")


if __name__ == "__main__":
    main()
