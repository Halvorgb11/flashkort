"""Prøv kortlageren mot det ekte Claude API-et, uten appen. Koster litt (med Haiku 5.5
noen øre for en vanlig PDF), så skriptet viser anslaget og spør før det sender noe.

    uv run python tools/try_generator.py notater.pdf
    uv run python tools/try_generator.py forelesning.pptx --antall få --språk engelsk
    uv run python tools/try_generator.py https://no.wikipedia.org/wiki/Celle_(biologi)
    uv run python tools/try_generator.py notater.pdf --ja          # ikke spør

Tar alle kildene «Les inn» tar: PDF, Word, PowerPoint, Excel, tekstfiler, bilder og
nettadresser. Nøkkelen hentes fra nøkkelringen (se flashkort/importing/apikey.py).
Ingenting lagres i databasen.
"""

import argparse
import sys
from pathlib import Path

from flashkort.importing import pipeline
from flashkort.importing.generator import MODEL, Amount, ClaudeGenerator, GeneratorError, Options
from flashkort.importing.model import Document
from flashkort.importing.sources import SourceError, load_file, load_web, spaced
from flashkort.importing.web import WebError, fetch, normalize_url

AMOUNTS = {amount.value.lower(): amount for amount in Amount}  # få, middels, mange


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("kilde", help="en fil eller en nettadresse")
    args.add_argument("--antall", choices=AMOUNTS, default="middels")
    args.add_argument("--språk", default="", help="f.eks. engelsk (standard: samme som kilden)")
    args.add_argument("--fokus", default="")
    args.add_argument("--ja", action="store_true", help="send uten å spørre")
    a = args.parse_args()

    try:
        if Path(a.kilde).exists() or not (url := normalize_url(a.kilde)):
            source = load_file(Path(a.kilde))
        else:
            source = load_web(fetch(url))
    except (SourceError, WebError) as error:
        print(error, file=sys.stderr)
        return 1
    parts = list(source.parts) or pipeline.parts_of(Document(kind="paste", text=source.text))  # tekstfiler
    if not parts:
        print("Fant ingen tekst å sende.", file=sys.stderr)
        return 1

    estimate = pipeline.estimate(parts)
    print(f"«{source.title}» ({source.summary}): {len(parts)} del(er), ca. {spaced(estimate.input_tokens)} tokens inn, "
          f"modell {MODEL}. Anslått kostnad: {pipeline.format_cost(estimate.cost_usd)}.")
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
    print(f"\n{len(result.drafts)} kort. Brukte {spaced(result.input_tokens)} tokens inn og "
          f"{spaced(result.output_tokens)} ut: {pipeline.format_cost(result.cost_usd)} (${result.cost_usd:.4f}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
