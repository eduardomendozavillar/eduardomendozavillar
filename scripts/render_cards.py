#!/usr/bin/env python3
"""Render the GitHub profile README cards as animated SVGs.

Visual language: "Horizonte de eventos" — deep-space paper (#050507), warm ink
(#f5f0ea), coral accent (#ed6a5b), Anton display type for the condensed
uppercase name, Manrope for body copy and JetBrains Mono for labels. Data comes
from data/profile.json (identity, theme, facts, signals, orbit, tiles, systems,
constellation, stack) and data/contributions.json (refreshed daily by
.github/workflows/update.yml). One SVG per card in cards/:

    header.svg                     hero with SVG black-hole scene + orbit chips
    tile-1..3.svg                  linked action tiles (shown at width 32.5%)
    system-<slug>.svg              one card per selected system
    constellation.svg              other systems in the constellation
    stack.svg                      tools grouped in four columns
    contributions-monthly.svg      monthly bars + streak/active/busiest stats
    contributions-graph.svg        the year calendar heatmap

The cards are shown through <img> tags, so they only use what works there:
an inline <style> block with CSS keyframes, SMIL <set> elements for the
count-up frames, and fonts subset with pyftsubset embedded as base64 WOFF data
URIs. Every element rests at its final state; animations move FROM a hidden
state, so turning animations off (prefers-reduced-motion) leaves the finished
frame.

STATIC=1 renders the final frame directly: keyframes and SMIL are not emitted,
for screenshotting before pushing.
"""
from __future__ import annotations

import base64
import json
import os
import random
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape as xesc

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats import active_days, current_streak, monthly_totals, most_active_day  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "cards"

STATIC = os.environ.get("STATIC") == "1"

MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun",
             "jul", "ago", "sep", "oct", "nov", "dic"]

# ---------------------------------------------------------------- data ----

def load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def fmt_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS_ES[int(m) - 1]}"


# ------------------------------------------------------------- helpers ----

def wrap(text: str, width_px: int, font_size: float = 14.0) -> list[str]:
    """Greedy word wrap assuming ~0.55em average glyph width."""
    limit = max(10, int(width_px / (0.55 * font_size)))
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if len(trial) > limit and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def wrap_items(items: list[str], width_px: int, font_size: float = 11.0) -> list[str]:
    """Greedy wrap treating each item as an atomic phrase joined by ' · '."""
    limit = max(10, int(width_px / (0.55 * font_size)))
    sep = " · "
    lines, cur = [], ""
    for item in items:
        trial = f"{cur}{sep}{item}" if cur else item
        if len(trial) > limit and cur:
            lines.append(cur)
            cur = item
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def countup(x: float, y: float, value: int, begin: float = 0.0, dur: float = 0.8,
            steps: int = 14, attrs: str = "", cls: str = "", suffix: str = "") -> str:
    """Number that counts up with SMIL <set> frames.

    A base <text> always shows the final value; intermediate frames are
    hidden by default and flashed in sequence by SMIL. CSS hides .cf frames
    under prefers-reduced-motion, and STATIC mode never emits them.
    """
    out = [f'<text x="{x:g}" y="{y:g}" {attrs}>{value}{suffix}</text>']
    if not STATIC and value > 0:
        # frames carry the base classes plus .cf (hidden unless SMIL runs)
        base_cls = " ".join(re.findall(r'class="([^"]*)"', attrs))
        frame_attrs = re.sub(r'\s*class="[^"]*"', "", attrs)
        step = dur / steps
        for i in range(1, steps):
            v = round(value * i / steps)
            if v == value:
                continue
            t = begin + dur * i / steps
            out.append(
                f'<text class="cf {base_cls}" style="display:none" x="{x:g}" y="{y:g}" {frame_attrs}>'
                f"{v}{suffix}"
                f'<set attributeName="display" to="inline" begin="{t:.2f}s" dur="{step:.2f}s" fill="remove"/>'
                f"</text>"
            )
    return "\n".join(out)


def text_w(text: str, size: float, factor: float = 0.6) -> float:
    """Rough mono/mixed text width for pill sizing."""
    return len(text) * factor * size


def highlighted_lines(lines: list[str], phrase: str, attr: str) -> list[str]:
    """Escape wrapped lines and emphasise a phrase, even across line breaks."""
    joined = " ".join(lines)
    start = joined.find(phrase)
    end = start + len(phrase) if start >= 0 else -1
    out: list[str] = []
    pos = 0
    for line in lines:
        line_start = pos
        line_end = pos + len(line)
        pos = line_end + 1  # joining space
        if start < 0 or line_end <= start or line_start >= end:
            out.append(xesc(line))
            continue
        a = max(line_start, start) - line_start
        b = min(line_end, end) - line_start
        pre, mid, post = line[:a], line[a:b], line[b:]
        chunk = xesc(pre)
        if mid:
            chunk += f'<tspan {attr}>{xesc(mid)}</tspan>'
        chunk += xesc(post)
        out.append(chunk)
    return out


# ------------------------------------------------------------- styling ----

