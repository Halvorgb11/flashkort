"""Små spørsmålsbokser med norske knappetekster og lakksegl i stedet for systemikoner.

Qt har ingen bokmålsoversettelse av standardknappene (bare nynorsk), så
`QMessageBox.question` og `QInputDialog.getText` ville vist «Yes/No» og
«OK/Cancel». Her lager vi knappene selv, med verb som sier hva som skjer.
Systemikonene (f.eks. et gult varseltrekant) passer ikke til pikselstilen, så
boksene viser et pikselert lakksegl med «?» eller «!».

Bruk `dialogs.ask(...)` (ikke `from flashkort.dialogs import ask`), så testene
kan bytte ut funksjonene på ett sted med `monkeypatch`.
"""

from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget

from flashkort import theme


def _box(parent: QWidget, title: str, text: str, seal: str) -> QMessageBox:
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text, QMessageBox.StandardButton.NoButton, parent)
    box.setIconPixmap(theme.pixmap(seal, parent or box))
    return box


def ask(parent: QWidget, title: str, text: str, yes: str, no: str, default_yes: bool) -> bool:
    """Ja/nei-spørsmål. Gir True hvis brukeren trykket `yes`-knappen.
    Enter trykker standardknappen (`default_yes`), Esc trykker `no`."""
    box = _box(parent, title, text, "seal_question")
    yes_button = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
    no_button = box.addButton(no, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes_button if default_yes else no_button)
    box.exec()
    return box.clickedButton() is yes_button


def confirm_delete(parent: QWidget, title: str, text: str) -> bool:
    """Bekreft sletting. «Avbryt» er standardvalget, så Enter aldri sletter noe."""
    return ask(parent, title, text, yes="Slett", no="Avbryt", default_yes=False)


def warn(parent: QWidget, title: str, text: str) -> None:
    """Noe gikk ikke, f.eks. et tomt navn. Bare én knapp: «OK»."""
    box = _box(parent, title, text, "seal_warning")
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def inform(parent: QWidget, title: str, text: str) -> None:
    """En beskjed, f.eks. at kortstokken er tom. Bare én knapp: «OK»."""
    box = _box(parent, title, text, "seal_question")
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def ask_text(parent: QWidget, title: str, label: str, ok: str) -> str | None:
    """Be om en tekstlinje. Gir None hvis brukeren avbrøt."""
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setOkButtonText(ok)
    dialog.setCancelButtonText("Avbryt")
    return dialog.textValue() if dialog.exec() else None
