# Roadmap: les inn informasjon og lag kort

Laget 2026-12-27. Beslutningene er tatt (se nederst). Status per fase står i oversikten.

## Mål

Én arbeidsflyt, **«Les inn»**:

1. Du velger en kilde: limt inn tekst, en fil, en nettside eller utklippstavlen.
2. Appen lager kortforslag.
3. Du ser over forslagene, retter og fjerner.
4. Kortene legges i en kortstokk du velger, eller i en ny stokk som opprettes.

**Ingenting lagres før du har godkjent forslagene.** Strukturert innhold, som «hund – perro»-lister og tabeller med to kolonner, blir til kort med faste regler, uten nett. PDF-er og løpende tekst sendes til Claude (Haiku 5.5), og det skjer bare når du trykker på knappen for det.

**Prioritet (brukeren, 2026-12-27):** PDF først, deretter Word.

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

### Fase 1: Veiviseren og innliming (middels)
Veiviseren og gjennomgangstabellen trengs for alle kilder, også PDF. Derfor bygges de først, med innlimt tekst som første kilde. Ingen nye pakker og ingen nett.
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

### Fase 2: PDF med Claude (stor), viktigst for brukeren
- **Kallet:**
  - Ny avhengighet: `anthropic` (det offisielle SDK-et).
  - Strukturert output (`client.messages.parse()` med et Pydantic-skjema) gir en gyldig liste med `{forside, bakside, kildeutdrag}` og et forslag til navn på kortstokken. Haiku 5.5 støtter strukturert output (sjekket i API-dokumentasjonen).
  - PDF-en sendes som `document`-blokk (base64), og Claude leser både teksten og sidebildene. Grensen er 32 MB og 600 sider per forespørsel.
- **Modell: Claude Haiku 5.5** (`claude-haiku-5-5`), valgt av brukeren for å holde kostnaden nede til prosjektet er ferdig. Bedre kvalitet kan komme senere.
  - Modellnavnet står ett sted i koden, så det er lett å bytte.
  - Kortlaging trenger lite tenking, så vi bruker `effort: low`, eller slår tenkingen av (det er lov på Haiku 5.5 opp til `effort: high`).
- **Store PDF-er deles i sidebiter med `pypdf`:**
  - En side er 1 500–3 000 tokens (tekst + sidebilde), så biter på rundt 30 sider holder seg under grensen. Base64 gjør filen omtrent en tredjedel større, så en bit bør være under ca. 24 MB for å holde seg under grensen på 32 MB per forespørsel.
  - Hver bit må holde seg under 100 000 tokens. Over det koster Haiku 5.5 fem ganger så mye, $0,50 / $2,50 i stedet for $0,10 / $0,50 per million tokens.
  - Bitene behandles én om gangen, med fremdriftslinje og «Avbryt».
- **Hvordan kortene skal lages** (står i prompten):
  - Ett faktum per kort («minimum information principle»).
  - Ingen ja/nei-kort.
  - Nok sammenheng på forsiden til at spørsmålet ikke er tvetydig.
  - Kortene er på samme språk som kilden, med mindre du velger noe annet.
- **Valg i veiviseren:** antall kort (få / middels / mange), kortspråk og en valgfri fokusbeskrivelse, for eksempel «bare latinske navn» eller «kapittel 3».
- **Samme knapp for innlimt tekst:** «Lag kortforslag med Claude» virker også for løpende tekst du limer inn.
- **Arbeidet kjører i en bakgrunnstråd**, så vinduet ikke fryser.
- **Kildeutdraget og sidenummeret** vises i gjennomgangen, så du ser hva kortet bygger på.
- **Kostnad:**
  - Før kjøringen vises et estimat. Det regnes ut uten nett, med 3 000 tokens per side som er i øvre ende, så det trengs ikke et ekstra kall.
  - Med Haiku 5.5 koster en PDF på 20 sider noen få øre.
  - Etterpå lagres forbruket på importen.
