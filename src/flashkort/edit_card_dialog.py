"""Liten dialog for å rette ett kort, f.eks. en skrivefeil du ser midt i en øvingsrunde."""

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from flashkort import dialogs
from flashkort.storage import Card, Storage


class EditCardDialog(QDialog):
    def __init__(self, storage: Storage, card: Card, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.card = card  # byttes ut med det lagrede kortet når du trykker «Lagre»
        self.setWindowTitle("Rediger kort")
        self.resize(760, 520)

        self.front_edit = self._text_field(card.front)
        self.back_edit = self._text_field(card.back)
        form = QFormLayout()
        form.addRow("Forside:", self.front_edit)
        form.addRow("Bakside:", self.back_edit)

        cancel_button = QPushButton("Avbryt")
        cancel_button.clicked.connect(self.reject)
        save_button = QPushButton("Lagre")
        save_button.setProperty("primary", True)  # rød lakk: hovedvalget
        save_button.setShortcut(QKeySequence("Ctrl+Return"))  # Cmd+Enter på Mac
        save_button.setToolTip("Cmd+Enter")
        save_button.clicked.connect(self.save)
        save_button.setDefault(True)
        cancel_button.setAutoDefault(False)

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(buttons)

        self.front_edit.setFocus()

    @staticmethod
    def _text_field(text: str) -> QPlainTextEdit:
        field = QPlainTextEdit(text)
        field.setTabChangesFocus(True)  # Tab hopper til neste felt
        return field

    def save(self) -> None:
        try:
            self.card = self.storage.update_card(
                self.card.id, self.front_edit.toPlainText(), self.back_edit.toPlainText()
            )
        except ValueError as error:  # f.eks. tom forside: dialogen blir stående åpen
            dialogs.warn(self, "Kunne ikke lagre kortet", str(error))
            return
        self.accept()
