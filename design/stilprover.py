"""Stilprøver for flashkort: tre varme 8-bit-temaer, lagt på den ekte appen.

Kjør fra prosjektmappen:  uv run python design/stilprover.py
Bildene havner i design/stilprover/ (oversikt.png + to skjermbilder per tema).

Appen endres ikke. Temaene legges på mens skriptet kjører:
- et stilark (QSS, Qts variant av CSS) for farger, fonter og bilder
- litt «kirurgi» på oppsettet: kortet pakkes inn i et papirark, og gjenstander
  (bøker, blekkhus, lys …) settes ved siden av

All pikselgrafikk tegnes her i koden: vi tegner i liten størrelse uten
kantutjevning (1 «kunstpiksel» = 1 piksel), og forstørrer med SCALE uten
utjevning, så pikslene blir skarpe firkanter.
"""

import math
import os
import random
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QImage, QPainter, QPen, QPixmap, QPolygon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from flashkort import study_view as study_view_module
from flashkort.main_window import MainWindow
from flashkort.storage import Storage

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
OUT = HERE / "stilprover"
SCALE = 3  # hver kunstpiksel blir 3×3 skjermpiksler
WINDOW = QSize(1100, 740)  # litt større enn appen i dag, så pikselknappene får plass


# --- Pikselverktøy ---------------------------------------------------------


def canvas(w: int, h: int) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    return img


def color(value) -> QColor:
    if isinstance(value, QColor):
        return value
    if isinstance(value, tuple):
        return QColor(*value)
    return QColor(value)


def put(img: QImage, x: int, y: int, c) -> None:
    if 0 <= x < img.width() and 0 <= y < img.height():
        img.setPixelColor(x, y, color(c))


def pixel_painter(img: QImage) -> QPainter:
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)  # skarpe piksler
    p.setPen(Qt.PenStyle.NoPen)
    return p


def upscale(img: QImage, s: int = SCALE) -> QImage:
    return img.scaled(img.width() * s, img.height() * s, Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.FastTransformation)  # «nærmeste nabo»: ingen utjevning


def save(img: QImage, folder: Path, name: str) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    upscale(img).save(str(path))
    return path.as_posix()


def from_ascii(rows: list[str], palette: dict[str, str]) -> QImage:
    img = canvas(len(rows[0]), len(rows))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette:
                put(img, x, y, palette[ch])
    return img


# --- Tre: planker sett ovenfra ----------------------------------------------


def wood_tile(pal: list[str], seed: int, w: int = 256, h: int = 128, plank: int = 16) -> QImage:
    """Flis med treplanker som kan gjentas sømløst. pal = fem farger, mørkest først."""
    rng = random.Random(seed)
    img = canvas(w, h)
    for top in range(0, h, plank):
        base = rng.choice([2, 2, 1, 3])  # hovedfargen varierer litt fra planke til planke
        for y in range(top, top + plank):
            for x in range(w):
                put(img, x, y, pal[base])
        # Årer: bølgete linjer med hull. sin() går opp i bredden, så flisen blir sømløs.
        for _ in range(6):
            y0 = top + rng.randint(2, plank - 2)
            k, amp, phase = rng.choice([1, 2, 3]), rng.uniform(0.4, 2.0), rng.uniform(0, 2 * math.pi)
            shade = pal[max(0, base - 1)] if rng.random() < 0.7 else pal[min(4, base + 1)]
            mask, on = [], True
            while len(mask) < w:
                mask += [on] * (rng.randint(4, 16) if on else rng.randint(1, 5))
                on = not on
            for x in range(w):
                y = y0 + round(amp * math.sin(2 * math.pi * k * x / w + phase))
                if mask[x] and top < y < top + plank:
                    put(img, x, y, shade)
        # Kvist av og til
        if rng.random() < 0.4:
            cx, cy = rng.randrange(w), top + plank // 2
            for dy in range(-3, 4):
                for dx in range(-5, 6):
                    d = (dx / 4.5) ** 2 + (dy / 2.6) ** 2
                    if 0.55 < d <= 1.1:
                        put(img, (cx + dx) % w, cy + dy, pal[0])
                    elif d <= 0.55:
                        put(img, (cx + dx) % w, cy + dy, pal[max(0, base - 1)])
            put(img, cx % w, cy, pal[0])
        # Fuge mellom plankene, og en skjøt et tilfeldig sted
        for x in range(w):
            put(img, x, top, pal[0])
            put(img, x, top + 1, pal[min(4, base + 1)])
        jx = rng.randrange(w)
        for y in range(top + 1, top + plank):
            put(img, jx, y, pal[0])
            put(img, (jx + 1) % w, y, pal[min(4, base + 1)])
    return img


