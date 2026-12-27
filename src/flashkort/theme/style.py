"""Stilarket (QSS, Qts variant av CSS) for temaet.

Widgetene finnes igjen på objektnavn (`QLabel#front` = en QLabel med
`setObjectName("front")`) eller egenskaper (`QPushButton[primary="true"]` =
en knapp med `setProperty("primary", True)`). Navnene settes i widgetkoden.

`$navn` byttes ut med verdiene i `values()`. Vi bruker `string.Template` og
ikke f-strenger, så krøllparentesene i QSS kan stå som de er.

Papir, knapper, felt og rullefelt er 9-slice-bilder (`$nine_<bilde>`, se
`nine_slice`): hjørnene tegnes som de er, og kanter og midte gjentas.
"""

from pathlib import Path
from string import Template

from flashkort.theme import art

ASSETS = Path(__file__).resolve().parent / "assets"

QSS = Template("""
/* --- Grunnlaget: pikselfont og lys tekst rett på pulten --- */
* {
    font-family: "$body_font";
    font-size: ${size_body}px;
    color: $on_wood;
}
QMainWindow, QDialog {
    background-image: url($assets/wood.png);
}
QLabel#heading, QLabel#deckTitle {
    font-family: "$heading_font";
    font-size: ${size_heading}px;
    color: $heading;
}
QLabel#hint {
    font-size: ${size_small}px;
    color: $hint;
}
QToolTip {
    background-color: $paper;
    color: $ink;
    border: 3px solid $paper_outline;
    padding: 3px 6px;
    font-size: ${size_small}px;
}

/* --- Statistikken: en pergamentlapp --- */
QFrame#stats {
    $nine_note
}
QFrame#stats QLabel { background: transparent; }
QLabel#statValue { font-size: ${size_stat}px; color: $ink; }
QLabel#statCaption { font-size: ${size_small}px; color: $ink_light; }
QLabel#statCaption[warning="true"] { color: $ribbon; }  /* «Streak · øv i dag!» */

/* --- Kortstokklisten: én lapp per stokk, bokmerke på den valgte --- */
QListWidget {
    background: transparent;
    border: none;
    outline: none;  /* ingen stiplet fokusramme */
}
QListWidget::item {
    $nine_note
    padding-left: 6px;
    margin-bottom: 6px;
    color: $ink;
}
QListWidget::item:hover {
    $nine_note_hover
}
QListWidget::item:selected {
    $nine_note_selected
    color: $ink;
}

/* --- Øvingen: kortet er et stort pergamentark --- */
QFrame#card {
    $nine_card
}
QFrame#card QLabel { background: transparent; }
QLabel#front { font-size: ${size_front}px; color: $ink; }
QLabel#back { font-size: ${size_back}px; color: $ink_answer; }
QLabel#repeat { font-size: ${size_small}px; color: $ink_light; }
QFrame#divider {
    background-image: url($assets/divider.png);
    border: none;
}

/* --- Knapper: messingplater, og rød lakk for hovedvalget (Øv, Kunne, Lagre …) --- */
QPushButton {
    $nine_button_normal
    padding: 3px 6px;
    color: $button_text;
}
QPushButton:focus, QPushButton:default {
    $nine_button_focus
}
QPushButton:hover {
    $nine_button_hover
}
QPushButton:pressed {
    $nine_button_pressed
    padding: 6px 6px 0px 6px;  /* teksten flytter seg 3 punkter ned: knappen ser trykket inn ut */
}
QPushButton[primary="true"] {
    $nine_primary_normal
    color: $primary_text;
}
QPushButton[primary="true"]:focus, QPushButton[primary="true"]:default {
    $nine_primary_focus
}
QPushButton[primary="true"]:hover {
    $nine_primary_hover
}
QPushButton[primary="true"]:pressed {
    $nine_primary_pressed
}
QPushButton:disabled, QPushButton[primary="true"]:disabled {
    $nine_button_disabled
    color: $disabled_text;
}

/* --- Tekstfelt og nedtrekkslister: papirlapper --- */
QLineEdit, QPlainTextEdit, QComboBox, QTableWidget {
    $nine_field_normal
    background: transparent;
    color: $ink;
    selection-background-color: $ribbon;
    selection-color: $paper;
}
QLineEdit, QComboBox { padding: 0px 3px; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QTableWidget:focus {
    $nine_field_focus
}
QLineEdit:disabled, QPlainTextEdit:disabled {
    $nine_field_disabled
    color: $ink_light;
}
QComboBox::drop-down {
    border: none;
    width: 30px;
}
QComboBox::down-arrow {
    image: url($assets/arrow_down.png);
    width: 15px;
    height: 9px;
}
QComboBox QAbstractItemView {
    background: $paper;
    color: $ink;
    border: 3px solid $paper_outline;
    selection-background-color: $ribbon;
    selection-color: $paper;
    outline: none;
}

/* --- Tabellen med kort i «Rediger» --- */
QTableWidget {
    gridline-color: $paper_aged;
    outline: none;
}
QHeaderView { background: transparent; }
QHeaderView::section {
    background-color: $brass_mid;
    color: $button_text;
    border: none;
    border-right: 3px solid $brass_dark;
    border-bottom: 3px solid $brass_outline;
    padding: 0px 9px;
}

/* --- «Les inn»: den valgte PDF-en som en papirlapp, og fremdriften --- */
QLabel#pdfInfo {
    $nine_field_normal
    color: $ink;
}
QProgressBar {
    $nine_field_normal
    min-height: 27px;
}
QProgressBar::chunk {
    background-color: $brass_mid;
    border-right: 3px solid $brass_outline;
}

/* --- Avkrysningsbokser (i tabeller og ellers) --- */
QTableView::indicator, QCheckBox::indicator {
    width: 27px;
    height: 27px;
}
QTableView::indicator:unchecked, QCheckBox::indicator:unchecked {
    image: url($assets/checkbox_off.png);
}
QTableView::indicator:checked, QCheckBox::indicator:checked {
    image: url($assets/checkbox_on.png);
}

/* --- Rammen rundt «Valgt kort» --- */
QGroupBox {
    font-family: "$heading_font";  /* gjelder bare tittelen; widgetene inni har sin egen font */
    font-size: ${size_heading}px;
    color: $heading;
    background: rgba(0, 0, 0, 60);
    border: 3px solid $wood_darkest;
    margin-top: 27px;
    padding: 21px 9px 9px 9px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0px 6px;
}

/* --- Rullefelt: messinghåndtak i et mørkt spor --- */
QScrollBar:vertical, QScrollBar:horizontal {
    $nine_scroll_groove
}
QScrollBar:vertical { width: 30px; }
QScrollBar:horizontal { height: 30px; }
QScrollBar::handle {
    $nine_scroll_handle
}
QScrollBar::handle:hover {
    $nine_scroll_handle_hover
}
QScrollBar::handle:vertical { min-height: 36px; }
QScrollBar::handle:horizontal { min-width: 36px; }
QScrollBar::add-line, QScrollBar::sub-line {  /* ingen pilknapper */
    border: none;
    background: none;
    width: 0px;
    height: 0px;
}
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
""")


