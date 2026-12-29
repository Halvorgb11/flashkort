# flashkort

## Om prosjektet
Privat flashkort-app som kjører lokalt på Mac-en. Python med Qt-grensesnitt. Bare til eget bruk: ingen sky, ingen brukerkontoer, alle data lagres lokalt. Unntak (2026-12-27): når brukeren ber om kortforslag, sendes PDF-en eller teksten til Claude API (se `ROADMAP.md`).

**Status (2026-12-28):** du kan lage, redigere og slette kortstokker og kort, og øve med «Kunne / Kunne ikke». Du kan også øve bare på kortene du bommet på, rette kort midt i en runde og se statistikk (streak, kort øvd, kort laget). Appen har et pikselert tema, «Studerkammeret». Med «Les inn» kan du lage mange kort på én gang fra innlimte lister, filer (PDF, Word, PowerPoint, Excel, tekst, bilder), nettsider og utklippstavlen. Tabeller med to kolonner blir kort uten nett, og resten lager Claude Haiku 5.5 forslag av. Dette er fase 0–4 i `ROADMAP.md`. Claude-delen er ikke prøvd mot det ekte API-et ennå. 190 tester går gjennom.

## Arbeidsregler for Claude
- **Hold denne filen oppdatert.** Når noe viktig bestemmes eller endres (formål, funksjoner, stack, mappestruktur, kommandoer, konvensjoner, kjente fallgruver), oppdater relevant seksjon her i samme arbeidsøkt.
- Skriv kort og konkret. Dette er en referanse, ikke en logg. Fjern det som ikke lenger stemmer.
- Skriv datoer som ÅÅÅÅ-MM-DD, aldri «i går» eller «forrige uke».
- Kommuniser med brukeren på norsk. I koden: engelske navn på variabler og funksjoner, norske kommentarer, docstrings og tekster i grensesnittet (samme stil som `~/Dev/docxreader`).
- Bygg i små steg brukeren kan følge, og skriv lesbar, godt kommentert kode fremfor smarte snarveier.
- Hold `storage.py`, `session.py` og `stats.py` fri for Qt, så de kan testes uten grensesnitt.
- Endres databasen: legg til en ny migrering bakerst i `MIGRATIONS` og skriv en test for oppgradering fra en eldre database. Endre aldri en migrering som er tatt i bruk.

## Teknologi / stack
- Python 3.12, prosjekt og avhengigheter styres med `uv` (`pyproject.toml` + `uv.lock`). Systemets `python3` er 3.9 og brukes ikke.
- `pyside6-essentials` (6.12): Qt for Python. Bare grunnmodulene (QtCore, QtGui, QtWidgets, QtTest), mye mindre enn hele `pyside6`. Importeres som `PySide6`.
- `anthropic` (2.25): Claude API-et, for kortforslag. Bruker `httpx2`, ikke `httpx`.
- `pypdf`: sidetall, tittel og oppdeling av PDF-er (Claude leser selve PDF-en).
- `docxreader[word,pptx,xlsx]`: brukerens eget prosjekt (`~/Dev/docxreader`), lagt til som lokal, redigerbar avhengighet (`[tool.uv.sources]`). Den leser Word, PowerPoint og Excel (python-docx, python-pptx, openpyxl), og gjør HTML om til tekst (`htmltext`, standardbiblioteket). Endringer i docxreader slår rett igjennom.
- `pillow`: skalerer ned bilder før de sendes til Claude.
- Utseendet: Qt Widgets med stilark (QSS) og stilen Fusion, pikselgrafikk som PNG og to pikselfonter fra Google Fonts (SIL Open Font License, lisensene ligger ved siden av fontene).
- SQLite via `sqlite3` i standardbiblioteket.
- `pytest` (dev) for tester.

## Funksjoner
Ønsket av brukeren 2026-12-14:
- enkel øving, kortstokker, legge til kort, «Kunne / Kunne ikke» og redigering
- øve bare på kort du bommet på eller som er merket «kunne ikke»
- rette kort midt i en runde
- statistikk

Slik virker det:
- **Statistikklinje** øverst i hovedvinduet:
  - **Streak:** dager på rad du har øvd. Den lever til midnatt dagen etter siste øving. Har du ikke øvd i dag, står det «Streak · øv i dag!» i oransje.
  - **Lengste streak.**
  - **Kort øvd:** første svar per kort per runde, så et kort du bommet på og så kunne, teller som ett.
  - **Kort laget:** også kort som er slettet senere.
  - **Kort i samlingen:** antall kort som finnes nå.
  - Datoene er lokal tid.
