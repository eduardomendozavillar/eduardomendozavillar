"""Render pipeline invariants: card set, <img>-safe techniques, README layout."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_CARDS = {
    "header.svg",
    "tile-1.svg",
    "tile-2.svg",
    "tile-3.svg",
    "system-sgdi.svg",
    "system-taller-by.svg",
    "system-clearledger.svg",
    "system-mycv.svg",
    "constellation.svg",
    "stack.svg",
    "contributions-monthly.svg",
    "contributions-graph.svg",
}

README_ORDER = [
    "header.svg",
    "tile-1.svg",
    "system-sgdi.svg",
    "system-taller-by.svg",
    "system-clearledger.svg",
    "system-mycv.svg",
    "constellation.svg",
    "stack.svg",
    "contributions-monthly.svg",
    "contributions-graph.svg",
]


def render(env_static: str) -> None:
    env = {**os.environ, "STATIC": env_static}
    proc = subprocess.run(
        [sys.executable, "scripts/render_cards.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"render_cards.py failed: {proc.stderr}"


def card_texts() -> dict[str, str]:
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted((ROOT / "cards").glob("*.svg"))
    }


def test_exact_card_set_and_animated_mode_contract():
    render("0")
    cards = card_texts()
    assert set(cards) == EXPECTED_CARDS
    for name, text in cards.items():
        xml.dom.minidom.parseString(text)  # well-formed XML
        assert "@keyframes" in text, f"{name}: missing CSS keyframes"
        assert "prefers-reduced-motion" in text, f"{name}: missing reduced-motion guard"
        assert "data:font/woff;base64," in text, f"{name}: fonts not embedded"
        assert "<script" not in text, f"{name}: scripts are not allowed in <img>"
        assert "http-equiv" not in text, f"{name}: http-equiv is not allowed"
        for forbidden in ('href="http', 'src="http', "url(http"):
            assert forbidden not in text, f"{name}: external reference {forbidden}"


def test_static_mode_omits_motion_and_keeps_fonts():
    try:
        render("1")
        cards = card_texts()
        assert set(cards) == EXPECTED_CARDS
        for name, text in cards.items():
            xml.dom.minidom.parseString(text)
            assert "@keyframes" not in text, f"{name}: static must drop keyframes"
            assert "<set " not in text, f"{name}: static must drop SMIL frames"
            assert "<animate" not in text, f"{name}: static must drop SMIL animation"
            assert "data:font/woff;base64," in text, f"{name}: fonts still embedded in static"
    finally:
        render("0")  # leave the animated set in cards/


def test_readme_links_all_cards_in_order():
    render("0")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # three linked tiles, each at 32.5%
    assert readme.count('width="32.5%"') == 3
    tile_links = {
        1: "https://portafolio-psi-five-95.vercel.app",
        2: "https://github.com/eduardomendozavillar",
        3: "https://www.linkedin.com/in/eduardo-mendoza-ing-sistemas",
    }
    for n, href in tile_links.items():
        pattern = (
            rf'<a\s+[^>]*href="{re.escape(href)}"[^>]*>\s*'
            rf'<img\s+src="cards/tile-{n}\.svg"\s+width="32\.5%"'
        )
        assert re.search(pattern, readme), f"tile-{n} is not wrapped in its link"

    # every expected card is referenced and exists; no unexpected card path is referenced
    refs = set(re.findall(r'cards/([A-Za-z0-9._-]+\.svg)', readme))
    assert refs == EXPECTED_CARDS
    for name in refs:
        assert (ROOT / "cards" / name).exists(), f"README references missing cards/{name}"

    # order in README matches the delegated layout
    positions = [readme.index(name) for name in README_ORDER]
    assert positions == sorted(positions), "cards must play in the specified order"
    assert readme.index("tile-1.svg") < readme.index("tile-2.svg") < readme.index("system-sgdi.svg")
    assert readme.index("tile-1.svg") < readme.index("tile-3.svg") < readme.index("system-sgdi.svg")

    # system cards are linked to their real destinations
    system_links = {
        "system-sgdi.svg": "https://sgdi-mvp.vercel.app",
        "system-taller-by.svg": "https://taller-by.vercel.app",
        "system-clearledger.svg": "https://github.com/eduardomendozavillar/clearledger",
        "system-mycv.svg": "https://github.com/eduardomendozavillar/mycv",
    }
    for card, href in system_links.items():
        pattern = (
            rf'<a\s+[^>]*href="{re.escape(href)}"[^>]*>\s*'
            rf'<img\s+src="cards/{re.escape(card)}"'
        )
        assert re.search(pattern, readme), f"{card} is not linked to {href}"

    # the calendar graph is linked to the GitHub profile
    assert re.search(
        r'<a\s+[^>]*href="https://github\.com/eduardomendozavillar"[^>]*>\s*'
        r'<img\s+src="cards/contributions-graph\.svg"',
        readme,
    )


def test_content_pins():
    render("0")
    cards = card_texts()

    header = cards["header.svg"]
    for pin in (
        "EDUARDO",
        "MENDOZA",
        "VILLAR",
        "inteligencia artificial",
        "SISTEMAS EN EL PORTAFOLIO",
    ):
        assert pin in header, f"header.svg missing content pin: {pin}"

    system_titles = {
        "sgdi": "SGDI — Ventanilla Única de Radicación",
        "taller-by": "taller.by",
        "clearledger": "ClearLedger",
        "mycv": "MyCV — estudio de hoja de vida",
    }
    for slug, title in system_titles.items():
        assert title in cards[f"system-{slug}.svg"], f"system-{slug}.svg missing title {title}"

    for pin in ("ACA1", "TH.RECLUTAMIENTO", "Recorder"):
        assert pin in cards["constellation.svg"], f"constellation.svg missing {pin}"

    for pin in ("Lenguajes", "Web y datos", "IA aplicada", "Calidad"):
        assert pin in cards["stack.svg"], f"stack.svg missing {pin}"


def test_readme_cv_blocks():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # índice 01–07 en Markdown con estado y links reales
    for name in ("ClearLedger", "ACA1", "Optimizador de Excel", "SGDI", "taller.by",
                 "Portafolio personal", "TH.RECLUTAMIENTO"):
        assert f"**{name}**" in readme, f"index row missing: {name}"
    for href in (
        "https://github.com/eduardomendozavillar/clearledger",
        "https://sgdi-mvp.vercel.app",
        "https://taller-by.vercel.app",
        "https://portafolio-psi-five-95.vercel.app",
    ):
        assert href in readme, f"index link missing: {href}"
    for tag in ("Repo público", "Demo ↗", "Práctica CUN", "Privado", "Producción desde 2022"):
        assert tag in readme, f"status tag missing: {tag}"

    # señales con números verificables
    for signal in ("28 repos públicos", "desde 2019", "7 sistemas en el portafolio",
                   "26 migraciones", "1.254 pruebas en SGDI", "36 pruebas en ClearLedger",
                   "+60 estudiantes", "+200 documentos"):
        assert signal in readme, f"signal missing: {signal}"

    # posicionamiento, trayectoria, CV e idiomas
    assert "**Ahora mismo**" in readme
    for pin in ("## Trayectoria", "Corporación Unificada Nacional de Educación Superior",
                "Hospital Universitario Julio Méndez Barreneche", "apoyo administrativo",
                "español nativo", "inglés B1"):
        assert pin in readme, f"trajectory missing: {pin}"
    for pdf in ("CV_Eduardo_Mendoza_AIEngineer_ES.pdf", "CV_Eduardo_Mendoza_AIEngineer_EN.pdf"):
        url = f"https://portafolio-psi-five-95.vercel.app/cv/{pdf}"
        assert url in readme, f"CV link missing: {url}"

    # resumen EN plegable
    assert "<details>" in readme and "<summary>" in readme and "</details>" in readme
    assert "Systems Engineer (graduated 2026)" in readme
