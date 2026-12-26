#!/usr/bin/env python3
"""Generate and validate adaptive dark/light SVG cards for Himanshu Rattan's GitHub profile.

Design system invariants enforced automatically:
- 1:1 native-to-rendered width matching an exact 864px GitHub README grid:
  - 2-column rows (Hero, Connect, Experience, Tech Stack, Projects): 2 x 430px (+ ~4px space = 864px)
  - 3-column row (Credentials): 3 x 285px (+ ~9px spaces = 864px)
  - 4-column row (Impact KPIs): 4 x 213px (+ ~12px spaces = 864px)
- WCAG 2.1 AA (>= 4.5:1) contrast verified for all dark & light text tokens
- Strict non-overflow assertions for pills, chips, and project tags (zero silent drops)
- Valid XML, <title> accessibility, and prefers-reduced-motion support
"""

from __future__ import annotations

import argparse
import html
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


# Exact 1:1 card widths matching README.md
W_HALF = 430
W_THIRD = 285
W_QUARTER = 213

THEMES = {
    "dark": {
        "bg": "#0B1926",
        "bg_alt": "#07111A",
        "code_bg": "#07111A",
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
        "code_bg": "#FFFFFF",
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
    w, h = W_HALF, 218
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

    pills = [
        (".NET Core", "teal"),
        ("C++17", "sky"),
        ("Full-Stack", "blue"),
        ("Flutter", "cyan"),
        ("AWS", "amber"),
    ]
    px = 22
    pill_svgs = []
    for label, ck in pills:
        pw = max(46, int(len(label) * 7.2 + 16))
        if px + pw > w - 16:
            raise ValueError(f"Hero identity pill '{label}' overflows x={px + pw} > {w - 16}")
        pill_svgs.append(
            f'<rect x="{px}" y="136" width="{pw}" height="24" rx="12" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{px + pw / 2:.1f}" y="152" text-anchor="middle" fill="{t[ck]}" font-size="11.2" font-weight="700" class="mono">{esc(label)}</text>'
        )
        px += pw + 6

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="url(#{grad_id})"/>
    <circle class="pulse" cx="28" cy="32" r="4" fill="{t['bar_teal']}"/>
    <text x="40" y="36" fill="{t['teal']}" font-size="11.5" font-weight="700" letter-spacing="0.7" class="mono">PUNE, INDIA  ·  AWS CERTIFIED</text>
    <text x="22" y="84" fill="{t['text']}" font-size="34" font-weight="800" letter-spacing="-0.8" class="sans">Himanshu Rattan</text>
    <text x="22" y="114" fill="{t['sub']}" font-size="14.5" font-weight="600" class="sans">Associate SDE I @ Jackson Hewitt</text>
    {''.join(pill_svgs)}
    <text x="22" y="190" fill="{t['muted']}" font-size="12" class="mono">&gt; "code and leave else on git"<tspan class="cursor" fill="{t['teal']}">_</tspan></text>"""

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


def render_hero_code(theme: str) -> str:
    t = THEMES[theme]
    w, h = W_HALF, 218
    grad_id = f"hero-code-bar-{theme}"
    extra_defs = f"""<linearGradient id="{grad_id}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['bar_sky']}"/>
      <stop offset="55%" stop-color="{t['bar_teal']}"/>
      <stop offset="100%" stop-color="{t['bar_amber']}"/>
    </linearGradient>"""

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="url(#{grad_id})"/>
    <circle cx="24" cy="27" r="4.5" fill="#F43F5E"/>
    <circle cx="40" cy="27" r="4.5" fill="#F59E0B"/>
    <circle cx="56" cy="27" r="4.5" fill="#10B981"/>
    <text x="74" y="31" fill="{t['muted']}" font-size="11.5" font-weight="600" class="mono">EngineerProfile.cs</text>
    <line x1="0" y1="45" x2="{w}" y2="45" stroke="{t['border']}" stroke-width="1"/>
    <text x="22" y="75" fill="{t['sky']}" font-size="12.5" font-weight="600" class="mono">EngineerProfile <tspan fill="{t['text']}">dev</tspan> <tspan fill="{t['muted']}">=</tspan> <tspan fill="{t['teal']}">new</tspan><tspan fill="{t['muted']}">()</tspan> {{</text>
    <text x="38" y="101" fill="{t['muted']}" font-size="12" class="mono">Role    = <tspan fill="{t['amber']}">"SDE I @ Jackson Hewitt"</tspan>,</text>
    <text x="38" y="125" fill="{t['muted']}" font-size="12" class="mono">Backend = <tspan fill="{t['teal']}">".NET Core · Spring · Node"</tspan>,</text>
    <text x="38" y="149" fill="{t['muted']}" font-size="12" class="mono">Systems = <tspan fill="{t['sky']}">"C++17 · Qt6 · Boost.Beast"</tspan>,</text>
    <text x="38" y="173" fill="{t['muted']}" font-size="12" class="mono">Apps    = <tspan fill="{t['emerald']}">"React 19 · Flutter · AWS"</tspan></text>
    <text x="22" y="197" fill="{t['muted']}" font-size="12.5" class="mono">}};</text>"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=14,
        clip_id=f"clip-hero-code-{theme}",
        title_text="EngineerProfile.cs — .NET Core, Spring Boot, Node, C++17, Qt6, Boost.Beast, React 19, Flutter, AWS",
        bg=t["code_bg"],
        border=t["border"],
        body=body,
        extra_defs=extra_defs,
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
    <text x="410" y="38" text-anchor="end" fill="{t['muted']}" font-size="15" font-weight="700" class="sans">↗</text>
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


def render_impact_card(
    theme: str,
    key: str,
    value: str,
    label: str,
    sub1: str,
    sub2: str,
    color_key: str,
) -> str:
    t = THEMES[theme]
    text_c = t[color_key]
    bar_c = t[f"bar_{color_key}"]
    w, h = W_QUARTER, 122

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="{bar_c}"/>
    <text x="16" y="45" fill="{t['text']}" font-size="28" font-weight="800" letter-spacing="-0.6" class="sans">{esc(value)}</text>
    <text x="16" y="69" fill="{text_c}" font-size="13.5" font-weight="700" class="sans">{esc(label)}</text>
    <text x="16" y="91" fill="{t['muted']}" font-size="11.8" class="mono">{esc(sub1)}</text>
    <text x="16" y="107" fill="{t['muted']}" font-size="11.8" class="mono">{esc(sub2)}</text>"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=12,
        clip_id=f"clip-imp-{key}-{theme}",
        title_text=f"{value} {label} — {sub1} {sub2}",
        bg=t["bg"],
        border=t["border"],
        body=body,
    )


def render_experience_card(
    theme: str,
    key: str,
    monogram: str,
    company: str,
    role_meta: str,
    accent_key: str,
    chips: list[tuple[str, str]],
    bullets: list[str],
) -> str:
    t = THEMES[theme]
    text_c = t[accent_key]
    bar_c = t[f"bar_{accent_key}"]
    w, h = W_HALF, 248

    cx = 24
    chip_svgs = []
    for text, ck in chips:
        cw = max(84, int(len(text) * 7.2 + 20))
        if cx + cw > w - 16:
            raise ValueError(f"Experience chip '{text}' overflows {cx + cw} > {w - 16}")
        chip_svgs.append(
            f'<rect x="{cx}" y="78" width="{cw}" height="24" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="94" text-anchor="middle" fill="{t[ck]}" font-size="11.2" font-weight="700" letter-spacing="0.4" class="mono">{esc(text)}</text>'
        )
        cx += cw + 8

    bullet_svgs = []
    for idx, b in enumerate(bullets):
        by = 130 + idx * 27
        bullet_svgs.append(
            f'<circle cx="29" cy="{by - 4}" r="2.7" fill="{bar_c}"/>'
            f'<text x="40" y="{by}" fill="{t["sub"]}" font-size="12.8" class="sans">{esc(b)}</text>'
        )

    body = f"""<rect x="0" y="0" width="5" height="{h}" fill="{bar_c}"/>
    <rect x="24" y="22" width="40" height="40" rx="10" fill="{bar_c}" fill-opacity="{t['tint_opacity']}" stroke="{bar_c}" stroke-opacity="0.5" stroke-width="1.2"/>
    <text x="44" y="48" text-anchor="middle" fill="{text_c}" font-size="16" font-weight="800" class="sans">{esc(monogram)}</text>
    <text x="76" y="39" fill="{t['text']}" font-size="18" font-weight="800" class="sans">{esc(company)}</text>
    <text x="76" y="58" fill="{t['muted']}" font-size="12" class="mono">{esc(role_meta)}</text>
    {''.join(chip_svgs)}
    {''.join(bullet_svgs)}"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=14,
        clip_id=f"clip-exp-{key}-{theme}",
        title_text=f"{company} — {role_meta}",
        bg=t["bg_alt"],
        border=t["border"],
        body=body,
    )


def render_credential_card(
    theme: str,
    key: str,
    kicker: str,
    title: str,
    subtitle: str,
    color_key: str,
) -> str:
    t = THEMES[theme]
    text_c = t[color_key]
    bar_c = t[f"bar_{color_key}"]
    w, h = W_THIRD, 86

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="{bar_c}"/>
    <circle cx="20" cy="25" r="3.8" fill="{bar_c}"/>
    <text x="31" y="29" fill="{text_c}" font-size="11.2" font-weight="700" letter-spacing="0.7" class="mono">{esc(kicker)}</text>
    <text x="16" y="52" fill="{t['text']}" font-size="14.5" font-weight="800" class="sans">{esc(title)}</text>
    <text x="16" y="71" fill="{t['muted']}" font-size="12" class="mono">{esc(subtitle)}</text>"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=12,
        clip_id=f"clip-cred-{key}-{theme}",
        title_text=f"{title} — {subtitle}",
        bg=t["bg_alt"],
        border=t["border"],
        body=body,
    )


