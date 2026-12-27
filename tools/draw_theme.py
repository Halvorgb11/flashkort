"""Tegner pikselgrafikken til temaet og lagrer den i src/flashkort/theme/assets/.

Kjør fra prosjektmappen etter at du har endret tegningene eller fargene i
`flashkort/theme/art.py`:

    uv run python tools/draw_theme.py

Alt tegnes i små «kunstpiksler» uten kantutjevning, og forstørres uten
utjevning («nærmeste nabo»), så pikslene blir skarpe firkanter. Hvert bilde
lagres i to størrelser:
- `navn.png`: SCALE ganger (3), for vanlige skjermer
- `navn@2x.png`: dobbelt så stort, for Retina. Qt velger selv riktig fil.

De tilfeldige detaljene (årer i treet, flekker på papiret) bruker faste frø,
så bildene blir like hver gang.
"""

import math
import os
import random
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPolygon

from flashkort.theme import art

ASSETS = Path(__file__).resolve().parent.parent / "src" / "flashkort" / "theme" / "assets"


# --- Pikselverktøy -------------------------------------------------------------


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


def from_ascii(rows: list[str], palette: dict[str, str]) -> QImage:
    """Lite bilde fra tekst: hvert tegn er én kunstpiksel, `palette` sier fargen."""
    img = canvas(len(rows[0]), len(rows))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette:
                put(img, x, y, palette[ch])
    return img


def save(img: QImage, name: str, scale: int = art.SCALE) -> None:
    """Lagrer `name.png` (scale ganger) og `name@2x.png` (2 × scale ganger)."""
    for suffix, factor in (("", scale), ("@2x", 2 * scale)):
        big = img.scaled(img.width() * factor, img.height() * factor, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)  # nærmeste nabo: ingen utjevning
        big.save(str(ASSETS / f"{name}{suffix}.png"))


# --- Tre: valnøttplanker sett ovenfra ---------------------------------------------


def wood_tile(seed: int = 3, w: int = 256, h: int = 128, plank: int = 16) -> QImage:
    """Flis med planker som kan gjentas sømløst i begge retninger."""
    pal = art.WOOD
    rng = random.Random(seed)
    img = canvas(w, h)
    for top in range(0, h, plank):
        base = rng.choice([2, 2, 1, 3])  # hovedfargen varierer litt fra planke til planke
        for y in range(top, top + plank):
            for x in range(w):
                put(img, x, y, pal[base])
        # Årer: bølgete linjer med hull. sin() går et helt antall ganger opp i bredden, så flisen blir sømløs.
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


# --- Pergament (9-slice) -------------------------------------------------------------


def parchment(corner: int, middle: int, paper: str = art.PAPER, ribbon: str | None = None, seed: int = 7) -> QImage:
    """Et pergamentark med kontur, gulnet kant og hard skygge nede til høyre.

    Bildet er corner + middle + corner kunstpiksler bredt og høyt. Bare hjørnene
    brukes én gang, alt annet gjentas, så tilfeldige flekker legges bare i
    hjørnene (ellers ville de blitt et prikkmønster).
    """
    rng = random.Random(seed)
    sh = 2  # skygge
    size = 2 * corner + middle
    x1 = y1 = size - sh - 1  # nedre høyre hjørne av selve arket
    img = canvas(size, size)
    for y in range(sh, size):
        for x in range(sh, size):
            put(img, x, y, art.SHADOW)

    def in_corner(x: int, y: int) -> bool:
        return (x < corner or x >= size - corner) and (y < corner or y >= size - corner)

    for y in range(0, y1 + 1):
        for x in range(0, x1 + 1):
            if x in (0, x1) and y in (0, y1):
                continue  # avrundede hjørner
            near_edge = min(x, y, x1 - x, y1 - y)
            if near_edge == 0:
                put(img, x, y, art.PAPER_OUTLINE)
            elif near_edge == 1:
                put(img, x, y, art.PAPER_AGED)
            elif in_corner(x, y) and near_edge <= 3 and rng.random() < 0.35:
                put(img, x, y, art.PAPER_AGED)  # flekker i hjørnene
            else:
                put(img, x, y, paper)
    for _ in range(corner * 2):  # noen ekstra mørke flekker i hjørnene
        x, y = rng.randrange(size), rng.randrange(size)
        if in_corner(x, y) and 1 < min(x, y, x1 - x, y1 - y) <= 3:
            put(img, x, y, QColor(art.PAPER_AGED).darker(115))
    if ribbon:  # bokmerke på valgt rad
        for y in range(0, y1 + 1):
            put(img, 3, y, ribbon)
            put(img, 4, y, ribbon)
        put(img, 3, y1 + 1, ribbon)
    return img


