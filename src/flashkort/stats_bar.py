"""Statistikklinjen øverst i hovedvinduet: fem «fliser» med et stort tall og en forklaring.

Utseendet ligger i stilarket (`theme/style.py`): linjen er `QFrame#stats`,
tallene `QLabel#statValue` og forklaringene `QLabel#statCaption`.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from flashkort.stats import Stats


def days_text(n: int) -> str:
    return f"{n} dag" if n == 1 else f"{n} dager"


class StatsBar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("stats")
        layout = QHBoxLayout(self)

        # (tall, forklaring) for hver flis. Forklaringen til streak endres hvis den står i fare.
        self.streak, self.streak_caption = self._add_tile(layout, "Streak")
        self.longest, _ = self._add_tile(layout, "Lengste streak")
        self.practiced, _ = self._add_tile(layout, "Kort øvd")
        self.created, _ = self._add_tile(layout, "Kort laget")
        self.now, _ = self._add_tile(layout, "Kort i samlingen")

        self.practiced.setToolTip("Hvert kort telles én gang per runde")
        self.created.setToolTip("Alle kort du har laget, også de du har slettet senere")

    @staticmethod
    def _add_tile(layout: QHBoxLayout, caption: str) -> tuple[QLabel, QLabel]:
        value = QLabel()
        value.setObjectName("statValue")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption_label = QLabel(caption)
        caption_label.setObjectName("statCaption")
        caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile = QVBoxLayout()
        tile.addWidget(value)
        tile.addWidget(caption_label)
        layout.addLayout(tile, stretch=1)  # like brede fliser
        return value, caption_label

    def show_stats(self, stats: Stats) -> None:
        self.streak.setText(days_text(stats.current_streak))
        # Øvde i går, men ikke i dag ennå: streaken ryker ved midnatt.
        at_risk = bool(stats.current_streak and not stats.practiced_today)
        self.streak_caption.setText("Streak · øv i dag!" if at_risk else "Streak")
        self.streak_caption.setProperty("warning", at_risk)  # stilarket gir den da en annen farge
        # Qt leser ikke stilarket på nytt av seg selv når en egenskap endres.
        self.streak_caption.style().unpolish(self.streak_caption)
        self.streak_caption.style().polish(self.streak_caption)
        self.longest.setText(days_text(stats.longest_streak))
        self.practiced.setText(str(stats.cards_practiced))
        self.created.setText(str(stats.cards_created))
        self.now.setText(str(stats.cards_now))