# --- Papir (9-slice: hjørnene beholdes, midten gjentas) ----------------------


def paper(t: dict, corner: int, middle: int, lines: bool, ribbon: str | None = None, seed: int = 7) -> QImage:
    """Et papirark med kontur, gulnede kanter og hard skygge nede til høyre.

    Bildet deles i 9 deler (corner | middle | corner). Midtdelen gjentas når arket
    blir større, så linjer i midten blir til linjeark.
    """
    rng = random.Random(seed)
    sh = 2  # skygge, i kunstpiksler
    size = 2 * corner + middle
    x1 = y1 = size - sh - 1  # nedre høyre hjørne av selve arket
    img = canvas(size, size)
    for y in range(sh, size):
        for x in range(sh, size):
            put(img, x, y, t["shadow"])
    def in_corner(x: int, y: int) -> bool:
        # Bare hjørnene brukes én gang. Alt annet gjentas, så tilfeldige flekker
        # der ville blitt til et prikkmønster.
        return (x < corner or x >= size - corner) and (y < corner or y >= size - corner)

    for y in range(0, y1 + 1):
        for x in range(0, x1 + 1):
            if x in (0, x1) and y in (0, y1):
                continue  # avrundede hjørner
            near_edge = min(x, y, x1 - x, y1 - y)
            if near_edge == 0:
                put(img, x, y, t["paper_outline"])
            elif near_edge == 1:
                put(img, x, y, t["paper_aged"])  # jevn, gulnet kant
            elif in_corner(x, y) and near_edge <= 3 and rng.random() < 0.35:
                put(img, x, y, t["paper_aged"])  # flekker i hjørnene
            else:
                put(img, x, y, t["paper"])
    style = t["paper_style"]
    if lines and style in ("index", "notebook"):
        ly = corner + middle // 2  # én blå linje i midtdelen = linjer hele veien ned
        for x in range(2, x1 - 1):
            put(img, x, ly, t["rule"])
    if style == "index":
        for x in range(2, x1 - 1):
            put(img, x, corner - 3, t["accent"])  # rød topplinje
    if style == "notebook":
        for y in range(1, y1):
            put(img, corner - 2, y, t["accent"])  # rød marglinje
        for x in range(1, x1):
            if rng.random() < 0.45:  # revet øverkant
                put(img, x, 0, (0, 0, 0, 0))
                put(img, x, 1, t["paper_outline"])
    if style == "parchment":
        for _ in range(corner * 2):  # ekstra mørke flekker i hjørnene
            x, y = rng.randrange(size), rng.randrange(size)
            if in_corner(x, y) and 1 < min(x, y, x1 - x, y1 - y) <= 3:
                put(img, x, y, QColor(t["paper_aged"]).darker(115))
    if ribbon:  # bokmerke på valgt rad
        for y in range(0, y1 + 1):
            put(img, 3, y, ribbon)
            put(img, 4, y, ribbon)
        put(img, 3, y1 + 1, ribbon)
    return img


# --- Knapper -----------------------------------------------------------------


def button(kind: str, pal: dict, state: str) -> QImage:
    """12×12 kunstpiksler, hjørner på 4. kind: brass | label | leather."""
    w = h = 12
    img = canvas(w, h)
    o, dark, mid, light = pal["outline"], pal["dark"], pal["mid"], pal["light"]
    if state == "hover":
        mid, light = pal["mid_hover"], pal["light_hover"]
    if state == "disabled":
        o, dark, mid, light = pal["dis_outline"], pal["dis_dark"], pal["dis_mid"], pal["dis_light"]
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            put(img, x, y, mid)
    for x in range(1, w - 1):
        put(img, x, 0, o)
        put(img, x, h - 1, o)
    for y in range(1, h - 1):
        put(img, 0, y, o)
        put(img, w - 1, y, o)
    top, bottom = (dark, light) if state == "pressed" else (light, dark)  # trykket inn: lyset snus
    for x in range(1, w - 1):
        put(img, x, 1, top)
        put(img, x, h - 2, bottom)
    for y in range(2, h - 2):
        put(img, 1, y, top)
        put(img, w - 2, y, bottom)
    if kind == "brass":
        for x, y in [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]:
            put(img, x, y, o)  # nagler
    if kind == "label":
        label = pal["label_hover"] if state == "hover" else pal["dis_label"] if state == "disabled" else pal["label"]
        for y in range(3, h - 3):
            for x in range(3, w - 3):
                put(img, x, y, label)
        for x in range(3, w - 3):
            put(img, x, 3 if state != "pressed" else h - 4, pal["label_shadow"])
    if kind == "leather":
        stitch = pal["dis_light"] if state == "disabled" else pal["stitch"]
        for x in range(2, w - 2):
            if x % 4 in (0, 1):
                put(img, x, 2, stitch)
                put(img, x, h - 3, stitch)
        for y in range(2, h - 2):
            if y % 4 in (0, 1):
                put(img, 2, y, stitch)
                put(img, w - 3, y, stitch)
    return img


