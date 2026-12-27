# Roadmap: les inn informasjon og lag kort

Laget 2026-12-27. Ingenting her er bygget ennå. Beslutningene som må tas før vi starter, står nederst.

## Mål

Én arbeidsflyt, **«Les inn»**:

1. Du velger en kilde: limt inn tekst, en fil, en nettside eller utklippstavlen.
2. Appen lager kortforslag.
3. Du ser over forslagene, retter og fjerner.
4. Kortene legges i en kortstokk du velger, eller i en ny stokk som opprettes.

**Ingenting lagres før du har godkjent forslagene.** Strukturert innhold, som «hund – perro»-lister og tabeller med to kolonner, blir til kort med faste regler, uten nett. Løpende tekst, som notater, artikler, PDF-er og lysbilder, kan sendes til Claude. Det skjer bare når du trykker på knappen for det.

## Rørledningen

```
 Kilde          Tekst          Kortforslag        Rydding           Gjennomgang          Lagring
 ─────          ─────          ───────────        ───────           ───────────          ───────
 limt inn  ──►  Document  ──►  regler        ──►  duplikater   ──►  du huker av,    ──►  valgt eller
 fil, URL       (tittel,       eller Claude       tomme sider       retter og velger     ny kortstokk,
 utklipp         tekst)        (CardDraft)        for lange         kortstokk            én transaksjon
```

| Steg | Inn | Ut | Modul |
|---|---|---|---|
| Kilde | sti, URL, tekst | `Document` (tittel, tekst eller fil, opphav) | `importing/sources.py` |
| Kortforslag (regler) | `Document` | `list[CardDraft]` | `importing/parsers.py` |
| Kortforslag (Claude) | `Document` + valg (antall, språk, fokus) | `list[CardDraft]` + forslag til navn på kortstokken | `importing/generator.py` |
| Rydding | forslag + kortene i målstokken | forslag med status: ny, finnes allerede, ugyldig | `importing/cleanup.py` |
| Gjennomgang | forslag | godkjente kort + valgt eller nytt navn på kortstokk | `import_dialog.py` (Qt) |
| Lagring | godkjente kort | kort i databasen + en rad i `imports` | `Storage.add_cards` |

### Kodestruktur

Pipelinen ligger uten Qt, akkurat som `storage.py`, så hele den kan testes uten grensesnitt og uten nett:

```
src/flashkort/importing/
  model.py      Document, CardDraft (front, back, source_excerpt, status, keep), ImportPlan
  sources.py    tekst, utklipp, filer og URL-er → Document
  parsers.py    regelbaserte formater → CardDraft
  generator.py  Claude → CardDraft (bak et lite grensesnitt, så testene kan bruke en falsk generator)
  cleanup.py    normalisering, duplikater, lengdegrenser
  pipeline.py   run(document, method) → ImportPlan, og save(plan, deck)
src/flashkort/import_dialog.py   veiviseren i appen
src/flashkort/cli.py             `flashkort import …` (fase 5)
```

### Databasen

- **Migrering 4** (fase 0):
  - Ny tabell `imports` med kolonnene `id`, `kind` (paste/file/url), `origin` (filsti eller URL), `title`, `method` (regler eller Claude + modell), `input_tokens`, `output_tokens` og `created_at`.
  - Ny kolonne `cards.import_id`, som peker til `imports(id)` med `ON DELETE SET NULL`.
  - Da kan du senere se hvor et kort kom fra, og angre en hel import.
- **Migrering 5** (fase 5): tabellen `drafts` for forslag som venter på gjennomgang (innboksen).
- **`Storage.add_cards(deck_id, cards, import_id)`** lagrer alle kortene i én transaksjon og øker `cards_created` med antallet.
- Som alltid får hver migrering en test for oppgradering fra forrige versjon.

---

## Fasene

Hver fase gir noe som kan brukes, og bygges i små commits med tester, som før.

### Fase 0: Grunnmur (liten)
- `model.py` og `cleanup.py`. Rydding betyr å fjerne mellomrom foran og bak, slå sammen doble mellomrom og finne duplikater uten hensyn til store og små bokstaver, både mot stokken og innad i importen.
- Migrering 4 og `Storage.add_cards`.
- **Ferdig når:** testene viser at duplikater oppdages, at en lagring som feiler halvveis rulles tilbake, og at «Kort laget» øker riktig.

### Fase 1: Lim inn tekst med fast format (middels), første nyttige versjon
Ingen nye pakker og ingen nett.
- **Formatene appen gjenkjenner:**
  - én linje per kort, med tabulator, `–`, `-`, `=`, `;` eller `:` mellom forside og bakside (skilletegnet gjettes automatisk, men kan velges)
  - CSV/TSV
  - Anki-eksport (.txt)
  - Markdown med `Q:` / `A:` eller `**begrep**: forklaring`
  - blokker skilt med tom linje (første linje er forsiden, resten er baksiden), for kort med flere linjer
