# flashkort

## Om prosjektet
Privat flashkort-app som kjører lokalt på Mac-en. Python med Qt-grensesnitt. Bare til eget bruk: ingen sky, ingen brukerkontoer, alle data lagres lokalt. Unntak (2026-12-27): når brukeren ber om kortforslag, sendes PDF-en eller teksten til Claude API (se `ROADMAP.md`).

**Status (2026-12-27):** du kan lage, redigere og slette kortstokker og kort, og øve med «Kunne / Kunne ikke». Du kan også øve bare på kortene du bommet på, rette kort midt i en runde og se statistikk (streak, kort øvd, kort laget). Appen har et pikselert tema, «Studerkammeret». Med «Les inn» kan du lime inn lister og lage mange kort på én gang (fase 0 og 1 i `ROADMAP.md`). 124 tester går gjennom.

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
  - Hver innlesing lagres i `imports`. PDF (med Claude) og Word kommer i fase 2 og 3.
- Ikke laget ennå: flytte kort til en annen stokk, slette kort midt i en runde, søk, statistikk per kortstokk, og repetisjon over flere dager (SM-2/FSRS).

## Mappestruktur
- `CLAUDE.md`: denne filen, prosjektkontekst for Claude.
- `README.md`: kort brukerveiledning.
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
    - `model.py`: `Document` (det en kilde blir til), `CardDraft` (et kortforslag med `status` og `keep`) og `Status`.
    - `cleanup.py`: `normalize`, `key` og `clean(drafts, existing_fronts)`. Duplikat = samme forside (`casefold`, så også æøå) som et kort i kortstokken.
    - `parsers.py`: `parse(text, fmt, separator) -> ParseResult` (forslag, format, skilletegn, `describe()`). `Format` er AUTO, LINES, BLOCKS og QA. Gjetting: Q/A hvis de fleste linjene er merket, ellers skilletegnet som finnes i minst 60 % av linjene, ellers blokker (minst to, skilt av tomme linjer).
    - `pipeline.py`: `save(storage, drafts, source, deck_id | new_deck_name)`. Lagrer forslagene som er huket av, og sletter en ny kortstokk igjen hvis lagringen feiler.
  - `import_dialog.py`: `ImportDialog(storage, selected_deck_id)`, veiviseren «Les inn» med to sider (kilde og gjennomgang). `self.drafts` er listen med forslag, og ryddes på nytt (`_reclean`) etter hver endring, men avkrysningen beholdes der statusen er den samme. `saved_deck` forteller hovedvinduet hvor kortene havnet.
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
  - `screenshots.py`: skjermbilder av alle skjermene og dialogene med eksempeldata, lagret i `build/skjermbilder/`.
- `tests/`:
  - `conftest.py`: `qapp`-fixturen og `QT_QPA_PLATFORM=offscreen`.
  - `test_storage.py`, inkludert migreringer og oppgradering fra versjon 1.
  - `test_session.py`.
  - `test_importing.py`: rydding og lagring i «Les inn».
  - `test_parsers.py`: formatene og gjettingen.
  - `test_import_dialog.py`: veiviseren.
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
- `uv run python tools/draw_theme.py`: tegn grafikken til temaet på nytt (etter endringer i tegningene eller i `theme/art.py`).
- `uv run python tools/screenshots.py [--retina]`: skjermbilder til `build/skjermbilder/`. Med `QT_QPA_PLATFORM=cocoa` foran tegnes de på den ekte skjermen, med macOS sin tekstmotor.
- `uv sync`: installer avhengigheter. `uv add <pakke>`: legg til en avhengighet.
- Git: lokalt repo (opprettet 2026-12-14), branch `main`, ingen remote. Commit-e-posten i repoet er GitHubs noreply-adresse (`git config user.email`), som i `docxreader`. Ikke bruk den private e-posten. Én commit per ferdige funksjon, med melding på norsk.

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
- 2026-12-27: Innlesing av informasjon bygges etter `ROADMAP.md`.
  - PDF er viktigst, deretter Word.
  - Det er greit at tekst og PDF-er sendes til Claude.
  - Modellen er Claude Haiku 5.5 (`claude-haiku-5-5`) inntil videre, for å holde kostnaden nede. Bedre kortkvalitet kommer når prosjektet er ferdig.
- 2026-12-14: Statistikken er felles for alle kortstokker. «Antall kort totalt» ble tolket som både «Kort øvd» og «Kort i samlingen», så begge vises. Brukeren kan be om å fjerne den ene.

## Åpne spørsmål
- Utseende videre? Mulige neste steg: animasjon når kortet snus, lyd (krever `pyside6-addons` eller `afplay`), flere gjenstander på pulten, eller et eget appikon.
- GitHub? I så fall som **privat** repo.
- **Innlesing (2026-12-27):** følg `ROADMAP.md`. Fase 0 og 1 er ferdige, og alle beslutningene er tatt. Neste er fase 2, PDF med Claude Haiku 5.5. docxreader gjenbrukes til Word etter små endringer der (beslutning 5 i roadmapen), og endringene gjøres først i fase 3.
- Andre funksjoner? Kandidater: statistikk per kortstokk eller over tid (graf), flytte kort mellom stokker, slette kort midt i øvingen og repetisjonsalgoritme (SM-2/FSRS) basert på `reviews`. (Import fra CSV er med i roadmapen.)