BASE_CSS = """
text{{font-family:'Manrope',ui-sans-serif,system-ui,sans-serif;fill:{ink}}}
.dsp{{font-family:'Anton','Arial Narrow',Impact,sans-serif;font-weight:400}}
.mono{{font-family:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,monospace}}
.outline{{fill:none;stroke:{ink};stroke-width:1.6;paint-order:stroke}}
.mu{{fill:{muted}}}
.ac{{fill:{accent}}}
.al{{fill:{accentLight}}}
.cy{{fill:{cyan}}}
.dim{{fill:{dim}}}
.an-rise{{animation:rise .55s cubic-bezier(.2,.7,.3,1) both}}
.an-riseBig{{animation:riseBig .6s cubic-bezier(.2,.7,.3,1) both}}
.an-pop{{animation:pop .35s cubic-bezier(.2,.7,.3,1) both;transform-box:fill-box;transform-origin:center}}
.an-grow{{animation:grow .6s cubic-bezier(.2,.7,.3,1) both;transform-box:fill-box;transform-origin:bottom}}
.an-slide{{animation:slide .55s cubic-bezier(.2,.7,.3,1) both}}
.an-twinkle{{animation:twinkle 3.2s ease-in-out infinite}}
.an-dash{{animation:dash 6s linear infinite}}
.an-halo{{animation:halo 2.8s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}
.an-nudge{{animation:nudge 1.6s ease-in-out infinite}}
"""

KEYFRAMES = """
@keyframes rise{from{opacity:0;transform:translateY(14px)}}
@keyframes riseBig{from{opacity:0;transform:translateY(24px) scale(.97)}}
@keyframes pop{from{opacity:0;transform:scale(.5)}}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes slide{from{opacity:0;transform:translateX(20px)}}
@keyframes twinkle{0%,100%{opacity:.35}50%{opacity:.9}}
@keyframes dash{to{stroke-dashoffset:-18}}
@keyframes halo{50%{opacity:.42;transform:scale(1.08)}}
@keyframes nudge{50%{transform:translateX(4px)}}
"""

REDUCED_MOTION = """
@media (prefers-reduced-motion: reduce){
  *{animation:none!important}
  .cf{display:none!important}
}
"""


def build_style(faces: list[tuple[str, Path, int]], th: dict) -> str:
    css = ""
    for fam, woff, weight in faces:
        b64 = base64.b64encode(woff.read_bytes()).decode()
        css += (f"@font-face{{font-family:'{fam}';font-weight:{weight};"
                f"src:url(data:font/woff;base64,{b64}) format('woff')}}\n")
    css += BASE_CSS.format(**th)
    if not STATIC:
        css += KEYFRAMES
    css += REDUCED_MOTION
    return css


def svg_doc(w: int, h: int, style: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img">\n'
        f"<style>{style}</style>\n{body}\n</svg>"
    )


def star_field(w: int, h: int, count: int, seed: int, th: dict) -> list[str]:
    """Deterministic star dots; twinkle via CSS only."""
    rng = random.Random(seed)
    out = []
    for _ in range(count):
        x = rng.uniform(8, w - 8)
        y = rng.uniform(8, h - 8)
        r = rng.choice([0.45, 0.55, 0.7, 0.85, 1.0, 1.2])
        op = rng.uniform(0.18, 0.62)
        delay = rng.uniform(0.0, 5.0)
        dur = rng.uniform(2.6, 5.2)
        warm = rng.random() < 0.28
        color = th["accentLight"] if warm else th["ink"]
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" fill="{color}" '
            f'opacity="{op:.2f}" class="an-twinkle" '
            f'style="animation-delay:-{delay:.1f}s;animation-duration:{dur:.1f}s"/>'
        )
    return out


def space_panel(w: int, h: int, th: dict, *, seed: int = 1, stars: int = 24,
                glow: tuple[float, float, float] = (0.72, 0.36, 0.58),
                rx: int = 18, extra_defs: str = "") -> str:
    """Rounded deep-space card panel with coral nebula glow and stars."""
    ww, hh = w - 3, h - 3
    gx, gy, gr = glow
    parts = [
        "<defs>",
        f'<radialGradient id="bgGlow" cx="{gx}" cy="{gy}" r="{gr}">',
        f'<stop offset="0" stop-color="{th["accent"]}" stop-opacity=".16"/>',
        f'<stop offset=".55" stop-color="{th["accent"]}" stop-opacity=".04"/>',
        f'<stop offset="1" stop-color="{th["paper"]}" stop-opacity="0"/>',
        "</radialGradient>",
        f'<clipPath id="panelClip"><rect x="1.5" y="1.5" width="{ww}" height="{hh}" rx="{rx}"/></clipPath>',
        extra_defs,
        "</defs>",
        f'<rect x="1.5" y="1.5" width="{ww}" height="{hh}" rx="{rx}" '
        f'fill="{th["paper"]}" stroke="{th["line"]}" stroke-width="1"/>',
        '<g clip-path="url(#panelClip)">',
        f'<rect x="1.5" y="1.5" width="{ww}" height="{hh}" fill="url(#bgGlow)"/>',
        *star_field(w, h, stars, seed, th),
        "</g>",
        f'<rect x="1.5" y="1.5" width="{ww}" height="{hh}" rx="{rx}" '
        f'fill="none" stroke="{th["line"]}" stroke-width="1"/>',
    ]
    return "\n".join(parts)


def pill_width(text: str, size: float = 9.5, pad: int = 22) -> int:
    return int(text_w(text, size)) + pad


# ------------------------------------------------------------- cards ----