# Hvilke hjørnemål (art.SLICE) hvert 9-slice-bilde har, ut fra begynnelsen av navnet.
NINE_SLICE_KIND = {"card": "card", "note": "note", "button": "button", "primary": "button",
                   "field": "field", "scroll": "scroll"}


def nine_slice(name: str, retina: bool) -> str:
    """`border-image` for et 9-slice-bilde, f.eks. `nine_slice("button_hover", retina=True)`.

    Hjørnene i `border-image: url(x.png) 12 12 12 12` måles i piksler i bildefilen,
    også når Qt selv henter `x@2x.png` til en Retina-skjerm. Da ville hjørnene blitt
    halvparten så store som de skal. Derfor velger vi filen selv: på Retina
    `x@2x.png` med dobbelt så store mål. `border-width` er i punkter og alltid lik.
    """
    corner = art.SLICE[NINE_SLICE_KIND[name.split("_")[0]]] * art.SCALE  # i punkter
    file, cut = (f"{name}@2x.png", 2 * corner) if retina else (f"{name}.png", corner)
    return (f'border-image: url("{(ASSETS / file).as_posix()}") {cut} {cut} {cut} {cut} repeat repeat; '  # "" pga. @
            f"border-width: {corner}px;")


def values(retina: bool) -> dict[str, object]:
    """Alt som kan stå som `$navn` i stilarket."""
    nine = {f"nine_{path.stem}": nine_slice(path.stem, retina)
            for path in ASSETS.glob("*.png")
            if "@" not in path.stem and path.stem.split("_")[0] in NINE_SLICE_KIND}
    sizes = {f"size_{name}": size for name, size in art.FONT_SIZE.items()}  # $size_body …
    return {
        "assets": ASSETS.as_posix(),
        "body_font": art.BODY_FONT,
        "heading_font": art.HEADING_FONT,
        **sizes,
        **nine,
        "on_wood": art.ON_WOOD,
        "heading": art.HEADING,
        "hint": art.HINT,
        "paper": art.PAPER,
        "paper_aged": art.PAPER_AGED,
        "paper_outline": art.PAPER_OUTLINE,
        "ink": art.INK,
        "ink_light": art.INK_LIGHT,
        "ink_answer": art.INK_ANSWER,
        "ribbon": art.RIBBON,
        "button_text": art.BUTTON_TEXT,
        "primary_text": art.PRIMARY_TEXT,
        "disabled_text": art.DISABLED_TEXT,
        "brass_mid": art.BRASS["mid"],
        "brass_dark": art.BRASS["dark"],
        "brass_outline": art.BRASS["outline"],
        "wood_darkest": art.WOOD[0],
    }


def stylesheet(retina: bool = False) -> str:
    return QSS.substitute(values(retina))  # substitute gir feil hvis en $navn mangler
