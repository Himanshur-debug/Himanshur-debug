#!/usr/bin/env python3
"""Generate dark and light GitHub Contribution Activity Graph SVGs.

Uses GitHub's GraphQL API (via GITHUB_TOKEN) or a local JSON file (--input)
to render self-hosted dark/light area-line activity graphs with zero external
third-party service dependencies.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.request
from pathlib import Path


GRAPHQL_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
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
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#0B1926",
        "border": "#1E3A52",
        "title": "#2DD4BF",
        "subtitle": "#94A3B8",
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
        "title": "#0D9488",
        "subtitle": "#475569",
        "grid": "#E2E8F0",
        "axis": "#64748B",
        "line": "#0284C7",
        "area_top": "#14B8A6",
        "area_bottom": "#F8FAFC",
        "point_fill": "#FFFFFF",
        "point_stroke": "#0D9488",
        "badge_bg": "#ECFEFF",
        "badge_text": "#0F172A",
    },
}


def fetch_calendar(username: str, token: str) -> dict:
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
            "User-Agent": "himanshur-debug-activity-graph",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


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

    # Fritsch-Carlson monotonicity constraint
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


def render_svg(
    username: str,
    days: list[dict],
    total_year: int,
    theme_name: str,
) -> str:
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
        f"{line_d} L {points[-1][0]:.2f} {base_y:.2f} "
        f"L {points[0][0]:.2f} {base_y:.2f} Z"
        if points
        else ""
    )

    # Horizontal gridlines & Y labels (5 ticks)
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

    # X-axis date ticks (every 5 days + last day)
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

    # Data point markers (highlight active days larger)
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

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Contribution Activity Graph for {username}">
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

  <!-- Header -->
  <text x="32" y="38" fill="{t["title"]}" font-size="18.5" font-weight="700" class="sans">Himanshu's Contribution Activity</text>
  <text x="32" y="60" fill="{t["subtitle"]}" font-size="12.5" class="mono">{date_range} · @{username}</text>

  <!-- Summary Pill -->
  <rect x="{width - 368}" y="22" width="336" height="36" rx="10" fill="{t["badge_bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="{width - 200}" y="44" text-anchor="middle" fill="{t["badge_text"]}" font-size="12.5" font-weight="600" class="mono">31d: {total_period}  ·  Peak: {peak_val}/day  ·  Year: {total_year}</text>

  <!-- Gridlines & Y Labels -->
  {"".join(grid_lines)}

  <!-- Area & Smooth Line -->
  <path d="{area_d}" fill="url(#area-grad-{theme_name})"/>
  <path d="{line_d}" stroke="url(#line-grad-{theme_name})" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>

  <!-- Data Points -->
  {"".join(circles)}

  <!-- X Labels -->
  {"".join(x_labels)}
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate GitHub activity graph SVGs.")
    parser.add_argument("--username", required=True, help="GitHub username")
    parser.add_argument("--out-dir", default="dist", help="Output directory for SVGs")
    parser.add_argument("--days", type=int, default=31, help="Number of recent days to plot")
    parser.add_argument("--input", help="Optional path to pre-fetched calendar JSON")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
        if "data" in raw:
            cal = raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        else:
            cal = raw
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
            return 1
        cal = fetch_calendar(args.username, token)

    all_days = [
        day
        for week in cal.get("weeks", [])
        for day in week.get("contributionDays", [])
    ]
    recent_days = all_days[-args.days :]
    total_year = int(cal.get("totalContributions", sum(d["contributionCount"] for d in recent_days)))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme in ("dark", "light"):
        svg = render_svg(args.username, recent_days, total_year, theme)
        out_path = out_dir / f"activity-graph-{theme}.svg"
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
