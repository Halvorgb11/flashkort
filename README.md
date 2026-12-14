# flashkort

Privat flashkort-app med Qt-grensesnitt. Kjører lokalt, og alle data lagres på maskinen.

## Kom i gang

```sh
uv run flashkort
```

1. Trykk **Ny kortstokk** og gi den et navn.
2. Skriv inn forside og bakside, og trykk **Legg til** (eller Cmd+Enter). Dialogen holdes åpen, så du kan legge inn flere kort.
3. Velg en kortstokk og trykk **Øv** (eller dobbeltklikk). **Mellomrom** viser svaret. Svar så **← Kunne ikke** eller **→ Kunne**. Kort du ikke kunne, kommer igjen senere i runden. **R** retter kortet som vises, og **Esc** tar deg tilbake.
4. Etter runden kan du øve på **de du bommet på** (B). Fra listen kan du når som helst øve på kortene som er merket **kunne ikke**.
5. Med **Rediger** kan du endre navn på kortstokken, rette eller slette kort, eller slette hele stokken.

Øverst ser du streak (dager på rad du har øvd), lengste streak, kort øvd, kort laget og kort i samlingen.

Kortene lagres i `~/Library/Application Support/flashkort/flashkort.db`.

## Tester

```sh
uv run pytest
```