- **Kortstokkliste:** navn, antall kort og antall «kunne ikke»-kort («Spansk   (12 kort, 3 kunne ikke)»). Knappene er «Ny kortstokk», «Legg til kort», «Rediger», «Øv på kunne ikke (N)» og «Øv». Dobbeltklikk eller Enter på en stokk øver på hele stokken.
- **Ny kortstokk:** du skriver inn navnet, og så åpnes «Legg til kort» med en gang. Navn er unike uten hensyn til store og små bokstaver (gjelder bare a–z, ikke æøå).
- **Legg til kort:** dialogen holdes åpen, så du kan legge inn mange kort på rad. Du velger kortstokk, forside og bakside, som begge kan ha flere linjer. Tab hopper mellom feltene, og Cmd+Enter legger til kortet.
- **Øving:**
  - Kortene kommer i tilfeldig rekkefølge. Først vises forsiden. Etter «Vis svar» velger du «Kunne» eller «Kunne ikke».
  - Kort du ikke kunne, legges bakerst i køen og kommer igjen, merket «Dette kortet bommet du på tidligere i runden». Runden er ferdig når du har kunnet alle kortene.
  - Øverst står «Kunne: 3 av 10». Til slutt vises «Du kunne X av Y kort på første forsøk», «Øv på de du bommet på (N)» og «Øv igjen».
  - Med «Rediger kort» (R) retter du kortet som vises nå, og runden fortsetter der den var.
  - Tastatur: Mellomrom = vis svar / øv igjen, ← = kunne ikke, → = kunne, R = rediger, B = øv på de du bommet på, Esc = tilbake.
- **«Kunne ikke»-merket (`cards.missed`):** settes eller fjernes av *første* svar på kortet i en runde. Svar på kort som kommer igjen i samme runde, endrer ikke merket. Ellers ville en fullført runde alltid fjernet alle merkene, siden runden bare slutter når du har kunnet alt. Det er forskjell på de to måtene å øve på bommede kort:
  - «Øv på kunne ikke» i hovedvinduet bruker merket, som lagres mellom øktene.
  - «Øv på de du bommet på» på slutten av en runde gjelder bare runden som nettopp ble ferdig.
- **Rediger** (én dialog per kortstokk): endre navn på stokken, tabell med alle kortene, og redigeringsfelt for kortet som er valgt. Der kan du lagre endringer (Cmd+Enter) og slette kortet. Nederst er «Slett kortstokk…», som også sletter alle kortene i stokken. Sletting må alltid bekreftes, og «Avbryt» er standardvalget. Bytter du kort eller lukker dialogen med ulagrede endringer, spør den om endringene skal lagres.
- **Utseende** (tema A, «Studerkammeret», valgt 2026-12-27): en varm 8-bit-stil.
  - Pult i valnøtt med pergamentark. Statistikken, hver kortstokk og kortet i øvingen er ark, og den valgte stokken har et rødt bokmerke.
  - Knappene er messingplater med nagler. Den røde lakkplaten er hovedvalget, alltid det Mellomrom eller → gjør: «Øv», «Vis svar», «Kunne», «Øv igjen», og «Legg til» / «Lagre» i dialogene. Knappen med fokus eller standardvalget har lys kant.
  - Tekstfelt er nedsenkede papirlapper, og rullefeltene har messinghåndtak.
  - På pulten står et lys og bøker (hovedvinduet), og bøker og et blekkhus med fjærpenn (øvingen).
  - Spørsmålsboksene viser et lakksegl med «?» eller «!» i stedet for systemikonene.
  - Fontene er Micro 5 for all tekst og Jacquarda Bastarda 9 (pikselert gammel håndskrift) for overskrifter.