def card_header(prof: dict, th: dict, fonts: dict) -> str:
    w, h = 880, 556
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("Manrope", fonts["manrope-600"], 600),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]

    cx, cy, R = 652, 248, 58
    extra_defs = (
        f'<radialGradient id="sphereGrad" cx=".38" cy=".32" r=".8">'
        f'<stop offset="0" stop-color="#1b1310"/>'
        f'<stop offset=".48" stop-color="#050506"/>'
        f'<stop offset=".72" stop-color="#000"/>'
        f'<stop offset="1" stop-color="#000"/></radialGradient>'
        f'<radialGradient id="haloGrad" cx=".5" cy=".5" r=".5">'
        f'<stop offset="0" stop-color="{th["accent"]}" stop-opacity=".28"/>'
        f'<stop offset=".55" stop-color="{th["accent"]}" stop-opacity=".08"/>'
        f'<stop offset="1" stop-color="{th["accent"]}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="diskGrad" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{th["accentSoft"]}"/>'
        f'<stop offset=".25" stop-color="{th["accent"]}"/>'
        f'<stop offset=".5" stop-color="{th["accentLight"]}"/>'
        f'<stop offset=".75" stop-color="{th["accent"]}"/>'
        f'<stop offset="1" stop-color="{th["accentSoft"]}"/></linearGradient>'
        f'<clipPath id="frontClip"><rect x="{cx - 190}" y="{cy - 2}" width="380" height="124"/></clipPath>'
    )

    body = [space_panel(w, h, th, seed=101, stars=70,
                        glow=(0.75, 0.42, 0.58), rx=22, extra_defs=extra_defs)]

    # topbar: repo path left, availability pill right
    body.append(
        f'<text class="mono an-rise" x="44" y="40" font-size="11.5" fill="{th["dim"]}">'
        f'<tspan fill="{th["ink"]}" font-weight="600">{xesc(prof["login"])}</tspan>'
        f'<tspan fill="{th["dim"]}"> / </tspan>'
        f'<tspan fill="{th["inkMuted"]}">README.md</tspan></text>'
    )
    short_loc = prof.get("location", "Santa Marta, Colombia").replace("Colombia", "CO")
    status = ("Disponible" if prof.get("available") else "Ocupado") + f" · {short_loc}"
    pill_w = int(text_w(status, 9.5, 0.58)) + 42
    px = w - 44 - pill_w
    body.append(
        f'<g class="an-rise" style="animation-delay:60ms">'
        f'<rect x="{px}" y="23" width="{pill_w}" height="25" rx="12.5" '
        f'fill="{th["paperRaised"]}" fill-opacity=".72" stroke="{th["line"]}" stroke-width="1"/>'
        f'<circle cx="{px + 15}" cy="35.5" r="5" fill="{th["ok"]}" opacity=".18"/>'
        f'<circle cx="{px + 15}" cy="35.5" r="2.6" fill="{th["ok"]}"/>'
        f'<text class="mono" x="{px + 24}" y="39" font-size="9.5" '
        f'fill="{th["ink"]}">{xesc(status)}</text></g>'
    )

    # left column: kicker, stacked name, about
    body.append(
        f'<line class="an-rise" x1="44" y1="92" x2="68" y2="92" stroke="{th["accentLight"]}" '
        f'stroke-width="1" opacity=".8"/>'
    )
    body.append(
        f'<text class="mono an-rise" style="animation-delay:40ms" x="78" y="96" '
        f'font-size="9" letter-spacing="0.9" fill="{th["accentLight"]}">'
        f'{xesc(prof["tagline"].upper())}</text>'
    )
    words = prof["name"].upper().split()
    ny = [164, 226, 288]
    for i, word in enumerate(words[:3]):
        if i == 1:
            cls = "dsp outline an-riseBig"
        elif i == 2:
            cls = "dsp ac an-riseBig"
        else:
            cls = "dsp an-riseBig"
        body.append(
            f'<text class="{cls}" style="animation-delay:{80 + i * 80}ms" '
            f'x="42" y="{ny[i]}" font-size="74">{xesc(word)}</text>'
        )

    about_lines = wrap(prof["about"], 440, 12.0)[:3]
    rich = highlighted_lines(
        about_lines,
        "inteligencia artificial aplicada",
        f'font-weight="600" fill="{th["ink"]}"',
    )
    for j, content in enumerate(rich):
        body.append(
            f'<text class="an-rise" style="animation-delay:{340 + j * 60}ms" '
            f'x="44" y="{326 + j * 19}" font-size="12" fill="{th["inkMuted"]}">'
            f"{content}</text>"
        )

    # scene: orbit rings, dotted constellation link, black hole, front arc
    scene = ['<g class="an-rise" style="animation-delay:120ms">']
    scene.append(
        f'<ellipse cx="{cx}" cy="{cy}" rx="170" ry="90" fill="none" stroke="#ffffff" '
        f'stroke-opacity=".14" stroke-width="1" stroke-dasharray="2 7" class="an-dash" '
        f'transform="rotate(-15 {cx} {cy})"/>'
    )
    scene.append(
        f'<ellipse cx="{cx}" cy="{cy}" rx="148" ry="74" fill="none" stroke="#ffffff" '
        f'stroke-opacity=".07" stroke-width="1" stroke-dasharray="2 7" class="an-dash" '
        f'style="animation-delay:-2.2s" transform="rotate(18 {cx} {cy})"/>'
    )
    scene.append("</g>")

    sat_positions = [(690, 126), (800, 212), (770, 344), (606, 386)]
    pts = " ".join(f"{x},{y}" for x, y in sat_positions)
    scene.append(
        f'<polyline points="{pts}" fill="none" stroke="#ffffff" stroke-opacity=".22" '
        f'stroke-width="1" stroke-dasharray="2 7" stroke-linecap="round" class="an-dash"/>'
    )
    for x, y in sat_positions:
        scene.append(f'<circle cx="{x}" cy="{y}" r="2.2" fill="{th["accent"]}"/>')

    # back disk (behind the sphere)
    scene.append(
        f'<g class="an-rise" style="animation-delay:180ms" transform="rotate(-16 {cx} {cy})">'
    )
    disk_specs = [
        (142, 40, 1.0, 0.22, None),
        (130, 35, 1.2, 0.42, "10 14"),
        (116, 30, 1.6, 0.66, None),
        (100, 25, 1.4, 0.55, None),
        (84, 20, 1.1, 0.4, None),
    ]
    for rx, ry, sw, op, dash in disk_specs:
        dash_attr = f' stroke-dasharray="{dash}" class="an-dash"' if dash else ""
        scene.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" '
            f'stroke="url(#diskGrad)" stroke-width="{sw}" opacity="{op}"{dash_attr}/>'
        )
    scene.append("</g>")

    # halo + dark sphere with warm glowing rim
    scene.append(
        f'<circle class="an-halo" cx="{cx}" cy="{cy}" r="98" fill="url(#haloGrad)"/>'
    )
    scene.append(
        f'<circle cx="{cx}" cy="{cy}" r="{R + 2}" fill="none" stroke="{th["accent"]}" '
        f'stroke-width="4" opacity=".22"/>'
    )
    scene.append(
        f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="url(#sphereGrad)" '
        f'stroke="{th["accentLight"]}" stroke-width="1.5" stroke-opacity=".85"/>'
    )

    # bright front arc clipped to the lower half, crossing in front of the sphere
    scene.append(
        f'<g clip-path="url(#frontClip)" class="an-rise" style="animation-delay:240ms">'
        f'<g transform="rotate(-16 {cx} {cy})">'
    )
    front_specs = [
        (134, 37, 1.6, th["accentLight"], 0.72),
        (118, 30, 2.2, th["accent"], 0.86),
        (102, 25, 2.0, th["accentLight"], 0.9),
        (86, 20, 1.5, th["accent"], 0.72),
    ]
    for rx, ry, sw, color, op in front_specs:
        scene.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" '
            f'stroke="{color}" stroke-width="{sw}" opacity="{op}"/>'
        )
    scene.append("</g></g>")

    # glass satellite chips linked by the dotted polyline
    orbit = prof.get("orbit", [])[:4]
    for i, sat in enumerate(orbit):
        if i >= len(sat_positions):
            break
        sx, sy = sat_positions[i]
        label = sat["label"]
        note = sat["note"].upper()
        cw = int(12 + 10 + text_w(label, 9.5, 0.58) + 6 + text_w(note, 7.5, 0.6) + 12)
        ch = 24
        x0, y0 = sx - cw / 2, sy - ch / 2
        tone = th["cyan"] if sat.get("tone") == "cyan" else th["accent"]
        border = th["accent"] if i == len(orbit) - 1 else "#ffffff"
        border_op = ".35" if i == len(orbit) - 1 else ".15"
        scene.append(
            f'<g class="an-rise" style="animation-delay:{240 + i * 90}ms">'
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{cw}" height="{ch}" rx="12" '
            f'fill="#0a0a0f" fill-opacity=".62" stroke="{border}" stroke-opacity="{border_op}" stroke-width="1"/>'
            f'<circle cx="{x0 + 12:.1f}" cy="{sy}" r="5" fill="{tone}" opacity=".22"/>'
            f'<circle cx="{x0 + 12:.1f}" cy="{sy}" r="2.4" fill="{tone}"/>'
            f'<text class="mono" x="{x0 + 21:.1f}" y="{sy + 3.3:g}" font-size="9.5" '
            f'fill="{th["ink"]}">{xesc(label)}</text>'
            f'<text class="mono" x="{x0 + 21 + text_w(label, 9.5, 0.58) + 5:.1f}" '
            f'y="{sy + 3.1:g}" font-size="7.5" fill="{th["dim"]}">{xesc(note)}</text>'
            f"</g>"
        )
    body.extend(scene)

    # orbit caption bottom-right, from signals
    signals = prof.get("signals", {})
    cap1 = f'{signals.get("systems", 7):02d} SISTEMAS EN EL PORTAFOLIO'
    cap2 = f'{signals.get("repos", 28)} REPOS P\u00daBLICOS \u00b7 DESDE {signals.get("githubSince", 2019)}'
    body.append(
        f'<text class="mono an-rise" style="animation-delay:360ms" x="{w - 44}" y="438" '
        f'font-size="9.5" letter-spacing="1.2" text-anchor="end" fill="{th["ink"]}" '
        f'opacity=".82">{xesc(cap1)}</text>'
    )
    body.append(
        f'<text class="mono an-rise" style="animation-delay:420ms" x="{w - 44}" y="454" '
        f'font-size="9.5" letter-spacing="1.2" text-anchor="end" fill="{th["dim"]}">'
        f'{xesc(cap2)}</text>'
    )

    # bottom hairline + facts
    body.append(
        f'<line class="an-rise" x1="44" y1="474" x2="{w - 44}" y2="474" '
        f'stroke="{th["line"]}" stroke-width="1"/>'
    )
    col_x = [44, 316, 596]
    for i, fact in enumerate(prof.get("facts", [])[:3]):
        x = col_x[i]
        body.append(
            f'<text class="mono an-rise" style="animation-delay:{440 + i * 60}ms" '
            f'x="{x}" y="504" font-size="9" letter-spacing="1.4" fill="{th["dim"]}">'
            f'{xesc(fact["label"].upper())}</text>'
        )
        body.append(
            f'<text class="an-rise" style="animation-delay:{460 + i * 60}ms" '
            f'x="{x}" y="526" font-size="11.5" fill="{th["ink"]}">'
            f'{xesc(fact["value"])}</text>'
        )

    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


