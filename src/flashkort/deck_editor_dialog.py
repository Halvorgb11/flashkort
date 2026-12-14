"""Dialog for å redigere en kortstokk: endre navn, endre og slette kort, slette stokken.

Oppsett, ovenfra og ned:
- navnet på kortstokken, med knappen «Gi nytt navn»
- tabell med alle kortene (forside | bakside)
- feltene for kortet som er valgt i tabellen, med «Slett kort» og «Lagre endringer»
- «Slett kortstokk…» og «Lukk»

Bytter du kort eller lukker dialogen med ulagrede endringer, spør dialogen om de skal lagres.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from flashkort.storage import Card, Deck, Storage


class DeckEditorDialog(QDialog):
    def __init__(self, storage: Storage, deck: Deck, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.deck = deck
        self.deck_deleted = False  # hovedvinduet leser denne etterpå
        self._card: Card | None = None  # kortet som vises i redigeringsfeltene
        self.resize(640, 560)
        self._update_title()

        # --- Navn på kortstokken ---
        self.name_edit = QLineEdit(deck.name)
        self.name_edit.returnPressed.connect(self.rename_deck)  # Enter i feltet = gi nytt navn
        rename_button = QPushButton("Gi nytt navn")
        rename_button.clicked.connect(self.rename_deck)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Navn:"))
        name_row.addWidget(self.name_edit)
        name_row.addWidget(rename_button)

        # --- Tabell med kortene ---
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Forside", "Bakside"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)  # redigering skjer i feltene under
        self.table.currentCellChanged.connect(self._on_current_row_changed)

        # --- Valgt kort ---
        self.front_edit = self._text_field()
        self.back_edit = self._text_field()
        self.delete_card_button = QPushButton("Slett kort")
        self.delete_card_button.clicked.connect(self.delete_card)
        self.save_button = QPushButton("Lagre endringer")
        self.save_button.setShortcut(QKeySequence("Ctrl+Return"))  # Cmd+Enter på Mac, som i «Legg til kort»
        self.save_button.setToolTip("Cmd+Enter")
        self.save_button.clicked.connect(self.save_card)

        card_buttons = QHBoxLayout()
        card_buttons.addStretch()
        card_buttons.addWidget(self.delete_card_button)
        card_buttons.addWidget(self.save_button)
        card_form = QFormLayout()
        card_form.addRow("Forside:", self.front_edit)
        card_form.addRow("Bakside:", self.back_edit)
        card_form.addRow(card_buttons)
        self.card_box = QGroupBox("Valgt kort")
        self.card_box.setLayout(card_form)

        # --- Nederst ---
        delete_deck_button = QPushButton("Slett kortstokk…")
        delete_deck_button.clicked.connect(self.delete_deck)
        close_button = QPushButton("Lukk")
        close_button.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addWidget(delete_deck_button)
        bottom.addStretch()
        bottom.addWidget(close_button)

        # Ingen knapp skal være «standardknapp». Ellers kunne Enter et sted i
        # dialogen trykke på en tilfeldig knapp, i verste fall «Slett kortstokk…».
        for button in (rename_button, self.delete_card_button, self.save_button,
                       delete_deck_button, close_button):
            button.setAutoDefault(False)

        layout = QVBoxLayout(self)
        layout.addLayout(name_row)
        layout.addWidget(self.table, stretch=1)
        layout.addWidget(self.card_box)
        layout.addLayout(bottom)

        self._fill_table()
        self.table.setFocus()  # piltastene blar i kortene med en gang

    @staticmethod
    def _text_field() -> QPlainTextEdit:
        field = QPlainTextEdit()
        field.setTabChangesFocus(True)  # Tab hopper til neste felt
        field.setMaximumHeight(90)
        return field

    def _update_title(self) -> None:
        self.setWindowTitle(f"Rediger «{self.deck.name}»")

    # --- Tabellen ---

    def _fill_table(self) -> None:
        cards = self.storage.cards(self.deck.id)
        self.table.setRowCount(len(cards))
        for row, card in enumerate(cards):
            self._set_row(row, card)
        if cards:
            self.table.selectRow(0)  # utløser _on_current_row_changed, som fyller feltene
        else:
            self._load_card(None)

    def _set_row(self, row: int, card: Card) -> None:
        for column, text in enumerate([card.front, card.back]):
            item = QTableWidgetItem(text.replace("\n", " ↵ "))  # vis linjeskift på én linje
            item.setData(Qt.ItemDataRole.UserRole, card)  # husk hele kortet på raden
            self.table.setItem(row, column, item)

    def _card_at(self, row: int) -> Card | None:
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_current_row_changed(self, row: int, _column: int, previous_row: int, _previous_column: int) -> None:
        if row == previous_row:  # bare en annen kolonne i samme rad
            return
        self._offer_to_save()
        self._load_card(self._card_at(row))

    # --- Valgt kort ---

    def _load_card(self, card: Card | None) -> None:
        """Vis `card` i redigeringsfeltene (None = ingen valgt, feltene slås av)."""
        self._card = card
        self.front_edit.setPlainText(card.front if card else "")
        self.back_edit.setPlainText(card.back if card else "")
        self.card_box.setEnabled(card is not None)

    def has_unsaved_changes(self) -> bool:
        if self._card is None:
            return False
        fields = (self.front_edit.toPlainText().strip(), self.back_edit.toPlainText().strip())
        return fields != (self._card.front, self._card.back)

    def _offer_to_save(self) -> None:
        """Spør om ulagrede endringer skal lagres, før vi bytter kort eller lukker."""
        if not self.has_unsaved_changes():
            return
        answer = QMessageBox.question(
            self,
            "Ulagrede endringer",
            "Du har endret kortet uten å lagre. Vil du lagre endringene?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Save:
            self.save_card()

    def save_card(self) -> bool:
        """Lagrer feltene til kortet. Gir False hvis det ikke gikk."""
        if self._card is None:
            return False
        try:
            card = self.storage.update_card(
                self._card.id, self.front_edit.toPlainText(), self.back_edit.toPlainText()
            )
        except ValueError as error:  # f.eks. tom forside
            QMessageBox.warning(self, "Kunne ikke lagre kortet", str(error))
            return False
        self._set_row(self._row_of(card.id), card)
        self._card = card
        return True

    def _row_of(self, card_id: int) -> int:
        for row in range(self.table.rowCount()):
            if self._card_at(row).id == card_id:
                return row
        raise LookupError(card_id)

    def delete_card(self) -> None:
        if self._card is None:
            return
        answer = QMessageBox.question(
            self,
            "Slett kort",
            f"Vil du slette kortet «{self._card.front}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # Enter = ikke slett
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.storage.delete_card(self._card.id)
        row = self._row_of(self._card.id)
        self._card = None  # glem kortet først, så vi ikke spør om å lagre et slettet kort
        self.table.removeRow(row)  # velger en annen rad og utløser _on_current_row_changed
        if self.table.rowCount() == 0:
            self._load_card(None)

    # --- Kortstokken ---

    def rename_deck(self) -> None:
        name = self.name_edit.text().strip()
        if name == self.deck.name:
            return
        try:
            self.storage.rename_deck(self.deck.id, name)
        except ValueError as error:  # tomt navn eller navnet er tatt
            QMessageBox.warning(self, "Kunne ikke endre navnet", str(error))
            self.name_edit.setText(self.deck.name)
            return
        self.deck = Deck(id=self.deck.id, name=name, card_count=self.deck.card_count)
        self.name_edit.setText(name)  # uten mellomrom rundt
        self._update_title()

    def delete_deck(self) -> None:
        count = self.table.rowCount()
        answer = QMessageBox.question(
            self,
            "Slett kortstokk",
            f"Vil du slette «{self.deck.name}» og alle {count} kortene i den?\nDette kan ikke angres.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # Enter = ikke slett
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.storage.delete_deck(self.deck.id)
        self.deck_deleted = True
        self._card = None  # ingenting å lagre lenger
        self.accept()

    def done(self, result: int) -> None:
        """Kalles uansett hvordan dialogen lukkes (Lukk, Esc eller lukkeknappen i vinduet)."""
        self._offer_to_save()
        super().done(result)
