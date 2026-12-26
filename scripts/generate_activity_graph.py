#!/usr/bin/env python3
"""Generate self-hosted dark/light GitHub Analytics SVGs:
- activity-graph-{dark,light}.svg
- stats-{dark,light}.svg
- top-langs-{dark,light}.svg

Queries GitHub's GraphQL API directly via GITHUB_TOKEN (zero flaky third-party
Vercel dependencies) and includes a UTC+14h upper window so IST (UTC+05:30)
same-day contributions are always captured.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path


GRAPHQL_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    name
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    pullRequests(first: 1) { totalCount }
    issues(first: 1) { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""

HIDDEN_LANGS = {"hack"}

THEMES = {
    "dark": {
        "bg": "#0B1926",
        "border": "#1E3A52",
        "title": "#2DD4BF",
        "subtitle": "#94A3B8",
        "text": "#E2E8F0",
        "value": "#F8FAFC",
        "icon": "#38BDF8",
        "ring": "#14B8A6",
        "ring_bg": "#163046",
        "grid": "#183046",
        "axis": "#94A3B8",
        "line": "#38BDF8",
        "area_top": "#14B8A6",
        "area_bottom": "#0B1926",
        "point_fill": "#F8FAFC",
        "point_stroke": "#14B8A6",
        "badge_bg": "#112538",
        "badge_text": "#E2E8F0",
    },
    "light": {
        "bg": "#F8FAFC",
        "border": "#CBD5E1",
        "title": "#0F766E",
        "subtitle": "#475569",
        "text": "#1E293B",
        "value": "#0F172A",
        "icon": "#0369A1",
        "ring": "#0D9488",
        "ring_bg": "#E2E8F0",
        "grid": "#E2E8F0",
        "axis": "#475569",
        "line": "#0284C7",
        "area_top": "#14B8A6",
        "area_bottom": "#F8FAFC",
        "point_fill": "#FFFFFF",
        "point_stroke": "#0D9488",
        "badge_bg": "#ECFEFF",
        "badge_text": "#0F172A",
    },
}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def fetch_user_analytics(username: str, token: str) -> dict:
    # Include up to UTC+14h so IST (UTC+05:30) same-day commits are never cut off
    now_utc = dt.datetime.now(dt.timezone.utc)
    to_dt = now_utc + dt.timedelta(hours=14)
    from_dt = to_dt - dt.timedelta(days=364)
    payload = json.dumps(
        {
            "query": GRAPHQL_QUERY,
            "variables": {
                "login": username,
                "from": from_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": to_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "himanshur-debug-analytics",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]


def monotone_path(points: list[tuple[float, float]]) -> str:
    """Build a smooth monotone cubic Bezier SVG path that never overshoots."""
    n = len(points)
    if n == 0:
        return ""
    if n == 1:
        x, y = points[0]
        return f"M {x:.2f} {y:.2f}"

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    deltas = [(ys[i + 1] - ys[i]) / max(xs[i + 1] - xs[i], 1e-6) for i in range(n - 1)]
    tangents = [0.0] * n
    tangents[0] = deltas[0]
    tangents[-1] = deltas[-1]

    for i in range(1, n - 1):
        if deltas[i - 1] * deltas[i] <= 0:
            tangents[i] = 0.0
        else:
            tangents[i] = (deltas[i - 1] + deltas[i]) / 2.0

    for i in range(n - 1):
        if abs(deltas[i]) < 1e-9:
            tangents[i] = 0.0
            tangents[i + 1] = 0.0
        else:
            alpha = tangents[i] / deltas[i]
            beta = tangents[i + 1] / deltas[i]
            sq = alpha * alpha + beta * beta
            if sq > 9.0:
                tau = 3.0 / math.sqrt(sq)
                tangents[i] = tau * alpha * deltas[i]
                tangents[i + 1] = tau * beta * deltas[i]

    cmds = [f"M {xs[0]:.2f} {ys[0]:.2f}"]
    for i in range(n - 1):
        dx = xs[i + 1] - xs[i]
        c1x = xs[i] + dx / 3.0
        c1y = ys[i] + tangents[i] * dx / 3.0
        c2x = xs[i + 1] - dx / 3.0
        c2y = ys[i + 1] - tangents[i + 1] * dx / 3.0
        cmds.append(
            f"C {c1x:.2f} {c1y:.2f}, {c2x:.2f} {c2y:.2f}, {xs[i + 1]:.2f} {ys[i + 1]:.2f}"
        )
    return " ".join(cmds)


def format_short_date(iso_date: str) -> str:
    parsed = dt.date.fromisoformat(iso_date)
    return parsed.strftime("%b %d").replace(" 0", " ")


def render_activity_svg(username: str, days: list[dict], total_year: int, theme_name: str) -> str:
    t = THEMES[theme_name]
    width, height = 960, 320
    pad_l, pad_r, pad_t, pad_b = 64, 34, 88, 52
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    counts = [int(d["contributionCount"]) for d in days]
    max_val = max(counts, default=0)
    y_max = max(4, int(math.ceil(max_val / 2.0) * 2)) if max_val > 0 else 4
    total_period = sum(counts)
    peak_val = max_val

    n = len(days)
    points: list[tuple[float, float]] = []
    for idx, count in enumerate(counts):
        x = pad_l + (plot_w * idx / max(n - 1, 1))
        y = pad_t + plot_h - (plot_h * (count / y_max))
        points.append((x, y))

    line_d = monotone_path(points)
    base_y = pad_t + plot_h
    area_d = (
        f"{line_d} L {points[-1][0]:.2f} {base_y:.2f} L {points[0][0]:.2f} {base_y:.2f} Z"
        if points
        else ""
    )

    grid_lines = []
    for step in range(5):
        frac = step / 4.0
        y = base_y - frac * plot_h
        val = int(round(frac * y_max))
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            f'stroke="{t["grid"]}" stroke-width="1" stroke-dasharray="4 4"/>'
        )
        grid_lines.append(
            f'<text x="{pad_l - 12}" y="{y + 4:.1f}" text-anchor="end" '
            f'fill="{t["axis"]}" font-size="12" class="mono">{val}</text>'
        )

    x_labels = []
    tick_indices = list(range(0, n, 5))
    if (n - 1) not in tick_indices and n > 0:
        if tick_indices and (n - 1) - tick_indices[-1] < 3:
            tick_indices[-1] = n - 1
        else:
            tick_indices.append(n - 1)

    for idx in tick_indices:
        x = points[idx][0]
        label = format_short_date(days[idx]["date"])
        x_labels.append(
            f'<text x="{x:.1f}" y="{base_y + 24}" text-anchor="middle" '
            f'fill="{t["axis"]}" font-size="12" class="mono">{label}</text>'
        )

    circles = []
    for (x, y), count in zip(points, counts):
        r = 4.2 if count > 0 else 2.2
        sw = 2.0 if count > 0 else 1.2
        circles.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" '
            f'fill="{t["point_fill"]}" stroke="{t["point_stroke"]}" stroke-width="{sw}"/>'
        )

    date_range = (
        f"{format_short_date(days[0]['date'])} – {format_short_date(days[-1]['date'])}"
        if days
        else "Last 31 Days"
    )

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Contribution Activity Graph for {esc(username)}">
  <title>Contribution Activity Graph for {esc(username)}</title>
  <defs>
    <linearGradient id="area-grad-{theme_name}" x1="0" y1="{pad_t}" x2="0" y2="{base_y}" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t["area_top"]}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t["area_bottom"]}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="line-grad-{theme_name}" x1="{pad_l}" y1="0" x2="{width - pad_r}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t["area_top"]}"/>
      <stop offset="100%" stop-color="{t["line"]}"/>
    </linearGradient>
    <style>
      .sans {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="14" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.5"/>

  <text x="32" y="38" fill="{t["title"]}" font-size="18.5" font-weight="700" class="sans">Himanshu's Contribution Activity</text>
  <text x="32" y="60" fill="{t["subtitle"]}" font-size="12.5" class="mono">{esc(date_range)} · @{esc(username)}</text>

  <rect x="{width - 368}" y="22" width="336" height="36" rx="10" fill="{t["badge_bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="{width - 200}" y="44" text-anchor="middle" fill="{t["badge_text"]}" font-size="12.5" font-weight="600" class="mono">{len(days)}d: {total_period}  ·  Peak: {peak_val}/day  ·  Year: {total_year}</text>

  {"".join(grid_lines)}

  <path d="{area_d}" fill="url(#area-grad-{theme_name})"/>
  <path d="{line_d}" stroke="url(#line-grad-{theme_name})" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>

  {"".join(circles)}

  {"".join(x_labels)}
</svg>
"""