def card_tile(prof: dict, th: dict, fonts: dict, tile: dict, idx: int) -> str:
    w, h = 286, 160
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]
    delay = idx * 90

    if idx == 0:
        extra_defs = (
            f'<linearGradient id="tileGrad" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{th["accentLight"]}"/>'
            f'<stop offset=".55" stop-color="{th["accent"]}"/>'
            f'<stop offset="1" stop-color="{th["accent"]}"/></linearGradient>'
            f'<radialGradient id="tileGlow" cx=".16" cy=".1" r=".7">'
            f'<stop offset="0" stop-color="#ffffff" stop-opacity=".24"/>'
            f'<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
        )
        body = [
            f'<defs>{extra_defs}</defs>',
            f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="16" '
            f'fill="url(#tileGrad)" stroke="{th["accentLight"]}" stroke-opacity=".55" stroke-width="1"/>',
            f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="16" fill="url(#tileGlow)"/>',
        ]
        fg = "#180d0b"
        caption_fg = "#180d0b"
        caption_op = ".72"
        pill_fill = "#180d0b"
        pill_fill_op = ".14"
        pill_stroke = "#180d0b"
        pill_stroke_op = ".22"
        pill_text = "#180d0b"
        arrow_fg = "#180d0b"
    else:
        extra_defs = (
            f'<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="#ffffff" stop-opacity=".08"/>'
            f'<stop offset=".45" stop-color="#ffffff" stop-opacity=".02"/>'
            f'<stop offset="1" stop-color="{th["accent"]}" stop-opacity=".07"/></linearGradient>'
        )
        body = [
            space_panel(w, h, th, seed=220 + idx, stars=10,
                        glow=(0.85, 0.15, 0.65), rx=16, extra_defs=extra_defs),
            f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="16" '
            f'fill="url(#glass)"/>',
        ]
        fg = th["ink"]
        caption_fg = th["inkMuted"]
        caption_op = "1"
        pill_fill = th["accentSoft"]
        pill_fill_op = "1"
        pill_stroke = th["accent"]
        pill_stroke_op = ".4"
        pill_text = th["accentLight"]
        arrow_fg = th["accent"]

    body.append(
        f'<text class="dsp an-rise" style="animation-delay:{delay}ms" x="24" y="58" '
        f'font-size="21" fill="{fg}">{xesc(tile["label"])}</text>'
    )
    body.append(
        f'<text class="an-rise" style="animation-delay:{delay + 100}ms" x="24" y="82" '
        f'font-size="11.5" fill="{caption_fg}" opacity="{caption_op}">'
        f'{xesc(tile["caption"])}</text>'
    )
    stat = tile["stat"]
    pw = pill_width(stat, 9.5, 20)
    body.append(
        f'<g class="an-rise" style="animation-delay:{delay + 180}ms">'
        f'<rect x="24" y="102" width="{pw}" height="22" rx="11" '
        f'fill="{pill_fill}" fill-opacity="{pill_fill_op}" stroke="{pill_stroke}" '
        f'stroke-opacity="{pill_stroke_op}" stroke-width="1"/>'
        f'<text class="mono" x="34" y="117" font-size="9.5" fill="{pill_text}">'
        f'{xesc(stat)}</text></g>'
    )
    body.append(
        f'<text class="an-nudge" x="{w - 34}" y="{h - 22}" font-size="18" '
        f'text-anchor="middle" fill="{arrow_fg}">\u2197</text>'
    )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