CHECK = ["......#", ".....##", "#...##.", "##.##..", ".###...", "..#....", "......."]
CROSS = ["#.....#", "##...##", ".##.##.", "..###..", ".##.##.", "##...##", "#.....#"]


# --- Gjenstander på pulten -----------------------------------------------------


def fill(p: QPainter, x, y, w, h, c) -> None:
    p.fillRect(x, y, w, h, color(c))


def outline_rect(p: QPainter, x, y, w, h, c) -> None:
    fill(p, x, y, w, 1, c)
    fill(p, x, y + h - 1, w, 1, c)
    fill(p, x, y, 1, h, c)
    fill(p, x + w - 1, y, 1, h, c)


def polygon(p: QPainter, points, c) -> None:
    p.setBrush(color(c))
    p.drawPolygon(QPolygon([QPoint(x, y) for x, y in points]))
    p.setBrush(Qt.BrushStyle.NoBrush)


def ellipse(p: QPainter, x, y, w, h, c) -> None:
    p.setBrush(color(c))
    p.drawEllipse(QRect(x, y, w, h))
    p.setBrush(Qt.BrushStyle.NoBrush)


def books(covers=("#6b2a22", "#2f4a32", "#4a3220")) -> QImage:
    img = canvas(44, 30)
    p = pixel_painter(img)
    for (x, y, w, h), cover in zip([(2, 20, 40, 8), (5, 12, 34, 8), (1, 4, 38, 8)], covers):
        fill(p, x, y, w, h, cover)
        fill(p, x + w - 6, y + 1, 5, h - 2, "#e8d9b0")  # sidene
        for yy in range(y + 2, y + h - 1, 2):
            fill(p, x + w - 6, yy, 5, 1, "#c9b385")
        fill(p, x + 3, y, 1, h, "#d9a84a")  # gullbånd
        fill(p, x + 6, y, 1, h, "#d9a84a")
        fill(p, x + 1, y + 1, w - 8, 1, color(cover).lighter(140))
        outline_rect(p, x, y, w, h, "#1a0e08")
    p.end()
    return img


def inkwell() -> QImage:
    img = canvas(26, 40)
    p = pixel_painter(img)
    polygon(p, [(21, 1), (24, 3), (20, 12), (16, 18), (13, 20), (14, 14), (18, 6)], "#8a7a62")  # fjær, kontur
    polygon(p, [(21, 2), (23, 4), (19, 12), (15, 17), (14, 18), (15, 14), (18, 7)], "#efe6d2")
    p.setPen(QPen(color("#3a2a1a"), 1))
    p.drawLine(12, 24, 21, 3)  # fjærpennens ryggrad
    p.setPen(Qt.PenStyle.NoPen)
    fill(p, 4, 26, 14, 12, "#0c1014")  # flaske
    fill(p, 5, 27, 12, 10, "#1e2a33")
    fill(p, 7, 22, 8, 5, "#0c1014")
    fill(p, 8, 23, 6, 4, "#1e2a33")
    fill(p, 6, 21, 10, 2, "#c08a3e")  # messingkant
    fill(p, 6, 28, 1, 6, "#4f6b7a")  # glassglans
    fill(p, 8, 30, 6, 4, "#e0cf9f")  # etikett
    fill(p, 9, 31, 4, 1, "#7a5a3a")
    p.end()
    return img


