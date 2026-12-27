"""Utseendet: tema A, «Studerkammeret». Varm 8-bit-stil med pergamentkort på en
valnøttpult, messingknapper og pikselfonter.

- `apply(app)` legger temaet på hele appen. Kalles én gang i `app.main()`.
- `PixelArt("candle")` er en widget som viser et av de ferdigtegnede bildene.
- `icon(...)`, `pixmap(...)` og `inline_image(...)` gir bildene til knapper,
  spørsmålsbokser og rik tekst.

Farger og mål ligger i `art.py`, stilarket i `style.py`, og bildene i `assets/`.
Bildene tegnes av `tools/draw_theme.py`. Hvert bilde finnes i to størrelser,
`navn.png` og `navn@2x.png` (Retina), og Qt velger selv den som passer skjermen.
"""

from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QFontDatabase, QIcon, QImageReader, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from flashkort.theme import art
from flashkort.theme.style import ASSETS, stylesheet

FONTS = Path(__file__).resolve().parent / "fonts"


def asset_path(name: str) -> Path:
    """Stien til bildet i vanlig størrelse (Qt finner `@2x`-filen ved siden av selv)."""
    path = ASSETS / f"{name}.png"
    if not path.exists():
        raise FileNotFoundError(f"Fant ikke bildet {path}. Kjør tools/draw_theme.py?")
    return path


def size_of(name: str) -> QSize:
    """Størrelsen bildet skal vises i, i punkter (= størrelsen på filen uten @2x)."""
    return QImageReader(str(asset_path(name))).size()


def icon(name: str) -> QIcon:
    """Ikon med begge størrelsene, så det blir skarpt på alle skjermer. (QIcon(fil)
    tar bare med @2x-filen hvis appen startet på en Retina-skjerm.)"""
    path = asset_path(name)
    result = QIcon()
    result.addFile(str(path))
    result.addFile(str(path.with_name(f"{name}@2x.png")))
    return result


def pixmap(name: str, widget: QWidget) -> QPixmap:
    """Bildet i riktig oppløsning for skjermen `widget` vises på."""
    return icon(name).pixmap(size_of(name), widget.devicePixelRatioF())


def inline_image(name: str) -> str:
    """HTML-bilde til rik tekst i en QLabel, f.eks. piltastene i hjelpeteksten."""
    return f'<img src="{asset_path(name).as_posix()}" style="vertical-align: middle">'


class PixelArt(QWidget):
    """En ferdigtegnet gjenstand (lys, bøker, blekkhus …), alltid i naturlig størrelse.

    Tegnes på nytt ved behov, så den blir skarp også hvis vinduet flyttes mellom
    en Retina-skjerm og en vanlig skjerm.
    """

    def __init__(self, name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName(name)
        self._icon = icon(name)
        self.setFixedSize(size_of(name))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._icon.pixmap(self.size(), self.devicePixelRatioF()))


def palette() -> QPalette:
    """Farger for det stilarket ikke dekker (f.eks. plassholdertekst i tomme felt)."""
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: art.WOOD[2],
        QPalette.ColorRole.WindowText: art.ON_WOOD,
        QPalette.ColorRole.Base: art.PAPER,
        QPalette.ColorRole.AlternateBase: art.PAPER_HOVER,
        QPalette.ColorRole.Text: art.INK,
        QPalette.ColorRole.PlaceholderText: art.INK_LIGHT,
        QPalette.ColorRole.Button: art.BRASS["mid"],
        QPalette.ColorRole.ButtonText: art.BUTTON_TEXT,
        QPalette.ColorRole.Highlight: art.RIBBON,
        QPalette.ColorRole.HighlightedText: art.PAPER,
        QPalette.ColorRole.ToolTipBase: art.PAPER,
        QPalette.ColorRole.ToolTipText: art.INK,
    }
    for role, value in roles.items():
        p.setColor(role, QColor(value))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(art.INK_LIGHT))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(art.DISABLED_TEXT))
    return p


_fonts_loaded = False


def load_fonts() -> None:
    global _fonts_loaded
    if _fonts_loaded:
        return
    for font_file in sorted(FONTS.glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(font_file)) < 0:  # krever absolutt sti
            raise RuntimeError(f"Kunne ikke laste fonten {font_file}")
    _fonts_loaded = True


def apply(app: QApplication) -> None:
    """Legg temaet på hele appen. Må kalles før vinduene lages."""
    app.setStyle("Fusion")  # Qts nøytrale stil: lar stilarket bestemme alt, også på Mac
    load_fonts()
    app.setPalette(palette())
    # Retina-grafikk hvis en av skjermene er Retina (se style.nine_slice). På en vanlig
    # skjerm blir den da krympet til halv størrelse, som også blir nesten like skarpt.
    retina = max((screen.devicePixelRatio() for screen in app.screens()), default=1) > 1
    app.setStyleSheet(stylesheet(retina))
