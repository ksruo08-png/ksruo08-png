#!/usr/bin/env python3
"""Generates assets/languages.svg and assets/stats.svg from your GitHub data.

Usage:
  GITHUB_TOKEN=... GH_USER=yourname python scripts/generate_cards.py
  python scripts/generate_cards.py --demo        # sample data, no network
"""
import datetime
import json
import math
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

ACCENT = "#2de2b0"
BG = "#0b1117"
PANEL_STROKE = "#e6edf3"
MUTED = "#8b98a5"
TRACK = "#1c2733"
FALLBACK = ["#e34c26", "#a855f7", "#3b82f6", "#ec4899", "#f59e0b", "#22c55e"]

QUERY = """
query($login:String!){
  user(login:$login){
    repositories(ownerAffiliations:OWNER, isFork:false, first:100){
      totalCount
      nodes{
        stargazerCount
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){
          edges{ size node{ name color } }
        }
      }
    }
    contributionsCollection{
      totalCommitContributions
      totalPullRequestContributions
    }
  }
}
"""


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        payload = json.load(r)
    if "errors" in payload:
        sys.exit(f"GitHub API error: {payload['errors']}")
    u = payload["data"]["user"]
    langs = {}
    stars = 0
    for repo in u["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            cur = langs.setdefault(name, {"size": 0, "color": e["node"]["color"]})
            cur["size"] += e["size"]
    cc = u["contributionsCollection"]
    return {
        "langs": langs,
        "repos": u["repositories"]["totalCount"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "stars": stars,
    }


def demo():
    return {
        "langs": {
            "HTML": {"size": 48, "color": "#e34c26"},
            "TypeScript": {"size": 27, "color": "#a855f7"},
            "Python": {"size": 19, "color": "#3b82f6"},
            "CSS": {"size": 7, "color": "#ec4899"},
        },
        "repos": 4, "commits": 5, "prs": 1, "stars": 0,
    }


def top_langs(langs, n=4):
    total = sum(v["size"] for v in langs.values()) or 1
    items = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:n]
    out = []
    for i, (name, v) in enumerate(items):
        out.append((name, 100.0 * v["size"] / total, v["color"] or FALLBACK[i % len(FALLBACK)]))
    return out


def radar(cx, cy, R, langs):
    # a radar needs at least 3 axes, so pad with 0% axes if you have fewer languages
    langs = list(langs)
    pad = [x for x in ("HTML", "CSS", "JavaScript", "Python", "Java") if x not in [l[0] for l in langs]]
    while len(langs) < 3:
        langs.append((pad.pop(0), 0.0, ACCENT))
    n = len(langs)
    mx = max(p for _, p, _ in langs)
    ang = [-math.pi / 2 + 2 * math.pi * i / n for i in range(n)]
    parts = []
    for k in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{cx + R * k * math.cos(a):.1f},{cy + R * k * math.sin(a):.1f}" for a in ang)
        parts.append(f'<polygon points="{pts}" fill="none" stroke="{TRACK}" stroke-width="1"/>')
    for a in ang:
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(a):.1f}" y2="{cy + R * math.sin(a):.1f}" stroke="{TRACK}"/>')
    pts, dots = [], []
    for a, (_, p, _) in zip(ang, langs):
        r = R * math.sqrt(p / mx)  # square-root scale so small languages stay visible
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        pts.append(f"{x:.1f},{y:.1f}")
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{ACCENT}"/>')
    parts.append(f'<polygon points="{" ".join(pts)}" fill="{ACCENT}" fill-opacity="0.25" stroke="{ACCENT}" stroke-width="2"/>')
    parts += dots
    for a, (name, _, _) in zip(ang, langs):
        lx, ly = cx + (R + 18) * math.cos(a), cy + (R + 18) * math.sin(a)
        anchor = "middle" if abs(math.cos(a)) < 0.3 else ("start" if math.cos(a) > 0 else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}" font-size="12" fill="#e6edf3">{escape(name)}</text>')
    return "\n".join(parts)


