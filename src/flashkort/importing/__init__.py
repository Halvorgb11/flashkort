"""«Les inn»: gjør en kilde (limt tekst, PDF, Word …) om til kortforslag som du
går gjennom før de lagres. Uten Qt, så alt kan testes uten grensesnitt.

Rørledningen (se ROADMAP.md):
    kilde → Document → kortforslag (CardDraft) → rydding → gjennomgang → lagring

- `model.py`: dataklassene `Document` og `CardDraft`.
- `cleanup.py`: rydder forslagene og finner duplikater.
- `pipeline.py`: lagrer de godkjente forslagene i en kortstokk (`save`).
"""
