# flashkort

Privat flashkort-app med Qt-grensesnitt. Kjører lokalt, og alle data lagres på maskinen.

## Kom i gang

```sh
uv run flashkort
```

1. Trykk **Ny kortstokk** og gi den et navn.
2. Skriv inn forside og bakside, og trykk **Legg til** (eller Cmd+Enter). Dialogen holdes åpen, så du kan legge inn flere kort.
3. Velg en kortstokk og trykk **Øv** (eller dobbeltklikk). **Mellomrom** viser svaret og går til neste kort, og **Esc** tar deg tilbake.

Kortene lagres i `~/Library/Application Support/flashkort/flashkort.db`.

## Tester

```sh
uv run pytest
```