- **Veiviseren «Les inn…»** får en knapp i hovedvinduet:
  1. Lim inn tekst og velg format. Appen viser hvor mange kort den fant.
  2. Gå gjennom forslagene i en tabell med avkrysning, forside, bakside og status («Ny», «Finnes allerede», «Mangler bakside»). Alt kan rettes i tabellen.
  3. Velg kortstokk: en som finnes, eller «Ny kortstokk: …». Trykk så «Legg til 23 kort».
- Veiviseren bruker temaet som allerede finnes, med tabell, felt og knapper.
- **Ferdig når:** 50 limte linjer «hund – perro» blir 50 kort i «Spansk», og kort som finnes fra før er krysset bort. Hvert format har tester, og veiviseren har en GUI-test.

### Fase 2: Filer (middels)
- Du kan dra en fil inn i vinduet, eller trykke «Velg fil…».
- **.txt, .md, .csv og .tsv** går rett til reglene fra fase 1.
- **.docx, .pptx, .xlsx og .html** gjøres om til tekst med leserne fra `~/Dev/docxreader` (se beslutning 5).
  - Tabeller med to kolonner i Word og Excel blir kort direkte, uten Claude. Det gjelder for eksempel ordlister og gloselister.
  - Lysbilder (.pptx) er gode kilder til kort. Overskriften og punktene blir kortforslag med Claude i fase 3.
- **PDF og bilder** leses ikke lokalt. Claude leser dem direkte i fase 3, slik docxreader allerede gjør. Før fase 3 er ferdig, får du en beskjed om at de krever Claude.
- **Ferdig når:** en Word-tabell med to kolonner og et Excel-ark blir kort uten nett.

### Fase 3: Kortforslag med Claude (stor)
For løpende tekst: notater, kapitler, artikler, PDF-er og lysbilder.
- **Kallet:**
  - Ny avhengighet: `anthropic` (det offisielle SDK-et).
  - `client.messages.parse()` med strukturert output (Pydantic-skjema). Det gir en gyldig liste med `{forside, bakside, kildeutdrag}` og et forslag til navn på kortstokken, så vi slipper å tolke fritekst.
  - PDF og bilder sendes som innholdsblokker. Grensen er 32 MB og 600 sider.
- **Modell:** Claude Opus 5.5 som standard, for best kvalitet. Kortlaging er ikke tung tenking, så vi bruker lav `effort`. Du kan velge en billigere modell i innstillingene (se beslutning 3).
- **Hvordan kortene skal lages** (står i prompten):
  - Ett faktum per kort («minimum information principle»).
  - Ingen ja/nei-kort.
  - Nok sammenheng på forsiden til at spørsmålet ikke er tvetydig.
  - Kortene er på samme språk som kilden, med mindre du velger noe annet.
- **Valg i veiviseren:** antall kort (få / middels / mange), kortspråk og en valgfri fokusbeskrivelse, for eksempel «bare latinske navn» eller «årstall og hendelser».
- **Lange dokumenter** deles opp etter overskriftene. docxreader-blokkene har allerede overskriftsnivåer. Delene behandles én om gangen, med fremdriftslinje og «Avbryt».
- **Arbeidet kjører i en bakgrunnstråd**, så vinduet ikke fryser.
- **Kildeutdraget** vises i gjennomgangen, så du ser hva kortet bygger på og kan oppdage feil.
- **Kostnad:**
  - Før kjøringen vises et estimat, regnet ut med token-telling i API-et, for eksempel «ca. 1 kr».
  - Etterpå lagres det faktiske forbruket på importen.
- **Nøkkelen:** SDK-et finner den selv, enten fra `ANTHROPIC_API_KEY` eller fra `ant auth login`. Den lagres aldri i databasen eller i repoet. Senere kan den lagres i macOS-nøkkelringen.
- **Feil vises på norsk:** ingen nett, ingen nøkkel, for mange forespørsler, eller at Claude avslo.
- **Tester:** pytest kaller aldri API-et, men bruker en falsk generator. Et eget skript, `tools/try_generator.py`, kan kjøres mot det ekte API-et. Det koster noen øre, så det kjøres bare når du ber om det.
- **Ferdig når:** én side med forelesningsnotater blir 15–30 gode forslag på under ett minutt, med kildeutdrag.

### Fase 4: Nettsider og utklippstavlen (liten til middels)
- **URL:** appen henter siden, finner hovedteksten og bruker tittelen som forslag til navn på kortstokken. Den bruker HTML-leseren i docxreader, eller `trafilatura` hvis den ikke er god nok.
- **«Lim inn som kort»** (Cmd+Shift+V i hovedvinduet) åpner veiviseren med det som ligger på utklippstavlen. Tekst går til reglene eller til Claude, og bilder går til Claude.
- **Ferdig når:** en limt Wikipedia-lenke blir kortforslag.

### Fase 5: Automatikk med innboks og kommandolinje (middels)
- **Kommandolinje:** `flashkort import fil.docx --kortstokk "Biologi" [--claude] [--uten-gjennomgang]`.
  - Strukturerte formater kan lagres rett i kortstokken.
  - Forslag fra Claude havner alltid i innboksen først.