def candle() -> QImage:
    img = canvas(18, 36)
    p = pixel_painter(img)
    ellipse(p, 0, 29, 17, 6, "#2b1709")  # fat
    ellipse(p, 1, 30, 15, 4, "#b8843a")
    fill(p, 3, 31, 6, 1, "#e0b465")
    fill(p, 5, 26, 8, 5, "#2b1709")
    fill(p, 6, 27, 6, 4, "#c08a3e")
    fill(p, 6, 10, 6, 17, "#5a4630")  # lyset
    fill(p, 7, 11, 4, 16, "#efe3c4")
    fill(p, 10, 11, 1, 16, "#d6c39a")
    fill(p, 7, 12, 1, 5, "#fbf5e6")  # rennende voks
    fill(p, 8, 8, 2, 3, "#2a1a10")  # veke
    polygon(p, [(8, 0), (11, 4), (11, 7), (9, 8), (7, 7), (6, 4)], "#f2a93b")  # flamme
    polygon(p, [(8, 3), (10, 5), (9, 7), (8, 7), (7, 5)], "#fde7a0")
    p.end()
    return img


def magnifier() -> QImage:
    img = canvas(32, 32)
    p = pixel_painter(img)
    p.setPen(QPen(color("#1a0e08"), 5))
    p.drawLine(19, 19, 29, 29)  # skaft
    p.setPen(QPen(color("#6b4429"), 3))
    p.drawLine(19, 19, 29, 29)
    p.setPen(Qt.PenStyle.NoPen)
    ellipse(p, 1, 1, 22, 22, "#1a0e08")
    ellipse(p, 2, 2, 20, 20, "#c08a3e")
    ellipse(p, 4, 4, 16, 16, "#a9c4c0")
    fill(p, 7, 7, 3, 1, "#e6f2ef")  # glans
    fill(p, 7, 8, 1, 2, "#e6f2ef")
    p.end()
    return img


def hourglass() -> QImage:
    img = canvas(20, 34)
    p = pixel_painter(img)
    for y in (0, 30):
        fill(p, 0, y, 20, 4, "#1a0e08")
        fill(p, 1, y + 1, 18, 2, "#6b4429")
    fill(p, 2, 4, 2, 26, "#4c2e1c")
    fill(p, 16, 4, 2, 26, "#4c2e1c")
    polygon(p, [(5, 4), (14, 4), (14, 8), (11, 15), (8, 15), (5, 8)], "#cfe0dc")  # glass
    polygon(p, [(8, 18), (11, 18), (14, 25), (14, 29), (5, 29), (5, 25)], "#cfe0dc")
    fill(p, 9, 15, 2, 3, "#cfe0dc")
    polygon(p, [(6, 9), (13, 9), (11, 13), (8, 13)], "#d9a84a")  # sand
    fill(p, 9, 14, 1, 10, "#d9a84a")
    polygon(p, [(5, 29), (14, 29), (12, 26), (9, 24), (7, 26)], "#d9a84a")
    p.end()
    return img


def pixmap(img: QImage) -> QPixmap:
    return QPixmap.fromImage(upscale(img))


# --- Temaene -------------------------------------------------------------------