def languages_svg(langs):
    today = datetime.date.today().isoformat()
    W, H = 840, 330
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">',
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>']
    # left panel
    s.append(f'<rect x="10" y="10" width="395" height="310" rx="12" fill="none" stroke="{PANEL_STROKE}" stroke-width="1.5"/>')
    s.append(f'<text x="28" y="40" font-size="13" fill="{ACCENT}">Language radar</text>')
    s.append(radar(207, 172, 88, langs))
    s.append(f'<text x="28" y="305" font-size="10" fill="{MUTED}">Share of code per language, square-root scale</text>')
    # right panel
    s.append(f'<rect x="425" y="10" width="405" height="310" rx="12" fill="none" stroke="{PANEL_STROKE}" stroke-width="1.5"/>')
    s.append(f'<text x="445" y="40" font-size="13" fill="{ACCENT}">Top languages</text>')
    x = 445.0
    total_w = 365.0
    for name, p, c in langs:
        w = total_w * p / sum(q for _, q, _ in langs)
        s.append(f'<rect x="{x:.1f}" y="52" width="{w:.1f}" height="8" fill="{c}"/>')
        x += w
    y = 92
    for name, p, c in langs:
        s.append(f'<circle cx="452" cy="{y - 4}" r="5" fill="{c}"/>')
        s.append(f'<text x="466" y="{y}" font-size="13" fill="#e6edf3">{escape(name)}</text>')
        s.append(f'<text x="810" y="{y}" font-size="13" text-anchor="end" fill="{ACCENT}">{p:.1f}%</text>')
        s.append(f'<rect x="445" y="{y + 10}" width="365" height="3" rx="1.5" fill="{TRACK}"/>')
        s.append(f'<rect x="445" y="{y + 10}" width="{365 * p / 100:.1f}" height="3" rx="1.5" fill="{c}"/>')
        y += 48
    s.append(f'<text x="445" y="305" font-size="10" fill="{MUTED}">updated on {today}</text>')
    s.append("</svg>")
    return "\n".join(s)


def stats_svg(d):
    W, H = 840, 90
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">',
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>',
         f'<rect x="10" y="8" width="820" height="74" rx="12" fill="none" stroke="{PANEL_STROKE}" stroke-width="1.5"/>']
    items = [("Repositories", d["repos"]), ("Commits in the last year", d["commits"]),
             ("Pull requests", d["prs"]), ("Stars received", d["stars"])]
    colw = 820 / 4
    for i, (label, val) in enumerate(items):
        x = 10 + colw * i + 20
        if i:
            s.append(f'<line x1="{10 + colw * i}" y1="22" x2="{10 + colw * i}" y2="68" stroke="{TRACK}"/>')
        s.append(f'<text x="{x:.0f}" y="34" font-size="11" fill="#e6edf3">{escape(label)}</text>')
        s.append(f'<text x="{x:.0f}" y="64" font-size="26" fill="{ACCENT}">{val}</text>')
    s.append("</svg>")
    return "\n".join(s)


def main():
    if "--demo" in sys.argv:
        data = demo()
    else:
        user = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER")
        token = os.environ.get("GITHUB_TOKEN")
        if not user or not token:
            sys.exit("Set GH_USER and GITHUB_TOKEN (or use --demo).")
        data = fetch(user, token)
    langs = top_langs(data["langs"])
    if not langs:
        sys.exit("No language data found (do you have any non-fork repos with code?).")
    os.makedirs("assets", exist_ok=True)
    with open("assets/languages.svg", "w") as f:
        f.write(languages_svg(langs))
    with open("assets/stats.svg", "w") as f:
        f.write(stats_svg(data))
    print("Wrote assets/languages.svg and assets/stats.svg")


if __name__ == "__main__":
    main()