- **Innboksmappe:** filer du legger i `~/Flashkort/Innboks/`, leses når appen starter eller mens den kjører (`QFileSystemWatcher`). Forslagene havner i «Til gjennomgang» (tabellen `drafts`), og hovedvinduet viser «3 importer venter». Ferdige filer flyttes til `Innboks/Ferdig/`.
- **macOS Snarveier og Del-menyen:** en snarvei sender markert tekst eller en URL fra Safari, Notater og andre apper til kommandolinjen, og videre til innboksen.
- **Ferdig når:** du deler en nettside fra Safari, og forslagene venter neste gang du åpner appen.

### Senere (ideer, ikke planlagt)
- Luketekst-kort (cloze).
- Bilder på kort (krever en endring i databasen).
- «Angre import».
- Batch-API-et (halv pris) for store mengder som ikke haster.
- Lokal tekstgjenkjenning (OCR) med macOS Vision.
- Forslag til kortstokk ut fra innholdet.
- Oppdatere kort når kilden endres.
- Hente fra Apple Notater.

---

## Oversikt

| Fase | Hva du får | Nye pakker | Database | Størrelse |
|---|---|---|---|---|
| 0 | Batch-lagring, duplikatsjekk og importhistorikk | – | migrering 4 | liten |
| 1 | Lim inn lister og tabeller, med gjennomgang | – | – | middels |
| 2 | Filer: .txt, .md, .csv, .docx, .pptx, .xlsx | docxreader (se beslutning 5) | – | middels |
| 3 | Kortforslag fra løpende tekst, PDF og bilder | `anthropic` | (bruker `imports`) | stor |
| 4 | Nettsider og utklippstavlen | ev. `trafilatura` | – | liten–middels |
| 5 | Innboks, kommandolinje og Snarveier | – | migrering 5 | middels |

Fase 1 gir nytte alene, uten nett og uten kostnad. Fase 3 gir mest, men krever beslutning 2 og 3.

## Beslutninger før vi starter

1. **Hvilke kilder er viktigst?** Jeg anbefaler denne rekkefølgen: limt inn tekst, så .docx/.pptx/PDF, så nettsider. Bytt om hvis du for eksempel mest skal lage kort fra PDF-er.
2. **Skal løpende tekst sendes til Claude?**
   - Prosjektet har så langt hatt regelen «ingen sky». Kortene ville fortsatt bli lagret bare lokalt, men teksten du sender, går til Anthropic.
   - **Jeg anbefaler ja**, men bare når du trykker på knappen. Alt annet skal virke uten nett.
   - Alternativet er en lokal språkmodell, som er gratis og fungerer uten nett, men gir merkbart dårligere kort og er tung å installere.
3. **Hvilken modell?** Standarden blir Claude Opus 5.5, som gir best kvalitet.
   - Priser per million tokens:
     - Opus 5.5: $4 inn / $20 ut.
     - Sonnet 5.5: $2 / $10.
     - Haiku 5.5: $0,10 / $0,50.
   - Et kapittel på ti sider er rundt 7 000 tokens inn og 3 000 ut. Med Opus 5.5 koster det omtrent en krone.
   - Du bestemmer om du vil ha en billigere modell som standard.
4. **Alltid gjennomgang før lagring?** Jeg anbefaler ja i appen. Kommandolinjen kan lagre strukturerte formater direkte hvis du ber om det med `--uten-gjennomgang`.
5. **Hvordan skal docxreader-leserne gjenbrukes?** Pakken importerer LangChain i `__init__.py`, så den drar med seg LangChain i dag. Valgene er:
   - **A:** Legg den til som lokal avhengighet slik den er. Det er enklest, men LangChain og det den trenger følger med.
   - **B (anbefalt):** Gjør leserne i docxreader uavhengige av LangChain, og gjør LangChain til en valgfri ekstra. Da kan flashkort bruke den med `uv add --editable ../docxreader`, og begge prosjektene får de samme leserne.
   - **C:** Kopier de få leserne vi trenger inn i flashkort. Det går raskt, men da finnes de i to versjoner.
6. **Duplikater:** jeg anbefaler å vise dem i gjennomgangen, men krysset bort som standard.

## Risikoer

| Risiko | Tiltak |
|---|---|
| Claude lager feil eller dårlige kort | Kildeutdrag på hvert forslag, gjennomgang før lagring, og et lite testsett med tekster hvis vi justerer prompten |
| Kostnaden løper løpsk | Estimat før kjøring, forbruket lagres per import, og lav `effort` |
| Vinduet fryser under lange jobber | Bakgrunnstråd, fremdriftslinje og «Avbryt» |
| Dårlig tekst fra PDF (spalter, orddeling) | PDF-en sendes til Claude, som leser sidene selv, i stedet for at vi trekker ut teksten lokalt |
| Flere og tyngre avhengigheter | Hver fase legger til høyst én pakke. Appen skal fortsatt starte og virke uten nett |
| Pikselfonten mangler tegn (f.eks. gresk eller kinesisk) | Qt bruker da en reservefont. Det virker, men passer ikke helt til stilen |
