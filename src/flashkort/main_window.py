"""Hovedvinduet: listen over kortstokker, og øvingsvisningen når du øver.

Vinduet har to «sider» i en QStackedWidget (bare én vises om gangen):
kortstokklisten og øvingsvisningen (`StudyView`).

Utseendet styres av temaet (`flashkort/theme/`). Her settes bare objektnavn
og egenskaper som stilarket kjenner igjen, pluss gjenstandene på pulten.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from flashkort import dialogs, theme
from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
from flashkort.import_dialog import ImportDialog
from flashkort.stats import collect
from flashkort.stats_bar import StatsBar
from flashkort.storage import Deck, Storage
from flashkort.study_view import StudyView


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage):
        super().__init__()
        self.storage = storage
        self.setWindowTitle("Flashkort")
        self.resize(1100, 740)

        # --- Side 1: statistikk og kortstokklisten ---
        self.stats_bar = StatsBar()
        self.empty_hint = QLabel("Ingen kortstokker ennå. Trykk «Ny kortstokk» for å begynne.")
        self.deck_list = QListWidget()
        # Dobbeltklikk eller Enter. Lambda fordi signalet sender med raden, og den
        # ville ellers havnet i only_missed-parameteren.
        self.deck_list.itemActivated.connect(lambda: self.study_selected_deck())
        self.deck_list.currentRowChanged.connect(self._update_buttons)

        new_deck_button = QPushButton("Ny kortstokk")
        new_deck_button.clicked.connect(self.new_deck)
        self.add_card_button = QPushButton("Legg til kort")
        self.add_card_button.clicked.connect(self.add_cards)
        read_in_button = QPushButton("Les inn …")
        read_in_button.setToolTip("Lag mange kort på én gang fra tekst, PDF eller Word")
        read_in_button.clicked.connect(self.read_in)
        self.edit_button = QPushButton("Rediger")
        self.edit_button.setToolTip("Endre navn, endre eller slette kort, eller slette kortstokken")
        self.edit_button.clicked.connect(self.edit_deck)
        self.study_missed_button = QPushButton("Øv på kunne ikke")
        self.study_missed_button.setToolTip("Øv bare på kortene du svarte «Kunne ikke» på sist du øvde på dem")
        self.study_missed_button.clicked.connect(lambda: self.study_selected_deck(only_missed=True))
        self.study_button = QPushButton("Øv")
        self.study_button.setProperty("primary", True)  # rød lakk: hovedvalget
        self.study_button.clicked.connect(lambda: self.study_selected_deck())  # clicked sender med True/False

        buttons = QHBoxLayout()
        buttons.addWidget(new_deck_button)
        buttons.addWidget(self.add_card_button)
        buttons.addWidget(read_in_button)
        buttons.addWidget(self.edit_button)
        buttons.addStretch()  # skyver øveknappene helt til høyre
        buttons.addWidget(self.study_missed_button)
        buttons.addWidget(self.study_button)

        heading = QLabel("Kortstokker")
        heading.setObjectName("heading")

        # Lyset og bokstabelen står på pulten til høyre for listen, nederst.
        props = QVBoxLayout()
        props.addStretch()
        props.addWidget(theme.PixelArt("candle"), 0, Qt.AlignmentFlag.AlignHCenter)
        props.addWidget(theme.PixelArt("books"), 0, Qt.AlignmentFlag.AlignHCenter)
        desk = QHBoxLayout()
        desk.addWidget(self.deck_list, stretch=1)
        desk.addLayout(props)

        deck_page = QWidget()
        layout = QVBoxLayout(deck_page)
        layout.addWidget(self.stats_bar)
        layout.addWidget(heading)
        layout.addWidget(self.empty_hint)
        layout.addLayout(desk, stretch=1)
        layout.addLayout(buttons)

        # --- Side 2: øving ---
        self.study_view = StudyView(self.storage)
        self.study_view.finished.connect(self.show_decks)

        self.pages = QStackedWidget()
        self.pages.addWidget(deck_page)
        self.pages.addWidget(self.study_view)
        self.setCentralWidget(self.pages)

        self.refresh_decks()

    # --- Kortstokklisten ---

    def refresh_decks(self, select_id: int | None = None) -> None:
        """Henter kortstokkene og statistikken på nytt fra databasen. Beholder
        valgt stokk, eller velger `select_id` hvis den er gitt."""
        self.stats_bar.show_stats(collect(self.storage))
        if select_id is None and (deck := self.selected_deck()):
            select_id = deck.id

        self.deck_list.clear()
        for deck in self.storage.decks():
            item = QListWidgetItem(self._deck_text(deck))
            item.setData(Qt.ItemDataRole.UserRole, deck)  # husk hele Deck-objektet på raden
            self.deck_list.addItem(item)
            if deck.id == select_id:
                self.deck_list.setCurrentItem(item)

        if self.deck_list.currentRow() < 0 and self.deck_list.count() > 0:
            self.deck_list.setCurrentRow(0)
        self.empty_hint.setVisible(self.deck_list.count() == 0)
        self._update_buttons()

    @staticmethod
    def _deck_text(deck: Deck) -> str:
        """«Spansk   (12 kort)», eller «Spansk   (12 kort, 3 kunne ikke)»."""
        counts = f"{deck.card_count} kort"
        if deck.missed_count:
            counts += f", {deck.missed_count} kunne ikke"
        return f"{deck.name}   ({counts})"

    def selected_deck(self) -> Deck | None:
        item = self.deck_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _update_buttons(self) -> None:
        deck = self.selected_deck()
        has_selection = deck is not None
        self.add_card_button.setEnabled(has_selection)
        self.edit_button.setEnabled(has_selection)
        self.study_button.setEnabled(has_selection)
        missed = deck.missed_count if deck else 0
        self.study_missed_button.setEnabled(missed > 0)
        self.study_missed_button.setText(f"Øv på kunne ikke ({missed})" if missed else "Øv på kunne ikke")

    # --- Handlinger ---

    def new_deck(self) -> None:
        name = dialogs.ask_text(self, "Ny kortstokk", "Navn på kortstokken:", ok="Lag kortstokk")
        if name is None:  # brukeren trykket Avbryt
            return
        try:
            deck = self.storage.create_deck(name)
        except ValueError as error:  # tomt navn eller navnet er tatt
            dialogs.warn(self, "Kunne ikke lage kortstokken", str(error))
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

    def read_in(self) -> None:
        """«Les inn»: mange kort på én gang, i den valgte kortstokken eller en ny."""
        deck = self.selected_deck()
        dialog = ImportDialog(self.storage, deck.id if deck else None, parent=self)
        if dialog.exec() and dialog.saved_deck:
            self.refresh_decks(select_id=dialog.saved_deck.id)  # vis stokken kortene kom i

    def edit_deck(self) -> None:
        deck = self.selected_deck()
        if deck is None:
            return
        dialog = DeckEditorDialog(self.storage, deck, parent=self)
        dialog.exec()
        # Er stokken slettet, velger refresh_decks den første i listen i stedet.
        self.refresh_decks(select_id=None if dialog.deck_deleted else deck.id)

    def study_selected_deck(self, only_missed: bool = False) -> None:
        """Øv på kortstokken som er valgt. Med `only_missed=True` bare på «kunne ikke»-kortene."""
        deck = self.selected_deck()
        if deck is None:
            return
        cards = self.storage.cards(deck.id, only_missed=only_missed)
        if not cards:
            dialogs.inform(
                self, "Kortstokken er tom", f"«{deck.name}» har ingen kort ennå. Legg til noen først."
            )
            return
        self.study_view.start(deck.name, cards, subtitle="bare kunne ikke" if only_missed else "")
        self.pages.setCurrentWidget(self.study_view)

    def show_decks(self) -> None:
        self.refresh_decks()  # øvingen kan ha endret «kunne ikke»-tallene
        self.pages.setCurrentIndex(0)
        self.deck_list.setFocus()