- **Nøkkelen** ligger i macOS-nøkkelringen, valgt av brukeren, og hentes med `security find-generic-password`. Den lagres aldri i databasen eller i repoet.
- **Feil vises på norsk:** ingen nett, ingen nøkkel, for mange forespørsler, for stor fil, eller at Claude avslo (`stop_reason: "refusal"`, som ikke har noen automatisk reserve på Haiku 5.5).
- **Tester:** pytest kaller aldri API-et, men bruker en falsk generator. Et eget skript, `tools/try_generator.py`, kan kjøres mot det ekte API-et. Det koster noen øre, så det kjøres bare når brukeren ber om det.
- **Ferdig når:** en PDF med forelesningsnotater blir gode kortforslag med kildeutdrag, og du kan legge dem i en ny kortstokk med PDF-ens tittel som forslag til navn.

### Fase 3: Word (middels)
- Du kan dra en fil inn i vinduet, eller trykke «Velg fil…». PDF virker allerede fra fase 2.
- **.docx** gjøres om til tekst lokalt, fordi Claude API ikke leser Word-filer. Overskriftene beholdes, så lange dokumenter kan deles opp etter dem før de sendes til Claude.
- **Tabeller med to kolonner** blir kort direkte uten Claude, for eksempel ordlister og gloselister.
- Word leses med docxreader etter endringene i beslutning 5. Endringene i docxreader gjøres først i denne fasen.
- **Ferdig når:** et Word-dokument med overskrifter blir kortforslag, og en tabell med to kolonner blir kort uten nett.

### Fase 4: Andre filer, nettsider og utklippstavlen (middels)
- **Filer:** .txt, .md, .csv og .tsv går til reglene fra fase 1. .pptx og .xlsx kommer hvis leserne fra fase 3 gjør det enkelt. Bilder sendes til Claude.
- **URL:** appen henter siden, finner hovedteksten og bruker tittelen som forslag til navn på kortstokken.
- **«Lim inn som kort»** (Cmd+Shift+V i hovedvinduet) åpner veiviseren med det som ligger på utklippstavlen.
- **Ferdig når:** en limt Wikipedia-lenke blir kortforslag.

### Fase 5: Automatikk med innboks og kommandolinje (middels)
- **Kommandolinje:** `flashkort import fil.pdf --kortstokk "Biologi" [--claude] [--uten-gjennomgang]`.
  - Strukturerte formater kan lagres rett i kortstokken.
  - Forslag fra Claude havner alltid i innboksen først.
- **Innboksmappe:** filer du legger i `~/Flashkort/Innboks/`, leses når appen starter eller mens den kjører (`QFileSystemWatcher`). Forslagene havner i «Til gjennomgang» (tabellen `drafts`), og hovedvinduet viser «3 importer venter». Ferdige filer flyttes til `Innboks/Ferdig/`.
- **macOS Snarveier og Del-menyen:** en snarvei sender markert tekst, en PDF eller en URL fra Safari, Notater og andre apper til kommandolinjen, og videre til innboksen.
- **Ferdig når:** du deler en PDF eller nettside, og forslagene venter neste gang du åpner appen.

### Senere (ideer, ikke planlagt)
- Luketekst-kort (cloze).
- Bilder på kort (krever en endring i databasen).
- «Angre import».
- Batch-API-et (halv pris) for store mengder som ikke haster.
- Bedre kvalitet på kortene: bytte til en sterkere modell, og et lite testsett med tekster for å måle forbedringer i prompten.
- Lokal tekstgjenkjenning (OCR) med macOS Vision.
- Forslag til kortstokk ut fra innholdet.
- Oppdatere kort når kilden endres.
- Hente fra Apple Notater.

---

## Oversikt

