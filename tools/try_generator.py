"""Prøv kortlageren mot det ekte Claude API-et, uten appen. Koster litt (med Haiku 5.5
noen øre for en vanlig PDF), så skriptet viser anslaget og spør før det sender noe.

    uv run python tools/try_generator.py notater.pdf
    uv run python tools/try_generator.py notater.txt --antall få --språk engelsk
    uv run python tools/try_generator.py notater.pdf --ja          # ikke spør

Nøkkelen hentes fra nøkkelringen (se flashkort/importing/apikey.py).
Ingenting lagres i databasen.
"""

import argparse
import sys
from pathlib import Path

from flashkort.importing import pipeline
from flashkort.importing.generator import MODEL, Amount, ClaudeGenerator, GeneratorError, Options
from flashkort.importing.model import Document
from flashkort.importing.pdf import PdfError


def spaced(n: int) -> str:
    return f"{n:,}".replace(",", " ")  # 103 400


AMOUNTS = {amount.value.lower(): amount for amount in Amount}  # få, middels, mange


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("fil", type=Path, help="en PDF eller en tekstfil")
    args.add_argument("--antall", choices=AMOUNTS, default="middels")
    args.add_argument("--språk", default="", help="f.eks. engelsk (standard: samme som kilden)")
    args.add_argument("--fokus", default="")
    args.add_argument("--ja", action="store_true", help="send uten å spørre")
    a = args.parse_args()

    if a.fil.suffix.lower() == ".pdf":
        document = Document(kind="file", path=a.fil)
    else:
        document = Document(kind="paste", text=a.fil.read_text(encoding="utf-8"))
    try:
        parts = pipeline.parts_of(document)
    except PdfError as error:
        print(error, file=sys.stderr)
        return 1
    if not parts:
        print("Fant ingen tekst å sende.", file=sys.stderr)
        return 1

    estimate = pipeline.estimate(parts)
    print(f"{len(parts)} del(er), ca. {spaced(estimate.input_tokens)} tokens inn, modell {MODEL}. "
          f"Anslått kostnad: {pipeline.format_cost(estimate.cost_usd)}.")
    if not a.ja and input("Send til Claude? [j/N] ").strip().lower() not in ("j", "ja", "y", "yes"):
        return 0

    options = Options(amount=AMOUNTS[a.antall], language=a.språk, focus=a.fokus)
    try:
        result = pipeline.generate(parts, ClaudeGenerator(), options,
                                   on_progress=lambda n, total, part: print(f"Del {n} av {total}: {part.describe()} …"))
    except GeneratorError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"\nForslag til kortstokk: {result.deck_name}\n")
    for number, draft in enumerate(result.drafts, start=1):
        page = f" (side {draft.page})" if draft.page else ""
        print(f"{number:3}. {draft.front}{page}\n     → {draft.back}\n     «{draft.source_excerpt}»")
    for warning in result.warnings:
        print(f"Advarsel: {warning}")
    print(f"\n{len(result.drafts)} kort. Brukte {spaced(result.input_tokens)} tokens inn og {spaced(result.output_tokens)} ut: "
          f"{pipeline.format_cost(result.cost_usd)} (${result.cost_usd:.4f}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