- **Les inn** (veiviser, `ImportDialog`):
  1. Lim inn tekst. Formatet og skilletegnet gjettes, men kan velges. Formatene er én linje per kort (tabulator, `–`, `-`, `=`, `;`, `:`, `,`, `->`, CSV og Anki-eksport), blokker skilt med tom linje, og `Q:` / `A:`.
  2. Gå gjennom forslagene i en tabell. Du velger kortstokk eller «Ny kortstokk …», og retter med dobbeltklikk (¶ = linjeskift). Duplikater, kort som står to ganger og kort som mangler tekst er krysset bort. «Legg til N kort» lagrer, og Cmd+Enter går videre eller lagrer.
  - **PDF og Claude:** «Velg PDF …» (eller dra en PDF inn i vinduet) sender PDF-en til Claude Haiku 5.5. Innlimt tekst kan også sendes til Claude («Lag kort med: Claude»).
    - Du velger antall (få / middels / mange), språk og fokus.
    - Før du sender, vises et anslag over kostnaden. Under kjøringen vises en fremdriftslinje, og «Avbryt» stopper etter delen som pågår.
    - I gjennomgangen ser du sidenummeret og et kildeutdrag (verktøytips). For en PDF foreslås en ny kortstokk med navnet Claude foreslo.
  - **Filer:** «Velg fil …», eller dra filen inn i veiviseren eller hovedvinduet.
    - **Office (Word, PowerPoint, Excel):** med «faste regler» blir tabeller med to kolonner til kort. Første rad er krysset bort som «Overskrift?», og sammenslåtte mellomtitler hoppes over. Med Claude sendes teksten, delt ved overskriftene (lysbilder og ark er overskrifter). Er det tabeller i filen, er «faste regler» valgt først, ellers Claude.
    - **Tekstfiler (.txt, .md, .csv, .tsv)** legges i tekstfeltet, som innlimt tekst. De leses som UTF-8, ellers Windows-1252.
    - **Bilder (.png, .jpg, .gif, .webp)** går til Claude. De skaleres ned til 1 568 piksler og snus riktig vei.
  - **Nettsider:** skriv eller lim inn en adresse og trykk «Hent» (siden hentes i bakgrunnen).
    - Bare artikkelteksten brukes, uten menyer, redigeringslenker, fotnoter og avsnitt som «Eksterne lenker».
    - Peker adressen på en PDF, lastes den ned og leses som PDF.
  - **«Lim inn som kort»** (Cmd+Shift+V i hovedvinduet) åpner veiviseren med det som ligger på utklippstavlen: en kopiert fil, et bilde, en nettadresse (hentes med en gang) eller tekst.
  - For filer og nettsider foreslås en ny kortstokk med tittelen, eller med navnet Claude foreslo.
  - Hver innlesing lagres i `imports`, med forbruket hos Claude.
  - **API-nøkkelen** ligger i macOS-nøkkelringen (tjeneste `flashkort`, konto `anthropic-api-key`). Den legges inn med `security add-generic-password -s flashkort -a anthropic-api-key -w` i Terminal. `ANTHROPIC_API_KEY` i miljøet går foran.
- Ikke laget ennå: flytte kort til en annen stokk, slette kort midt i en runde, søk, statistikk per kortstokk, og repetisjon over flere dager (SM-2/FSRS).

