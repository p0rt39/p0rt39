#!/usr/bin/env python3
"""Fetch GitHub GraphQL 12-month contribution data and regenerate activity-{dark,light}.svg."""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "p0rt39")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#161b22",
        "border": "#30363d",
        "fg": "#f0f6fc",
        "muted": "#8b949e",
        "gold": "#f5c98a",
        "amber": "#e8a463",
        "glow": "#f5c98a",
        "glow2_op": "0.07",
        "divider": "#262c34",
        "ramp": ["#21262d", "#4a381e", "#7c5a28", "#c28b42", "#f5c98a"],
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "fg": "#1f2328",
        "muted": "#656d76",
        "gold": "#a85d12",
        "amber": "#c97a2b",
        "glow": "#f8c898",
        "glow2_op": "0.18",
        "divider": "#e5e9ee",
        "ramp": ["#ebedf0", "#fae6c8", "#f0c482", "#d48436", "#a85d12"],
    },
}

FONT_SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fetch_contributions(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-profile-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body:
        raise RuntimeError(f"GraphQL errors: {body['errors']}")
    return body["data"]["user"]["contributionsCollection"]


def level(count: int) -> int:
    if count == 0:
        return 0
    if count <= 2:
        return 1
    if count <= 6:
        return 2
    if count <= 14:
        return 3
    return 4


def render_svg(data: dict, mode: str) -> str:
    t = THEMES[mode]
    ramp = t["ramp"]
    cal = data["contributionCalendar"]
    weeks = cal["weeks"]
    # restrictedContributionsCount counts contributions the token cannot see
    # (private repos). It is never part of the calendar, so add it to the total.
    visible = cal["totalContributions"]
    restricted = data.get("restrictedContributionsCount", 0)
    total = visible + restricted
    breakdown = f"{visible} public + {restricted} private" if restricted else "no private contributions"
    commits = data["totalCommitContributions"]
    prs = data["totalPullRequestContributions"]
    issues = data["totalIssueContributions"]
    repos = data["totalRepositoryContributions"]

    all_days = [d for w in weeks for d in w["contributionDays"]]
    peak = max(all_days, key=lambda d: d["contributionCount"]) if all_days else {"contributionCount": 0, "date": "-"}

    x0, y0 = 282, 56
    pitch, cell = 10.5, 8.5
    rects: list[str] = []
    month_labels: list[tuple[float, str]] = []
    last_m: int | None = None

    for wi, w in enumerate(weeks):
        wx = x0 + wi * pitch
        if w["contributionDays"]:
            m = int(w["contributionDays"][0]["date"][5:7])
            if m != last_m and wi < len(weeks) - 2:
                if not month_labels or (wx - month_labels[-1][0]) >= 34:
                    month_labels.append((wx, MONTHS[m - 1]))
                last_m = m
        for d in w["contributionDays"]:
            wy = y0 + d["weekday"] * pitch
            lv = level(d["contributionCount"])
            rects.append(f'<rect x="{wx:.1f}" y="{wy:.1f}" width="{cell}" height="{cell}" rx="2" fill="{ramp[lv]}"/>')

    m_svg = "".join(
        f'<text x="{mx:.1f}" y="47" font-family="{FONT_MONO}" font-size="9.5" fill="{t["muted"]}">{ml}</text>'
        for mx, ml in month_labels
    )

    leg_x = 742
    leg_svg = [
        f'<text x="{leg_x - 6}" y="28.5" font-family="{FONT_MONO}" font-size="9.5" text-anchor="end" fill="{t["muted"]}">Less</text>'
    ]
    for i, col in enumerate(ramp):
        leg_svg.append(f'<rect x="{leg_x + i * 12}" y="20" width="9" height="9" rx="2" fill="{col}"/>')
    leg_svg.append(
        f'<text x="{leg_x + 5 * 12 + 4}" y="28.5" font-family="{FONT_MONO}" font-size="9.5" fill="{t["muted"]}">More</text>'
    )

    return f"""<svg width="860" height="172" viewBox="0 0 860 172" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="actGlow-{mode}" cx="15%" cy="15%" r="50%">
      <stop offset="0%" stop-color="{t['glow']}" stop-opacity="{t['glow2_op']}"/>
      <stop offset="100%" stop-color="{t['glow']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="clip-act-{mode}"><rect x="1" y="1" width="858" height="170" rx="14"/></clipPath>
  </defs>

  <g clip-path="url(#clip-act-{mode})">
    <rect x="1" y="1" width="858" height="170" rx="14" fill="{t['bg']}"/>
    <rect x="1" y="1" width="858" height="170" rx="14" fill="url(#actGlow-{mode})"/>
  </g>
  <rect x="1" y="1" width="858" height="170" rx="14" stroke="{t['border']}" stroke-width="1.2"/>

  <!-- Left stats panel -->
  <text x="22" y="29" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" fill="{t['gold']}">05 // ACTIVITY (12M)</text>
  <text x="22" y="64" font-family="{FONT_SANS}" font-size="32" font-weight="700" fill="{t['fg']}">{total}<tspan dx="8" font-family="{FONT_SANS}" font-size="12" font-weight="400" fill="{t['muted']}">contributions</tspan></text>
  <text x="22" y="83" font-family="{FONT_MONO}" font-size="10" fill="{t['muted']}">{breakdown}</text>

  <!-- 2x2 mini metrics -->
  <text x="22" y="108" font-family="{FONT_MONO}" font-size="11" fill="{t['muted']}">Commits</text>
  <text x="86" y="108" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t['gold']}">{commits}</text>
  <text x="144" y="108" font-family="{FONT_MONO}" font-size="11" fill="{t['muted']}">PRs</text>
  <text x="184" y="108" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t['fg']}">{prs}</text>

  <text x="22" y="130" font-family="{FONT_MONO}" font-size="11" fill="{t['muted']}">Issues</text>
  <text x="86" y="130" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t['fg']}">{issues}</text>
  <text x="144" y="130" font-family="{FONT_MONO}" font-size="11" fill="{t['muted']}">Repos</text>
  <text x="184" y="130" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t['fg']}">{repos}</text>

  <text x="22" y="153" font-family="{FONT_MONO}" font-size="10" fill="{t['muted']}">Peak: <tspan fill="{t['amber']}">{peak['contributionCount']}</tspan> ({peak['date']})</text>

  <!-- Vertical divider -->
  <line x1="262" y1="20" x2="262" y2="155" stroke="{t['divider']}" stroke-width="1"/>

  <!-- Right 52-week heatmap -->
  <text x="282" y="29" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" fill="{t['muted']}">52-WEEK CONTRIBUTION HEATMAP</text>
  {''.join(leg_svg)}
  {m_svg}
  {''.join(rects)}

</svg>
"""


def main() -> int:
    if not TOKEN:
        print("Error: GH_TOKEN or GITHUB_TOKEN is required.", file=sys.stderr)
        return 1
    data = fetch_contributions(USERNAME, TOKEN)
    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for mode in ("dark", "light"):
        (assets_dir / f"activity-{mode}.svg").write_text(render_svg(data, mode), encoding="utf-8")
    cal = data["contributionCalendar"]
    total = cal["totalContributions"] + data.get("restrictedContributionsCount", 0)
    print(f"Updated activity-{{dark,light}}.svg for {USERNAME} (total={total})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