def card_system(prof: dict, th: dict, fonts: dict, system: dict, idx: int) -> str:
    w = 880
    has_stats = bool(system.get("stats"))
    h = 266 if has_stats else 196
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]

    body = [
        space_panel(w, h, th, seed=520 + idx * 37, stars=22,
                    glow=(0.88, 0.12, 0.62), rx=18)
    ]

    kicker = f'{idx + 1:02d} · {system["kicker"].upper()}'
    body.append(
        f'<text class="mono an-rise" x="44" y="42" font-size="10" letter-spacing="1.4" '
        f'fill="{th["dim"]}">{xesc(kicker)}</text>'
    )

    tag = system["tag"]
    live = system.get("tagKind") == "live"
    tag_w = pill_width(tag, 9.5, 24)
    tx = w - 44 - tag_w
    if live:
        tag_fill, tag_stroke, tag_stroke_op, tag_text = (
            th["accentSoft"], th["accent"], ".45", th["accentLight"]
        )
    else:
        tag_fill, tag_stroke, tag_stroke_op, tag_text = (
            th["paperRaised"], th["cyan"], ".35", th["cyan"]
        )
    body.append(
        f'<g class="an-rise" style="animation-delay:40ms">'
        f'<rect x="{tx}" y="24" width="{tag_w}" height="22" rx="11" '
        f'fill="{tag_fill}" stroke="{tag_stroke}" stroke-opacity="{tag_stroke_op}" stroke-width="1"/>'
        f'<text class="mono" x="{tx + 12}" y="39" font-size="9.5" fill="{tag_text}">'
        f'{xesc(tag)}</text></g>'
    )

    body.append(
        f'<text class="dsp an-rise" style="animation-delay:80ms" x="44" y="86" '
        f'font-size="31" fill="{th["ink"]}">{xesc(system["title"])}</text>'
    )

    desc_lines = wrap(system["description"], w - 88, 13.0)[:3]
    for j, line in enumerate(desc_lines):
        body.append(
            f'<text class="an-rise" style="animation-delay:{120 + j * 50}ms" '
            f'x="44" y="{116 + j * 19}" font-size="13" fill="{th["inkMuted"]}">'
            f'{xesc(line)}</text>'
        )

    if has_stats:
        body.append(
            f'<line class="an-rise" style="animation-delay:220ms" x1="44" y1="168" '
            f'x2="{w - 44}" y2="168" stroke="{th["line"]}" stroke-width="1"/>'
        )
        for i, stat in enumerate(system["stats"][:3]):
            sx = 44 + i * 132
            body.append(
                f'<g class="an-rise" style="animation-delay:{240 + i * 70}ms">'
                f'<text class="dsp" x="{sx}" y="198" font-size="27" fill="{th["ink"]}">'
                f'{xesc(stat["value"])}</text>'
                f'<text class="mono" x="{sx}" y="215" font-size="9" letter-spacing="1.1" '
                f'fill="{th["dim"]}">{xesc(stat["label"].upper())}</text></g>'
            )

    # chips bottom-left
    base_y = h - 20 if has_stats else h - 18
    chip_x = 44.0
    for j, chip in enumerate(system["chips"]):
        cw = text_w(chip, 9.5, 0.6) + 18
        body.append(
            f'<g class="an-rise" style="animation-delay:{280 + j * 45}ms">'
            f'<rect x="{chip_x:.1f}" y="{base_y - 14}" width="{cw:.1f}" height="20" rx="10" '
            f'fill="{th["paperRaised"]}" stroke="{th["line"]}" stroke-width="1"/>'
            f'<text class="mono" x="{chip_x + 9:.1f}" y="{base_y}" font-size="9.5" '
            f'fill="{th["inkMuted"]}">{xesc(chip)}</text></g>'
        )
        chip_x += cw + 6

    # link bottom-right with nudging arrow
    link_label = system["linkLabel"]
    body.append(
        f'<text class="mono an-rise" style="animation-delay:340ms" x="{w - 61}" '
        f'y="{base_y}" font-size="11.5" text-anchor="end" fill="{th["accentLight"]}">'
        f'{xesc(link_label)}</text>'
    )
    body.append(
        f'<text class="mono an-nudge" x="{w - 55}" y="{base_y}" font-size="12" '
        f'fill="{th["accentLight"]}">\u2197</text>'
    )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


