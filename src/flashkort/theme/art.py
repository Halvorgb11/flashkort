"""Farger og mål for tema A, «Studerkammeret»: valnøttpult, pergament og messing.

Brukes av både stilarket (`style.py`) og skriptet som tegner pikselgrafikken
(`tools/draw_theme.py`). Ingen Qt her, bare tall og fargekoder.

Pikselgrafikken tegnes i «kunstpiksler» og forstørres SCALE ganger uten
utjevning, så hver kunstpiksel blir en skarp firkant på 3 × 3 punkter
(6 × 6 skjermpiksler på Retina, der hvert punkt er 2 × 2 piksler).
"""

SCALE = 3

# 9-slice: hvor mange kunstpiksler hjørnene i hvert bilde er. Hjørnene tegnes
# som de er, og resten gjentas når flaten blir større (QSS `border-image`).
SLICE = {
    "card": 8,  # det store kortet i øvingen
    "note": 5,  # lapper: statistikken og radene i kortstokklisten
    "button": 4,
    "field": 3,  # tekstfelt
    "scroll": 2,  # rullefelt
}

# --- Tre (mørkest først) ---
WOOD = ["#1f120b", "#2e1a10", "#3d2416", "#4c2e1c", "#5d3a24"]

# --- Papir ---
PAPER = "#ead6a6"
PAPER_HOVER = "#f2e2b8"
PAPER_AGED = "#d2b277"  # gulnet kant
PAPER_OUTLINE = "#4a2d17"
PAPER_DISABLED = "#bfae8a"
SHADOW = (0, 0, 0, 120)  # hard skygge under arkene (rgba)

# --- Blekk (tekst på papir) ---
INK = "#3a2412"
INK_LIGHT = "#7a5a3a"
INK_ANSWER = "#6a2414"  # svaret, i rødbrunt blekk
RIBBON = "#8e2a1e"  # bokmerket på valgt kortstokk, og markert tekst

# --- Tekst rett på pulten ---
ON_WOOD = "#e8cf9a"
HEADING = "#f0c56a"
HINT = "#b89a6a"
FOCUS = "#f6e2a8"  # lys ring rundt knappen eller feltet som har fokus

# --- Knapper ---
DISABLED = {"outline": "#2b1f16", "dark": "#4d4034", "mid": "#6b5d4e", "light": "#86786a"}
BRASS = {"outline": "#2b1709", "dark": "#7a4e1f", "mid": "#b8843a", "light": "#e0b465",
         "mid_hover": "#c9944a", "light_hover": "#f0c878"}
LACQUER = {"outline": "#2b0c08", "dark": "#5a1610", "mid": "#8e2a1e", "light": "#c04a34",  # rød lakk
           "mid_hover": "#a3352a", "light_hover": "#d4604a"}
BUTTON_TEXT = "#2a170c"
PRIMARY_TEXT = "#f6dfb0"
DISABLED_TEXT = "#3a3028"

# --- Fonter ---
# Begge er pikselfonter. Teksten blir skarp når én fontpiksel blir et helt antall
# punkter: i Micro 5 er en fontpiksel 1/11 av fontstørrelsen, i Jacquarda
# Bastarda 9 er den 1/13. 33 px gir altså 3 × 3 punkter, like store som i grafikken.
BODY_FONT = "Micro 5"
HEADING_FONT = "Jacquarda Bastarda 9"  # pikselert gammel håndskrift
FONT_SIZE = {
    "small": 22,  # fontpiksel 2
    "body": 33,  # 3
    "stat": 44,  # 4
    "back": 55,  # 5
    "front": 66,  # 6
    "heading": 39,  # 3 (Jacquarda: 39 / 13)
}
