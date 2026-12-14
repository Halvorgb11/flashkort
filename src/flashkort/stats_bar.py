"""Statistikklinjen øverst i hovedvinduet: fem «fliser» med et stort tall og en forklaring."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from flashkort.stats import Stats


def days_text(n: int) -> str:
    return f"{n} dag" if n == 1 else f"{n} dager"


class StatsBar(QFrame):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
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
        value.setStyleSheet("font-size: 18pt; font-weight: bold;")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption_label = QLabel(caption)
        caption_label.setStyleSheet("color: gray;")
        caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile = QVBoxLayout()
        tile.addWidget(value)
        tile.addWidget(caption_label)
        layout.addLayout(tile, stretch=1)  # like brede fliser
        return value, caption_label

    def show_stats(self, stats: Stats) -> None:
        self.streak.setText(days_text(stats.current_streak))
        if stats.current_streak and not stats.practiced_today:
            # Øvde i går, men ikke i dag ennå: streaken ryker ved midnatt.
            self.streak_caption.setText("Streak · øv i dag!")
            self.streak_caption.setStyleSheet("color: #d9822b; font-weight: bold;")
        else:
            self.streak_caption.setText("Streak")
            self.streak_caption.setStyleSheet("color: gray;")
        self.longest.setText(days_text(stats.longest_streak))
        self.practiced.setText(str(stats.cards_practiced))
        self.created.setText(str(stats.cards_created))
        self.now.setText(str(stats.cards_now))
