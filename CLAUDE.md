# flashkort

## Om prosjektet
Privat flashkort-app som kjører lokalt på Mac-en. Python med Qt-grensesnitt. Bare til eget bruk: ingen sky, ingen brukerkontoer, alle data lagres lokalt.

**Status (2026-12-14):** du kan lage, redigere og slette kortstokker og kort, og øve med «Kunne / Kunne ikke». 42 tester går gjennom.

## Arbeidsregler for Claude
- **Hold denne filen oppdatert.** Når noe viktig bestemmes eller endres (formål, funksjoner, stack, mappestruktur, kommandoer, konvensjoner, kjente fallgruver), oppdater relevant seksjon her i samme arbeidsøkt.
- Skriv kort og konkret. Dette er en referanse, ikke en logg. Fjern det som ikke lenger stemmer.
- Skriv datoer som ÅÅÅÅ-MM-DD, aldri «i går» eller «forrige uke».
- Kommuniser med brukeren på norsk. I koden: engelske navn på variabler og funksjoner, norske kommentarer, docstrings og tekster i grensesnittet (samme stil som `~/Dev/docxreader`).
- Bygg i små steg brukeren kan følge, og skriv lesbar, godt kommentert kode fremfor smarte snarveier.
- Hold `storage.py` og `session.py` fri for Qt, så de kan testes uten grensesnitt.

## Teknologi / stack
- Python 3.12, prosjekt og avhengigheter styres med `uv` (`pyproject.toml` + `uv.lock`). Systemets `python3` er 3.9 og brukes ikke.
- `pyside6-essentials` (6.12): Qt for Python. Bare grunnmodulene (QtCore, QtGui, QtWidgets, QtTest), mye mindre enn hele `pyside6`. Importeres som `PySide6`.
- SQLite via `sqlite3` i standardbiblioteket.
- `pytest` (dev) for tester.

## Funksjoner
Ønsket av brukeren 2026-12-14: enkel flashkortøving, lage kortstokker, legge til kort, «Kunne / Kunne ikke», og redigere kort og kortstokker.
- **Kortstokkliste:** navn og antall kort. Knappene «Ny kortstokk», «Legg til kort», «Rediger» og «Øv». Dobbeltklikk eller Enter på en stokk starter øving.
- **Ny kortstokk:** du skriver inn navnet, og så åpnes «Legg til kort» med en gang. Navn er unike uten hensyn til store og små bokstaver (gjelder bare a–z, ikke æøå).
- **Legg til kort:** dialogen holdes åpen, så du kan legge inn mange kort på rad. Du velger kortstokk, forside og bakside, som begge kan ha flere linjer. Tab hopper mellom feltene, og Cmd+Enter legger til kortet.
- **Øving:** kortene i tilfeldig rekkefølge, ett om gangen. Først vises forsiden. Etter «Vis svar» velger du «Kunne» eller «Kunne ikke». Kort du ikke kunne, legges bakerst i køen og kommer igjen, merket «Dette kortet bommet du på tidligere i runden». Runden er ferdig når du har kunnet alle kortene. Øverst står «Kunne: 3 av 10», og til slutt «Du kunne X av Y kort på første forsøk» og «Øv igjen». Tastatur: Mellomrom = vis svar (og øv igjen), ← = kunne ikke, → = kunne, Esc = tilbake.
- **Rediger** (én dialog per kortstokk): endre navn på stokken, tabell med alle kortene, og redigeringsfelt for kortet som er valgt. Der kan du lagre endringer (Cmd+Enter) og slette kortet. Nederst er «Slett kortstokk…», som også sletter alle kortene i stokken. Sletting må alltid bekreftes, og «Nei» er standardvalget. Bytter du kort eller lukker dialogen med ulagrede endringer, spør den om endringene skal lagres.
- Ikke laget ennå: flytte kort til en annen stokk, rette et kort midt i en øvingsrunde, søk, og repetisjon over flere dager.

## Mappestruktur
- `CLAUDE.md`: denne filen, prosjektkontekst for Claude.
- `README.md`: kort brukerveiledning.
- `pyproject.toml` / `uv.lock` / `.python-version`: Python-prosjektet. Kommandoen `flashkort` peker på `flashkort.app:main`.
- `src/flashkort/`
  - `app.py`: oppstart (`main`, `default_db_path`). Lager `QApplication`, åpner databasen og viser hovedvinduet.
  - `storage.py`: all databasekode. `Storage` med `create_deck`, `decks`, `rename_deck`, `delete_deck`, `add_card`, `cards`, `update_card`, `delete_card` og `close`. Dessuten dataklassene `Deck` og `Card` og feilen `DeckNameTaken`. Ugyldig input eller id som ikke finnes gir `ValueError`.
  - `session.py`: `StudySession`, én øvingsrunde som en kø. Har `current`, `answer(knew)`, `done`, `total`, `known`, `missed_count`, `first_try_count` og `current_was_missed`. Uten Qt.
  - `main_window.py`: `MainWindow`, med to sider i en `QStackedWidget`: kortstokklisten og `StudyView`.
  - `study_view.py`: `StudyView`, øvingsvisningen med tre tilstander (spørsmål, svar, ferdig). Sender signalet `finished` når du vil tilbake.
  - `add_card_dialog.py`: `AddCardDialog`.
  - `deck_editor_dialog.py`: `DeckEditorDialog`, der du endrer navn, redigerer og sletter kort og sletter stokken. `deck_deleted` forteller hovedvinduet om stokken ble slettet.
  - `__init__.py`: bare en docstring. Importerer ikke Qt, så tester av lagringen slipper å laste Qt.