THEMES = [
    {
        "key": "A",
        "title": "A · Studerkammeret",
        "subtitle": "Valnøttpult, pergament og messingknapper",
        "wood": ["#1f120b", "#2e1a10", "#3d2416", "#4c2e1c", "#5d3a24"],
        "paper_style": "parchment",
        "paper": "#ead6a6", "paper_aged": "#d2b277", "paper_outline": "#4a2d17",
        "shadow": (0, 0, 0, 120), "rule": "#000000", "accent": "#000000", "ribbon": "#8e2a1e",
        "ink": "#3a2412", "ink_light": "#7a5a3a", "ink_answer": "#6a2414",
        "on_wood": "#e8cf9a", "heading": "#f0c56a", "hint": "#b89a6a",
        "button_kind": "brass",
        "button": {"outline": "#2b1709", "dark": "#7a4e1f", "mid": "#b8843a", "light": "#e0b465",
                   "mid_hover": "#c9944a", "light_hover": "#f0c878",
                   "dis_outline": "#2b1f16", "dis_dark": "#4d4034", "dis_mid": "#6b5d4e", "dis_light": "#86786a"},
        "primary": {"outline": "#2b0c08", "dark": "#5a1610", "mid": "#8e2a1e", "light": "#c04a34",
                    "mid_hover": "#a3352a", "light_hover": "#d4604a",
                    "dis_outline": "#2b1f16", "dis_dark": "#4d4034", "dis_mid": "#6b5d4e", "dis_light": "#86786a"},
        "button_text": "#2a170c", "primary_text": "#f6dfb0", "disabled_text": "#3a3028",
        "divider": ["####..", "#3a2412"],
        "heading_font": "Jacquarda Bastarda 9", "body_font": "Micro 5", "card_font": "Micro 5",
        "sizes": {"body": 30, "button": 30, "small": 24, "heading": 40, "deck": 32,
                  "front": 64, "back": 50, "stat": 44},
        "props_main": [candle, books], "props_left": books, "props_right": inkwell,
    },
    {
        "key": "B",
        "title": "B · Kartoteket",
        "subtitle": "Mahognipult, arkivkort og etikettholdere",
        "wood": ["#1c0c08", "#2c130d", "#3b1a12", "#4b2218", "#5c2b1e"],
        "paper_style": "index",
        "paper": "#f3ead2", "paper_aged": "#e2d3ae", "paper_outline": "#3b2a1c",
        "shadow": (0, 0, 0, 120), "rule": "#9fb3c8", "accent": "#b8463a", "ribbon": "#b8463a",
        "ink": "#2a2a3a", "ink_light": "#6a6a78", "ink_answer": "#7a2418",
        "on_wood": "#ead9b8", "heading": "#d9a95a", "hint": "#b8977a",
        "button_kind": "label",
        "button": {"outline": "#22140a", "dark": "#6e4a1e", "mid": "#a87a35", "light": "#d6a75a",
                   "mid_hover": "#b8873e", "light_hover": "#e6b86a",
                   "label": "#efe4c8", "label_hover": "#fbf4df", "label_shadow": "#cbb991",
                   "dis_outline": "#2b1f16", "dis_dark": "#4d4034", "dis_mid": "#6b5d4e", "dis_light": "#86786a",
                   "dis_label": "#bdb39f"},
        "primary": {"outline": "#22140a", "dark": "#6e4a1e", "mid": "#a87a35", "light": "#d6a75a",
                    "mid_hover": "#b8873e", "light_hover": "#e6b86a",
                    "label": "#efe4c8", "label_hover": "#fbf4df", "label_shadow": "#b8463a",
                    "dis_outline": "#2b1f16", "dis_dark": "#4d4034", "dis_mid": "#6b5d4e", "dis_light": "#86786a",
                    "dis_label": "#bdb39f"},
        "button_text": "#2a2a3a", "primary_text": "#8a2418", "disabled_text": "#6a6458",
        "divider": ["#", "#b8463a"],
        "heading_font": "VT323", "body_font": "VT323", "card_font": "VT323",
        "sizes": {"body": 26, "button": 26, "small": 22, "heading": 48, "deck": 34,
                  "front": 56, "back": 46, "stat": 40},
        "props_main": [magnifier], "props_left": magnifier, "props_right": lambda: books(("#2f3f5a", "#6b2a22", "#3f3a2a")),
    },
    {
        "key": "C",
        "title": "C · Feltdagboka",
        "subtitle": "Mørk eik, dagboksider og lærknapper",
        "wood": ["#17110c", "#241a12", "#32241a", "#413022", "#523d2b"],
        "paper_style": "notebook",
        "paper": "#efe2c0", "paper_aged": "#d9c497", "paper_outline": "#3d2a18",
        "shadow": (0, 0, 0, 130), "rule": "#a9b8c4", "accent": "#c0574a", "ribbon": "#2f5a3a",
        "ink": "#2b2016", "ink_light": "#6b5a48", "ink_answer": "#2d4a6b",
        "on_wood": "#e6cfa0", "heading": "#e0b060", "hint": "#a8906c",
        "button_kind": "leather",
        "button": {"outline": "#1e0d08", "dark": "#4a1b12", "mid": "#6b2a1c", "light": "#8a3a26",
                   "mid_hover": "#7a3322", "light_hover": "#9c4630", "stitch": "#d8b07a",
                   "dis_outline": "#1e1612", "dis_dark": "#3a302a", "dis_mid": "#4d423a", "dis_light": "#6a5e54"},
        "primary": {"outline": "#0c1a10", "dark": "#1c3522", "mid": "#2f5a3a", "light": "#447a50",
                    "mid_hover": "#386a44", "light_hover": "#528c5e", "stitch": "#e0c48a",
                    "dis_outline": "#1e1612", "dis_dark": "#3a302a", "dis_mid": "#4d423a", "dis_light": "#6a5e54"},
        "button_text": "#f0d9b0", "primary_text": "#f0e4c0", "disabled_text": "#8a7e72",
        "divider": ["##..", "#2d4a6b"],
        "heading_font": "Jacquard 12", "body_font": "Jersey 10", "card_font": "Jersey 10",
        "sizes": {"body": 24, "button": 24, "small": 20, "heading": 44, "deck": 34,
                  "front": 52, "back": 44, "stat": 36},
        "props_main": [hourglass], "props_left": candle, "props_right": hourglass,
    },
]


