"""Veiviseren «Les inn»: tekst, PDF eller Word inn, kortforslag ut, og du godkjenner før noe lagres.

Tre sider i en QStackedWidget:
1. **Kilde** (SOURCE): lim inn tekst, eller velg eller dra inn en fil (PDF eller
   Word). Velg om kortene lages med faste regler (uten nett) eller av Claude.
   - PDF-er går alltid til Claude.
   - Word: de faste reglene lager kort av tabeller med to kolonner, og Claude lager kort av teksten.
2. **Arbeid** (WORKING): fremdrift mens Claude lager forslag, i en bakgrunnstråd,
   så vinduet ikke fryser. «Avbryt» stopper etter delen som pågår.
3. **Gjennomgang** (REVIEW): velg kortstokk (eller en ny), og gå gjennom forslagene
   i en tabell. Huk av, rett forside og bakside (dobbeltklikk), og trykk «Legg til».

Selve arbeidet gjøres i `flashkort.importing` (uten Qt). Dialogen holder listen
med forslag (`self.drafts`) og viser den i tabellen. Etter hver endring ryddes
listen på nytt mot kortstokken, så status og duplikater alltid stemmer.
"""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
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
from flashkort.importing.generator import MODEL, Amount, ClaudeGenerator, Generation, GeneratorError, Options, Part
from flashkort.importing.model import CardDraft, Document, Status
from flashkort.importing.parsers import SEPARATORS, Format, ParseResult, parse
from flashkort.importing.pdf import PdfError, read_pdf
from flashkort.importing.word import WordError, read_word, table_drafts
from flashkort.storage import Deck, Import, Storage

NEW_DECK = None  # data for «Ny kortstokk …» i listen over kortstokker
RULES, CLAUDE = "rules", "claude"  # måtene å lage kort på

# Sidene i veiviseren
SOURCE, WORKING, REVIEW = range(3)
# Kolonnene i gjennomgangstabellen
KEEP, FRONT, BACK, PAGE, STATUS = range(5)

# Status som ikke er «Ny», vises med lysere blekk, og advarsler med rødt.
STATUS_COLOR = {Status.NEW: theme.art.INK, Status.LONG: theme.art.RIBBON}
LANGUAGES = ["samme som kilden", "norsk", "engelsk", "spansk", "tysk", "fransk"]

# Tråder som fortsatt jobber etter at dialogen er lukket. Python må holde på dem
# til de er ferdige, ellers krasjer Qt når trådobjektet slettes mens tråden kjører.
_running_threads: set[QThread] = set()


def _display(text: str) -> str:
    """Flere linjer vises på én linje i tabellen, som i «Rediger» (pikselfonten har ikke ↵)."""
    return text.replace("\n", " ¶ ")


def _from_display(text: str) -> str:
    return text.replace(" ¶ ", "\n").replace("¶", "\n")


def _file_size(size: int) -> str:
    """«340 kB» eller «2,1 MB»."""
    if size < 1_000_000:
        return f"{max(1, round(size / 1000))} kB"
    return f"{size / 1_000_000:.1f}".replace(".", ",") + " MB"


class GenerationThread(QThread):
    """Sender delene til Claude i bakgrunnen. Signalene kommer fram i hovedtråden."""

    progress = Signal(int, int, str)  # nummer, antall, «side 1–20»
    succeeded = Signal(object)  # Generation
    failed = Signal(str)  # melding til brukeren

    def __init__(self, parts: list[Part], generator, options: Options):
        super().__init__()
        self.parts, self.generator, self.options = parts, generator, options

    def run(self) -> None:
        try:
            result = pipeline.generate(
                self.parts, self.generator, self.options,
                on_progress=lambda number, total, part: self.progress.emit(number, total, part.describe()),
                should_stop=self.isInterruptionRequested,  # «Avbryt» kaller requestInterruption()
            )
        except GeneratorError as error:
            self.failed.emit(str(error))
        except Exception as error:  # noqa: BLE001  (en uventet feil skal vises, ikke krasje appen)
            self.failed.emit(f"Uventet feil: {error}")
        else:
            self.succeeded.emit(result)