## Mappestruktur
- `CLAUDE.md`: denne filen, prosjektkontekst for Claude.
- `README.md`: presentasjon (skjermbilder, funksjoner, hvordan appen er bygget) og brukerveiledning.
- `LICENSE`: MIT. Fontene har egne OFL-lisenser i `theme/fonts/`.
- `.github/workflows/ci.yml`: CI (ruff og pytest).
- `docs/skjermbilder/`: skjermbildene i README, laget med `tools/screenshots.py --retina` (kopiert fra `build/skjermbilder/retina/`). Lag dem på nytt når utseendet endres.
- `ROADMAP.md`: plan for å lese inn informasjon (tekst, filer, nettsider) og lage kort, i seks faser. Følg den når vi bygger denne funksjonen, og oppdater den når en fase er ferdig eller planen endres.
- `pyproject.toml` / `uv.lock` / `.python-version`: Python-prosjektet. Kommandoen `flashkort` peker på `flashkort.app:main`.
- `src/flashkort/`
  - `app.py`: oppstart (`main`, `default_db_path`). Lager `QApplication`, åpner databasen og viser hovedvinduet.
  - `storage.py`: all databasekode.
    - `MIGRATIONS` og `SCHEMA_VERSION`.
    - `Storage` med metoder for kortstokker (`create_deck`, `decks`, `rename_deck`, `delete_deck`), kort (`add_card`, `add_cards(deck_id, cards, source)` for mange på én gang, `cards(deck_id, only_missed)`, `update_card`, `delete_card`), svar (`record_answer`), innlesinger (`imports`) og statistikk (`study_days`, `cards_practiced`, `cards_created`, `card_count`).
    - Dataklassene `Deck` (med `missed_count`), `Card` (med `missed`) og `Import` (én innlesing), og feilen `DeckNameTaken`.
    - Ugyldig input eller id som ikke finnes gir `ValueError`.
  - `session.py`: `StudySession`, én øvingsrunde som en kø. Har `current`, `answer(knew)`, `done`, `total`, `known`, `missed_count`, `missed_cards()`, `first_try_count`, `current_was_missed` og `replace_card`. Uten Qt.
  - `stats.py`: `Stats`, `streaks(days, today)` og `collect(storage, today)`. Uten Qt.
  - `importing/`: «Les inn» (se `ROADMAP.md`). Uten Qt.
    - `model.py`: `Document` (det en kilde blir til, med `sections` for Word), `CardDraft` (et kortforslag med `status`, `keep` og `likely_header`) og `Status`.
    - `cleanup.py`: `normalize`, `key` og `clean(drafts, existing_fronts)`. Duplikat = samme forside (`casefold`, så også æøå) som et kort i kortstokken.
    - `parsers.py`: `parse(text, fmt, separator) -> ParseResult` (forslag, format, skilletegn, `describe()`). `Format` er AUTO, LINES, BLOCKS og QA. Gjetting: Q/A hvis de fleste linjene er merket, ellers skilletegnet som finnes i minst 60 % av linjene, ellers blokker (minst to, skilt av tomme linjer).
    - `apikey.py`: `api_key()` henter nøkkelen fra miljøet eller nøkkelringen (`security find-generic-password`), ellers `MissingApiKey` med en forklaring.
    - `sources.py`: én inngang for alle kildene.
      - `load_file(path) -> FileSource` har `kind` (pdf, office, text, image eller web), `title`, `summary`, `origin`, `parts`, `table_cards` og `text`.
      - `load_web(page)` gjør en hentet nettside om til en `FileSource`.
      - `SUPPORTED`, `FILE_FILTER`, `read_text_file`, `file_size` og `spaced` hører også hjemme her. Feil gir `SourceError`.
    - `office.py`: `read_office(path) -> OfficeDocument` (tittel, `sections` delt ved overskriftene, `tables` med rå celler, antall ord), lest med docxreader. Excel-tabellene hentes fra `TABLE_READERS`, for tekstversjonen har en ekstra «Rad»-kolonne. `table_drafts(tables)` gir kort fra tabeller med to kolonner. Feil gir `OfficeError`.
    - `images.py`: `prepare_image(data) -> PreparedImage`. Bildet snus riktig vei (EXIF), skaleres til høyst 1 568 piksler, og blir JPEG eller PNG under 4 MB. Feil gir `ImageError`.
    - `web.py`:
      - `normalize_url` og `fetch(url) -> WebPage`, med `urllib` og en generisk User-Agent.
      - `clean_html` er en HTML-renser som tar `mw-content-text`, `<main>`, `<article>` eller `<body>`, og dropper `SKIP_TAGS` og `NOISE_CLASSES`.
      - `page_sections` deler teksten ved overskriftene og dropper `NOISE_HEADINGS`.
      - PDF-adresser lastes ned til en midlertidig fil. Feil gir `WebError`.
    - `pdf.py`: `read_pdf` gir tittel og sidetall, og `split_pdf` deler i `PdfPart`-er på høyst 20 sider og 24 MB. En bit som blir for stor, halveres. Feil gir `PdfError` med norsk melding.
    - `generator.py`: `ClaudeGenerator.generate(part, options) -> Generation`.
      - `MODEL = "claude-haiku-5-5"` og `PRICE_PER_MILLION`.
      - Systemprompten står i `SYSTEM_PROMPT`. Svaret kommer som strukturert output (`messages.parse` med Pydantic-skjemaet `_Answer`), med `effort: low`.
      - Avslag og svar som blir for lange, blir advarsler. API-feil blir `GeneratorError` med norsk melding.
      - `Part` er én forespørsel (PDF-bytes eller tekst), og `Options` er antall, språk og fokus.
    - `pipeline.py`:
      - `parts_of(document)` deler et dokument i deler. `pack_sections` slår sammen kapitler uten å kutte midt i dem, og `split_text` deler tekst ved avsnitt (40 000 tegn).
      - `estimate(parts)` anslår uten nett (3 000 tokens per side), og `format_cost` viser øre eller kroner.
      - `generate(parts, generator, options, on_progress, should_stop)` kjører delene etter tur.
      - `save(storage, drafts, source, deck_id | new_deck_name)` lagrer forslagene som er huket av, og sletter en ny kortstokk igjen hvis lagringen feiler.
  - `import_dialog.py`: `ImportDialog(storage, selected_deck_id)`, veiviseren «Les inn» med tre sider: kilde, arbeid og gjennomgang (`SOURCE`, `WORKING`, `REVIEW`). Claude kjører i `GenerationThread` (QThread). `dialog.generator` kan byttes ut i tester. `self.drafts` er listen med forslag, og ryddes på nytt (`_reclean`) etter hver endring, men avkrysningen beholdes der statusen er den samme. `saved_deck` forteller hovedvinduet hvor kortene havnet.
  - `main_window.py`: `MainWindow`, med to sider i en `QStackedWidget`: statistikk og kortstokkliste på den ene, `StudyView` på den andre. `refresh_decks` oppdaterer også statistikken.
  - `stats_bar.py`: `StatsBar`, de fem statistikkflisene.
  - `study_view.py`: `StudyView(storage)`, øvingsvisningen med tre tilstander (spørsmål, svar, ferdig). Lagrer hvert svar. Sender signalet `finished` når du vil tilbake.
  - `add_card_dialog.py`: `AddCardDialog`.
  - `edit_card_dialog.py`: `EditCardDialog`, for å rette ett kort (brukes midt i øvingen). `dialog.card` er det lagrede kortet etter «Lagre».
  - `deck_editor_dialog.py`: `DeckEditorDialog`, der du endrer navn, redigerer og sletter kort og sletter stokken. `deck_deleted` forteller hovedvinduet om stokken ble slettet.
  - `dialogs.py`: spørsmålsbokser med norske knapper og lakksegl: `ask`, `confirm_delete`, `warn`, `inform` og `ask_text`. Bruk `dialogs.warn` / `dialogs.inform`, ikke `QMessageBox.warning` / `information`.
  - `theme/`: utseendet.
    - `__init__.py`:
      - `apply(app)` legger på stilen Fusion, fontene, paletten og stilarket.
      - `PixelArt("candle")` er en widget som viser en gjenstand, alltid skarp.
      - `icon`, `pixmap`, `size_of` og `inline_image` (bilde i rik tekst) gir bildene.
    - `art.py`: farger, fonter og mål (`SCALE`, `SLICE`, `FONT_SIZE`). Uten Qt. Brukes både av stilarket og av tegneskriptet.
    - `style.py`: stilarket som `string.Template`. `$size_*` er skriftstørrelser, og `$nine_<bilde>` er en ferdig `border-image` (se `nine_slice`). Widgetene finnes igjen på objektnavn (`QLabel#front`) og egenskaper (`QPushButton[primary="true"]`).
    - `assets/`: pikselgrafikken. Tegnes av `tools/draw_theme.py`, og hvert bilde finnes som `navn.png` og `navn@2x.png`. Endre aldri bildene for hånd uten å endre tegneskriptet, ellers forsvinner endringen neste gang skriptet kjøres.
    - `fonts/`: Micro 5 og Jacquarda Bastarda 9, med lisensene.
  - `__init__.py`: bare en docstring. Importerer ikke Qt, så tester av lagringen slipper å laste Qt.
