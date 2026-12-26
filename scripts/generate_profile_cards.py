#!/usr/bin/env python3
"""Generate adaptive dark/light SVG UI cards for Himanshu Rattan's GitHub Profile README.

Mix selected:
- Engineering Impact at a Glance: Option 1 (Telemetry Bento KPI cards)
- Experience & Credentials: Option 3 (Spotlight Monogram cards + 3 Credential cards)
- Tech Stack & Toolbox: Option 1 (2x2 Bento Category cards with rounded pills)
- Featured Projects: Option 1 (Clickable Telemetry Bento cards with top accent bar)
"""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path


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
        "teal": "#2DD4BF",
        "sky": "#38BDF8",
        "cyan": "#22D3EE",
        "blue": "#60A5FA",
        "amber": "#F59E0B",
        "emerald": "#34D399",
    },
    "light": {
        "bg": "#F8FAFC",
        "bg_alt": "#FFFFFF",
        "border": "#CBD5E1",
        "text": "#0F172A",
        "sub": "#334155",
        "muted": "#475569",
        "pill_bg": "#EFF6FF",
        "pill_border": "#CBD5E1",
        "pill_text": "#0F172A",
        "teal": "#0D9488",
        "sky": "#0284C7",
        "cyan": "#0891B2",
        "blue": "#2563EB",
        "amber": "#D97706",
        "emerald": "#059669",
    },
}

SVG_STYLE = """
  <style>
    .sans { font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }
    .mono { font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }
  </style>
"""


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def render_impact_card(theme: str, key: str, value: str, label: str, sub1: str, sub2: str, color_key: str) -> str:
    t = THEMES[theme]
    c = t[color_key]
    w, h = 186, 122
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(value)} {esc(label)}">
  <defs>
    <clipPath id="clip-imp-{key}-{theme}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12"/>
    </clipPath>
    {SVG_STYLE}
  </defs>
  <g clip-path="url(#clip-imp-{key}-{theme})">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t['bg']}"/>
    <rect x="0" y="0" width="{w}" height="4" fill="{c}"/>
    <text x="16" y="44" fill="{t['text']}" font-size="27" font-weight="800" letter-spacing="-0.6" class="sans">{esc(value)}</text>
    <text x="16" y="68" fill="{c}" font-size="13.5" font-weight="700" class="sans">{esc(label)}</text>
    <text x="16" y="90" fill="{t['muted']}" font-size="11.5" class="mono">{esc(sub1)}</text>
    <text x="16" y="106" fill="{t['muted']}" font-size="11.5" class="mono">{esc(sub2)}</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12" stroke="{t['border']}" stroke-width="1.3"/>
</svg>
"""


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
    accent = t[accent_key]
    w, h = 440, 244

    # Lay out top impact chips cleanly
    cx = 26
    chip_svgs = []
    for text, ck in chips:
        cc = t[ck]
        cw = max(84, int(len(text) * 7.2 + 22))
        chip_svgs.append(
            f'<rect x="{cx}" y="78" width="{cw}" height="24" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="94" text-anchor="middle" fill="{cc}" font-size="11" font-weight="700" letter-spacing="0.4" class="mono">{esc(text)}</text>'
        )
        cx += cw + 8

    bullet_svgs = []
    for idx, b in enumerate(bullets):
        by = 128 + idx * 26
        bullet_svgs.append(
            f'<circle cx="31" cy="{by - 4}" r="2.6" fill="{accent}"/>'
            f'<text x="42" y="{by}" fill="{t["sub"]}" font-size="12.5" class="sans">{esc(b)}</text>'
        )

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(company)} — {esc(role_meta)}">
  <defs>
    <clipPath id="clip-exp-{key}-{theme}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/>
    </clipPath>
    {SVG_STYLE}
  </defs>
  <g clip-path="url(#clip-exp-{key}-{theme})">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="{t['bg_alt'] if theme == 'dark' else t['bg']}"/>
    <rect x="0" y="0" width="5" height="{h}" fill="{accent}"/>
    <rect x="26" y="22" width="40" height="40" rx="10" fill="{accent}" fill-opacity="0.15" stroke="{accent}" stroke-opacity="0.55" stroke-width="1.2"/>
    <text x="46" y="48" text-anchor="middle" fill="{accent}" font-size="16" font-weight="800" class="sans">{esc(monogram)}</text>
    <text x="78" y="39" fill="{t['text']}" font-size="18" font-weight="800" class="sans">{esc(company)}</text>
    <text x="78" y="58" fill="{t['muted']}" font-size="12" class="mono">{esc(role_meta)}</text>
    {''.join(chip_svgs)}
    {''.join(bullet_svgs)}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" stroke="{t['border']}" stroke-width="1.3"/>
</svg>
"""


