# flashkort

[![CI](https://github.com/Halvorgb11/flashkort/actions/workflows/ci.yml/badge.svg)](https://github.com/Halvorgb11/flashkort/actions/workflows/ci.yml)
[![Lisens: MIT](https://img.shields.io/badge/lisens-MIT-blue.svg)](LICENSE)

Flashkort-app for Mac i pikselstil. Du kan skrive kortene selv, eller la appen lage dem av PDF-er, Word-, PowerPoint- og Excel-filer, bilder og nettsider. Tabeller med to kolonner blir kort etter faste regler. Løpende tekst sendes til Claude, som foreslår kort. Du ser over forslagene før noe lagres, og alle data ligger lokalt på maskinen.

![Hovedvinduet med statistikk og kortstokker](docs/skjermbilder/hovedvindu.png)

<table>
  <tr>
    <td><img src="docs/skjermbilder/oving.png" alt="Øving: svaret på kortet vises"></td>
    <td><img src="docs/skjermbilder/les-inn-claude.png" alt="Les inn: kortforslag fra Claude laget av en PDF"></td>
  </tr>
  <tr>
    <td>Øving med «Kunne» og «Kunne ikke»</td>
    <td>Kortforslag fra en PDF, klare til gjennomgang</td>
  </tr>
</table>

## Funksjoner

- **Øving:** kortene kommer i tilfeldig rekkefølge, og kort du bommer på, kommer igjen senere i runden. Etterpå kan du øve bare på dem du bommet på.
- **Statistikk:** streak (dager på rad), lengste streak, kort øvd, kort laget og kort i samlingen.
- **Les inn:** lim inn en liste («hund – perro», CSV, Anki-eksport, `Q:` / `A:`), eller dra inn en fil eller skriv en nettadresse. Duplikater og tomme kort blir krysset bort.
- **Claude:** viser et anslag over kostnaden før noe sendes, og ingenting lagres før du har godkjent forslagene.

## Slik er den bygget

- **Python 3.12, Qt (PySide6) og SQLite**, med avhengighetene styrt av [uv](https://docs.astral.sh/uv/).
- **Logikken er skilt fra grensesnittet.** Lagring, øvingsrunder, statistikk og innlesing har ingen Qt-kode, så de kan testes uten vinduer.
- **190 tester.** GUI-testene klikker seg gjennom appen uten synlige vinduer. Ingen tester går ut på nettet eller kaller Claude. De bruker en lokal testserver og en falsk Claude-klient i stedet.
- **Claude Haiku 5.5** gir strukturert output, validert mot et Pydantic-skjema. Store PDF-er deles i biter på høyst 20 sider, og kallene går i en bakgrunnstråd som kan avbrytes.
- **Office-filer** leses med [docxreader](https://github.com/Halvorgb11/docxreader), et bibliotek jeg har skrevet selv.
- **All pikselgrafikken** tegnes av et skript (`tools/draw_theme.py`) med faste frø, så den blir lik hver gang. Temaet ble valgt blant tre stilprøver (se `design/`).
- **Databasen** oppgraderes med nummererte migreringer. Testene sjekker oppgradering fra eldre versjoner, og at en migrering som feiler, ikke endrer noe.

## Kom i gang

Appen er laget for macOS, fordi API-nøkkelen ligger i nøkkelringen. Testene kjører også på Linux i CI.

flashkort bruker [docxreader](https://github.com/Halvorgb11/docxreader) til Word, PowerPoint og Excel, som en lokal avhengighet i mappen ved siden av (`../docxreader`). Klon begge i samme mappe:

```sh
git clone https://github.com/Halvorgb11/docxreader.git
git clone https://github.com/Halvorgb11/flashkort.git
cd flashkort
uv run flashkort
```

1. Trykk **Ny kortstokk** og gi den et navn.
2. Skriv inn forside og bakside, og trykk **Legg til** (eller Cmd+Enter). Dialogen holdes åpen, så du kan legge inn flere kort.
3. Velg en kortstokk og trykk **Øv** (eller dobbeltklikk). **Mellomrom** viser svaret. Svar så **← Kunne ikke** eller **→ Kunne**. Kort du ikke kunne, kommer igjen senere i runden. **R** retter kortet som vises, og **Esc** tar deg tilbake.
4. Etter runden kan du øve på **de du bommet på** (B). Fra listen kan du når som helst øve på kortene som er merket **kunne ikke**.
5. Med **Rediger** kan du endre navn på kortstokken, rette eller slette kort, eller slette hele stokken.
6. Med **Les inn …** lager du mange kort på én gang. Lim inn en liste, for eksempel «hund – perro» på hver linje, CSV, en Anki-eksport eller `Q:` / `A:`. Se så over forslagene og legg dem i en kortstokk, eller i en ny. Kort som finnes fra før, er krysset bort.
7. Velg eller dra inn en fil i «Les inn» (eller rett i hovedvinduet): **PDF**, **Word**, **PowerPoint**, **Excel**, en tekstfil (.txt, .md, .csv) eller et **bilde**. Du kan også skrive en **nettadresse** og trykke «Hent». **Cmd+Shift+V** i hovedvinduet limer inn det som ligger på utklippstavlen. Tabeller med to kolonner, for eksempel gloselister, blir kort uten nett. Ellers lager Claude kortforslag av teksten. Det samme gjelder notater du limer inn, hvis du velger «Lag kort med: Claude». Du ser et anslag over kostnaden før noe sendes. Med Claude Haiku 5.5 koster en vanlig PDF noen øre.

### API-nøkkel til Claude

PDF og kortforslag krever en API-nøkkel fra [console.anthropic.com](https://console.anthropic.com). Legg den i macOS-nøkkelringen ved å skrive dette i Terminal. Du blir spurt om nøkkelen, så den ikke havner i historikken.

```sh
security add-generic-password -s flashkort -a anthropic-api-key -w
```

Øverst ser du streak (dager på rad du har øvd), lengste streak, kort øvd, kort laget og kort i samlingen.

Kortene lagres i `~/Library/Application Support/flashkort/flashkort.db`.

## Utseende

Appen har en varm 8-bit-stil, temaet «Studerkammeret». Kortene er pergamentark på en pult i valnøtt, med messingknapper, pikselfonter og et lys, bøker og et blekkhus på pulten. Den røde knappen er alltid hovedvalget, altså det Mellomrom eller → gjør.

Fargene og målene står i `src/flashkort/theme/art.py`, og stilarket i `theme/style.py`. Har du endret tegningene eller fargene, tegner du grafikken på nytt slik:

```sh
uv run python tools/draw_theme.py
```

Skjermbilder av alle skjermene og dialogene, med eksempeldata (havner i `build/skjermbilder/`). Bildene øverst er laget slik, med `--retina`:

```sh
uv run python tools/screenshots.py            # vanlig skjerm
uv run python tools/screenshots.py --retina   # Retina
```

## Tester

```sh
uv run pytest        # alle testene, uten nett og uten synlige vinduer
uv run ruff check .  # lint
```

GitHub Actions kjører begge på Python 3.12 og 3.13 ved hver push og pull request.

## Lisens

[MIT](LICENSE). Fontene Micro 5 og Jacquarda Bastarda 9 er fra Google Fonts, under SIL Open Font License (lisensene ligger i `src/flashkort/theme/fonts/`).