def make_assets(t: dict) -> dict:
    folder = OUT / "assets" / t["key"]
    a = {"wood": save(wood_tile(t["wood"], seed=3), folder, "wood.png")}
    a["card"] = save(paper(t, corner=8, middle=8, lines=True), folder, "card.png")
    a["note"] = save(paper(t, corner=5, middle=4, lines=False), folder, "note.png")
    a["note_selected"] = save(paper(t, corner=5, middle=4, lines=False, ribbon=t["ribbon"]), folder, "note_sel.png")
    for name, pal in (("btn", t["button"]), ("prim", t["primary"])):
        for state in ("normal", "hover", "pressed", "disabled"):
            a[f"{name}_{state}"] = save(button(t["button_kind"], pal, state), folder, f"{name}_{state}.png")
    pattern, ink = t["divider"]
    a["divider"] = save(from_ascii([pattern], {"#": ink}), folder, "divider.png")
    return a


def stylesheet(t: dict, a: dict) -> str:
    s = t["sizes"]
    slice9 = lambda url, n: f"border-image: url({url}) {n} {n} {n} {n} repeat repeat; border-width: {n}px;"
    note = SCALE * 5
    card = SCALE * 8
    btn = SCALE * 4
    rules = [
        f'* {{ font-family: "{t["body_font"]}"; font-size: {s["body"]}px; color: {t["on_wood"]}; }}',
        f"QMainWindow {{ background-image: url({a['wood']}); }}",
        f'QLabel#heading {{ font-family: "{t["heading_font"]}"; font-size: {s["heading"]}px; color: {t["heading"]}; }}',
        f'QLabel#deckTitle {{ font-family: "{t["heading_font"]}"; font-size: {s["deck"]}px; color: {t["heading"]}; }}',
        f"QLabel#progress {{ color: {t['on_wood']}; }}",
        f"QLabel#hint {{ font-size: {s['small']}px; color: {t['hint']}; }}",
        f"QFrame#stats {{ {slice9(a['note'], note)} }}",
        f'QLabel#statValue {{ font-family: "{t["card_font"]}"; font-size: {s["stat"]}px; color: {t["ink"]}; }}',
        f"QLabel#statCaption {{ font-size: {s['small']}px; color: {t['ink_light']}; }}",
        "QListWidget { background: transparent; border: none; outline: none; }",
        f"QListWidget::item {{ {slice9(a['note'], note)} color: {t['ink']}; margin-bottom: 4px; }}",
        f"QListWidget::item:selected {{ {slice9(a['note_selected'], note)} color: {t['ink']}; }}",
        f"QPushButton {{ {slice9(a['btn_normal'], btn)} color: {t['button_text']}; font-size: {s['button']}px; padding: 0 6px; }}",
        f"QPushButton:hover {{ {slice9(a['btn_hover'], btn)} }}",
        f"QPushButton:pressed {{ {slice9(a['btn_pressed'], btn)} padding-top: 3px; }}",
        f"QPushButton:disabled {{ {slice9(a['btn_disabled'], btn)} color: {t['disabled_text']}; }}",
        f"QPushButton#primary {{ {slice9(a['prim_normal'], btn)} color: {t['primary_text']}; }}",
        f"QPushButton#primary:hover {{ {slice9(a['prim_hover'], btn)} }}",
        f"QPushButton#primary:pressed {{ {slice9(a['prim_pressed'], btn)} }}",
        f"QFrame#card {{ {slice9(a['card'], card)} }}",
        "QFrame#card QLabel { background: transparent; }",
        f'QLabel#front {{ font-family: "{t["card_font"]}"; font-size: {s["front"]}px; color: {t["ink"]}; }}',
        f'QLabel#back {{ font-family: "{t["card_font"]}"; font-size: {s["back"]}px; color: {t["ink_answer"]}; }}',
        f"QLabel#repeat {{ font-size: {s['small']}px; color: {t['ink_light']}; }}",
        f"QFrame#divider {{ background-image: url({a['divider']}); border: none; }}",
    ]
    return "\n".join(rules)