def render_credential_card(
    theme: str,
    key: str,
    kicker: str,
    title: str,
    subtitle: str,
    color_key: str,
    highlight_border: bool = False,
) -> str:
    t = THEMES[theme]
    c = t[color_key]
    border = c if highlight_border else t["border"]
    border_opacity = "0.65" if highlight_border else "1"
    w, h = 286, 82
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)} — {esc(subtitle)}">
  <defs>{SVG_STYLE}</defs>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t['bg_alt'] if theme == 'dark' else t['bg']}" stroke="{border}" stroke-opacity="{border_opacity}" stroke-width="1.3"/>
  <circle cx="22" cy="24" r="3.8" fill="{c}"/>
  <text x="33" y="28" fill="{c}" font-size="11" font-weight="700" letter-spacing="0.7" class="mono">{esc(kicker)}</text>
  <text x="18" y="51" fill="{t['text']}" font-size="14.5" font-weight="800" class="sans">{esc(title)}</text>
  <text x="18" y="69" fill="{t['muted']}" font-size="12" class="mono">{esc(subtitle)}</text>
</svg>
"""


def render_stack_card(theme: str, key: str, title: str, color_key: str, items: list[str]) -> str:
    t = THEMES[theme]
    c = t[color_key]
    w, h = 440, 162

    # Auto-wrap pill chips cleanly inside [18..422]
    x_start, x_max = 18, 422
    cx, cy = x_start, 48
    chip_svgs = []
    for item in items:
        cw = max(48, int(len(item) * 7.4 + 22))
        if cx + cw > x_max and cx > x_start:
            cx = x_start
            cy += 36
        chip_svgs.append(
            f'<rect x="{cx}" y="{cy}" width="{cw}" height="28" rx="14" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="{cy + 18}" text-anchor="middle" fill="{t["pill_text"]}" font-size="11.8" font-weight="600" class="mono">{esc(item)}</text>'
        )
        cx += cw + 8

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)} tech stack">
  <defs>
    <clipPath id="clip-stk-{key}-{theme}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/>
    </clipPath>
    {SVG_STYLE}
  </defs>
  <g clip-path="url(#clip-stk-{key}-{theme})">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="{t['bg']}"/>
    <rect x="0" y="0" width="{w}" height="3.5" fill="{c}"/>
    <circle cx="24" cy="26" r="4.2" fill="{c}"/>
    <text x="36" y="30" fill="{c}" font-size="12" font-weight="700" letter-spacing="0.8" class="mono">{esc(title)}</text>
    {''.join(chip_svgs)}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" stroke="{t['border']}" stroke-width="1.3"/>
</svg>
"""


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
    c = t[color_key]
    w, h = 440, 178

    tx = 20
    tag_svgs = []
    for tag in tags:
        tw = max(52, int(len(tag) * 7.1 + 18))
        if tx + tw > 420:
            break
        tag_svgs.append(
            f'<rect x="{tx}" y="136" width="{tw}" height="24" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="152" text-anchor="middle" fill="{t["pill_text"]}" font-size="11.2" font-weight="600" class="mono">{esc(tag)}</text>'
        )
        tx += tw + 7

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)} — {esc(category)}">
  <defs>
    <clipPath id="clip-prj-{key}-{theme}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/>
    </clipPath>
    {SVG_STYLE}
  </defs>
  <g clip-path="url(#clip-prj-{key}-{theme})">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="{t['bg']}"/>
    <rect x="0" y="0" width="{w}" height="3.5" fill="{c}"/>
    <circle cx="26" cy="30" r="4.2" fill="{c}"/>
    <text x="38" y="34" fill="{c}" font-size="11.5" font-weight="700" letter-spacing="0.8" class="mono">{esc(category)}</text>
    <text x="418" y="34" text-anchor="end" fill="{t['muted']}" font-size="14" font-weight="700" class="sans">↗</text>
    <text x="20" y="64" fill="{t['text']}" font-size="18.5" font-weight="800" class="sans">{esc(title)}</text>
    <text x="20" y="92" fill="{t['sub']}" font-size="12.8" class="sans">{esc(line1)}</text>
    <text x="20" y="112" fill="{t['sub']}" font-size="12.8" class="sans">{esc(line2)}</text>
    {''.join(tag_svgs)}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" stroke="{t['border']}" stroke-width="1.3"/>