def field(state: str) -> QImage:
    """Tekstfelt: en papirlapp som ligger litt nedsenket. 8 × 8 med hjørner på 3.

    Ytterste ring er gjennomsiktig, eller lys når feltet har fokus.
    """
    size = 8
    paper = art.PAPER_DISABLED if state == "disabled" else art.PAPER
    shade = QColor(paper).darker(118)  # skygge innerst oppe og til venstre: feltet ser nedsenket ut
    img = canvas(size, size)
    for y in range(size):
        for x in range(size):
            ring = min(x, y, size - 1 - x, size - 1 - y)
            corner = x in (0, size - 1) and y in (0, size - 1)
            if ring == 0:
                if state == "focus" and not corner:
                    put(img, x, y, art.FOCUS)
            elif ring == 1:
                if not (x in (1, size - 2) and y in (1, size - 2)):
                    put(img, x, y, art.PAPER_OUTLINE)
            elif ring == 2 and (x == 2 or y == 2):
                put(img, x, y, shade)
            else:
                put(img, x, y, paper)
    return img


# --- Knapper -----------------------------------------------------------------


def button(pal: dict, state: str) -> QImage:
    """Messingplate med nagler i hjørnene. 12 × 12, hjørner på 4.

    state: normal | hover | pressed (lyset snus, platen ser trykket inn ut) |
    disabled | focus (lys kontur).
    """
    w = h = 12
    img = canvas(w, h)
    o, dark, mid, light = pal["outline"], pal["dark"], pal["mid"], pal["light"]
    if state == "hover":
        mid, light = pal["mid_hover"], pal["light_hover"]
    if state == "disabled":
        o, dark, mid, light = (art.DISABLED[k] for k in ("outline", "dark", "mid", "light"))
    rivet = o
    if state == "focus":
        o = art.FOCUS
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            put(img, x, y, mid)
    for x in range(1, w - 1):
        put(img, x, 0, o)
        put(img, x, h - 1, o)
    for y in range(1, h - 1):
        put(img, 0, y, o)
        put(img, w - 1, y, o)
    top, bottom = (dark, light) if state == "pressed" else (light, dark)
    for x in range(1, w - 1):
        put(img, x, 1, top)
        put(img, x, h - 2, bottom)
    for y in range(2, h - 2):
        put(img, 1, y, top)
        put(img, w - 2, y, bottom)
    for x, y in [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]:
        put(img, x, y, rivet)  # nagler
    return img


def scroll_part(kind: str) -> QImage:
    """Rullefelt, 6 × 6 med hjørner på 2. kind: groove (sporet) | handle | handle_hover."""
    size = 6
    img = canvas(size, size)
    if kind == "groove":
        outline, top, bottom, mid = art.WOOD[0], "#140b06", art.WOOD[1], "#180e08"
    else:
        hover = kind == "handle_hover"
        outline = art.BRASS["outline"]
        top = art.BRASS["light_hover" if hover else "light"]
        mid = art.BRASS["mid_hover" if hover else "mid"]
        bottom = art.BRASS["dark"]
    for y in range(size):
        for x in range(size):
            if x in (0, size - 1) and y in (0, size - 1):
                continue
            ring = min(x, y, size - 1 - x, size - 1 - y)
            if ring == 0:
                put(img, x, y, outline)
            elif x == 1 or y == 1:
                put(img, x, y, top)
            elif x == size - 2 or y == size - 2:
                put(img, x, y, bottom)
            else:
                put(img, x, y, mid)
    return img


# --- Ikoner -------------------------------------------------------------------------

CHECK = ["......#", ".....##", "#...##.", "##.##..", ".###...", "..#....", "......."]
CROSS = ["#.....#", "##...##", ".##.##.", "..###..", ".##.##.", "##...##", "#.....#"]
ARROW_DOWN = ["#####", ".###.", "..#.."]
KEY_LEFT = ["..#....", ".##....", "#######", ".##....", "..#...."]

