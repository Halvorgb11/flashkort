"""Øvingsvisningen: viser forsiden, så svaret, og så sier du om du kunne det.

Visningen er alltid i én av tre tilstander:
- spørsmål: bare forsiden vises, knapp «Vis svar»
- svar: begge sider vises, knappene «Kunne ikke» og «Kunne»
- ferdig: oppsummering, knappene «Øv på de du bommet på» og «Øv igjen»

Tastatur: Mellomrom = vis svar (og «Øv igjen» til slutt), ← = kunne ikke,
→ = kunne, R = rediger kortet, B = øv på de du bommet på (til slutt),
Esc = tilbake til kortstokkene.
Køen av kort og tellingen styres av `StudySession`. Hvert svar lagres med
`Storage.record_answer`, som også setter og fjerner «kunne ikke»-merket.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from flashkort.edit_card_dialog import EditCardDialog
from flashkort.session import StudySession
from flashkort.storage import Card, Storage

QUESTION_HINT = "Mellomrom: vis svar   ·   R: rediger kortet   ·   Esc: tilbake"
ANSWER_HINT = "←: kunne ikke   ·   →: kunne   ·   R: rediger kortet   ·   Esc: tilbake"
FINISHED_HINT = "Mellomrom: øv igjen   ·   Esc: tilbake"
FINISHED_WITH_MISSED_HINT = "Mellomrom: øv igjen   ·   B: øv på de du bommet på   ·   Esc: tilbake"


class StudyView(QWidget):
    finished = Signal()  # sendes når brukeren vil tilbake til kortstokklisten

    def __init__(self, storage: Storage):
        super().__init__()
        self.storage = storage
        self.deck_name = ""
        self.subtitle = ""
        self.cards: list[Card] = []
        self.session = StudySession([])
        self.showing_answer = False

        self.deck_label = QLabel()
        self.deck_label.setStyleSheet("font-weight: bold;")
        self.progress_label = QLabel()

        self.repeat_label = QLabel("Dette kortet bommet du på tidligere i runden")
        self.repeat_label.setStyleSheet("color: gray;")
        self.repeat_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Behold plassen når merknaden er skjult, så kortteksten ikke hopper opp og ned.
        policy = self.repeat_label.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.repeat_label.setSizePolicy(policy)
        self.front_label = self._card_label(font_size=24)
        self.back_label = self._card_label(font_size=20)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)

        back_button = QPushButton("Tilbake til kortstokker")
        back_button.clicked.connect(self.finished)
        self.edit_button = QPushButton("Rediger kort")
        self.edit_button.setToolTip("Rett kortet som vises nå (R)")
        self.edit_button.clicked.connect(self.edit_current_card)
        self.show_answer_button = QPushButton("Vis svar")
        self.show_answer_button.clicked.connect(self.show_answer)
        self.missed_button = QPushButton("✗  Kunne ikke")
        self.missed_button.clicked.connect(lambda: self.answer(knew=False))
        self.knew_button = QPushButton("✓  Kunne")
        self.knew_button.clicked.connect(lambda: self.answer(knew=True))
        self.practice_missed_button = QPushButton()  # teksten settes i show_finished
        self.practice_missed_button.clicked.connect(self.practice_missed)
        self.again_button = QPushButton("Øv igjen")
        self.again_button.clicked.connect(self.restart)
        self.state_buttons = [self.show_answer_button, self.missed_button, self.knew_button,
                              self.practice_missed_button, self.again_button]
        # Knappene skal ikke kunne få fokus. Ellers ville Mellomrom «trykke» på
        # knappen som har fokus (f.eks. Tilbake) i stedet for snarveien under.
        for button in [back_button, self.edit_button, *self.state_buttons]:
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Snarveiene sjekker selv om de passer i tilstanden vi er i.
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.on_space)
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, self.on_left)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, self.on_right)
        QShortcut(QKeySequence(Qt.Key.Key_B), self, self.on_b)
        QShortcut(QKeySequence(Qt.Key.Key_R), self, self.edit_current_card)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.finished.emit)

        self.hint_label = QLabel()
        self.hint_label.setStyleSheet("color: gray;")

        top = QHBoxLayout()
        top.addWidget(self.deck_label)
        top.addStretch()
        top.addWidget(self.progress_label)

        bottom = QHBoxLayout()
        bottom.addWidget(back_button)
        bottom.addWidget(self.edit_button)
        bottom.addStretch()
        for button in self.state_buttons:
            bottom.addWidget(button)

        # Hjelpeteksten får egen linje nederst, ellers blir knappelinjen bredere enn vinduet.
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.repeat_label)
        layout.addWidget(self.front_label, stretch=1)
        layout.addWidget(line)
        layout.addWidget(self.back_label, stretch=1)
        layout.addLayout(bottom)
        layout.addWidget(self.hint_label)

    @staticmethod
    def _card_label(font_size: int) -> QLabel:
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)  # vis teksten som den er, også tegn som < og &
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"font-size: {font_size}pt;")
        return label

    def _show_buttons(self, *visible: QPushButton) -> None:
        """Vis bare knappene som hører til tilstanden vi er i."""
        for button in self.state_buttons:
            button.setVisible(button in visible)
        self.edit_button.setVisible(not self.session.done)  # ingen kort å rette når runden er ferdig

    # --- Tilstander ---

    def start(self, deck_name: str, cards: list[Card], subtitle: str = "") -> None:
        """Start en ny runde med kortene i tilfeldig rekkefølge.
        `subtitle` vises etter navnet, f.eks. «bare kunne ikke»."""
        self.deck_name = deck_name
        self.subtitle = subtitle
        self.cards = cards
        self.deck_label.setText(f"{deck_name}  ·  {subtitle}" if subtitle else deck_name)
        self.session = StudySession(cards)
        self.show_question()

    def restart(self) -> None:
        """«Øv igjen»: ny runde med de samme kortene, stokket på nytt."""
        self.start(self.deck_name, self.cards, self.subtitle)

    def practice_missed(self) -> None:
        """Ny runde med bare kortene du bommet på i runden som nettopp ble ferdig."""
        missed = self.session.missed_cards()
        if missed:
            self.start(self.deck_name, missed, "de du bommet på")

    def show_question(self) -> None:
        if self.session.done:
            self.show_finished()
            return
        self.showing_answer = False
        self.progress_label.setText(f"Kunne: {self.session.known} av {self.session.total}")
        self.repeat_label.setVisible(self.session.current_was_missed)
        self.front_label.setText(self.session.current.front)
        self.back_label.setText("")
        self.hint_label.setText(QUESTION_HINT)
        self._show_buttons(self.show_answer_button)

    def show_answer(self) -> None:
        self.showing_answer = True
        self.back_label.setText(self.session.current.back)
        self.hint_label.setText(ANSWER_HINT)
        self._show_buttons(self.missed_button, self.knew_button)

    def answer(self, knew: bool) -> None:
        card = self.session.current
        # Første svar i runden = kortet er ikke bommet på før i denne runden.
        self.storage.record_answer(card.id, knew, first_in_round=not self.session.current_was_missed)
        self.session.answer(knew)
        self.show_question()

    def show_finished(self) -> None:
        self.showing_answer = False
        self.progress_label.setText("")
        self.repeat_label.setVisible(False)
        self.front_label.setText("Ferdig!")
        self.back_label.setText(
            f"Du kunne {self.session.first_try_count} av {self.session.total} kort på første forsøk."
        )
        missed = self.session.missed_count
        if missed:
            self.practice_missed_button.setText(f"Øv på de du bommet på ({missed})")
            self.hint_label.setText(FINISHED_WITH_MISSED_HINT)
            self._show_buttons(self.practice_missed_button, self.again_button)
        else:
            self.hint_label.setText(FINISHED_HINT)
            self._show_buttons(self.again_button)

    def edit_current_card(self) -> None:
        """Rett kortet som vises nå. Runden fortsetter der den var."""
        if self.session.done:
            return
        dialog = EditCardDialog(self.storage, self.session.current, parent=self)
        if not dialog.exec():  # Avbryt
            return
        card = dialog.card
        self.session.replace_card(card)
        self.cards = [card if c.id == card.id else c for c in self.cards]  # også ved «Øv igjen»
        self.front_label.setText(card.front)
        if self.showing_answer:
            self.back_label.setText(card.back)

    # --- Tastatur ---

    def on_space(self) -> None:
        if self.session.done:
            self.restart()
        elif not self.showing_answer:
            self.show_answer()

    def on_left(self) -> None:
        if self.showing_answer:
            self.answer(knew=False)

    def on_right(self) -> None:
        if self.showing_answer:
            self.answer(knew=True)

    def on_b(self) -> None:
        if self.session.done:
            self.practice_missed()