def compute_rank(commits: int, prs: int, stars: int, repos: int) -> tuple[str, float]:
    score = commits * 2.0 + prs * 4.0 + stars * 3.0 + repos * 1.5
    pct = min(96.0, max(24.0, 20.0 + math.log1p(score) * 16.0))
    if score >= 350:
        grade = "A+"
    elif score >= 200:
        grade = "A"
    elif score >= 110:
        grade = "A-"
    elif score >= 60:
        grade = "B+"
    elif score >= 30:
        grade = "B"
    else:
        grade = "B-"
    return grade, pct


def render_stats_svg(user: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 430, 184

    cc = user["contributionsCollection"]
    commits = int(cc.get("totalCommitContributions", 0))
    prs = int(user.get("pullRequests", {}).get("totalCount", 0))
    issues = int(user.get("issues", {}).get("totalCount", 0))
    repos_node = user.get("repositories", {})
    repo_count = int(repos_node.get("totalCount", 0))
    stars = sum(int(r.get("stargazerCount", 0)) for r in repos_node.get("nodes", []))
    total_contribs = int(cc.get("contributionCalendar", {}).get("totalContributions", 0))

    grade, pct = compute_rank(commits, prs, stars, repo_count)
    cx, cy, radius = 352, 102, 38
    circ = 2 * math.pi * radius
    dash = circ * (pct / 100.0)

    rows = [
        ("Total Commits (1y):", str(commits), "M8 1a7 7 0 1 0 0 14A7 7 0 0 0 8 1zm0 2.5a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9zm0 2a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z"),
        ("Total PRs:", str(prs), "M4 3a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm0 8a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm8 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zM4 6v5m8 0V6.5A2.5 2.5 0 0 0 9.5 4H8"),
        ("Contributions (1y):", str(total_contribs), "M8 1.5l1.9 3.9 4.3.6-3.1 3 .7 4.3L8 11.2 4.2 13.3l.7-4.3-3.1-3 4.3-.6z"),
        ("Public Repos:", str(repo_count), "M2 2.5A1.5 1.5 0 0 1 3.5 1h9A1.5 1.5 0 0 1 14 2.5v11a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 2 13.5v-11zM5 4.5h6M5 8h6M5 11.5h4"),
        ("Stars / Issues:", f"{stars} / {issues}", "M8 1.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zm0 3.2v3.8m0 2.2v.1"),
    ]

    row_svgs = []
    for idx, (label, val, path_d) in enumerate(rows):
        y = 66 + idx * 24
        row_svgs.append(
            f'<g transform="translate(22, {y - 12})">'
            f'<path d="{path_d}" stroke="{t["icon"]}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f"</g>"
            f'<text x="46" y="{y}" fill="{t["text"]}" font-size="13" font-weight="600" class="sans">{esc(label)}</text>'
            f'<text x="270" y="{y}" text-anchor="end" fill="{t["value"]}" font-size="13" font-weight="700" class="mono">{esc(val)}</text>'
        )

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Himanshu's GitHub Stats: {commits} commits, {prs} PRs, {total_contribs} yearly contributions, {repo_count} public repos">
  <title>Himanshu's GitHub Stats</title>
  <defs>
    <style>
      .sans {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }}
    </style>
  </defs>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.3"/>
  <text x="22" y="34" fill="{t["title"]}" font-size="17" font-weight="800" class="sans">Himanshu's GitHub Stats</text>
  {"".join(row_svgs)}
  <circle cx="{cx}" cy="{cy}" r="{radius}" stroke="{t["ring_bg"]}" stroke-width="6"/>
  <circle cx="{cx}" cy="{cy}" r="{radius}" stroke="{t["ring"]}" stroke-width="6" stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>
  <text x="{cx}" y="{cy + 7}" text-anchor="middle" fill="{t["value"]}" font-size="22" font-weight="800" class="sans">{esc(grade)}</text>
