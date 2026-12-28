#!/usr/bin/env python3
"""Generate and validate adaptive dark/light SVG cards for Himanshu Rattan's GitHub profile.

Design system invariants enforced automatically:
- Clean desktop proportions for GitHub's ~828–896px profile README container:
  - Full-width Hero Identity banner: 820 x 160
  - 2-column Direct Connect cards (2 x 2): 400 x 66
- WCAG 2.1 AA (>= 4.5:1) contrast verified for all dark & light text tokens
- Strict non-overflow assertions for pills and card subtitles (zero silent drops)
- Valid XML, <title> accessibility, and prefers-reduced-motion support
"""

from __future__ import annotations

import argparse
import html
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


# Native SVG dimensions matching README.md layout
W_HERO = 820
W_HALF = 400

THEMES = {
    "dark": {
        "bg": "#0B1926",
        "bg_alt": "#07111A",
        "border": "#1E3A52",
        "text": "#F8FAFC",
        "sub": "#CBD5E1",
        "muted": "#94A3B8",
        "pill_bg": "#122A3E",
        "pill_border": "#1E3A52",
        "pill_text": "#E2E8F0",
        "tint_opacity": "0.15",
        # Text-safe WCAG AA/AAA tokens
        "teal": "#2DD4BF",
        "sky": "#38BDF8",
        "cyan": "#22D3EE",
        "blue": "#60A5FA",
        "amber": "#F59E0B",
        "emerald": "#34D399",
        # Vivid accent bars/dots
        "bar_teal": "#2DD4BF",
        "bar_sky": "#38BDF8",
        "bar_cyan": "#22D3EE",
        "bar_blue": "#60A5FA",
        "bar_amber": "#F59E0B",
        "bar_emerald": "#34D399",
    },
    "light": {
        "bg": "#F8FAFC",
        "bg_alt": "#FFFFFF",
        "border": "#CBD5E1",
        "text": "#0F172A",
        "sub": "#334155",
        "muted": "#475569",
        "pill_bg": "#F1F5F9",
        "pill_border": "#CBD5E1",
        "pill_text": "#0F172A",
        "tint_opacity": "0.08",
        # Darkened WCAG AA (>= 4.5:1) text tokens on #F8FAFC / #FFFFFF / #F1F5F9
        "teal": "#0F766E",
        "sky": "#0369A1",
        "cyan": "#0E7490",
        "blue": "#1D4ED8",
        "amber": "#9A3412",
        "emerald": "#047857",
        # Vivid accent bars/dots (decorative UI accents)
        "bar_teal": "#0D9488",
        "bar_sky": "#0284C7",
        "bar_cyan": "#0891B2",
        "bar_blue": "#2563EB",
        "bar_amber": "#D97706",
        "bar_emerald": "#059669",
    },
}

BASE_CSS = (
    ".sans { font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }\n"
    "      .mono { font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }"
)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def _rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = _rel_luminance(fg), _rel_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def verify_theme_contrast() -> None:
    """Assert WCAG 2.1 AA (>= 4.5:1) for every text token across both themes."""
    for name, t in THEMES.items():
        surfaces = [t["bg"], t["bg_alt"], t["pill_bg"]]
        tokens = ["text", "sub", "muted", "teal", "sky", "cyan", "blue", "amber", "emerald"]
        for tok in tokens:
            for surf in surfaces:
                ratio = contrast_ratio(t[tok], surf)
                if ratio < 4.5:
                    raise ValueError(
                        f"WCAG AA failure in {name}: {tok} ({t[tok]}) on {surf} = {ratio:.2f}:1 (< 4.5:1)"
                    )


def svg_card_shell(
    *,
    w: int,
    h: int,
    rx: int,
    clip_id: str,
    title_text: str,
    bg: str,
    border: str,
    body: str,
    extra_defs: str = "",
    extra_css: str = "",
) -> str:
    css = f"{BASE_CSS}\n      {extra_css}".rstrip() if extra_css else BASE_CSS
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title_text)}">
  <title>{esc(title_text)}</title>
  <defs>
    <clipPath id="{esc(clip_id)}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}"/>
    </clipPath>
    {extra_defs}
    <style>
      {css}
    </style>
  </defs>
  <g clip-path="url(#{esc(clip_id)})">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}" fill="{bg}"/>
    {body}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}" stroke="{border}" stroke-width="1.3"/>
