"""API-nøkkelen til Claude, fra macOS-nøkkelringen.

Nøkkelen lagres én gang, i Terminal (du blir spurt om nøkkelen, så den ikke havner i historikken):

    security add-generic-password -s flashkort -a anthropic-api-key -w

Den ligger da kryptert i nøkkelringen, aldri i en fil i prosjektet. Er
miljøvariabelen ANTHROPIC_API_KEY satt, brukes den i stedet (nyttig for å prøve
en annen nøkkel).
"""

import os
import subprocess

SERVICE = "flashkort"
ACCOUNT = "anthropic-api-key"
STORE_COMMAND = f"security add-generic-password -s {SERVICE} -a {ACCOUNT} -w"


class MissingApiKey(RuntimeError):
    """Fant ingen nøkkel. Meldingen forteller hvordan den legges inn."""


def api_key() -> str:
    if key := os.environ.get("ANTHROPIC_API_KEY", "").strip():
        return key
    try:
        # -w skriver bare passordet (nøkkelen). Finnes den ikke, gir kommandoen feilkode.
        result = subprocess.run(
            ["security", "find-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w"],
            capture_output=True, text=True, timeout=10, check=False,  # returkoden sjekkes under
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):  # ikke en Mac, eller nøkkelringen svarer ikke
        result = None
    if result is not None and result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    raise MissingApiKey(
        "Fant ingen API-nøkkel for Claude i nøkkelringen.\n\n"
        f"Legg den inn ved å skrive dette i Terminal (du blir spurt om nøkkelen):\n{STORE_COMMAND}"
    )
