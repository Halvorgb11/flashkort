"""Veiviseren «Les inn»: lim inn tekst, se over kortforslagene og legg dem i en kortstokk.

To sider i en QStackedWidget:
1. **Kilde:** lim inn tekst og velg format. Appen viser hvor mange kort den fant.
2. **Gjennomgang:** velg kortstokk (eller en ny), og gå gjennom forslagene i en
   tabell. Huk av, rett forside og bakside (dobbeltklikk), og trykk «Legg til».

Selve arbeidet gjøres i `flashkort.importing` (uten Qt). Dialogen holder listen
med forslag (`self.drafts`) og viser den i tabellen. Etter hver endring ryddes
listen på nytt mot kortstokken, så status og duplikater alltid stemmer.
"""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from flashkort import dialogs, theme
from flashkort.importing import pipeline
from flashkort.importing.cleanup import clean
from flashkort.importing.model import CardDraft, Status
from flashkort.importing.parsers import SEPARATORS, Format, ParseResult, parse
from flashkort.storage import Deck, Import, Storage

NEW_DECK = None  # data for «Ny kortstokk …» i listen over kortstokker

# Kolonnene i gjennomgangstabellen
KEEP, FRONT, BACK, STATUS = range(4)

# Status som ikke er «Ny», vises med lysere blekk, og advarsler med rødt.
STATUS_COLOR = {Status.NEW: theme.art.INK, Status.LONG: theme.art.RIBBON}


def _display(text: str) -> str:
    """Flere linjer vises på én linje i tabellen, som i «Rediger» (pikselfonten har ikke ↵)."""
    return text.replace("\n", " ¶ ")


def _from_display(text: str) -> str:
    return text.replace(" ¶ ", "\n").replace("¶", "\n")


