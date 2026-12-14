"""Øvingsvisningen: viser forsiden, så svaret, så neste kort.

Tastatur: Mellomrom = vis svar / neste kort, Esc = tilbake til kortstokkene.
Selve rekkefølgen og hvor langt du har kommet styres av `StudySession`.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from flashkort.session import StudySession
from flashkort.storage import Card


class StudyView(QWidget):
    finished = Signal()  # sendes når brukeren vil tilbake til kortstokklisten

    def __init__(self):
        super().__init__()
        self.deck_name = ""
        self.cards: list[Card] = []
        self.session = StudySession([])
        self.showing_answer = False

        self.deck_label = QLabel()
        self.deck_label.setStyleSheet("font-weight: bold;")
        self.progress_label = QLabel()

        self.front_label = self._card_label(font_size=24)
        self.back_label = self._card_label(font_size=20)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)

        back_button = QPushButton("Tilbake til kortstokker")
        back_button.clicked.connect(self.finished)
        self.action_button = QPushButton()
        self.action_button.clicked.connect(self.on_action)
        # Knappene skal ikke kunne få fokus. Ellers ville Mellomrom «trykke» på
        # knappen som har fokus (f.eks. Tilbake) i stedet for å gå til neste kort.
        for button in (back_button, self.action_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.on_action)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.finished.emit)

        hint = QLabel("Mellomrom: vis svar / neste   ·   Esc: tilbake")
        hint.setStyleSheet("color: gray;")

        top = QHBoxLayout()
        top.addWidget(self.deck_label)
        top.addStretch()
        top.addWidget(self.progress_label)

        bottom = QHBoxLayout()
        bottom.addWidget(back_button)
        bottom.addStretch()
        bottom.addWidget(hint)
        bottom.addStretch()
        bottom.addWidget(self.action_button)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.front_label, stretch=1)
        layout.addWidget(line)
        layout.addWidget(self.back_label, stretch=1)
        layout.addLayout(bottom)

    @staticmethod
    def _card_label(font_size: int) -> QLabel:
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)  # vis teksten som den er, også tegn som < og &
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"font-size: {font_size}pt;")
        return label

    def start(self, deck_name: str, cards: list[Card]) -> None:
        """Start en ny runde med kortene i tilfeldig rekkefølge."""
        self.deck_name = deck_name
        self.cards = cards
        self.deck_label.setText(deck_name)
        self.session = StudySession(cards)
        self.show_question()

    def show_question(self) -> None:
        if self.session.done:
            self.show_finished()
            return
        self.showing_answer = False
        self.progress_label.setText(f"Kort {self.session.position} av {self.session.total}")
        self.front_label.setText(self.session.current.front)
        self.back_label.setText("")
        self.action_button.setText("Vis svar")

    def show_answer(self) -> None:
        self.showing_answer = True
        self.back_label.setText(self.session.current.back)
        self.action_button.setText("Neste")

    def show_finished(self) -> None:
        self.progress_label.setText("")
        self.front_label.setText(f"Ferdig! Du har gått gjennom alle {self.session.total} kortene.")
        self.back_label.setText("")
        self.action_button.setText("Øv igjen")

    def on_action(self) -> None:
        """Hovedknappen (og Mellomrom) gjør ulike ting avhengig av hvor i runden vi er."""
        if self.session.done:
            self.start(self.deck_name, self.cards)  # «Øv igjen»: ny runde, ny stokking
        elif not self.showing_answer:
            self.show_answer()
        else:
            self.session.next()
            self.show_question()