- `tools/`:
  - `draw_theme.py`: tegner all pikselgrafikken (tre, pergament, knapper, felt, rullefelt, ikoner, segl, gjenstander) i kunstpiksler, og lagrer den forstørret 3 og 6 ganger uten utjevning. Faste frø, så resultatet blir likt hver gang.
  - `screenshots.py`: skjermbilder av alle skjermene og dialogene med eksempeldata, lagret i `build/skjermbilder/`. «Les inn» med PDF vises med falske forslag, så det koster ingenting.
  - `try_generator.py`: prøver kortlageren mot det ekte API-et på en PDF eller tekstfil, og skriver ut kortene og kostnaden. Den viser anslaget og spør før den sender.
- `tests/`:
  - `conftest.py`: `qapp`-fixturen, `QT_QPA_PLATFORM=offscreen`, og `server`, en lokal nettserver med faste sider (testene går aldri ut på nett).
  - `helpers.py`: `make_pdf`, `make_docx`, `png` og testartikkelen `ARTICLE`, som brukes av flere testfiler.
  - `test_storage.py`, inkludert migreringer og oppgradering fra versjon 1.
  - `test_session.py`.
  - `test_importing.py`: rydding og lagring i «Les inn».
  - `test_parsers.py`: formatene og gjettingen.
  - `test_import_dialog.py`: veiviseren, også PDF-flyten med en falsk kortlager og en ekte bakgrunnstråd.
  - `test_office.py`: Word med ekte .docx-filer, laget i testen. Her ligger **kontrakttesten** mot docxreader (`test_docxreader_contract`): overskriftsnivåer og rå tabellceller.
  - `test_claude_import.py`: nøkkelen, PDF-oppdelingen, kortlageren med en falsk klient (forespørselen, advarsler og feilmeldinger) og rørledningen. **Ingen tester kaller API-et.**
  - `test_stats.py`: streak-tilfeller og `collect`.
  - `test_theme.py`: stilarket kan leses uten advarsler, alle bildene finnes, Retina-filene brukes riktig, og vinduet holder størrelsen. Fixturen `themed` legger temaet på og fjerner det etterpå. De andre GUI-testene kjører uten tema.
  - `test_gui.py`: klikker seg gjennom appen uten synlige vinduer. Fixturer:
    - `answer_dialogs` bytter ut `dialogs.ask` og `dialogs.warn`.
    - `edit_dialog_answers` bytter ut `EditCardDialog.exec`.
    - `spansk` gir en stokk med tre kort.
    - `answer_all` svarer til runden er ferdig.
- `.gitignore`: holder `.venv`, cache og `*.db` utenfor git.
- `design/`: bilder av de tre stilprøvene (A, B og C) fra 2026-12-15, med en README. Skriptet og de andre fontene ligger i git-historikken (commit `adf8a04`).
- `build/`: skjermbilder og annet som lages på nytt. Holdes utenfor git.