def card_constellation(prof: dict, th: dict, fonts: dict) -> str:
    w, h = 880, 190
    faces = [("Manrope", fonts["manrope-400"], 400),
             ("Manrope", fonts["manrope-600"], 600),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]

    body = [space_panel(w, h, th, seed=601, stars=26,
                        glow=(0.82, 0.24, 0.6), rx=18)]
    body.append(
        f'<text class="mono an-rise" x="44" y="40" font-size="10" letter-spacing="1.5" '
        f'fill="{th["accentLight"]}">TAMBI\u00c9N EN LA CONSTELACI\u00d3N</text>'
    )
    rows = prof.get("constellation", [])[:5]
    for i, item in enumerate(rows):
        y = 68 + i * 24
        tone = th["cyan"] if i % 2 else th["accent"]
        body.append(
            f'<g class="an-rise" style="animation-delay:{60 + i * 50}ms">'
            f'<circle cx="50" cy="{y - 4}" r="5.5" fill="{tone}" opacity=".18"/>'
            f'<circle cx="50" cy="{y - 4}" r="2.8" fill="{tone}"/>'
            f'<text x="64" y="{y}" font-size="12.5" fill="{th["inkMuted"]}">'
            f'<tspan font-weight="600" fill="{th["ink"]}">{xesc(item["name"])}</tspan>'
            f'<tspan> \u2014 {xesc(item["detail"])}</tspan></text></g>'
        )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


def card_stack(prof: dict, th: dict, fonts: dict) -> str:
    w, h = 880, 202
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]

    body = [space_panel(w, h, th, seed=701, stars=18,
                        glow=(0.2, 0.18, 0.56), rx=18)]
    body.append(
        f'<text class="mono an-rise" x="44" y="38" font-size="10" letter-spacing="1.5" '
        f'fill="{th["accentLight"]}">HERRAMIENTAS</text>'
    )
    body.append(
        f'<text class="dsp an-rise" style="animation-delay:50ms" x="44" y="76" '
        f'font-size="28" fill="{th["ink"]}">CON QU\u00c9 TRABAJO</text>'
    )
    for i, col in enumerate(prof.get("stack", [])[:4]):
        x = 44 + i * 204
        body.append(
            f'<text class="mono an-rise" style="animation-delay:{100 + i * 50}ms" '
            f'x="{x}" y="104" font-size="10" letter-spacing="1.2" fill="{th["accentLight"]}">'
            f'{xesc(col["title"])}</text>'
        )
        lines = wrap_items(col["items"], 180, 10.5)
        for j, line in enumerate(lines):
            body.append(
                f'<text class="an-rise" style="animation-delay:{140 + i * 50 + j * 35}ms" '
                f'x="{x}" y="{124 + j * 15.5:g}" font-size="10.5" fill="{th["inkMuted"]}">'
                f'{xesc(line)}</text>'
            )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