QUESTION = [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."]
EXCLAIM = ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."]


def checkbox(checked: bool) -> QImage:
    """Avkrysningsboks: en liten papirrute med blekkramme, og en rød hake når den er krysset av. 9 × 9."""
    size = 9
    img = canvas(size, size)
    shade = QColor(art.PAPER).darker(118)
    for y in range(size):
        for x in range(size):
            if x in (0, size - 1) or y in (0, size - 1):
                if not (x in (0, size - 1) and y in (0, size - 1)):  # avrundede hjørner
                    put(img, x, y, art.PAPER_OUTLINE)
            elif x == 1 or y == 1:
                put(img, x, y, shade)  # nedsenket, som tekstfeltene
            else:
                put(img, x, y, art.PAPER)
    if checked:
        for y, row in enumerate(CHECK):
            for x, ch in enumerate(row):
                if ch == "#":
                    put(img, 1 + x, 1 + y, art.RIBBON)
    return img


def seal(mark: list[str]) -> QImage:
    """Rødt lakksegl med et tegn i, til spørsmålsboksene. 16 × 16."""
    img = canvas(16, 16)
    p = pixel_painter(img)
    ellipse(p, 0, 1, 15, 15, "#1a0705")  # skygge/kontur
    ellipse(p, 0, 0, 15, 15, "#2b0c08")
    ellipse(p, 1, 1, 13, 13, art.LACQUER["mid"])
    ellipse(p, 3, 3, 9, 9, art.LACQUER["dark"])  # pregingen
    fill(p, 3, 2, 3, 1, art.LACQUER["light"])  # glans
    fill(p, 2, 3, 1, 2, art.LACQUER["light"])
    p.end()
    for y, row in enumerate(mark):
        for x, ch in enumerate(row):
            if ch == "#":
                put(img, 5 + x, 4 + y, art.PRIMARY_TEXT)
    return img


# --- Gjenstander på pulten -------------------------------------------------------------


def books() -> QImage:
    img = canvas(44, 30)
    p = pixel_painter(img)
    covers = ("#6b2a22", "#2f4a32", "#4a3220")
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


# --- Alt sammen ----------------------------------------------------------------------


def main() -> None:
    app = QGuiApplication([])  # noqa: F841  (Qt vil ha en app før det tegnes)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for old in ASSETS.glob("*.png"):  # ingen gamle filer som ikke lenger brukes
        old.unlink()

    save(wood_tile(), "wood")
    c, n = art.SLICE["card"], art.SLICE["note"]
    save(parchment(corner=c, middle=8), "card")
    save(parchment(corner=n, middle=4), "note")
    save(parchment(corner=n, middle=4, paper=art.PAPER_HOVER), "note_hover")
    save(parchment(corner=n, middle=4, ribbon=art.RIBBON), "note_selected")
    for state in ("normal", "hover", "pressed", "disabled", "focus"):
        save(button(art.BRASS, state), f"button_{state}")
    for state in ("normal", "hover", "pressed", "focus"):  # avslått ser likt ut for alle knapper
        save(button(art.LACQUER, state), f"primary_{state}")
    for state in ("normal", "focus", "disabled"):
        save(field(state), f"field_{state}")
    for kind in ("groove", "handle", "handle_hover"):
        save(scroll_part(kind), f"scroll_{kind}")
    save(from_ascii(["####.."], {"#": art.INK}), "divider")  # stiplet strek mellom forside og svar
    save(from_ascii(ARROW_DOWN, {"#": art.INK}), "arrow_down")
    save(from_ascii(CHECK, {"#": "#3f7a3a"}), "check")
    save(from_ascii(CROSS, {"#": "#9a2a1e"}), "cross")
    # Piltaster i hjelpeteksten. Den er skrevet med fontpiksler på 2, så pilene forstørres 2 ganger.
    save(from_ascii(KEY_LEFT, {"#": art.HINT}), "key_left", scale=2)
    save(from_ascii([row[::-1] for row in KEY_LEFT], {"#": art.HINT}), "key_right", scale=2)
    save(checkbox(False), "checkbox_off")
    save(checkbox(True), "checkbox_on")
    save(seal(QUESTION), "seal_question")
    save(seal(EXCLAIM), "seal_warning")
    save(books(), "books")
    save(inkwell(), "inkwell")
    save(candle(), "candle")
    print(f"Ferdig: {len(list(ASSETS.glob('*.png')))} filer i {ASSETS}")


if __name__ == "__main__":
    main()
