"""Generate assets/stats.svg from the GitHub GraphQL API.

Run locally with `GITHUB_TOKEN=$(gh auth token) python scripts/gen_stats.py`
or let .github/workflows/stats.yml refresh it daily.
"""
import json
import os
import urllib.request
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

USER = os.environ.get("GH_USER", "snskr28")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = Path(__file__).resolve().parent.parent / "assets" / "stats.svg"
SKIP_LANGS = {"HTML", "CSS", "SCSS", "TeX", "Dockerfile", "VBScript", "Batchfile", "Makefile"}

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes { languages(first: 8, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}
"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def streaks(days):
    today = date.today().isoformat()
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    for d in reversed(days):
        if d["date"] == today and not d["contributionCount"]:
            continue  # today isn't over yet
        if not d["contributionCount"]:
            break
        current += 1
    return current, longest


def build(u):
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    current, longest = streaks(days)
    active = sum(1 for d in days if d["contributionCount"])
    weeks_all = cc["contributionCalendar"]["weeks"]
    best_week = max(sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks_all)
    total = cc["contributionCalendar"]["totalContributions"]
    years = (datetime.now(timezone.utc) - datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))).days / 365.25

    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            if n in SKIP_LANGS:
                continue
            langs[n] = langs.get(n, 0) + e["size"]
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    lang_total = sum(v for _, v in top) or 1

    tiles = [
        (f"{total:,}", "contributions · 1y"),
        (f"{cc['totalCommitContributions']:,}", "commits · 1y"),
        (str(active), "active days · 1y"),
        (str(best_week), "busiest week"),
        (str(u["repositories"]["totalCount"]), "public repos"),
        (f"{longest}d", "longest streak"),
    ]

    W, H = 1200, 330
    s = []
    a = s.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub stats for {USER}">')
    a("""<style>
.mono{font-family:ui-monospace,'Cascadia Code','SF Mono',Menlo,Consolas,monospace}
.disp{font-family:'Archivo Black','Arial Black','Segoe UI Black','Helvetica Neue',Arial,sans-serif;font-weight:900}
.ink{fill:#e7e6e3}.ink2{fill:#b4ada1}.ink3{fill:#8a857c}.sig{fill:#ff5a1f}
.tile{opacity:0;animation:in .6s cubic-bezier(.22,1,.36,1) forwards}
@keyframes in{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.bar{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:grow 1.1s cubic-bezier(.22,1,.36,1) .5s forwards}
@keyframes grow{to{transform:scaleX(1)}}
.cell{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:rise .5s cubic-bezier(.22,1,.36,1) forwards}
@keyframes rise{to{transform:scaleY(1)}}
@media (prefers-reduced-motion:reduce){.tile,.bar,.cell{animation:none!important;opacity:1;transform:none}}
</style>""")
    a(f'<rect width="{W}" height="{H}" rx="18" fill="#111214"/>')
    a(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="17.5" fill="none" stroke="#2a2d32"/>')
    a('<text x="40" y="48" class="mono sig" font-size="14" letter-spacing="2">// BUILD LOG</text>')
    a(f'<text x="{W-40}" y="48" text-anchor="end" class="mono ink3" font-size="13" letter-spacing="1">auto-updated {date.today():%d %b %Y}</text>')

    # stat tiles, 3 x 2
    tw, th, gx, gy, x0, y0 = 196, 104, 12, 12, 40, 70
    for i, (val, label) in enumerate(tiles):
        x = x0 + (i % 3) * (tw + gx)
        y = y0 + (i // 3) * (th + gy)
        a(f'<g class="tile" style="animation-delay:{i*90}ms">')
        a(f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="10" fill="#18191c" stroke="#2a2d32"/>')
        a(f'<rect x="{x}" y="{y+22}" width="3" height="30" fill="#ff5a1f"/>')
        a(f'<text x="{x+20}" y="{y+56}" class="disp ink" font-size="40">{escape(val)}</text>')
        a(f'<text x="{x+20}" y="{y+84}" class="mono ink3" font-size="12" letter-spacing=".5">{escape(label)}</text>')
        a("</g>")

    # language mix
    lx, lw = 690, 470
    a(f'<text x="{lx}" y="92" class="mono ink2" font-size="13" letter-spacing="1.5">LANGUAGE MIX · PUBLIC REPOS</text>')
    shades = ["#ff5a1f", "#e7e6e3", "#b4ada1", "#8a857c", "#5a5d63"]
    cx = lx
    for i, (n, v) in enumerate(top):
        w = lw * v / lang_total
        a(f'<rect class="bar" style="animation-delay:{500+i*120}ms" x="{cx:.1f}" y="106" width="{max(w-3,1):.1f}" height="14" rx="3" fill="{shades[i]}"/>')
        cx += w
    for i, (n, v) in enumerate(top):
        col, row = i % 2, i // 2
        x, y = lx + col * 240, 152 + row * 26
        a(f'<rect x="{x}" y="{y-10}" width="10" height="10" rx="2" fill="{shades[i]}"/>')
        a(f'<text x="{x+20}" y="{y}" class="mono ink" font-size="14">{escape(n)}</text>')
        a(f'<text x="{x+210}" y="{y}" text-anchor="end" class="mono ink3" font-size="13">{v/lang_total*100:.0f}%</text>')

    # last 26 weeks of activity
    weeks = cc["contributionCalendar"]["weeks"][-52:]
    sums = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    peak = max(sums) or 1
    a(f'<text x="{lx}" y="244" class="mono ink2" font-size="13" letter-spacing="1.5">WEEKLY ACTIVITY · 52 WK</text>')
    bw = lw / 52
    for i, v in enumerate(sums):
        h = 4 + 46 * v / peak
        fill = "#ff5a1f" if v == peak else ("#e7e6e3" if v else "#2a2d32")
        op = "1" if v == peak else (f"{0.35 + 0.5 * v / peak:.2f}" if v else "1")
        a(f'<rect class="cell" style="animation-delay:{700+i*14}ms" x="{lx + i*bw:.1f}" y="{306-h:.1f}" width="{bw-2.5:.1f}" height="{h:.1f}" rx="2" fill="{fill}" fill-opacity="{op}"/>')
    a("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(fetch()), encoding="utf-8")
    print(f"wrote {OUT}")