# --- Eksempeldata og oppsett -----------------------------------------------------

BOTANY = [("Løvetann", "Taraxacum officinale"), ("Blåbær", "Vaccinium myrtillus"), ("Gran", "Picea abies"),
          ("Furu", "Pinus sylvestris"), ("Bjørk", "Betula pubescens"), ("Hvitveis", "Anemone nemorosa"),
          ("Rogn", "Sorbus aucuparia"), ("Tyttebær", "Vaccinium vitis-idaea"), ("Liljekonvall", "Convallaria majalis"),
          ("Reinrose", "Dryas octopetala"), ("Røsslyng", "Calluna vulgaris"), ("Prestekrage", "Leucanthemum vulgare"),
          ("Ørevier", "Salix aurita"), ("Kvitkløver", "Trifolium repens")]


def demo_storage() -> Storage:
    s = Storage(":memory:")
    botany = s.create_deck("Botanikk – latinske navn")
    cards = [s.add_card(botany.id, f, b) for f, b in BOTANY]
    elements = s.create_deck("Grunnstoffer")
    element_cards = [s.add_card(elements.id, f"Grunnstoff {i}", f"Symbol {i}") for i in range(24)]
    spansk = s.create_deck("Spansk")
    spansk_cards = [s.add_card(spansk.id, f"ord {i}", f"palabra {i}") for i in range(40)]
    stars = s.create_deck("Stjernebilder")
    for i in range(8):
        s.add_card(stars.id, f"stjernebilde {i}", f"constelación {i}")
    now = datetime.now()
    for days_ago in [*range(0, 5), *range(9, 21)]:  # streak 5, lengste 12
        for c in element_cards[:12]:
            s.record_answer(c.id, knew=True, first_in_round=True, when=now - timedelta(days=days_ago, hours=1))
    for c in cards[3:6] + spansk_cards[:5]:
        s.record_answer(c.id, knew=False, first_in_round=True, when=now)
    return s


def prop_label(img: QImage) -> QLabel:
    label = QLabel()
    label.setPixmap(pixmap(img))
    label.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter)
    return label


def dress_up(window: MainWindow, t: dict) -> None:
    """Endrer oppsettet litt så temaet får papirkort og gjenstander. Bare for prøvene."""
    # Hovedsiden: overskrift, statistikk, liste med gjenstander ved siden av
    page = window.pages.widget(0)
    layout = page.layout()
    heading = next(w for w in page.findChildren(QLabel) if w.text() == "<b>Kortstokker</b>")
    heading.setText("Kortstokker")
    heading.setObjectName("heading")
    window.stats_bar.setObjectName("stats")
    window.stats_bar.setFrameShape(QFrame.Shape.NoFrame)
    values = [window.stats_bar.streak, window.stats_bar.longest, window.stats_bar.practiced,
              window.stats_bar.created, window.stats_bar.now]
    for label in window.stats_bar.findChildren(QLabel):
        label.setObjectName("statValue" if label in values else "statCaption")
    index = layout.indexOf(window.deck_list)
    layout.removeWidget(window.deck_list)
    row = QHBoxLayout()
    row.addWidget(window.deck_list, 1)
    column = QVBoxLayout()
    column.addStretch()
    for make in t["props_main"]:
        column.addWidget(prop_label(make()))
    row.addLayout(column)
    layout.insertLayout(index, row, 1)
    window.study_button.setObjectName("primary")

    # Øvingen: kortet blir ett papirark, med gjenstander på hver side
    v = window.study_view
    vlayout = v.layout()
    divider = next(f for f in v.findChildren(QFrame) if f.frameShape() == QFrame.Shape.HLine)
    card = QFrame()
    card.setObjectName("card")
    card_layout = QVBoxLayout(card)
    for w, stretch in [(v.repeat_label, 0), (v.front_label, 1), (divider, 0), (v.back_label, 1)]:
        vlayout.removeWidget(w)
        card_layout.addWidget(w, stretch)
    divider.setFrameShape(QFrame.Shape.NoFrame)
    divider.setObjectName("divider")
    divider.setFixedHeight(SCALE)
    desk = QHBoxLayout()
    desk.addWidget(prop_label(t["props_left"]()), 0, Qt.AlignmentFlag.AlignBottom)
    desk.addWidget(card, 1)
    desk.addWidget(prop_label(t["props_right"]()), 0, Qt.AlignmentFlag.AlignBottom)
    vlayout.insertLayout(1, desk, 1)
    for w, name in [(v.front_label, "front"), (v.back_label, "back"), (v.repeat_label, "repeat"),
                    (v.deck_label, "deckTitle"), (v.progress_label, "progress"), (v.hint_label, "hint")]:
        w.setObjectName(name)
    # Pikselfontene mangler ✓ ✗: bruk pikselikoner i stedet
    v.knew_button.setText(" Kunne")  # mellomrom mellom ikon og tekst
    v.knew_button.setIcon(QIcon(pixmap(from_ascii(CHECK, {"#": "#3f7a3a"}))))
    v.missed_button.setText(" Kunne ikke")
    v.missed_button.setIcon(QIcon(pixmap(from_ascii(CROSS, {"#": "#9a2a1e"}))))
    for b in (v.knew_button, v.missed_button):
        b.setIconSize(QSize(7 * SCALE, 7 * SCALE))
    v.knew_button.setObjectName("primary")


