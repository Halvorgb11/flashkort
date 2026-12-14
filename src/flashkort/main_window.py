"""Hovedvinduet: listen over kortstokker, og øvingsvisningen når du øver.

Vinduet har to «sider» i en QStackedWidget (bare én vises om gangen):
kortstokklisten og øvingsvisningen (`StudyView`).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from flashkort import dialogs
from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
from flashkort.storage import Deck, Storage
from flashkort.study_view import StudyView


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage):
        super().__init__()
        self.storage = storage
        self.setWindowTitle("Flashkort")
        self.resize(720, 520)

        # --- Side 1: kortstokklisten ---
        self.empty_hint = QLabel("Ingen kortstokker ennå. Trykk «Ny kortstokk» for å begynne.")
        self.deck_list = QListWidget()
        self.deck_list.itemActivated.connect(self.study_selected_deck)  # dobbeltklikk eller Enter
        self.deck_list.currentRowChanged.connect(self._update_buttons)

        new_deck_button = QPushButton("Ny kortstokk")
        new_deck_button.clicked.connect(self.new_deck)
        self.add_card_button = QPushButton("Legg til kort")
        self.add_card_button.clicked.connect(self.add_cards)
        self.edit_button = QPushButton("Rediger")
        self.edit_button.setToolTip("Endre navn, endre eller slette kort, eller slette kortstokken")
        self.edit_button.clicked.connect(self.edit_deck)
        self.study_button = QPushButton("Øv")
        self.study_button.clicked.connect(self.study_selected_deck)

        buttons = QHBoxLayout()
        buttons.addWidget(new_deck_button)
        buttons.addWidget(self.add_card_button)
        buttons.addWidget(self.edit_button)
        buttons.addStretch()  # skyver «Øv» helt til høyre
        buttons.addWidget(self.study_button)

        deck_page = QWidget()
        layout = QVBoxLayout(deck_page)
        layout.addWidget(QLabel("<b>Kortstokker</b>"))
        layout.addWidget(self.empty_hint)
        layout.addWidget(self.deck_list)
        layout.addLayout(buttons)

        # --- Side 2: øving ---
        self.study_view = StudyView()
        self.study_view.finished.connect(self.show_decks)

        self.pages = QStackedWidget()
        self.pages.addWidget(deck_page)
        self.pages.addWidget(self.study_view)
        self.setCentralWidget(self.pages)

        self.refresh_decks()

    # --- Kortstokklisten ---

    def refresh_decks(self, select_id: int | None = None) -> None:
        """Henter kortstokkene på nytt fra databasen. Beholder valgt stokk,
        eller velger `select_id` hvis den er gitt."""
        if select_id is None and (deck := self.selected_deck()):
            select_id = deck.id

        self.deck_list.clear()
        for deck in self.storage.decks():
            item = QListWidgetItem(f"{deck.name}   ({deck.card_count} kort)")
            item.setData(Qt.ItemDataRole.UserRole, deck)  # husk hele Deck-objektet på raden
            self.deck_list.addItem(item)
            if deck.id == select_id:
                self.deck_list.setCurrentItem(item)

        if self.deck_list.currentRow() < 0 and self.deck_list.count() > 0:
            self.deck_list.setCurrentRow(0)
        self.empty_hint.setVisible(self.deck_list.count() == 0)
        self._update_buttons()

    def selected_deck(self) -> Deck | None:
        item = self.deck_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _update_buttons(self) -> None:
        has_selection = self.selected_deck() is not None
        self.add_card_button.setEnabled(has_selection)
        self.edit_button.setEnabled(has_selection)
        self.study_button.setEnabled(has_selection)

    # --- Handlinger ---

    def new_deck(self) -> None:
        name = dialogs.ask_text(self, "Ny kortstokk", "Navn på kortstokken:", ok="Lag kortstokk")
        if name is None:  # brukeren trykket Avbryt
            return
        try:
            deck = self.storage.create_deck(name)
        except ValueError as error:  # tomt navn eller navnet er tatt
            QMessageBox.warning(self, "Kunne ikke lage kortstokken", str(error))
            return
        self.refresh_decks(select_id=deck.id)
        self.add_cards()  # en ny stokk er tom, så gå rett til å legge inn kort

    def add_cards(self) -> None:
        deck = self.selected_deck()
        if deck is None:
            return
        dialog = AddCardDialog(self.storage, self.storage.decks(), deck.id, parent=self)
        dialog.exec()  # venter til dialogen lukkes
        self.refresh_decks(select_id=dialog.current_deck_id())  # oppdaterer antall kort

    def edit_deck(self) -> None:
        deck = self.selected_deck()
        if deck is None:
            return
        dialog = DeckEditorDialog(self.storage, deck, parent=self)
        dialog.exec()
        # Er stokken slettet, velger refresh_decks den første i listen i stedet.
        self.refresh_decks(select_id=None if dialog.deck_deleted else deck.id)

    def study_selected_deck(self) -> None:
        deck = self.selected_deck()
        if deck is None:
            return
        cards = self.storage.cards(deck.id)
        if not cards:
            QMessageBox.information(
                self, "Kortstokken er tom", f"«{deck.name}» har ingen kort ennå. Legg til noen først."
            )
            return
        self.study_view.start(deck.name, cards)
        self.pages.setCurrentWidget(self.study_view)

    def show_decks(self) -> None:
        self.pages.setCurrentIndex(0)
        self.deck_list.setFocus()
