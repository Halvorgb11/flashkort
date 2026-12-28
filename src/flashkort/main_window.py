"""Hovedvinduet: listen over kortstokker, og øvingsvisningen når du øver.

Vinduet har to «sider» i en QStackedWidget (bare én vises om gangen):
kortstokklisten og øvingsvisningen (`StudyView`).

Utseendet styres av temaet (`flashkort/theme/`). Her settes bare objektnavn
og egenskaper som stilarket kjenner igjen, pluss gjenstandene på pulten.
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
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
from flashkort.importing.sources import SUPPORTED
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
        read_in_button.setToolTip("Lag mange kort på én gang fra tekst, en fil eller en nettside.\n"
                                  "Cmd+Shift+V limer inn fra utklippstavlen. Du kan også dra en fil inn i vinduet.")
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

        # «Lim inn som kort» og filer som dras inn, åpner «Les inn» med innholdet.
        QShortcut(QKeySequence("Ctrl+Shift+V"), self, self.paste_as_cards)  # Cmd+Shift+V på Mac
        self.setAcceptDrops(True)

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

    def read_in(self, prepare: Callable[[ImportDialog], None] | None = None) -> None:
        """«Les inn»: mange kort på én gang, i den valgte kortstokken eller en ny.
        `prepare(dialog)` fyller veiviseren først, f.eks. med en fil som ble dratt inn."""
        deck = self.selected_deck()
        dialog = ImportDialog(self.storage, deck.id if deck else None, parent=self)
        if prepare:
            prepare(dialog)
        if dialog.exec() and dialog.saved_deck:
            self.refresh_decks(select_id=dialog.saved_deck.id)  # vis stokken kortene kom i

    def paste_as_cards(self) -> None:
        """Cmd+Shift+V: «Les inn» med det som ligger på utklippstavlen (tekst, nettadresse, bilde eller fil)."""
        if self.pages.currentIndex() != 0:  # ikke midt i en øvingsrunde
            return
        mime = QApplication.clipboard().mimeData()
        self.read_in(lambda dialog: dialog.paste_from(mime))

    def _dropped_file(self, event) -> Path | None:
        urls = event.mimeData().urls()
        if (self.pages.currentIndex() == 0 and len(urls) == 1 and urls[0].isLocalFile()
                and urls[0].toLocalFile().lower().endswith(SUPPORTED)):
            return Path(urls[0].toLocalFile())
        return None

    def dragEnterEvent(self, event) -> None:
        if self._dropped_file(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        if path := self._dropped_file(event):
            event.acceptProposedAction()
            self.read_in(lambda dialog: dialog.choose_file(path))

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