def strip_inline_styles(window: QWidget) -> None:
    """Appen har noen få stiler skrevet rett på widgetene (f.eks. grå tekst). De ville
    overstyrt temaet, så de fjernes i prøvene. I en ekte versjon flyttes de til stilarket."""
    for w in window.findChildren(QWidget):
        if w.styleSheet():
            w.setStyleSheet("")


def render_theme(app: QApplication, t: dict) -> tuple[QImage, QImage]:
    assets = make_assets(t)
    storage = demo_storage()
    window = MainWindow(storage)
    dress_up(window, t)
    app.setStyleSheet(stylesheet(t, assets))
    window.resize(WINDOW)
    window.show()
    window.activateWindow()
    QTest.qWaitForWindowActive(window)

    botany = next(d for d in storage.decks() if d.name.startswith("Botanikk"))
    window.refresh_decks(select_id=botany.id)
    strip_inline_styles(window)
    app.processEvents()
    main = window.grab().toImage()

    window.study_selected_deck()
    v = window.study_view
    while v.session.current.front != "Løvetann":  # samme kort i alle prøvene
        v.session._queue.rotate(-1)
    v.session.known = 5
    v.show_question()
    v.show_answer()
    strip_inline_styles(window)
    app.processEvents()
    study = window.grab().toImage()

    main.save(str(OUT / f"{t['key']}_hovedvindu.png"))
    study.save(str(OUT / f"{t['key']}_oving.png"))
    window.close()
    storage.close()
    return main, study


def overview(results: list[tuple[dict, QImage, QImage]]) -> None:
    """Alle tre temaene i ett bilde: én rad per tema, hovedvindu og øving ved siden av hverandre."""
    shot_w, shot_h = WINDOW.width() // 2, WINDOW.height() // 2
    margin, title_h = 24, 64
    img = QImage(margin * 3 + shot_w * 2, margin + len(results) * (title_h + shot_h + margin), QImage.Format.Format_RGB32)
    img.fill(QColor("#140c08"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    y = margin
    for t, main, study in results:
        font = QFont(t["heading_font"])
        font.setPixelSize(36)
        p.setFont(font)
        p.setPen(QColor(t["heading"]))
        p.drawText(margin, y + 34, t["title"])
        small = QFont(t["body_font"])
        small.setPixelSize(18)
        p.setFont(small)
        p.setPen(QColor(t["on_wood"]))
        p.drawText(margin, y + 58, t["subtitle"])
        y += title_h
        for x, shot in ((margin, main), (margin * 2 + shot_w, study)):
            # Halv størrelse. Er bildet litt bredere enn vanlig, krympes det litt mer, uten å forvrenges.
            scaled = shot.scaled(QSize(shot_w, shot_h), Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            p.drawImage(x, y, scaled)
        y += shot_h + margin
    p.end()
    img.save(str(OUT / "oversikt.png"))


def main() -> None:
    app = QApplication([])
    app.setStyle("Fusion")  # Qts nøytrale stil: lar stilarket bestemme alt
    for font_file in FONTS.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font_file))
    # Hint uten piltegn (fontene mangler ← →)
    study_view_module.ANSWER_HINT = "< kunne ikke   ·   > kunne   ·   R: rediger kortet   ·   Esc: tilbake"
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for t in THEMES:
        main_img, study_img = render_theme(app, t)
        results.append((t, main_img, study_img))
    overview(results)
    print(f"Ferdig: {OUT}")


if __name__ == "__main__":
    main()
