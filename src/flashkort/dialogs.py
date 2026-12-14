"""Små spørsmålsbokser med norske knappetekster.

Qt har ingen bokmålsoversettelse av standardknappene (bare nynorsk), så
`QMessageBox.question` og `QInputDialog.getText` ville vist «Yes/No» og
«OK/Cancel». Her lager vi knappene selv, med verb som sier hva som skjer.

Bruk `dialogs.ask(...)` (ikke `from flashkort.dialogs import ask`), så testene
kan bytte ut funksjonene på ett sted med `monkeypatch`.
"""

from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget


def ask(parent: QWidget, title: str, text: str, yes: str, no: str, default_yes: bool) -> bool:
    """Ja/nei-spørsmål. Gir True hvis brukeren trykket `yes`-knappen.
    Enter trykker standardknappen (`default_yes`), Esc trykker `no`."""
    box = QMessageBox(QMessageBox.Icon.Question, title, text, QMessageBox.StandardButton.NoButton, parent)
    yes_button = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
    no_button = box.addButton(no, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes_button if default_yes else no_button)
    box.exec()
    return box.clickedButton() is yes_button


def confirm_delete(parent: QWidget, title: str, text: str) -> bool:
    """Bekreft sletting. «Avbryt» er standardvalget, så Enter aldri sletter noe."""
    return ask(parent, title, text, yes="Slett", no="Avbryt", default_yes=False)


def ask_text(parent: QWidget, title: str, label: str, ok: str) -> str | None:
    """Be om en tekstlinje. Gir None hvis brukeren avbrøt."""
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setOkButtonText(ok)
    dialog.setCancelButtonText("Avbryt")
    return dialog.textValue() if dialog.exec() else None
