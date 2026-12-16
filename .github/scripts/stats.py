#!/usr/bin/env python3
"""Render the "Some numbers" card of the profile README.

The workflow in .github/workflows/main.yml runs this with its GITHUB_TOKEN and
publishes the SVG to the `output` branch, next to the snake. Only public data is
counted, so the card shows the same numbers to everyone who opens the profile.

usage: GITHUB_TOKEN=... python3 .github/scripts/stats.py dist/stats.svg
"""

import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

LOGIN = "Deivison-Costa"
# Left out of the language mix: notebooks, LaTeX and old Pascal coursework.
EXCLUDED_REPOS = {"Secure-Login-System", "Frequency-Domain-Filtering", "TCC"}
TOP_LANGUAGES = 8
# This account is from 2022, but my first GitHub account (the one I lost the
# password to) is from 2017, so the card counts from there.
ON_GITHUB_SINCE = 2017
# Linguist colours that vanish on the dark background of the card.
COLOR_OVERRIDES = {
    "C": "#a8b9cc",
    "Python": "#4b8bbe",
    "PLpgSQL": "#6b9bd8",
    "CSS": "#a074c4",
    "Makefile": "#7fae4a",
    "Shell": "#89e051",
}

SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Ubuntu,Arial,sans-serif"
MONO = "'JetBrains Mono','Fira Code','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"

QUERY = """
query($login: String!, $after: String, $prs: String!) {
  user(login: $login) {
    repositories(first: 100, after: $after, ownerAffiliations: OWNER,
                 privacy: PUBLIC, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
  search(query: $prs, type: ISSUE, first: 1) { issueCount }
}
"""


def graphql(token, variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]