class ImportDialog(QDialog):
    def __init__(self, storage: Storage, selected_deck_id: int | None = None, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.generator = ClaudeGenerator()  # testene bytter den ut med en falsk
        self.drafts: list[CardDraft] = []
        self.parsed = ParseResult([], Format.LINES)
        self.rule_drafts: list[CardDraft] = []  # det de faste reglene fant
        self.parts: list[Part] = []  # det Claude skal lese
        self.file_path: Path | None = None  # valgt PDF eller Word-fil
        self.file_kind = ""  # "pdf" eller "word"
        self.file_title = ""
        self.table_cards: list[CardDraft] = []  # Word: kort fra tabeller med to kolonner
        self.source = Import(kind="paste", method="rules")  # lagres sammen med kortene
        self.thread: GenerationThread | None = None
        self.saved_deck: Deck | None = None  # hovedvinduet leser denne etterpå
        self.setWindowTitle("Les inn")
        self.resize(1000, 760)
        self.setAcceptDrops(True)  # dra en PDF eller Word-fil inn i vinduet

        self.pages = QStackedWidget()
        self.pages.addWidget(self._source_page())
        self.pages.addWidget(self._working_page())
        self.pages.addWidget(self._review_page(selected_deck_id))
        layout = QVBoxLayout(self)
        layout.addWidget(self.pages)

        # Cmd+Enter = «Neste» / «Lag kortforslag» på første side og «Legg til» på den siste.
        QShortcut(QKeySequence("Ctrl+Return"), self, self._on_ctrl_return)
        self._update_source()

    # --- Side 1: kilde ---

    def _source_page(self) -> QWidget:
        heading = QLabel("Les inn")
        heading.setObjectName("heading")

        file_button = QPushButton("Velg fil …")
        file_button.setToolTip("PDF eller Word (.docx). Du kan også dra filen inn i vinduet.")
        file_button.clicked.connect(self._ask_for_file)
        self.remove_file_button = QPushButton("Fjern filen")
        self.remove_file_button.clicked.connect(self.remove_file)
        file_row = QHBoxLayout()
        file_row.addWidget(file_button)
        file_row.addWidget(self.remove_file_button)
        file_row.addStretch()

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "Lim inn tekst her, f.eks. én linje per kort:\nhund – perro\nkatt – gato\n\n"
            "… eller notater og fagtekst som Claude skal lage kort av."
        )
        self.text_edit.setTabChangesFocus(True)
        self.text_edit.textChanged.connect(self._update_source)
        self.file_label = QLabel()  # vises i stedet for tekstfeltet når en fil er valgt
        self.file_label.setObjectName("fileInfo")
        self.file_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_label.setWordWrap(True)
        self.source_stack = QStackedWidget()
        self.source_stack.addWidget(self.text_edit)
        self.source_stack.addWidget(self.file_label)

        self.method_box = QComboBox()
        self.method_box.addItem("faste regler (uten nett)", RULES)
        self.method_box.addItem("Claude (Haiku 5.5)", CLAUDE)
        self.method_box.currentIndexChanged.connect(self._update_source)
        method_row = QHBoxLayout()
        method_row.addWidget(QLabel("Lag kort med:"))
        method_row.addWidget(self.method_box)
        method_row.addStretch()

        # Valg for de faste reglene
        self.format_box = QComboBox()
        for fmt in Format:
            self.format_box.addItem(fmt.value, fmt)
        self.format_box.currentIndexChanged.connect(self._update_source)
        self.separator_box = QComboBox()
        self.separator_box.addItem("gjett selv", None)
        for separator, name in SEPARATORS.items():
            self.separator_box.addItem(name, separator)
        self.separator_box.currentIndexChanged.connect(self._update_source)
        self.rules_options = QWidget()
        rules_row = QHBoxLayout(self.rules_options)
        rules_row.setContentsMargins(0, 0, 0, 0)
        rules_row.addWidget(QLabel("Format:"))
        rules_row.addWidget(self.format_box)
        rules_row.addWidget(QLabel("Skilletegn:"))
        rules_row.addWidget(self.separator_box)
        rules_row.addStretch()

        # Valg for Claude
        self.amount_box = QComboBox()
        for amount in Amount:
            self.amount_box.addItem(amount.value, amount)
        self.amount_box.setCurrentIndex(self.amount_box.findData(Amount.MEDIUM))
        self.language_box = QComboBox()
        self.language_box.setEditable(True)  # du kan skrive et annet språk
        self.language_box.addItems(LANGUAGES)
        self.focus_edit = QLineEdit()
        self.focus_edit.setPlaceholderText("Fokus (valgfritt), f.eks. «bare årstall»")
        self.claude_options = QWidget()
        claude_row = QHBoxLayout(self.claude_options)
        claude_row.setContentsMargins(0, 0, 0, 0)
        claude_row.addWidget(QLabel("Antall:"))
        claude_row.addWidget(self.amount_box)
        claude_row.addWidget(QLabel("Språk:"))
        claude_row.addWidget(self.language_box)
        claude_row.addWidget(self.focus_edit, stretch=1)

        self.found_label = QLabel()  # «Fant 23 kort …» eller «Claude leser 34 sider …»
        self.found_label.setObjectName("hint")
        self.found_label.setWordWrap(True)
        cancel_button = QPushButton("Avbryt")
        cancel_button.clicked.connect(self.reject)
        self.next_button = QPushButton("Neste")
        self.next_button.setProperty("primary", True)
        self.next_button.setToolTip("Cmd+Enter")
        self.next_button.clicked.connect(self.next_step)
        buttons = QHBoxLayout()
        buttons.addWidget(self.found_label, stretch=1)
        buttons.addWidget(cancel_button)
        buttons.addWidget(self.next_button)
        for button in (file_button, self.remove_file_button, cancel_button, self.next_button):
            button.setAutoDefault(False)  # Enter i tekstfeltet skal lage ny linje, ikke trykke en knapp

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(heading)
        layout.addLayout(file_row)
        layout.addWidget(self.source_stack, stretch=1)
        layout.addLayout(method_row)
        layout.addWidget(self.rules_options)
        layout.addWidget(self.claude_options)
        layout.addLayout(buttons)
        return page

    def _method(self) -> str:
        return self.method_box.currentData()

    def _update_source(self) -> None:
        """Oppdaterer side 1 etter hver endring: tekst, fil, måte eller valg."""
        has_file = self.file_path is not None
        pdf = self.file_kind == "pdf"
        if pdf and self._method() != CLAUDE:
            self.method_box.setCurrentIndex(self.method_box.findData(CLAUDE))  # kaller denne metoden igjen
            return
        self.method_box.setEnabled(not pdf)  # PDF-er kan bare leses av Claude
        self.source_stack.setCurrentWidget(self.file_label if has_file else self.text_edit)
        self.remove_file_button.setVisible(has_file)
        rules = self._method() == RULES
        self.rules_options.setVisible(rules and not has_file)  # format og skilletegn gjelder bare innlimt tekst
        self.claude_options.setVisible(not rules)

        if rules:
            if has_file:  # Word: tabeller med to kolonner
                self.rule_drafts = self.table_cards
                count = len(self.rule_drafts)
                self.found_label.setText(
                    f"Fant {count} kort i tabeller med to kolonner." if count else
                    "Fant ingen tabeller med to kolonner. Velg Claude for å lage kort av teksten."
                )
            else:
                fmt = self.format_box.currentData()
                self.separator_box.setEnabled(fmt in (Format.AUTO, Format.LINES))
                self.parsed = parse(self.text_edit.toPlainText(), fmt, self.separator_box.currentData())
                self.rule_drafts = self.parsed.drafts
                count = len(self.rule_drafts)
                self.found_label.setText(f"Fant {count} kort: {self.parsed.describe()}." if count
                                         else "Lim inn tekst, eller velg en fil.")
            self.next_button.setText("Neste")
            self.next_button.setEnabled(count > 0)
            return

        if not has_file:
            self.parts = pipeline.parts_of(Document(kind="paste", text=self.text_edit.toPlainText()))
        if self.parts:
            what = {"pdf": f"{self.parts[-1].last_page} sider", "word": "dokumentet"}.get(self.file_kind, "teksten")
            pieces = f" i {len(self.parts)} deler" if len(self.parts) > 1 else ""
            cost = pipeline.format_cost(pipeline.estimate(self.parts).cost_usd)
            self.found_label.setText(f"Claude leser {what}{pieces}. Anslått kostnad: {cost}.")
        else:
            self.found_label.setText("Fant ingen tekst." if has_file else "Lim inn tekst, eller velg en fil.")
        self.next_button.setText("Lag kortforslag")
        self.next_button.setEnabled(bool(self.parts))

    def _ask_for_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Velg fil", str(Path.home()),
                                              "PDF og Word (*.pdf *.docx)")
        if path:
            self.choose_file(Path(path))

    def choose_file(self, path: Path) -> None:
        """Les en PDF eller Word-fil og vis den i stedet for tekstfeltet."""
        suffix = path.suffix.lower()
        size = _file_size(path.stat().st_size) if path.exists() else ""
        try:
            if suffix == ".pdf":
                title, pages = read_pdf(path)
                parts = pipeline.parts_of(Document(kind="file", path=path))
                table_cards: list[CardDraft] = []
                kind = "pdf"
                details = f"{pages} sider · {size}\n\nClaude leser PDF-en og lager kortforslag."
            elif suffix == ".docx":
                word = read_word(path)
                title = word.title
                parts = pipeline.parts_of(Document(kind="file", sections=word.sections))
                table_cards = table_drafts(word.tables)
                kind = "word"
                words = f"{word.words:,}".replace(",", " ")  # 12 345 (bare tallet: «2,1 MB» skal beholde kommaet)
                tables = f"{len(word.tables)} tabell" + ("er" if len(word.tables) != 1 else "")
                details = (f"{words} ord · {tables} · {size}\n\n"
                           "De faste reglene lager kort av tabeller med to kolonner. Claude lager kort av teksten.")
            else:
                dialogs.warn(self, "Filtypen støttes ikke", "Velg en PDF eller et Word-dokument (.docx).")
                return
        except (PdfError, WordError) as error:
            dialogs.warn(self, f"Kunne ikke lese {path.name}", str(error))
            return
        self.file_path, self.file_kind, self.file_title = path, kind, title
        self.parts, self.table_cards = parts, table_cards
        self.file_label.setText(f"{path.name}\n{details}")
        # Word med tabeller: de faste reglene først (uten nett). Ellers Claude.
        self.method_box.setCurrentIndex(self.method_box.findData(RULES if table_cards else CLAUDE))
        self._update_source()

    def remove_file(self) -> None:
        self.file_path, self.file_kind, self.file_title = None, "", ""
        self.parts, self.table_cards = [], []
        self._update_source()

    def dragEnterEvent(self, event) -> None:
        if self.pages.currentIndex() == SOURCE and self._dropped_file(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        if path := self._dropped_file(event):
            self.choose_file(path)
            event.acceptProposedAction()

    @staticmethod
    def _dropped_file(event) -> Path | None:
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith((".pdf", ".docx")):
            return Path(urls[0].toLocalFile())
        return None

    def _suggest_new_deck(self, name: str) -> None:
        """En fil er som regel et nytt tema: velg «Ny kortstokk …» med et forslag til navn."""
        self.deck_box.setCurrentIndex(self.deck_box.findData(NEW_DECK))
        if not self.new_name_edit.text().strip():
            self.new_name_edit.setText(name)

    def next_step(self) -> None:
        if not self.next_button.isEnabled():
            return
        if self._method() == RULES:
            if self.file_path is not None:
                self.source = Import(kind="file", method="rules", origin=str(self.file_path), title=self.file_title)
                self._suggest_new_deck(self.file_title)
            else:
                self.source = Import(kind="paste", method="rules")
            self.show_review(self.rule_drafts)
        else:
            self.start_generation()

    # --- Side 2: Claude arbeider ---

    def _working_page(self) -> QWidget:
        heading = QLabel("Claude lager kortforslag")
        heading.setObjectName("heading")
        self.progress_label = QLabel()  # «Del 1 av 2: side 1–20 …»
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        note = QLabel("Det tar vanligvis noen sekunder per del. Du ser over forslagene før noe lagres.")
        note.setObjectName("hint")
        note.setWordWrap(True)
        self.stop_button = QPushButton("Avbryt")
        self.stop_button.setToolTip("Stopper etter delen som pågår, og beholder det som alt er laget")
        self.stop_button.setAutoDefault(False)
        self.stop_button.clicked.connect(self.stop_generation)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(self.stop_button)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(heading)
        layout.addStretch()
        layout.addWidget(self.progress_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(note)
        layout.addStretch()
        layout.addLayout(buttons)
        return page

    def _options(self) -> Options:
        language = self.language_box.currentText().strip()
        return Options(
            amount=self.amount_box.currentData(),
            language="" if language in ("", LANGUAGES[0]) else language,
            focus=self.focus_edit.text().strip(),
        )

    def start_generation(self) -> None:
        if not self.parts or self.thread is not None:
            return
        self.progress_bar.setRange(0, len(self.parts))
        self.progress_bar.setValue(0)
        self.progress_label.setText("Starter …")
        self.stop_button.setEnabled(True)
        self.pages.setCurrentIndex(WORKING)
        self.thread = GenerationThread(self.parts, self.generator, self._options())
        self.thread.progress.connect(self._on_progress)
        self.thread.succeeded.connect(self._on_generated)
        self.thread.failed.connect(self._on_failed)
        _running_threads.add(self.thread)
        thread = self.thread
        self.thread.finished.connect(lambda: _running_threads.discard(thread))
        self.thread.start()

    def stop_generation(self) -> None:
        if self.thread is not None:
            self.thread.requestInterruption()
            self.stop_button.setEnabled(False)
            self.progress_label.setText(self.progress_label.text() + "  Avbryter etter denne delen …")

    def _on_progress(self, number: int, total: int, what: str) -> None:
        self.progress_bar.setValue(number - 1)
        self.progress_label.setText(f"Del {number} av {total}: {what} …")

    def _on_failed(self, message: str) -> None:
        self.thread = None
        self.pages.setCurrentIndex(SOURCE)
        dialogs.warn(self, "Kunne ikke lage kortforslag", message)

    def _on_generated(self, generation: Generation) -> None:
        self.thread = None
        if not generation.drafts:
            self.pages.setCurrentIndex(SOURCE)
            details = "\n".join(generation.warnings)
            dialogs.warn(self, "Ingen kortforslag", "Claude laget ingen kort." + (f"\n\n{details}" if details else ""))
            return
        self.source = Import(
            kind="file" if self.file_path else "paste",
            method=MODEL,
            origin=str(self.file_path) if self.file_path else "",
            title=self.file_title,
            input_tokens=generation.input_tokens,
            output_tokens=generation.output_tokens,
        )
        if self.file_path is not None:  # foreslå en ny kortstokk med navnet Claude foreslo
            self._suggest_new_deck(generation.deck_name or self.file_title)
        elif self.deck_box.currentData() is NEW_DECK and not self.new_name_edit.text().strip():
            self.new_name_edit.setText(generation.deck_name)
        tokens = f"{generation.input_tokens + generation.output_tokens:,}".replace(",", " ")  # 12 345
        used = f"Claude brukte {tokens} tokens ({pipeline.format_cost(generation.cost_usd)})."
        self.cost_label.setText(" ".join([used, *generation.warnings]))
        self.show_review(generation.drafts)

    # --- Side 3: gjennomgang ---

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

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", "Forside", "Bakside", "Side", "Status"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(KEEP, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(KEEP, 15 * theme.art.SCALE)  # plass til avkrysningsboksen (9 kunstpiksler) med luft
        header.setSectionResizeMode(FRONT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(BACK, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(PAGE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(STATUS, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                   | QAbstractItemView.EditTrigger.EditKeyPressed)
        # Radhøyden følger ikke fonten i stilarket (se fallgruvene i CLAUDE.md).
        self.table.ensurePolished()
        self.table.verticalHeader().setDefaultSectionSize(self.table.fontMetrics().height() + 2 * theme.art.SCALE)
        self.table.itemChanged.connect(self._on_item_changed)

        self.cost_label = QLabel()  # forbruk og advarsler fra Claude
        self.cost_label.setObjectName("hint")
        self.cost_label.setWordWrap(True)
        self.summary_label = QLabel()  # «23 av 25 kort er huket av»
        self.summary_label.setObjectName("hint")
        back_button = QPushButton("Tilbake")
        back_button.clicked.connect(lambda: self.pages.setCurrentIndex(SOURCE))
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
        layout.addWidget(self.cost_label)
        layout.addLayout(buttons)
        return page

    def show_review(self, drafts: list[CardDraft]) -> None:
        """Rydd forslagene mot den valgte kortstokken og vis dem."""
        if not drafts:
            return
        if self.source.method == "rules":
            self.cost_label.setText("")
        self.drafts = clean(drafts, self._existing_fronts())
        self.new_name_edit.setVisible(self.deck_box.currentData() is NEW_DECK)
        self.table.setColumnHidden(PAGE, all(d.page is None for d in self.drafts))
        self._fill_table()
        self.pages.setCurrentIndex(REVIEW)
        self.table.setFocus()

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
        is_new = self.deck_box.currentData() is NEW_DECK
        self.new_name_edit.setVisible(is_new)
        if is_new:
            self.new_name_edit.setFocus()
        self._reclean()  # duplikatene avhenger av hvilken kortstokk kortene skal inn i

    def _fill_table(self) -> None:
        self.table.blockSignals(True)  # ikke reager på våre egne endringer
        self.table.setRowCount(len(self.drafts))
        for row, draft in enumerate(self.drafts):
            keep = QTableWidgetItem()
            keep.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            keep.setCheckState(Qt.CheckState.Checked if draft.keep else Qt.CheckState.Unchecked)
            front = QTableWidgetItem(_display(draft.front))
            back = QTableWidgetItem(_display(draft.back))
            if draft.source_excerpt:  # hva kortet bygger på, når du holder musa over
                tip = f"«{draft.source_excerpt}»" + (f"  (side {draft.page})" if draft.page else "")
                front.setToolTip(tip)
                back.setToolTip(tip)
            page = QTableWidgetItem(str(draft.page) if draft.page else "")
            page.setFlags(Qt.ItemFlag.ItemIsEnabled)
            status = QTableWidgetItem(draft.status.value)
            status.setFlags(Qt.ItemFlag.ItemIsEnabled)  # kan ikke redigeres
            status.setForeground(QBrush(QColor(STATUS_COLOR.get(draft.status, theme.art.INK_LIGHT))))
            for column, item in ((KEEP, keep), (FRONT, front), (BACK, back), (PAGE, page), (STATUS, status)):
                self.table.setItem(row, column, item)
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

    # --- Lagring og lukking ---

    def save(self) -> None:
        if not self.save_button.isEnabled():
            return
        deck_id = self.deck_box.currentData()
        try:
            if deck_id is NEW_DECK:
                deck, _ = pipeline.save(self.storage, self.drafts, self.source,
                                        new_deck_name=self.new_name_edit.text())
            else:
                deck, _ = pipeline.save(self.storage, self.drafts, self.source, deck_id=deck_id)
        except ValueError as error:  # f.eks. at navnet på den nye kortstokken er tatt
            dialogs.warn(self, "Kunne ikke legge til kortene", str(error))
            return
        self.saved_deck = deck
        self.accept()

    def done(self, result: int) -> None:
        """Lukkes dialogen mens Claude jobber, stoppes tråden etter delen som pågår,
        og svaret kastes. Tråden blir liggende i `_running_threads` til den er ferdig."""
        if self.thread is not None:
            self.thread.requestInterruption()
            for signal in (self.thread.progress, self.thread.succeeded, self.thread.failed):
                signal.disconnect()
            self.thread = None
        super().done(result)

    def _on_ctrl_return(self) -> None:
        if self.pages.currentIndex() == SOURCE:
            self.next_step()
        elif self.pages.currentIndex() == REVIEW:
            self.save()
