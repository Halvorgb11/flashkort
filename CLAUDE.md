# flashkort

## Om prosjektet
Privat flashkort-app som kjører lokalt på Mac-en. Python med Qt-grensesnitt. Bare til eget bruk: ingen sky, ingen brukerkontoer, alle data lagres lokalt.

**Status (2026-12-14):** du kan lage, redigere og slette kortstokker og kort, og øve med «Kunne / Kunne ikke». Du kan også øve bare på kortene du bommet på, rette kort midt i en runde og se statistikk (streak, kort øvd, kort laget). 77 tester går gjennom.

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
- Ikke laget ennå: flytte kort til en annen stokk, slette kort midt i en runde, søk, statistikk per kortstokk, og repetisjon over flere dager (SM-2/FSRS).

## Mappestruktur
- `CLAUDE.md`: denne filen, prosjektkontekst for Claude.
- `README.md`: kort brukerveiledning.
- `pyproject.toml` / `uv.lock` / `.python-version`: Python-prosjektet. Kommandoen `flashkort` peker på `flashkort.app:main`.
- `src/flashkort/`
  - `app.py`: oppstart (`main`, `default_db_path`). Lager `QApplication`, åpner databasen og viser hovedvinduet.
  - `storage.py`: all databasekode.
    - `MIGRATIONS` og `SCHEMA_VERSION`.
    - `Storage` med metoder for kortstokker (`create_deck`, `decks`, `rename_deck`, `delete_deck`), kort (`add_card`, `cards(deck_id, only_missed)`, `update_card`, `delete_card`), svar (`record_answer`) og statistikk (`study_days`, `cards_practiced`, `cards_created`, `card_count`).
    - Dataklassene `Deck` (med `missed_count`) og `Card` (med `missed`), og feilen `DeckNameTaken`.
    - Ugyldig input eller id som ikke finnes gir `ValueError`.
  - `session.py`: `StudySession`, én øvingsrunde som en kø. Har `current`, `answer(knew)`, `done`, `total`, `known`, `missed_count`, `missed_cards()`, `first_try_count`, `current_was_missed` og `replace_card`. Uten Qt.
  - `stats.py`: `Stats`, `streaks(days, today)` og `collect(storage, today)`. Uten Qt.
  - `main_window.py`: `MainWindow`, med to sider i en `QStackedWidget`: statistikk og kortstokkliste på den ene, `StudyView` på den andre. `refresh_decks` oppdaterer også statistikken.
  - `stats_bar.py`: `StatsBar`, de fem statistikkflisene.
  - `study_view.py`: `StudyView(storage)`, øvingsvisningen med tre tilstander (spørsmål, svar, ferdig). Lagrer hvert svar. Sender signalet `finished` når du vil tilbake.
  - `add_card_dialog.py`: `AddCardDialog`.
  - `edit_card_dialog.py`: `EditCardDialog`, for å rette ett kort (brukes midt i øvingen). `dialog.card` er det lagrede kortet etter «Lagre».
  - `deck_editor_dialog.py`: `DeckEditorDialog`, der du endrer navn, redigerer og sletter kort og sletter stokken. `deck_deleted` forteller hovedvinduet om stokken ble slettet.
  - `dialogs.py`: spørsmålsbokser med norske knapper: `ask`, `confirm_delete` og `ask_text`.
  - `__init__.py`: bare en docstring. Importerer ikke Qt, så tester av lagringen slipper å laste Qt.
- `tests/`:
  - `test_storage.py`, inkludert migreringer og oppgradering fra versjon 1.
  - `test_session.py`.
  - `test_stats.py`: streak-tilfeller og `collect`.
  - `test_gui.py`: klikker seg gjennom appen uten synlige vinduer. Fixturer:
    - `answer_dialogs` bytter ut `dialogs.ask` og `QMessageBox.warning`.
    - `edit_dialog_answers` bytter ut `EditCardDialog.exec`.
    - `spansk` gir en stokk med tre kort.
    - `answer_all` svarer til runden er ferdig.
- `.gitignore`: holder `.venv`, cache og `*.db` utenfor git.
- `design/`: stilprøver for et pikselert utseende. Ikke en del av appen, og ikke committet ennå.
  - `stilprover.py` legger temaene A, B og C på den ekte appen med eksempeldata, og lagrer skjermbilder i `design/stilprover/`: `oversikt.png`, og `<tema>_hovedvindu.png` og `<tema>_oving.png` per tema.
  - All pikselgrafikk (tre, papir, knapper, gjenstander) tegnes i koden og forstørres med `SCALE` = 3.
  - `design/fonts/`: pikselfonter fra Google Fonts, med lisensene som `OFL-*.txt` (SIL Open Font License).