def render_stack_card(theme: str, key: str, title: str, color_key: str, items: list[str]) -> str:
    t = THEMES[theme]
    text_c = t[color_key]
    bar_c = t[f"bar_{color_key}"]
    w, h = W_HALF, 132

    x_start, x_max = 18, w - 18
    cx, cy = x_start, 48
    rows = 1
    chip_svgs = []
    for item in items:
        cw = max(44, int(len(item) * 7.2 + 18))
        if cx + cw > x_max and cx > x_start:
            cx = x_start
            cy += 36
            rows += 1
        if cy + 28 > h - 12:
            raise ValueError(f"Stack card '{key}' item '{item}' overflows height ({cy + 28} > {h - 12})")
        chip_svgs.append(
            f'<rect x="{cx}" y="{cy}" width="{cw}" height="28" rx="14" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="{cy + 18}" text-anchor="middle" fill="{t["pill_text"]}" font-size="11.8" font-weight="600" class="mono">{esc(item)}</text>'
        )
        cx += cw + 7

    if rows != 2:
        raise ValueError(f"Stack card '{key}' expected exactly 2 balanced rows, got {rows}")

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="{bar_c}"/>
    <circle cx="24" cy="26" r="4.2" fill="{bar_c}"/>
    <text x="36" y="30" fill="{text_c}" font-size="12" font-weight="700" letter-spacing="0.8" class="mono">{esc(title)}</text>
    {''.join(chip_svgs)}"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=14,
        clip_id=f"clip-stk-{key}-{theme}",
        title_text=f"{title}: {', '.join(items)}",
        bg=t["bg"],
        border=t["border"],
        body=body,
    )