LEVEL_COLORS = ["#1b1c24", "#3a2a2c", "#6b3a38", "#a84c44", "#ed6a5b"]


def level_for(count: int) -> int:
    if count <= 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 10:
        return 3
    return 4


def card_monthly(prof: dict, th: dict, data: dict, fonts: dict) -> str:
    w, h = 880, 300
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]
    base = 260  # base delay on the page

    days = data["days"]
    months = [m for m in monthly_totals(days)][-12:]
    peak = most_active_day(days)
    streak = current_streak(days)
    actives = active_days(days)
    best = max(months, key=lambda m: m["total"]) if months else None

    body = [space_panel(w, h, th, seed=301, stars=18,
                        glow=(0.78, 0.3, 0.55), rx=18)]
    body.append(
        f'<text class="dsp an-rise" x="48" y="50" font-size="23" fill="{th["ink"]}">'
        f'CONTRIBUCIONES \u00b7 \u00daLTIMOS 12 MESES</text>'
    )
    body.append(
        f'<text class="an-rise mu" style="animation-delay:70ms" x="48" y="74" '
        f'font-size="12.5" fill="{th["inkMuted"]}">{data["totalContributions"]} '
        f'contribuciones en el \u00faltimo a\u00f1o</text>'
    )

    # bars
    gx, gy, gh = 48, 98, 92
    pitch = (w - 2 * gx) / max(len(months), 1)
    bw = min(30, pitch * 0.52)
    max_total = max((m["total"] for m in months), default=1) or 1
    for i, m in enumerate(months):
        bh = max(3, (m["total"] / max_total) * gh)
        bx = gx + i * pitch + (pitch - bw) / 2
        is_best = best and m["ym"] == best["ym"]
        color = th["accent"] if is_best else "#6b3a38"
        d = base + 60 + i * 45
        body.append(
            f'<rect class="an-grow" style="animation-delay:{d}ms" x="{bx:g}" '
            f'y="{gy + gh - bh:g}" width="{bw:g}" height="{bh:g}" rx="3" '
            f'fill="{color}"/>'
        )
        lbl = MONTHS_ES[int(m["ym"][5:]) - 1]
        body.append(
            f'<text class="mono an-pop mu" style="animation-delay:{d + 200}ms" '
            f'x="{bx + bw / 2:g}" y="{gy + gh + 18}" font-size="10" text-anchor="middle" '
            f'fill="{th["dim"]}">{lbl}</text>'
        )
        if is_best:
            body.append(
                f'<g class="an-pop" style="animation-delay:{d + 380}ms">'
                f'<text class="mono" x="{bx + bw / 2:g}" y="{gy + gh - bh - 8:g}" '
                f'font-size="12" text-anchor="middle" fill="{th["accent"]}">'
                f'{m["total"]}</text></g>'
            )
    body.append(f'<line x1="{gx}" y1="{gy + gh}" x2="{w - gx}" y2="{gy + gh}" '
                f'stroke="{th["line"]}" stroke-width="1"/>')

    # stat chips: streak / active days / busiest day; the first two count up
    chips = [("Racha actual", "streak", 48),
             ("D\u00edas activos", "actives", 48 + 258),
             ("D\u00eda m\u00e1s activo", "peak", 48 + 2 * 258)]
    for i, (label, kind, cx) in enumerate(chips):
        d = base + 520 + i * 130
        vx, vy = cx + 14, 274
        attrs = f'class="mono" font-size="13" fill="{th["ink"]}"'
        if kind == "streak":
            value = countup(vx, vy, streak, begin=0.8, dur=0.7, attrs=attrs, suffix=" d\u00edas")
        elif kind == "actives":
            value = countup(vx, vy, actives, begin=0.9, dur=0.7, attrs=attrs, suffix=" d\u00edas")
        else:
            peak_txt = f'{fmt_date(peak["date"])} \u00b7 {peak["count"]}' if peak else "\u2014"
            value = (f'<text class="mono" x="{vx}" y="{vy}" font-size="13" '
                     f'fill="{th["ink"]}">{peak_txt}</text>')
        body.append(
            f'<g class="an-rise" style="animation-delay:{d}ms">'
            f'<rect x="{cx}" y="240" width="242" height="44" rx="10" '
            f'fill="{th["paperRaised"]}" stroke="{th["line"]}" stroke-width="1"/>'
            f'<text x="{cx + 14}" y="258" font-size="11" fill="{th["dim"]}">{label}</text>'
            f"{value}</g>"
        )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


