# flashkort

Privat flashkort-app med Qt-grensesnitt. Kjører lokalt, og alle data lagres på maskinen.

## Kom i gang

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

Skjermbilder av alle skjermene og dialogene, med eksempeldata (havner i `build/skjermbilder/`):

```sh
uv run python tools/screenshots.py            # vanlig skjerm
uv run python tools/screenshots.py --retina   # Retina
```

Fontene Micro 5 og Jacquarda Bastarda 9 er fra Google Fonts, under SIL Open Font License (se `theme/fonts/`).

## Tester

```sh
uv run pytest
```