</svg>
"""


def render_hero_identity(theme: str) -> str:
    t = THEMES[theme]
    w, h = W_HERO, 160
    grad_id = f"hero-id-bar-{theme}"
    extra_defs = f"""<linearGradient id="{grad_id}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['bar_teal']}"/>
      <stop offset="55%" stop-color="{t['bar_sky']}"/>
      <stop offset="100%" stop-color="{t['bar_amber']}"/>
    </linearGradient>"""
    extra_css = (
        "@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }\n"
        "      @keyframes blink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }\n"
        "      .pulse { animation: pulseDot 2.4s ease-in-out infinite; }\n"
        "      .cursor { animation: blink 1.1s step-end infinite; }\n"
        "      @media (prefers-reduced-motion: reduce) { .pulse, .cursor { animation: none; } }"
    )

    pill_rows = [
        [(".NET Core", "teal"), ("C++17", "sky"), ("Full-Stack", "blue")],
        [("Flutter", "cyan"), ("AWS", "amber")],
    ]
    right_x = 472
    pill_svgs = []
    for row_idx, row in enumerate(pill_rows):
        px = right_x
        py = 52 + row_idx * 37
        for label, ck in row:
            pw = max(60, int(len(label) * 7.6 + 26))
            if px + pw > w - 24:
                raise ValueError(f"Hero identity pill '{label}' overflows x={px + pw} > {w - 24}")
            pill_svgs.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="28" rx="14" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
                f'<text x="{px + pw / 2:.1f}" y="{py + 18}" text-anchor="middle" fill="{t[ck]}" font-size="11.5" font-weight="700" class="mono">{esc(label)}</text>'
            )
            px += pw + 8

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="url(#{grad_id})"/>
    <circle class="pulse" cx="34" cy="30" r="4" fill="{t['bar_teal']}"/>
    <text x="46" y="34" fill="{t['teal']}" font-size="11.5" font-weight="700" letter-spacing="0.7" class="mono">PUNE, INDIA  ·  AWS CERTIFIED</text>
    <text x="28" y="80" fill="{t['text']}" font-size="36" font-weight="800" letter-spacing="-0.8" class="sans">Himanshu Rattan</text>
    <text x="28" y="109" fill="{t['sub']}" font-size="15" font-weight="600" class="sans">Associate SDE I @ Jackson Hewitt</text>
    <text x="28" y="138" fill="{t['muted']}" font-size="12" class="mono">&gt; "code and leave else on git"<tspan class="cursor" fill="{t['teal']}">_</tspan></text>
    <line x1="440" y1="22" x2="440" y2="138" stroke="{t['border']}" stroke-width="1" stroke-opacity="0.7"/>
    <text x="{right_x}" y="34" fill="{t['muted']}" font-size="11" font-weight="700" letter-spacing="1.0" class="mono">CORE STACK</text>
    {''.join(pill_svgs)}
    <text x="{right_x}" y="138" fill="{t['muted']}" font-size="11.5" class="mono">Backend · Systems · Cloud</text>"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=14,
        clip_id=f"clip-hero-id-{theme}",
        title_text="Himanshu Rattan — Associate Software Developer I at Jackson Hewitt (.NET Core, C++17, Full-Stack, Flutter, AWS)",
        bg=t["bg"],
        border=t["border"],
        body=body,
        extra_defs=extra_defs,
        extra_css=extra_css,
    )


def render_connect_card(
    theme: str,
    key: str,
    badge: str,
    title: str,
    subtitle: str,
    color_key: str,
) -> str:
    t = THEMES[theme]
    text_c = t[color_key]
    bar_c = t[f"bar_{color_key}"]
    w, h = W_HALF, 66

    # Guard against horizontal overflow
    est_sub_end = 68 + len(subtitle) * 7.2
    if est_sub_end > w - 28:
        raise ValueError(f"Connect card '{key}' subtitle '{subtitle}' may overflow ({est_sub_end:.1f} > {w - 28})")

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="{bar_c}"/>
    <rect x="16" y="16" width="36" height="36" rx="9" fill="{bar_c}" fill-opacity="{t['tint_opacity']}" stroke="{bar_c}" stroke-opacity="0.45" stroke-width="1.1"/>
    <text x="34" y="39" text-anchor="middle" fill="{text_c}" font-size="13.5" font-weight="800" class="mono">{esc(badge)}</text>
    <text x="66" y="32" fill="{t['text']}" font-size="14.5" font-weight="800" class="sans">{esc(title)}</text>
    <text x="{w - 20}" y="38" text-anchor="end" fill="{t['muted']}" font-size="15" font-weight="700" class="sans">↗</text>
    <text x="66" y="50" fill="{t['muted']}" font-size="12" class="mono">{esc(subtitle)}</text>"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=12,
        clip_id=f"clip-lnk-{key}-{theme}",
        title_text=f"{title} — {subtitle}",
        bg=t["bg"],
        border=t["border"],
        body=body,
    )


def build_all() -> dict[Path, str]:
    assets_root = Path(__file__).resolve().parent.parent / "assets"
    out = assets_root / "cards"

    connects = [
        ("portfolio", "{}", "Portfolio", "himanshur-debug.github.io", "teal"),
        ("linkedin", "in", "LinkedIn", "linkedin.com/in/himanshurattan", "sky"),
        ("email", "@", "Email", "himanshu.rattan01@gmail.com", "amber"),
        ("repos", "</>", "Repositories", "github.com/Himanshur-debug · 15+ repos", "emerald"),
    ]

    files: dict[Path, str] = {}
    for theme in ("dark", "light"):
        files[assets_root / f"header-identity-{theme}.svg"] = render_hero_identity(theme)

        for key, badge, title, sub, ck in connects:
            files[out / f"link-{key}-{theme}.svg"] = render_connect_card(theme, key, badge, title, sub, ck)

    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify GitHub profile SVG cards.")
    parser.add_argument("--check", action="store_true", help="Verify generated SVGs match files on disk without writing.")
    args = parser.parse_args()

    verify_theme_contrast()
    files = build_all()

    for path, content in files.items():
        ET.fromstring(content)

    if args.check:
        mismatches = []
        for path, content in files.items():
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                mismatches.append(str(path))
        if mismatches:
            print("SVG drift detected in:", ", ".join(mismatches), file=sys.stderr)
            return 1
        print(f"OK: {len(files)} SVGs verified (WCAG AA + XML + bounds + zero drift)")
        return 0

    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    print(f"Generated and verified {len(files)} SVGs (WCAG AA + XML + bounds)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