class ImportDialog(QDialog):
    def __init__(self, storage: Storage, selected_deck_id: int | None = None, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.drafts: list[CardDraft] = []
        self.parsed = ParseResult([], Format.LINES)
        self.saved_deck: Deck | None = None  # hovedvinduet leser denne etterpå
        self.setWindowTitle("Les inn")
        self.resize(1000, 760)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._source_page())
        self.pages.addWidget(self._review_page(selected_deck_id))
        layout = QVBoxLayout(self)
        layout.addWidget(self.pages)

        # Cmd+Enter = «Neste» på første side og «Legg til» på den andre.
        QShortcut(QKeySequence("Ctrl+Return"), self, self._on_ctrl_return)
        self._parse()

    # --- Side 1: kilde ---

    def _source_page(self) -> QWidget:
        heading = QLabel("Lim inn tekst")
        heading.setObjectName("heading")
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("Én linje per kort, f.eks.\nhund – perro\nkatt – gato")
        self.text_edit.setTabChangesFocus(True)
        self.text_edit.textChanged.connect(self._parse)

        self.format_box = QComboBox()
        for fmt in Format:
            self.format_box.addItem(fmt.value, fmt)
        self.format_box.currentIndexChanged.connect(self._parse)
        self.separator_box = QComboBox()
        self.separator_box.addItem("gjett selv", None)
        for separator, name in SEPARATORS.items():
            self.separator_box.addItem(name, separator)
        self.separator_box.currentIndexChanged.connect(self._parse)

        self.found_label = QLabel()  # «Fant 23 kort: én linje per kort, skilt med …»
        self.found_label.setObjectName("hint")
        self.found_label.setWordWrap(True)

        options = QHBoxLayout()
        options.addWidget(QLabel("Format:"))
        options.addWidget(self.format_box)
        options.addWidget(QLabel("Skilletegn:"))
        options.addWidget(self.separator_box)
        options.addStretch()

        cancel_button = QPushButton("Avbryt")
        cancel_button.clicked.connect(self.reject)
        self.next_button = QPushButton("Neste")
        self.next_button.setProperty("primary", True)
        self.next_button.setToolTip("Cmd+Enter")
        self.next_button.clicked.connect(self.show_review)
        buttons = QHBoxLayout()
        buttons.addWidget(self.found_label, stretch=1)
        buttons.addWidget(cancel_button)
        buttons.addWidget(self.next_button)
        for button in (cancel_button, self.next_button):
            button.setAutoDefault(False)  # Enter i tekstfeltet skal lage ny linje, ikke trykke en knapp

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(heading)
        layout.addWidget(self.text_edit, stretch=1)
        layout.addLayout(options)
        layout.addLayout(buttons)
        return page

    def _parse(self) -> None:
        """Tolker teksten på nytt hver gang den eller formatvalget endres."""
        fmt = self.format_box.currentData()
        self.separator_box.setEnabled(fmt in (Format.AUTO, Format.LINES))
        self.parsed = parse(self.text_edit.toPlainText(), fmt, self.separator_box.currentData())
        count = len(self.parsed.drafts)
        if count:
            self.found_label.setText(f"Fant {count} kort: {self.parsed.describe()}.")
        else:
            self.found_label.setText("Lim inn tekst for å lage kort.")
        self.next_button.setEnabled(count > 0)

    # --- Side 2: gjennomgang ---

    def _review_page(self, selected_deck_id: int | None) -> QWidget:
        heading = QLabel("Se over kortene")
        heading.setObjectName("heading")

        self.deck_box = QComboBox()
        for deck in self.storage.decks():
            self.deck_box.addItem(deck.name, deck.id)
        self.deck_box.addItem("Ny kortstokk …", NEW_DECK)
        index = self.deck_box.findData(selected_deck_id) if selected_deck_id is not None else -1
        self.deck_box.setCurrentIndex(index if index >= 0 else self.deck_box.count() - 1)
        self.deck_box.currentIndexChanged.connect(self._on_deck_changed)
        self.new_name_edit = QLineEdit()
        self.new_name_edit.setPlaceholderText("Navn på den nye kortstokken")
        self.new_name_edit.textChanged.connect(self._update_summary)
        deck_row = QHBoxLayout()
        deck_row.addWidget(QLabel("Legg i:"))
        deck_row.addWidget(self.deck_box)
        deck_row.addWidget(self.new_name_edit, stretch=1)
        deck_row.addStretch()  # tar plassen når navnefeltet er skjult, så listen står ved etiketten

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["", "Forside", "Bakside", "Status"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(KEEP, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(KEEP, 15 * theme.art.SCALE)  # plass til avkrysningsboksen (9 kunstpiksler) med luft
        header.setSectionResizeMode(FRONT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(BACK, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(STATUS, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                   | QAbstractItemView.EditTrigger.EditKeyPressed)
        # Radhøyden følger ikke fonten i stilarket (se fallgruvene i CLAUDE.md).
        self.table.ensurePolished()
        self.table.verticalHeader().setDefaultSectionSize(self.table.fontMetrics().height() + 2 * theme.art.SCALE)
        self.table.itemChanged.connect(self._on_item_changed)

        self.summary_label = QLabel()  # «23 av 25 kort er huket av»
        self.summary_label.setObjectName("hint")
        back_button = QPushButton("Tilbake")
        back_button.clicked.connect(lambda: self.pages.setCurrentIndex(0))
        cancel_button = QPushButton("Avbryt")
        cancel_button.clicked.connect(self.reject)
        self.save_button = QPushButton("Legg til")
        self.save_button.setProperty("primary", True)
        self.save_button.setToolTip("Cmd+Enter")
        self.save_button.clicked.connect(self.save)
        buttons = QHBoxLayout()
        buttons.addWidget(self.summary_label, stretch=1)
        buttons.addWidget(back_button)
        buttons.addWidget(cancel_button)
        buttons.addWidget(self.save_button)
        for button in (back_button, cancel_button, self.save_button):
            button.setAutoDefault(False)  # Enter i navnefeltet eller tabellen skal ikke lagre

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(heading)
        layout.addLayout(deck_row)
        layout.addWidget(self.table, stretch=1)
        layout.addLayout(buttons)
        return page

    def show_review(self) -> None:
        """«Neste»: rydd forslagene mot den valgte kortstokken og vis dem."""
        if not self.parsed.drafts:
            return
        self.drafts = clean(self.parsed.drafts, self._existing_fronts())
        self._on_deck_box_shown()
        self._fill_table()
        self.pages.setCurrentIndex(1)
        self.table.setFocus()

    def _on_deck_box_shown(self) -> None:
        self.new_name_edit.setVisible(self.deck_box.currentData() is NEW_DECK)

    def _existing_fronts(self) -> list[str]:
        deck_id = self.deck_box.currentData()
        return [] if deck_id is NEW_DECK else [c.front for c in self.storage.cards(deck_id)]

    def _reclean(self) -> None:
        """Rydder på nytt etter en endring. Avkrysningen beholdes der statusen er den samme."""
        old = self.drafts
        new = clean(old, self._existing_fronts())
        self.drafts = [n if n.status != o.status else replace(n, keep=o.keep) for n, o in zip(new, old)]
        self._fill_table()

    def _on_deck_changed(self) -> None:
        self._on_deck_box_shown()
        if self.deck_box.currentData() is NEW_DECK:
            self.new_name_edit.setFocus()
        self._reclean()  # duplikatene avhenger av hvilken kortstokk kortene skal inn i

    def _fill_table(self) -> None:
        self.table.blockSignals(True)  # ikke reager på våre egne endringer
        self.table.setRowCount(len(self.drafts))
        for row, draft in enumerate(self.drafts):
            keep = QTableWidgetItem()
            keep.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            keep.setCheckState(Qt.CheckState.Checked if draft.keep else Qt.CheckState.Unchecked)
            status = QTableWidgetItem(draft.status.value)
            status.setFlags(Qt.ItemFlag.ItemIsEnabled)  # kan ikke redigeres
            color = QBrush(QColor(STATUS_COLOR.get(draft.status, theme.art.INK_LIGHT)))
            status.setForeground(color)
            self.table.setItem(row, KEEP, keep)
            self.table.setItem(row, FRONT, QTableWidgetItem(_display(draft.front)))
            self.table.setItem(row, BACK, QTableWidgetItem(_display(draft.back)))
            self.table.setItem(row, STATUS, status)
        self.table.blockSignals(False)
        self._update_summary()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        row, draft = item.row(), self.drafts[item.row()]
        if item.column() == KEEP:
            self.drafts[row] = replace(draft, keep=item.checkState() == Qt.CheckState.Checked)
            self._update_summary()
        elif item.column() in (FRONT, BACK):
            text = _from_display(item.text())
            changed = replace(draft, front=text) if item.column() == FRONT else replace(draft, back=text)
            self.drafts[row] = changed
            self._reclean()  # rettingen kan gjøre et tomt kort gyldig, eller lage et duplikat

    def _checked(self) -> list[CardDraft]:
        return [d for d in self.drafts if d.keep and d.status is not Status.INVALID]

    def _update_summary(self) -> None:
        count = len(self._checked())
        self.summary_label.setText(f"{count} av {len(self.drafts)} kort er huket av.")
        self.save_button.setText(f"Legg til {count} kort" if count != 1 else "Legg til 1 kort")
        needs_name = self.deck_box.currentData() is NEW_DECK and not self.new_name_edit.text().strip()
        self.save_button.setEnabled(count > 0 and not needs_name)

    # --- Lagring ---

    def save(self) -> None:
        if not self.save_button.isEnabled():
            return
        deck_id = self.deck_box.currentData()
        source = Import(kind="paste", method="rules")
        try:
            if deck_id is NEW_DECK:
                deck, _ = pipeline.save(self.storage, self.drafts, source, new_deck_name=self.new_name_edit.text())
            else:
                deck, _ = pipeline.save(self.storage, self.drafts, source, deck_id=deck_id)
        except ValueError as error:  # f.eks. at navnet på den nye kortstokken er tatt
            dialogs.warn(self, "Kunne ikke legge til kortene", str(error))
            return
        self.saved_deck = deck
        self.accept()

    def _on_ctrl_return(self) -> None:
        if self.pages.currentIndex() == 0:
            self.show_review()
        else:
            self.save()