</svg>
"""


def main() -> int:
    out = Path(__file__).resolve().parent.parent / "assets" / "cards"
    out.mkdir(parents=True, exist_ok=True)

    impacts = [
        ("latency", "98%", "Latency Cut", "6s → ~100ms API", "indexing & JMeter", "teal"),
        ("pdfs", "75k+", "PDFs Processed", "Multi-threaded", "batch engine", "sky"),
        ("nodes", "1,000+", "Monitored Nodes", "C++ Boost.Beast", "& Qt6 telemetry", "cyan"),
        ("apis", "30+", "Production APIs", ".NET Core &", "Spring Boot 3", "blue"),
        ("aws", "AWS", "Cloud Certified", "Practitioner ·", "PG-DAC Grade A", "amber"),
    ]

    experiences = [
        (
            "jackson-hewitt",
            "JH",
            "Jackson Hewitt",
            "Associate SDE I · Sept 2025 – Present",
            "teal",
            [("-98% LATENCY", "teal"), ("75K+ PDFS", "sky"), ("AI AGENTS", "amber")],
            [
                "Shipped 30+ Web APIs across .NET microservices & monoliths",
                "High-concurrency text scheduling & JMeter perf suites",
                "Decommissioned legacy vendor saving 5% org-wide",
                "Automation tests, code reviews & Agile ceremonies",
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
        ("cdac", "PG-DAC · GRADE A", "C-DAC Pune", "Feb 2025 – Aug 2025", "teal", False),
        ("cu", "B.E. COMPUTER SCIENCE", "Chandigarh University", "2019 – 2023 · Punjab, IN", "sky", False),
        ("certs", "CERTIFICATIONS", "AWS Cloud Practitioner", "+ NPTEL OS Fundamentals", "amber", True),
    ]

    stacks = [
        ("languages", "LANGUAGES", "teal", ["C#", "C++17", "C", "Java 21", "Dart", "JavaScript", "SQL", "Groovy"]),
        ("backend", ".NET, BACKEND & SYSTEMS", "sky", [".NET Core", ".NET Framework", "Spring Boot 3", "Node.js", "Boost.Beast", "Qt5/Qt6", "OpenSSL", "CMake"]),
        ("cloud", "CLOUD, DATA & OBSERVABILITY", "amber", ["AWS (Lambda·EC2·S3·SQS)", "DynamoDB", "Azure DevOps", "Splunk", "MySQL", "MongoDB", "SQL Server"]),
        ("frontend", "FRONTEND, MOBILE & QA", "emerald", ["React 19", "Flutter", "Riverpod", "Vite 7", "Tailwind", "JMeter", "JUnit 5", "ASan/UBSan", "Linux"]),
    ]

    projects = [
        (
            "nexusevents",
            "FULL-STACK PLATFORM",
            "NexusEvents",
            "Spring Boot 3 (Java 21) & React 19 event discovery, ticketing",
            "& host studio with JWT RBAC, Stripe, locking & Cloudinary.",
            "teal",
            ["Java 21", "Spring Boot 3", "React 19", "Stripe", "MySQL"],
        ),
        (
            "monitoring",
            "C++ / QT / TLS WEBSOCKETS",
            "Monitoring System",
            "Async wss:// telemetry suite (Boost.Beast, OpenSSL, MySQL)",
            "reading Linux /proc & /sys with dark Qt ServerUI & QtCharts.",
            "sky",
            ["C++", "Boost.Beast", "OpenSSL", "Qt5/Qt6", "MySQL"],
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
            "Flutter / Dart (Android + iOS) travel planner with Riverpod,",
            "Material 3 animations & OWASP MASVS PBKDF2 vault security.",
            "blue",
            ["Flutter", "Dart", "Riverpod", "OWASP MASVS"],
        ),
        (
            "mail-banking",
            "SECURITY WEB & C++ OOP",
            "Mail Validator & Banking C++",
            "XSS-safe email diagnostics (standalone checks & AbortController)",
            "+ object-oriented C++ banking engine with file persistence.",
            "amber",
            ["JavaScript", "XSS-Safe DOM", "C++", "File I/O"],
        ),
        (
            "portfolio",
            "LIVE PORTFOLIO",
            "himanshur-debug.github.io",
            "Personal engineering site with Zero-CLS typing hero, resume",
            "timeline, filterable project modals & live GitHub telemetry.",
            "emerald",
            ["HTML5", "CSS3", "JavaScript", "GitHub Pages"],
        ),
    ]

    generated = []
    for theme in ("dark", "light"):
        for key, val, lbl, s1, s2, ck in impacts:
            p = out / f"impact-{key}-{theme}.svg"
            p.write_text(render_impact_card(theme, key, val, lbl, s1, s2, ck), encoding="utf-8")
            generated.append(p)

        for key, mono, comp, meta, ak, chips, bullets in experiences:
            p = out / f"exp-{key}-{theme}.svg"
            p.write_text(render_experience_card(theme, key, mono, comp, meta, ak, chips, bullets), encoding="utf-8")
            generated.append(p)

        for key, kicker, title, sub, ck, hb in credentials:
            p = out / f"cred-{key}-{theme}.svg"
            p.write_text(render_credential_card(theme, key, kicker, title, sub, ck, hb), encoding="utf-8")
            generated.append(p)

        for key, title, ck, items in stacks:
            p = out / f"stack-{key}-{theme}.svg"
            p.write_text(render_stack_card(theme, key, title, ck, items), encoding="utf-8")
            generated.append(p)

        for key, cat, title, l1, l2, ck, tags in projects:
            p = out / f"proj-{key}-{theme}.svg"
            p.write_text(render_project_card(theme, key, cat, title, l1, l2, ck, tags), encoding="utf-8")
            generated.append(p)

    for svg_path in generated:
        ET.parse(svg_path)

    print(f"Generated and XML-validated {len(generated)} SVG cards in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
