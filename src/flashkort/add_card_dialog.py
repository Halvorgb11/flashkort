"""Dialog for å legge til kort. Den holdes åpen, så du kan skrive inn mange kort på rad."""

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from flashkort import dialogs
from flashkort.storage import Deck, Storage


class AddCardDialog(QDialog):
    def __init__(self, storage: Storage, decks: list[Deck], deck_id: int, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.setWindowTitle("Legg til kort")
        self.resize(760, 560)

        # Velg kortstokk. Hver rad husker stokkens id som «data».
        self.deck_box = QComboBox()
        for deck in decks:
            self.deck_box.addItem(deck.name, deck.id)
        self.deck_box.setCurrentIndex(max(0, self.deck_box.findData(deck_id)))

        self.front_edit = self._text_field("Spørsmål / ord")
        self.back_edit = self._text_field("Svar / oversettelse")

        form = QFormLayout()
        form.addRow("Kortstokk:", self.deck_box)
        form.addRow("Forside:", self.front_edit)
        form.addRow("Bakside:", self.back_edit)

        self.status = QLabel()  # «Lagt til i …» etter hvert kort

        add_button = QPushButton("Legg til")
        add_button.setProperty("primary", True)  # rød lakk: hovedvalget
        add_button.setShortcut(QKeySequence("Ctrl+Return"))  # Cmd+Enter på Mac
        add_button.setToolTip("Cmd+Enter")
        add_button.clicked.connect(self.add_card)
        close_button = QPushButton("Lukk")
        close_button.clicked.connect(self.accept)

        buttons = QHBoxLayout()
        buttons.addWidget(self.status)
        buttons.addStretch()
        buttons.addWidget(close_button)
        buttons.addWidget(add_button)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(buttons)

        self.front_edit.setFocus()

    @staticmethod
    def _text_field(placeholder: str) -> QPlainTextEdit:
        field = QPlainTextEdit()
        field.setPlaceholderText(placeholder)
        field.setTabChangesFocus(True)  # Tab hopper til neste felt i stedet for å skrive et tabulatortegn
        return field

    def current_deck_id(self) -> int:
        return self.deck_box.currentData()

    def add_card(self) -> None:
        try:
            self.storage.add_card(
                self.current_deck_id(), self.front_edit.toPlainText(), self.back_edit.toPlainText()
            )
        except ValueError as error:  # f.eks. tom forside eller bakside
            dialogs.warn(self, "Kunne ikke legge til kortet", str(error))
            return

        count = len(self.storage.cards(self.current_deck_id()))
        self.status.setText(f"Lagt til i «{self.deck_box.currentText()}» ({count} kort).")
        self.front_edit.clear()
        self.back_edit.clear()
        self.front_edit.setFocus()  # klar for neste kort