## Data
- Databasen ligger i `~/Library/Application Support/flashkort/flashkort.db` (Qts `AppDataLocation`). Ta kopi av den filen for å sikkerhetskopiere kortene. (2026-12-14: filen fantes ikke ennå, så appen var ikke tatt i bruk.)
- Miljøvariabelen `FLASHKORT_DB=/sti/til/fil.db` gir en annen databasefil, f.eks. for å prøve ting uten å røre de ekte kortene.
- Tabeller:
  - `decks`: id, name, created_at.
  - `cards`: id, deck_id, front, back, missed, created_at.
  - `reviews`: ett svar per rad med id, card_id, knew, first_in_round og reviewed_at (lokal tid som ISO-tekst).
  - `counters`: name og value. Foreløpig bare `cards_created`.
- Sletter du en stokk, slettes kortene i den (`ON DELETE CASCADE`). `reviews.card_id` blir da `NULL` (`ON DELETE SET NULL`), så svarhistorikken og streaken beholdes.
- Skjemaversjonen ligger i `PRAGMA user_version`, nå 3. Den nye versjonen er `len(MIGRATIONS)`. Migreringer:
  - 1: kortstokker og kort.
  - 2: `cards.missed` og `reviews`.
  - 3: `counters`. `cards_created` startet med antall kort som fantes da, siden tidligere slettede kort er ukjente.

## Kommandoer
- `uv run flashkort`: start appen.
- `uv run pytest`: kjør tester.
- `uv run python design/stilprover.py`: lag stilprøvene på nytt.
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
- Pikselfontene har æøå, men ingen har ✓ eller ✗, og bare Press Start 2P har ← og →. Bruk pikselikoner eller `<` og `>`.
- Font-erfaringer:
  - I Pixelify Sans ligner 5 en S, og fonten blir uskarp i mange størrelser.
  - I Press Start 2P og Silkscreen ligner Ø en 0.
  - Micro 5, Jersey 10 og VT323 er lettleste. Jacquarda Bastarda 9 og Jacquard 12 (gammel håndskrift i piksler) passer til overskrifter.
- QSS `border-image` med `repeat` gjentar alt utenom hjørnene. Tilfeldige flekker i pikselgrafikken må derfor ligge i hjørnene, ellers blir de et prikkmønster.
- Stiler skrevet rett på widgetene (`setStyleSheet` i koden, f.eks. grå tekst i `StatsBar` og `StudyView`) overstyrer stilarket for appen. Et tema må flytte dem til stilarket.
- Bruk `QT_QPA_PLATFORM=offscreen` for å kjøre Qt uten synlige vinduer (tester og skjermbilder). Meldingen «This plugin does not support propagateSizeHints()» er ufarlig.

## Beslutninger
- 2026-12-14: Prosjektet ligger i `~/Dev/flashkort`. Python + Qt for grensesnittet.
- 2026-12-14: PySide6 fremfor PyQt6. PySide6 er Qt-selskapets egen binding (LGPL-lisens), og API-ene er nesten like.
- 2026-12-14: SQLite for lagring (foreslått av Claude, ingen innvendinger). Én fil, følger med Python, takler mange kort, og gjør det enkelt å legge til repetisjonsdata senere.
- 2026-12-14: Lokalt git-repo, ønsket av brukeren.
- 2026-12-14: All redigering av en kortstokk samles i én dialog («Rediger»), i stedet for mange knapper i hovedvinduet.
- 2026-12-14: «Kunne ikke»-merket bestemmes av første svar i runden (se Funksjoner). Alle svar lagres i `reviews`, også for senere repetisjonsalgoritme.
- 2026-12-14: Statistikken er felles for alle kortstokker. «Antall kort totalt» ble tolket som både «Kort øvd» og «Kort i samlingen», så begge vises. Brukeren kan be om å fjerne den ene.

## Åpne spørsmål
- **Utseende (2026-12-15):** brukeren vil ha en varm 8-bit-stil. Flashkortene skal være papirark på en pult i mørkt tre, med en rustikk, antikk og gammeldags forskerstemning, og alle knapper pikselert og i samme tema. Tre stilprøver er laget i `design/`, og brukeren har ikke valgt ennå:
  - **A, Studerkammeret:** valnøtt, pergament og messingknapper. Fontene er Micro 5 og Jacquarda Bastarda 9.
  - **B, Kartoteket:** mahogni, arkivkort og etikettholdere. Fonten er VT323.
  - **C, Feltdagboka:** mørk eik, dagboksider og lærknapper med søm. Fontene er Jersey 10 og Jacquard 12.
  - Planen er å bli i Qt Widgets med stilark (QSS) og pikselgrafikk, ikke bytte verktøy.
- GitHub? I så fall som **privat** repo.
- Neste funksjoner? Kandidater: statistikk per kortstokk eller over tid (graf), flytte kort mellom stokker, slette kort midt i øvingen, repetisjonsalgoritme (SM-2/FSRS) basert på `reviews`, import fra CSV.