def render_project_card(
    theme: str,
    key: str,
    category: str,
    title: str,
    line1: str,
    line2: str,
    color_key: str,
    tags: list[str],
) -> str:
    t = THEMES[theme]
    text_c = t[color_key]
    bar_c = t[f"bar_{color_key}"]
    w, h = W_HALF, 178

    tx = 20
    tag_svgs = []
    for tag in tags:
        tw = max(48, int(len(tag) * 7.1 + 18))
        if tx + tw > w - 18:
            raise ValueError(f"Project card '{key}' tag '{tag}' overflows ({tx + tw} > {w - 18})")
        tag_svgs.append(
            f'<rect x="{tx}" y="136" width="{tw}" height="24" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="152" text-anchor="middle" fill="{t["pill_text"]}" font-size="11.4" font-weight="600" class="mono">{esc(tag)}</text>'
        )
        tx += tw + 7

    body = f"""<rect x="0" y="0" width="{w}" height="3.5" fill="{bar_c}"/>
    <circle cx="26" cy="30" r="4.2" fill="{bar_c}"/>
    <text x="38" y="34" fill="{text_c}" font-size="11.5" font-weight="700" letter-spacing="0.8" class="mono">{esc(category)}</text>
    <text x="{w - 20}" y="34" text-anchor="end" fill="{t['muted']}" font-size="14" font-weight="700" class="sans">↗</text>
    <text x="20" y="64" fill="{t['text']}" font-size="18.5" font-weight="800" class="sans">{esc(title)}</text>
    <text x="20" y="92" fill="{t['sub']}" font-size="13" class="sans">{esc(line1)}</text>
    <text x="20" y="112" fill="{t['sub']}" font-size="13" class="sans">{esc(line2)}</text>
    {''.join(tag_svgs)}"""

    return svg_card_shell(
        w=w,
        h=h,
        rx=14,
        clip_id=f"clip-prj-{key}-{theme}",
        title_text=f"{title} ({category}) — {line1} {line2}",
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

    impacts = [
        ("latency", "98%", "Latency Cut", "6s → ~100ms API", "indexing & JMeter", "teal"),
        ("pdfs", "75k+", "PDFs Processed", "Multi-threaded", "batch engine", "sky"),
        ("nodes", "1,000+", "Monitored Nodes", "C++ Boost.Beast", "& Qt6 telemetry", "cyan"),
        ("apis", "30+", "Production APIs", ".NET Core &", "Spring Boot 3", "blue"),
    ]

    experiences = [
        (
            "jackson-hewitt",
            "JH",
            "Jackson Hewitt",
            "Associate SDE I · Sep 2025 – Present",
            "teal",
            [("-98% LATENCY", "teal"), ("75K+ PDFS", "sky"), ("AI AGENTS", "amber")],
            [
                "Shipped 30+ Web APIs across .NET microservices & monoliths",
                "Built internal AI agents & cut legacy vendor cost by 5%",
                "Multi-threaded 75k+ PDF batch engine & JMeter profiling",
                "High-concurrency scheduling APIs, tests & Agile leadership",
            ],
        ),
        (
            "incedo",
            "IN",
            "Incedo Inc.",
            "Software Engineer · Jan – Sep 2024",
            "sky",
            [("1,000+ NODES", "sky"), ("30% FASTER", "teal"), ("2× MYSQL", "amber")],
            [
                "Spearheaded end-to-end Linux Network Monitor in C++",
                "Improved network response time by 30% under load",
                "Optimized Linux resource usage by 20% & MySQL 2×",
                "Authored system architecture & technical design specs",
            ],
        ),
    ]

    credentials = [
        ("cdac", "PG-DAC · GRADE A", "C-DAC Pune", "Feb – Aug 2025", "teal"),
        ("cu", "B.E. COMPUTER SCIENCE", "Chandigarh University", "2019 – 2023 · Punjab, IN", "sky"),
        ("certs", "CERTIFICATIONS", "AWS Certified Practitioner", "NPTEL OS Fundamentals", "amber"),
    ]

    stacks = [
        ("languages", "LANGUAGES", "teal", ["C#", "C++17", "C", "Java 21", "Dart", "JavaScript", "SQL", "Groovy"]),
        ("backend", ".NET, BACKEND & SYSTEMS", "sky", [".NET Core", ".NET", "Spring Boot 3", "Node.js", "Boost.Beast", "Qt6", "OpenSSL", "CMake"]),
        ("cloud", "CLOUD & DATA", "amber", ["AWS", "Lambda", "EC2/S3", "SQS", "DynamoDB", "Azure DevOps", "Splunk", "MySQL", "MongoDB"]),
        ("frontend", "FRONTEND, MOBILE & QA", "emerald", ["React 19", "Flutter", "Riverpod", "Vite 7", "Tailwind", "JMeter", "JUnit 5", "ASan/UBSan"]),
    ]

    projects = [
        (
            "nexusevents",
            "FULL-STACK PLATFORM",
            "NexusEvents",
            "Event discovery, ticketing & host studio in Spring Boot 3",
            "and React 19 with JWT RBAC, Stripe, locking & Cloudinary.",
            "teal",
            ["Java 21", "Spring Boot 3", "React 19", "Stripe", "MySQL"],
        ),
        (
            "monitoring",
            "C++ / QT / TLS WEBSOCKETS",
            "Monitoring System",
            "Async wss:// telemetry suite (Boost.Beast, OpenSSL, MySQL)",
            "reading Linux /proc & /sys with dark Qt6 ServerUI & QtCharts.",
            "sky",
            ["C++", "Boost.Beast", "OpenSSL", "Qt6", "MySQL"],
        ),
        (
            "chatcli",
            "C++17 NETWORKING & TUI",
            "ChatCLI-SP",
            "Zero-dep non-blocking POSIX poll() LAN chat with HMAC-SHA256",
            "room auth, DoS defenses, raw-mode TUI & ASan/UBSan tests.",
            "cyan",
            ["C++17", "POSIX poll()", "HMAC-SHA256", "TUI"],
        ),
        (
            "travelgo",
            "CROSS-PLATFORM FLUTTER",
            "TravelGO 2.0",
            "Cross-platform Flutter & Dart travel planner with Riverpod,",
            "Material 3 animations & OWASP MASVS PBKDF2 vault security.",
            "blue",
            ["Flutter", "Dart", "Riverpod", "OWASP MASVS"],
        ),
        (
            "mail-validator",
            "FRONTEND SECURITY & WEB",
            "Mail Validator",
            "Security-hardened email diagnostics with XSS-safe DOM,",
            "standalone typo/disposable checks & AbortController timeouts.",
            "amber",
            ["JavaScript", "XSS-Safe DOM", "HTML5", "CSS3"],
        ),
        (
            "banking-cpp",
            "C++ OOP & PERSISTENCE",
            "Banking System (C++)",
            "Object-oriented console banking engine supporting account",
            "lifecycle, validated transactions & persistent file storage.",
            "emerald",
            ["C++", "OOP", "File I/O", "Console UI"],
        ),
    ]

    files: dict[Path, str] = {}
    for theme in ("dark", "light"):
        files[assets_root / f"header-identity-{theme}.svg"] = render_hero_identity(theme)
        files[assets_root / f"header-code-{theme}.svg"] = render_hero_code(theme)

        for key, badge, title, sub, ck in connects:
            files[out / f"link-{key}-{theme}.svg"] = render_connect_card(theme, key, badge, title, sub, ck)

        for key, val, lbl, s1, s2, ck in impacts:
            files[out / f"impact-{key}-{theme}.svg"] = render_impact_card(theme, key, val, lbl, s1, s2, ck)

        for key, mono, comp, meta, ak, chips, bullets in experiences:
            files[out / f"exp-{key}-{theme}.svg"] = render_experience_card(
                theme, key, mono, comp, meta, ak, chips, bullets
            )

        for key, kicker, title, sub, ck in credentials:
            files[out / f"cred-{key}-{theme}.svg"] = render_credential_card(theme, key, kicker, title, sub, ck)

        for key, title, ck, items in stacks:
            files[out / f"stack-{key}-{theme}.svg"] = render_stack_card(theme, key, title, ck, items)

        for key, cat, title, l1, l2, ck, tags in projects:
            files[out / f"proj-{key}-{theme}.svg"] = render_project_card(
                theme, key, cat, title, l1, l2, ck, tags
            )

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