## Data
- Databasen ligger i `~/Library/Application Support/flashkort/flashkort.db` (Qts `AppDataLocation`). Ta kopi av den filen for å sikkerhetskopiere kortene. (2026-12-14: filen fantes ikke ennå, så appen var ikke tatt i bruk.)
- Miljøvariabelen `FLASHKORT_DB=/sti/til/fil.db` gir en annen databasefil, f.eks. for å prøve ting uten å røre de ekte kortene.
- Tabeller:
  - `decks`: id, name, created_at.
  - `cards`: id, deck_id, front, back, missed, created_at.
  - `reviews`: ett svar per rad med id, card_id, knew, first_in_round og reviewed_at (lokal tid som ISO-tekst).
  - `counters`: name og value. Foreløpig bare `cards_created`.
  - `imports`: én innlesing per rad, med id, kind (paste/file/url), method (`rules` eller modellnavnet), origin, title, input_tokens, output_tokens og created_at (lokal tid). `cards.import_id` peker hit (`ON DELETE SET NULL`), og er NULL for kort lagt til for hånd.
- Sletter du en stokk, slettes kortene i den (`ON DELETE CASCADE`). `reviews.card_id` blir da `NULL` (`ON DELETE SET NULL`), så svarhistorikken og streaken beholdes.
- Skjemaversjonen ligger i `PRAGMA user_version`, nå 4. Den nye versjonen er `len(MIGRATIONS)`. Migreringer:
  - 1: kortstokker og kort.
  - 2: `cards.missed` og `reviews`.
  - 3: `counters`. `cards_created` startet med antall kort som fantes da, siden tidligere slettede kort er ukjente.
  - 4: `imports` og `cards.import_id`.

## Kommandoer
- `uv run flashkort`: start appen.
- `uv run pytest`: kjør tester.
- `uv run ruff check .`: lint (oppsett i `[tool.ruff]` i `pyproject.toml`, linjelengde 120). CI kjører både ruff og pytest.
- `uv run python tools/draw_theme.py`: tegn grafikken til temaet på nytt (etter endringer i tegningene eller i `theme/art.py`).
- `uv run python tools/try_generator.py fil.pdf [--antall få|middels|mange] [--språk engelsk] [--ja]`: prøv Claude mot det ekte API-et. Det koster litt, så kjør det bare når brukeren ber om det.
- `uv run python tools/screenshots.py [--retina]`: skjermbilder til `build/skjermbilder/`. Med `QT_QPA_PLATFORM=cocoa` foran tegnes de på den ekte skjermen, med macOS sin tekstmotor.
- `uv sync`: installer avhengigheter. `uv add <pakke>`: legg til en avhengighet.
- Git: repo opprettet 2026-12-14, branch `main`. Remote `origin` er det **offentlige** GitHub-repoet `Halvorgb11/flashkort` (opprettet privat 2026-12-29, offentlig fra samme dag). GitHub Actions (`.github/workflows/ci.yml`) kjører ruff og pytest på Python 3.12 og 3.13 på Linux, med docxreader hentet til `../docxreader`. Push bare når brukeren ber om det, og sjekk først at ingen hemmeligheter eller personlige data er med. Commit-e-posten i repoet er GitHubs noreply-adresse (`git config user.email`), som i `docxreader`. Ikke bruk den private e-posten. `docxreader` er et **offentlig** repo: commit-meldinger der er på engelsk, og push bare når brukeren ber om det. Én commit per ferdige funksjon, med melding på norsk.