def card_graph(prof: dict, th: dict, data: dict, fonts: dict) -> str:
    w, h = 880, 212
    faces = [("Anton", fonts["anton-400"], 400),
             ("Manrope", fonts["manrope-400"], 400),
             ("Manrope", fonts["manrope-600"], 600),
             ("JetBrains Mono", fonts["jetbrains-400"], 400)]
    base = 780

    days = data["days"]
    weeks: list[list[dict]] = []
    for d in days:
        if not weeks or (len(weeks[-1]) == 7):
            weeks.append([])
        weeks[-1].append(d)
    peak = most_active_day(days)
    peak_date = peak["date"] if peak else None

    body = [space_panel(w, h, th, seed=401, stars=12,
                        glow=(0.82, 0.28, 0.6), rx=18)]
    total = data["totalContributions"]
    body.append(
        f'<text class="dsp an-rise" x="48" y="46" font-size="22" fill="{th["ink"]}">'
        f'TODOS LOS D\u00cdAS, <tspan fill="{th["accent"]}">EN ROJO</tspan></text>'
    )
    body.append(
        f'<text class="mono an-rise" style="animation-delay:60ms" x="{w - 48}" y="44" '
        f'font-size="10" letter-spacing="1.3" text-anchor="end" fill="{th["dim"]}">'
        f'Se redibuja a diario</text>'
    )
    peak_line = f'pico {peak["count"]} el {fmt_date(peak["date"])}' if peak else "a\u00fan sin picos"
    body.append(
        f'<text class="an-rise" style="animation-delay:80ms" x="48" y="68" font-size="12.5" '
        f'fill="{th["inkMuted"]}"><tspan font-weight="600" fill="{th["ink"]}">{total}</tspan> '
        f'contribuciones \u00b7 {active_days(days)} d\u00edas activos \u00b7 {peak_line}</text>'
    )

    # grid: pop in left to right
    gx, gy, pitch, size = 48, 80, 14, 11
    cols = len(weeks)
    for ci, week in enumerate(weeks):
        for ri, d in enumerate(week):
            lvl = level_for(d["count"])
            is_peak = d["date"] == peak_date and lvl > 0
            cx = gx + ci * pitch
            cy = gy + ri * pitch
            delay = base + ci * 14 + ri * 7
            if ci == cols - 1:
                # today: outline square
                body.append(
                    f'<rect class="an-pop" style="animation-delay:{delay}ms" '
                    f'x="{cx}" y="{cy}" width="{size}" height="{size}" rx="2.5" '
                    f'fill="none" stroke="{th["line"]}" stroke-width="1"/>'
                )
                continue
            body.append(
                f'<rect class="an-pop" style="animation-delay:{delay}ms" x="{cx}" y="{cy}" '
                f'width="{size}" height="{size}" rx="2.5" fill="{LEVEL_COLORS[lvl]}"'
                + (f' stroke="{th["accent"]}" stroke-width="1.2"' if is_peak else "")
                + "/>"
            )
    # legend below the grid, bottom-left
    ly = h - 14
    body.append(
        f'<text class="an-rise mu" style="animation-delay:{base + 600}ms" '
        f'x="48" y="{ly}" font-size="10.5" fill="{th["inkMuted"]}">Menos</text>'
    )
    for i, c in enumerate(LEVEL_COLORS):
        body.append(
            f'<rect class="an-pop" style="animation-delay:{base + 640 + i * 40}ms" '
            f'x="{48 + 40 + i * 16}" y="{ly - 10}" width="11" height="11" rx="2.5" fill="{c}"/>'
        )
    body.append(
        f'<text class="an-rise mu" style="animation-delay:{base + 850}ms" '
        f'x="{48 + 40 + len(LEVEL_COLORS) * 16 + 8}" y="{ly}" font-size="10.5" '
        f'fill="{th["inkMuted"]}">M\u00e1s</text>'
    )
    return svg_doc(w, h, build_style(faces, th), "\n".join(body))


# ------------------------------------------------------------------ main ----

def main() -> int:
    prof = load_json(ROOT / "data" / "profile.json")
    data = load_json(ROOT / "data" / "contributions.json")
    fonts = {p.stem: p for p in (ROOT / "fonts").glob("*.woff")}
    required = {"anton-400", "manrope-400", "manrope-600", "jetbrains-400"}
    missing = required - set(fonts)
    if missing:
        print(f"missing fonts: {missing} \u2014 run scripts/build_fonts.py", file=sys.stderr)
        return 1
    th = dict(prof["theme"], muted=prof["theme"]["inkMuted"])

    CARDS.mkdir(exist_ok=True)
    cards: dict[str, str] = {"header.svg": card_header(prof, th, fonts)}
    for i, tile in enumerate(prof["tiles"][:3], 1):
        cards[f"tile-{i}.svg"] = card_tile(prof, th, fonts, tile, i - 1)
    for i, system in enumerate(prof["systems"]):
        slug = re.sub(r"[^a-z0-9]+", "-", system["slug"].lower()).strip("-")
        cards[f"system-{slug}.svg"] = card_system(prof, th, fonts, system, i)
    cards["constellation.svg"] = card_constellation(prof, th, fonts)
    cards["stack.svg"] = card_stack(prof, th, fonts)
    cards["contributions-monthly.svg"] = card_monthly(prof, th, data, fonts)
    cards["contributions-graph.svg"] = card_graph(prof, th, data, fonts)

    for name, content in cards.items():
        path = CARDS / name
        path.write_text(content, encoding="utf-8")
        print(f"{name}: {path.stat().st_size / 1024:.1f} KB")

    for stale in sorted(CARDS.glob("*.svg")):
        if stale.name not in cards:
            stale.unlink()
            print(f"removed stale {stale.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
