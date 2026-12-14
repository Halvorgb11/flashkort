# flashkort

## Om prosjektet
Privat flashkort-app som kjører lokalt på Mac-en. Python med Qt-grensesnitt. Bare til eget bruk: ingen sky, ingen brukerkontoer, alle data lagres lokalt.

**Status (2026-12-14):** første versjon virker. Du kan lage kortstokker, legge til kort og øve. 20 tester går gjennom.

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
Første versjon (ønsket av brukeren 2026-12-14): enkel flashkortøving, lage nye kortstokker og legge kort til i eksisterende stokker.
- **Kortstokkliste:** navn og antall kort. Knappene «Ny kortstokk», «Legg til kort» og «Øv». Dobbeltklikk eller Enter på en stokk starter øving.
- **Ny kortstokk:** du skriver inn navnet, og så åpnes «Legg til kort» med en gang. Navn er unike uten hensyn til store og små bokstaver (gjelder bare a–z, ikke æøå).
- **Legg til kort:** dialogen holdes åpen, så du kan legge inn mange kort på rad. Du velger kortstokk, forside og bakside, som begge kan ha flere linjer. Tab hopper mellom feltene, og Cmd+Enter legger til kortet.
- **Øving:** kortene i tilfeldig rekkefølge, ett om gangen. Først vises forsiden, så svaret, så neste kort. «Kort 3 av 10» øverst. Etter siste kort kan du trykke «Øv igjen». Tastatur: Mellomrom = vis svar / neste, Esc = tilbake.
- Ikke laget ennå: redigere eller slette kort og kortstokker, og at kort du ikke kunne kommer igjen.

## Mappestruktur
- `CLAUDE.md`: denne filen, prosjektkontekst for Claude.
- `README.md`: kort brukerveiledning.
- `pyproject.toml` / `uv.lock` / `.python-version`: Python-prosjektet. Kommandoen `flashkort` peker på `flashkort.app:main`.
- `src/flashkort/`
  - `app.py`: oppstart (`main`, `default_db_path`). Lager `QApplication`, åpner databasen og viser hovedvinduet.
  - `storage.py`: all databasekode. `Storage` (`create_deck`, `decks`, `add_card`, `cards`, `close`), dataklassene `Deck` og `Card`, og feilen `DeckNameTaken`.
  - `session.py`: `StudySession`, én øvingsrunde (stokking, `current`, `next`, `position`/`total`, `done`). Uten Qt.
  - `main_window.py`: `MainWindow`, med to sider i en `QStackedWidget`: kortstokklisten og `StudyView`.
  - `study_view.py`: `StudyView`, øvingsvisningen. Sender signalet `finished` når du vil tilbake.
  - `add_card_dialog.py`: `AddCardDialog`.
  - `__init__.py`: bare en docstring. Importerer ikke Qt, så tester av lagringen slipper å laste Qt.
- `tests/`: `test_storage.py`, `test_session.py`, og `test_gui.py` (røyktester som klikker seg gjennom appen uten synlige vinduer).

## Data
- Databasen ligger i `~/Library/Application Support/flashkort/flashkort.db` (Qts `AppDataLocation`). Ta kopi av den filen for å sikkerhetskopiere kortene.
- Miljøvariabelen `FLASHKORT_DB=/sti/til/fil.db` gir en annen databasefil, f.eks. for å prøve ting uten å røre de ekte kortene.
- Tabellene er `decks` (id, name, created_at) og `cards` (id, deck_id, front, back, created_at). Sletter du en stokk, slettes kortene i den også (`ON DELETE CASCADE`).
- Skjemaversjonen ligger i `PRAGMA user_version` (nå 1, `SCHEMA_VERSION` i `storage.py`). Endres tabellene, øker vi tallet og skriver oppgraderingskode i `_create_tables`, så eksisterende kort ikke går tapt.

## Kommandoer
- `uv run flashkort`: start appen.
- `uv run pytest`: kjør tester.
- `uv sync`: installer avhengigheter. `uv add <pakke>`: legg til en avhengighet.

## Kjente fallgruver
- Qt-snarveier (Mellomrom/Esc i `StudyView`) virker bare i det aktive vinduet. I tester må vinduet aktiveres med `activateWindow()` + `QTest.qWaitForWindowActive()`. Ellers ser det ut som om snarveiene ikke virker.
- Knappene i `StudyView` har `NoFocus`. Ellers ville Mellomrom trykket på knappen som har fokus, f.eks. «Tilbake», i stedet for å gå til neste kort.
- Korttekst vises med `Qt.TextFormat.PlainText`, så tegn som `<` og `&` vises som de er og ikke tolkes som HTML.
- Bruk `QT_QPA_PLATFORM=offscreen` for å kjøre Qt uten synlige vinduer (tester og skjermbilder). Meldingen «This plugin does not support propagateSizeHints()» er ufarlig.

## Beslutninger
- 2026-12-14: Prosjektet ligger i `~/Dev/flashkort`. Python + Qt for grensesnittet.
- 2026-12-14: PySide6 fremfor PyQt6. PySide6 er Qt-selskapets egen binding (LGPL-lisens), og API-ene er nesten like.
- 2026-12-14: SQLite for lagring (foreslått av Claude, ingen innvendinger). Én fil, følger med Python, takler mange kort, og gjør det enkelt å legge til repetisjonsdata senere.

## Åpne spørsmål
- Git: lokalt repo? Eventuelt GitHub, og da **privat** repo.
- Neste funksjoner? Kandidater: redigere/slette kort og stokker, «Kunne / Kunne ikke» med repetisjon av kort du bommet på, repetisjonsalgoritme (SM-2/FSRS), import fra CSV.