## Kjente fallgruver
- Qt-snarveier (Mellomrom, piltaster, R, B, Esc i `StudyView`) virker bare i det aktive vinduet. I tester må vinduet aktiveres med `activateWindow()` + `QTest.qWaitForWindowActive()`. Ellers ser det ut som om snarveiene ikke virker.
- Knappene i `StudyView` har `NoFocus`. Ellers ville Mellomrom trykket på knappen som har fokus, f.eks. «Tilbake», i stedet for å gå til neste kort.
- PySide sender signalets argumenter til slotten hvis den tar imot dem: `itemActivated` sender raden og `clicked` sender `checked`. Kobles et signal til en metode med valgfrie parametere (som `study_selected_deck(only_missed=False)`), havner argumentet der. Bruk `lambda: self.metode()`.
- Qt har ikke bokmålsoversettelse av standardknapper (bare `qtbase_nn.qm`). Bruk `dialogs.py` i stedet for `QMessageBox.question` og `QInputDialog.getText`, ellers blir knappene «Yes/No» og «OK/Cancel». `QMessageBox.warning` er greit, siden «OK» er likt på norsk.
- I `QDialog` blir den første knappen med `autoDefault` standardknapp, og den trykkes av Enter. I `DeckEditorDialog` har alle knappene `setAutoDefault(False)`, så Enter aldri kan trykke «Slett kortstokk…».
- Modale dialoger (`dialogs.ask`, `dialog.exec()`) blokkerer tester. Bytt dem ut med `monkeypatch`, se fixturene i `test_gui.py`.
- `sqlite3.executescript()` kjører hver setning for seg (autocommit), også inne i `with db:`. Migreringene pakkes derfor i `BEGIN; … COMMIT;` og rulles tilbake ved feil.
- `update_card` bruker `UPDATE … RETURNING` (krever SQLite 3.35 eller nyere, uv-Python har 3.53) og `fetchall()`, så spørringen kjøres helt ferdig før commit.
- Tid lagres som lokal tid fra Python (`datetime.now()`), ikke SQLites `CURRENT_TIMESTAMP` (UTC). Ellers ville øving like etter midnatt havnet på feil dag i streaken.
- Hold den nederste knappelinjen i `StudyView` smal. Blir den bredere enn vinduet, vokser hele vinduet. Hjelpeteksten har derfor egen linje.
- Korttekst vises med `Qt.TextFormat.PlainText`, så tegn som `<` og `&` vises som de er og ikke tolkes som HTML.
- `QFontDatabase.addApplicationFont` gir -1 (feil) med relativ sti. Bruk absolutt sti (`Path(...).resolve()`).
- Pikselfontene er skarpe bare når én fontpiksel blir et helt antall punkter. I Micro 5 er en fontpiksel 1/11 av fontstørrelsen (bruk 22, 33, 44, 55 eller 66 px), og i Jacquarda Bastarda 9 er den 1/13 (39 px). Bruk aldri `font-weight: bold` på pikselfonter, for Qt lager da en utsmurt fetversjon.
- Micro 5 mangler ✓ ✗ ← → ↵. Bruk pikselikonene (`check`, `cross`, `key_left`, `key_right`) og ¶ for linjeskift. «» finnes, men ser ut som << >>.
- Font-erfaringer fra stilprøvene:
  - I Pixelify Sans ligner 5 en S, og fonten blir uskarp i mange størrelser.
  - I Press Start 2P og Silkscreen ligner Ø en 0.
  - Micro 5, Jersey 10 og VT323 er lettleste. Jacquarda Bastarda 9 og Jacquard 12 (gammel håndskrift i piksler) passer til overskrifter.
- QSS `border-image` med `repeat` gjentar alt utenom hjørnene. Tilfeldige flekker i pikselgrafikken må derfor ligge i hjørnene, ellers blir de et prikkmønster.
- QSS `border-image` måler hjørnene i piksler i bildefilen, også når Qt selv henter `@2x`-filen på Retina. Da blir hjørnene halvparten så store, og naglene gjentas langs kanten. `style.nine_slice` velger derfor fil og mål selv ut fra skjermen. `background-image` og `image` (treet, streken, pila) virker med Qts egen `@2x`-henting.
- `@` i en `url()` uten anførselstegn gir «Could not parse application stylesheet». Bruk `url("...")`.
- `QIcon(fil)` tar bare med `@2x`-filen hvis appen startet på en Retina-skjerm. `theme.icon` legger derfor til begge filene selv.
- Stiler skrevet rett på widgetene (`setStyleSheet` i koden) overstyrer stilarket for appen. Gi widgeten et objektnavn eller en egenskap, og skriv stilen i `theme/style.py`. Når en egenskap endres mens appen kjører (f.eks. `warning` på streak-teksten), må widgeten få `style().unpolish(w)` og `style().polish(w)`, ellers leses ikke stilarket på nytt.
- Skjulte widgets teller ikke i et oppsett, men synlige gjør det, også før første runde. `StudyView` skjuler derfor tilstandsknappene i `__init__`. Ellers ville alle sju stått på én linje og gjort vinduet bredere enn 1100.
- `QTableWidget.itemChanged` sendes også når koden selv fyller tabellen. `ImportDialog._fill_table` bruker derfor `blockSignals(True)` mens den fyller, ellers ville hver rad utløst en ny rydding.
- Radhøyden i `QTableWidget` følger ikke fonten i stilarket. `DeckEditorDialog` setter den selv etter `ensurePolished()`.
- Wikipedia legger språklisten (200 lenker), «[rediger]» og fotnotetall inne i `<main>`. Derfor bruker `clean_html` `mw-content-text` og en liste med støyklasser i stedet for bare `<main>`. Testet mot en ekte side 2026-12-28: 2 519 ord ble 1 725.
- En pytest-fixture som importeres fra en annen testfil, gir F811 i ruff og er skjør. Felles fixturer skal ligge i `conftest.py`, og felles hjelpere i `tests/helpers.py`.
- `ThreadingHTTPServer.serve_forever()` sjekker bare hvert halve sekund om den skal stoppe. I tester må den få `poll_interval=0.02`, ellers bruker hver test et halvt sekund på å stenge serveren.
- docxreader er en redigerbar avhengighet. En endring der slår rett igjennom i flashkort, så kjør testene her etter endringer der. Kontrakttesten fanger det flashkort bruker.
- python-docx: `cell.merge(...)` slår sammen teksten i cellene. I tester må cellene flettes først og få tekst etterpå, ellers blir det «Dyr\nDyr».
- `anthropic` 2.x bruker `httpx2`. I tester lages API-feil med `httpx2.Request` og `httpx2.Response`, for eksempel `anthropic.RateLimitError("…", response=httpx2.Response(429, request=…), body=None)`.
- `messages.parse(output_format=…, output_config={"effort": "low"})` slår sammen skjemaet og effort i `output_config`, så begge kan sendes.
- PDF-er sendes som base64, som gjør dem omtrent en tredjedel større. Grensen er 32 MB per forespørsel, så en bit må være under ca. 24 MB.
- Haiku 5.5 koster fem ganger så mye over 100 000 tokens per forespørsel. Derfor høyst 20 sider per bit.
- En `QThread` som slettes mens den kjører, krasjer appen. `ImportDialog` legger tråden i `_running_threads` til den er ferdig, og kobler fra signalene hvis dialogen lukkes underveis.
- I `str.format`-uttrykk med tusenskille (`f"{n:,}"`): bytt bare kommaet i tallet, ikke i hele teksten, ellers forsvinner desimalkommaet i «1,50 kr».
- I `string.Template` må navnene være unike: `heading` var både en farge og en størrelse, og det ble `#f0c56apx`. Derfor brukes prefiksene `size_` og `nine_`.
- Bruk `QT_QPA_PLATFORM=offscreen` for å kjøre Qt uten synlige vinduer (tester og skjermbilder). Meldingen «This plugin does not support propagateSizeHints()» er ufarlig.