def collect(token):
    variables = {"login": LOGIN, "after": None, "prs": f"author:{LOGIN} is:pr is:public"}
    repos, data = [], None
    while True:
        data = graphql(token, variables)
        page = data["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        variables["after"] = page["pageInfo"]["endCursor"]

    sizes, colors = {}, {}
    for repo in repos:
        if repo["name"] in EXCLUDED_REPOS:
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = COLOR_OVERRIDES.get(name, edge["node"]["color"] or "#565f89")

    total = sum(sizes.values()) or 1
    ranked = sorted(sizes.items(), key=lambda item: item[1], reverse=True)
    languages = [(name, size / total, colors[name]) for name, size in ranked[:TOP_LANGUAGES]]
    other = 1 - sum(share for _, share, _ in languages)

    return {
        "repos": len(repos),
        "stars": sum(repo["stargazerCount"] for repo in repos),
        "prs": data["search"]["issueCount"],
        "since": ON_GITHUB_SINCE,
        "languages": languages,
        "other": other,
    }


def count_up(x, y, value, color, start):
    """Stack a few frames of the number and swap them, so it ticks up on load."""
    steps = sorted({round(value * f) for f in (0.12, 0.3, 0.5, 0.7, 0.86, 1)})
    out = []
    for i, step in enumerate(steps):
        t = start + i * 0.09
        hide = "" if i == len(steps) - 1 else f'<set attributeName="opacity" to="0" begin="{t + 0.09:.2f}s"/>'
        out.append(
            f'<text x="{x}" y="{y}" class="num" fill="{color}" opacity="0">{step}'
            f'<set attributeName="opacity" to="1" begin="{t:.2f}s"/>{hide}</text>'
        )
    return "".join(out)


def render(stats, today):
    tiles = [
        ("public repositories", stats["repos"], "#7aa2f7", True),
        ("stars on my repos", stats["stars"], "#e0af68", True),
        ("public pull requests", stats["prs"], "#bb9af7", True),
        ("on GitHub since", stats["since"], "#9ece6a", False),
    ]
    parts = []
    for i, (label, value, color, animate) in enumerate(tiles):
        x, y = 32 + (i % 2) * 216, 66 + (i // 2) * 90
        delay = 0.15 + i * 0.12
        number = (
            count_up(x + 24, y + 44, value, color, delay + 0.2)
            if animate
            else f'<text x="{x + 24}" y="{y + 44}" class="num" fill="{color}">{value}</text>'
        )
        parts.append(
            f'<g class="tile" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x}" y="{y}" width="200" height="76" rx="12" fill="#1f2335" stroke="#292e42"/>'
            f'<rect x="{x}" y="{y + 20}" width="3" height="36" rx="1.5" fill="{color}"/>'
            f"{number}"
            f'<text x="{x + 24}" y="{y + 63}" class="label">{escape(label)}</text></g>'
        )

    bar_x, bar_w = 512, 456
    segments, cursor = [], bar_x
    for name, share, color in stats["languages"] + [("Other", stats["other"], "#3b4261")]:
        width = share * bar_w
        if width >= 0.5:
            segments.append(f'<rect x="{cursor:.1f}" y="72" width="{max(width - 2, 0.5):.1f}" height="12" fill="{color}"/>')
        cursor += width

    legend = []
    for i, (name, share, color) in enumerate(stats["languages"]):
        x, y = bar_x + (i % 2) * 236, 122 + (i // 2) * 32
        legend.append(
            f'<g class="leg" style="animation-delay:{0.9 + i * 0.08:.2f}s">'
            f'<circle cx="{x + 5}" cy="{y - 4.5}" r="5" fill="{color}"/>'
            f'<text x="{x + 18}" y="{y}" class="lang">{escape(name)}</text>'
            f'<text x="{x + 220}" y="{y}" class="pct" text-anchor="end">{share * 100:.1f}%</text></g>'
        )

    summary = ", ".join(f"{name} {share * 100:.0f}%" for name, share, _ in stats["languages"][:5])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="260" viewBox="0 0 1000 260" role="img" aria-labelledby="title desc">
<title id="title">Deivison Costa on GitHub</title>
<desc id="desc">{stats['repos']} public repositories, {stats['stars']} stars, {stats['prs']} public pull requests, on GitHub since {stats['since']}. Top languages: {escape(summary)}.</desc>
<style>
.mono{{font-family:{MONO}}}
.note{{font:500 13px {MONO};fill:#565f89}}
.num{{font:700 30px {SANS}}}
.label{{font:400 13.5px {SANS};fill:#a9b1d6}}
.lang{{font:500 14px {SANS};fill:#c0caf5}}
.pct{{font:400 12.5px {MONO};fill:#787c99}}
.tile{{opacity:0;animation:rise .7s cubic-bezier(.2,.7,.2,1) forwards}}
.leg{{opacity:0;animation:fade .5s ease-out forwards}}
.sheen{{animation:sheen 5s ease-in-out 2s infinite;transform:translateX(-140px)}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
@keyframes fade{{to{{opacity:1}}}}
@keyframes sheen{{0%{{transform:translateX(-140px)}}55%,100%{{transform:translateX(600px)}}}}
@media (prefers-reduced-motion:reduce){{.tile,.leg{{animation:none;opacity:1}}.sheen{{display:none}}}}
</style>
<defs>
<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="bar"><rect x="{bar_x}" y="72" width="0" height="12" rx="6"><animate attributeName="width" from="0" to="{bar_w}" begin="0.45s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .7 .2 1"/></rect></clipPath>
</defs>
<rect x=".5" y=".5" width="999" height="259" rx="16" fill="#1a1b26" stroke="#292e42"/>
<text x="32" y="44" class="note">// github, public stuff only</text>
<text x="{bar_x}" y="44" class="note">// languages, by bytes of code</text>
<text x="968" y="44" class="note" text-anchor="end" opacity=".7">updated {today}</text>
{''.join(parts)}
<line x1="480" y1="66" x2="480" y2="232" stroke="#292e42"/>
<rect x="{bar_x}" y="72" width="{bar_w}" height="12" rx="6" fill="#24283b"/>
<g clip-path="url(#bar)">{''.join(segments)}<rect class="sheen" x="{bar_x}" y="72" width="120" height="12" fill="url(#shine)"/></g>
{''.join(legend)}
</svg>
"""


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    stats = collect(token)
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    os.makedirs(os.path.dirname(sys.argv[1]) or ".", exist_ok=True)
    with open(sys.argv[1], "w", encoding="utf-8") as handle:
        handle.write(render(stats, today))
    print(f"wrote {sys.argv[1]}: {stats['repos']} repos, {stats['stars']} stars, {stats['prs']} PRs")


if __name__ == "__main__":
    main()