| Fase | Hva du får | Nye pakker | Database | Størrelse | Status |
|---|---|---|---|---|---|
| 0 | Batch-lagring, duplikatsjekk og importhistorikk | – | migrering 4 | liten | ferdig 2026-12-27 |
| 1 | Veiviseren: lim inn lister og tabeller, med gjennomgang | – | – | middels | ferdig 2026-12-27 |
| 2 | Kortforslag fra PDF (og limt tekst) med Claude Haiku 5.5 | `anthropic`, `pypdf` | (bruker `imports`) | stor | bygget 2026-12-27, ikke prøvd mot API-et ennå (nøkkelen er lagt inn) |
| 3 | Word (.docx), også tabeller | docxreader (`--extra word`) | – | middels | ferdig 2026-12-28 |
| 4 | Andre filer, nettsider og utklippstavlen | docxreader `pptx`/`xlsx`, `pillow` | – | middels | ferdig 2026-12-28 |
| 5 | Innboks, kommandolinje og Snarveier | – | migrering 5 | middels | ikke startet |

## Beslutninger (2026-12-27)

1. **Kilder:** PDF er viktigst, deretter Word. Rekkefølgen på fasene er lagt om etter dette.
2. **Claude:** det er greit at tekst og PDF-er sendes til Claude. Det skjer bare når brukeren trykker på knappen for det. Alt annet virker uten nett, og kortene lagres fortsatt bare lokalt.
3. **Modell:** Claude Haiku 5.5 inntil videre, for å holde kostnaden nede. Kvaliteten på kortene kan forbedres når prosjektet er ferdig.
4. **Gjennomgang før lagring:** alltid i appen. Kommandolinjen kan lagre strukturerte formater direkte med `--uten-gjennomgang`. (Anbefalingen, ikke motsagt.)
5. **docxreader: gjenbruk etter små endringer der (alternativ B).** En egen agent vurderte dette 2026-12-27, og brukeren hadde sagt ja til endringer i docxreader. Endringene ble gjort 2026-12-28 (docxreader 0.2.0, commit `f92ac26`, pushet til GitHub 2026-12-29):
   - LangChain importeres først når den trengs, i `__init__.py`.
   - Menyen i `readers/__init__.py` importerer hver leser først når den brukes. Mangler pakken, kommer en tydelig feilmelding.
   - `MIME_TYPES` flyttes ut av `media.py`, og `extract_msg` importeres først når den trengs.
   - `Block` får feltet `rows` med de rå tabellcellene. I dag blir Word-tabeller bare markdown, der sammenslåtte celler blir doble og linjeskift forsvinner.
   - I `pyproject.toml` blir alle avhengigheter valgfrie extras (`word`, `pptx`, `xlsx`, `outlook`, `calendar`, `media`, `agent`, `all`). Dev-gruppen bruker `all`, så docxreader virker som før.
   - flashkort legger den til med `uv add --editable ../docxreader --extra word`. Da følger bare python-docx og lxml med.
   - En kontrakttest i flashkort sjekker at en Word-fil gir riktige overskriftsnivåer og tabellceller. Den fanger endringer i docxreader som ville knekt flashkort.
   - PDF skriver vi selv i flashkort, med `pypdf` og `anthropic`. Logikken i docxreader er laget for LangChain og stopper ved 20 sider.
   - Agenten prøvde endringene på en kopi, og alle de 254 testene i docxreader gikk gjennom.
6. **Duplikater:** vises i gjennomgangen, men er krysset bort som standard. (Anbefalingen, ikke motsagt.)

## Risikoer

| Risiko | Tiltak |
|---|---|
| Claude lager feil eller dårlige kort (mer sannsynlig med en billig modell) | Kildeutdrag og sidenummer på hvert forslag, gjennomgang før lagring, og bytte modell senere |
| Kostnaden løper løpsk | Haiku 5.5, biter under 100 000 tokens, estimat før kjøring, forbruket lagres per import, og lav `effort` |
| Vinduet fryser under lange jobber | Bakgrunnstråd, fremdriftslinje og «Avbryt» |
| Dårlig tekst fra PDF (spalter, orddeling) | PDF-en sendes til Claude, som leser sidene selv, i stedet for at vi trekker ut teksten lokalt |
| Flere og tyngre avhengigheter | Hver fase legger til høyst én pakke. Appen skal fortsatt starte og virke uten nett |
| Pikselfonten mangler tegn (f.eks. gresk eller kinesisk) | Qt bruker da en reservefont. Det virker, men passer ikke helt til stilen |