## Beslutninger
- 2026-12-14: Prosjektet ligger i `~/Dev/flashkort`. Python + Qt for grensesnittet.
- 2026-12-14: PySide6 fremfor PyQt6. PySide6 er Qt-selskapets egen binding (LGPL-lisens), og API-ene er nesten like.
- 2026-12-14: SQLite for lagring (foreslått av Claude, ingen innvendinger). Én fil, følger med Python, takler mange kort, og gjør det enkelt å legge til repetisjonsdata senere.
- 2026-12-14: Lokalt git-repo, ønsket av brukeren.
- 2026-12-14: All redigering av en kortstokk samles i én dialog («Rediger»), i stedet for mange knapper i hovedvinduet.
- 2026-12-14: «Kunne ikke»-merket bestemmes av første svar i runden (se Funksjoner). Alle svar lagres i `reviews`, også for senere repetisjonsalgoritme.
- 2026-12-27: Brukeren valgte stilprøve A, «Studerkammeret» (se Funksjoner). Vi blir i Qt Widgets med QSS.
- 2026-12-27: Grafikken tegnes av et skript og lagres som PNG i repoet, i stedet for å tegnes når appen starter. Appen starter da raskere, og bildene kan ses på og sammenlignes.
- 2026-12-27: Én kunstpiksel er 3 × 3 punkter (`SCALE`), også i fontene der det går (brødtekst 33 px). Små tekster (forklaringer og hjelpetekst) har 2 × 2.
- 2026-12-27: API-nøkkelen ligger i macOS-nøkkelringen, valgt av brukeren. Den hentes med `security`, uten en ekstra pakke.
- 2026-12-27: Innlesing av informasjon bygges etter `ROADMAP.md`.
  - PDF er viktigst, deretter Word.
  - Det er greit at tekst og PDF-er sendes til Claude.
  - Modellen er Claude Haiku 5.5 (`claude-haiku-5-5`) inntil videre, for å holde kostnaden nede. Bedre kortkvalitet kommer når prosjektet er ferdig.
- 2026-12-14: Statistikken er felles for alle kortstokker. «Antall kort totalt» ble tolket som både «Kort øvd» og «Kort i samlingen», så begge vises. Brukeren kan be om å fjerne den ene.

## Åpne spørsmål
- Utseende videre? Mulige neste steg: animasjon når kortet snus, lyd (krever `pyside6-addons` eller `afplay`), flere gjenstander på pulten, eller et eget appikon.
- **Innlesing (2026-12-28):** følg `ROADMAP.md`. Fase 0–4 er ferdige. Claude-delen er testet uten nett, men ikke prøvd mot det ekte API-et. Nøkkelen ligger i nøkkelringen (2026-12-28). Spør før et ekte kall, selv om det koster lite. Neste er fase 5: innboks, kommandolinje og Snarveier.
- Andre funksjoner? Kandidater: statistikk per kortstokk eller over tid (graf), flytte kort mellom stokker, slette kort midt i øvingen og repetisjonsalgoritme (SM-2/FSRS) basert på `reviews`. (Import fra CSV er med i roadmapen.)