- `tests/`: `test_storage.py`, `test_session.py`, og `test_gui.py` (klikker seg gjennom appen uten synlige vinduer). Fixturen `answer_dialogs` erstatter `QMessageBox.question` og `QMessageBox.warning` med et fast svar og husker titlene på spørsmålene.
- `.gitignore`: holder `.venv`, cache og `*.db` utenfor git.

## Data
- Databasen ligger i `~/Library/Application Support/flashkort/flashkort.db` (Qts `AppDataLocation`). Ta kopi av den filen for å sikkerhetskopiere kortene.
- Miljøvariabelen `FLASHKORT_DB=/sti/til/fil.db` gir en annen databasefil, f.eks. for å prøve ting uten å røre de ekte kortene.
- Tabellene er `decks` (id, name, created_at) og `cards` (id, deck_id, front, back, created_at). Sletter du en stokk, slettes kortene i den også (`ON DELETE CASCADE`).
- Skjemaversjonen ligger i `PRAGMA user_version` (nå 1, `SCHEMA_VERSION` i `storage.py`). Endres tabellene, øker vi tallet og skriver oppgraderingskode i `_create_tables`, så eksisterende kort ikke går tapt.

## Kommandoer
- `uv run flashkort`: start appen.
- `uv run pytest`: kjør tester.
- `uv sync`: installer avhengigheter. `uv add <pakke>`: legg til en avhengighet.
- Git: lokalt repo (opprettet 2026-12-14), branch `main`, ingen remote. Commit-e-posten i repoet er GitHubs noreply-adresse (`git config user.email`), som i `docxreader`. Ikke bruk den private e-posten. Én commit per ferdige funksjon, med melding på norsk.

## Kjente fallgruver
- Qt-snarveier (Mellomrom/Esc i `StudyView`) virker bare i det aktive vinduet. I tester må vinduet aktiveres med `activateWindow()` + `QTest.qWaitForWindowActive()`. Ellers ser det ut som om snarveiene ikke virker.
- Knappene i `StudyView` har `NoFocus`. Ellers ville Mellomrom trykket på knappen som har fokus, f.eks. «Tilbake», i stedet for å gå til neste kort.
- Korttekst vises med `Qt.TextFormat.PlainText`, så tegn som `<` og `&` vises som de er og ikke tolkes som HTML.
- I `QDialog` blir den første knappen med `autoDefault` standardknapp, og den trykkes av Enter. I `DeckEditorDialog` har alle knappene `setAutoDefault(False)`, så Enter aldri kan trykke «Slett kortstokk…».
- Modale dialoger (`QMessageBox`, `dialog.exec()`) blokkerer tester. Bytt dem ut med `monkeypatch`, se `answer_dialogs` og `test_delete_deck_from_main_window`.
- `update_card` bruker `UPDATE … RETURNING` (krever SQLite 3.35 eller nyere, uv-Python har 3.53) og `fetchall()`, så spørringen kjøres helt ferdig før commit.
- Bruk `QT_QPA_PLATFORM=offscreen` for å kjøre Qt uten synlige vinduer (tester og skjermbilder). Meldingen «This plugin does not support propagateSizeHints()» er ufarlig.

## Beslutninger
- 2026-12-14: Prosjektet ligger i `~/Dev/flashkort`. Python + Qt for grensesnittet.
- 2026-12-14: PySide6 fremfor PyQt6. PySide6 er Qt-selskapets egen binding (LGPL-lisens), og API-ene er nesten like.
- 2026-12-14: SQLite for lagring (foreslått av Claude, ingen innvendinger). Én fil, følger med Python, takler mange kort, og gjør det enkelt å legge til repetisjonsdata senere.
- 2026-12-14: Lokalt git-repo, ønsket av brukeren.
- 2026-12-14: «Kunne / Kunne ikke» gjelder bare den pågående runden. Ingenting om svarene lagres i databasen ennå.
- 2026-12-14: All redigering av en kortstokk samles i én dialog («Rediger»), i stedet for mange knapper i hovedvinduet.

## Åpne spørsmål
- GitHub? I så fall som **privat** repo.
- Neste funksjoner? Kandidater: øve bare på kortene du bommet på, rette et kort midt i øvingen, flytte kort mellom stokker, lagre svarhistorikk og repetisjonsalgoritme (SM-2/FSRS), import fra CSV.