</svg>
"""


def render_top_langs_svg(user: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 430, 184

    totals: dict[str, tuple[int, str]] = {}
    for repo in user.get("repositories", {}).get("nodes", []):
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            if name.lower() in HIDDEN_LANGS:
                continue
            color = edge["node"].get("color") or "#38BDF8"
            size = int(edge["size"])
            prev_size, prev_color = totals.get(name, (0, color))
            totals[name] = (prev_size + size, prev_color or color)

    ranked = sorted(totals.items(), key=lambda kv: kv[1][0], reverse=True)[:6]
    total_bytes = sum(v[0] for _, v in ranked) or 1

    bar_x, bar_y, bar_w, bar_h = 22, 54, 386, 10
    bx = float(bar_x)
    bar_segs = []
    for name, (size, color) in ranked:
        seg_w = (size / total_bytes) * bar_w
        bar_segs.append(
            f'<rect x="{bx:.2f}" y="{bar_y}" width="{max(seg_w, 2.0):.2f}" height="{bar_h}" fill="{esc(color)}"/>'
        )
        bx += seg_w

    legend_items = []
    for idx, (name, (size, color)) in enumerate(ranked):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * 198
        ly = 94 + row * 30
        pct = (size / total_bytes) * 100.0
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{esc(color)}"/>'
            f'<text x="{lx + 18}" y="{ly}" fill="{t["text"]}" font-size="13" font-weight="600" class="sans">{esc(name)} '
            f'<tspan fill="{t["subtitle"]}" font-size="12" class="mono">{pct:.1f}%</tspan></text>'
        )

    summary = ", ".join(f"{n} {(s / total_bytes) * 100:.1f}%" for n, (s, _) in ranked)

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Most Used Languages: {esc(summary)}">
  <title>Most Used Languages</title>
  <defs>
    <clipPath id="lang-bar-clip-{theme_name}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }}
    </style>
  </defs>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.3"/>
  <text x="22" y="34" fill="{t["title"]}" font-size="17" font-weight="800" class="sans">Most Used Languages</text>
  <g clip-path="url(#lang-bar-clip-{theme_name})">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="{t["ring_bg"]}"/>
    {"".join(bar_segs)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate self-hosted GitHub analytics SVGs.")
    parser.add_argument("--username", required=True, help="GitHub username")
    parser.add_argument("--out-dir", default="dist", help="Output directory for SVGs")
    parser.add_argument("--days", type=int, default=31, help="Number of recent days to plot")
    parser.add_argument("--input", help="Optional path to pre-fetched GraphQL JSON")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
        user = raw["data"]["user"] if "data" in raw else raw
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
            return 1
        user = fetch_user_analytics(args.username, token)

    cal = user["contributionsCollection"]["contributionCalendar"]
    all_days = [
        day
        for week in cal.get("weeks", [])
        for day in week.get("contributionDays", [])
    ]
    recent_days = all_days[-args.days :]
    total_year = int(cal.get("totalContributions", sum(d["contributionCount"] for d in recent_days)))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {}
    for theme in ("dark", "light"):
        outputs[out_dir / f"activity-graph-{theme}.svg"] = render_activity_svg(
            args.username, recent_days, total_year, theme
        )
        outputs[out_dir / f"stats-{theme}.svg"] = render_stats_svg(user, theme)
        outputs[out_dir / f"top-langs-{theme}.svg"] = render_top_langs_svg(user, theme)

    for out_path, svg in outputs.items():
        ET.fromstring(svg)
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
