"""Tester for temaet: stilarket kan leses, alle bildene finnes, og Retina-grafikken brukes riktig."""

import re
from pathlib import Path

import pytest
from PySide6.QtCore import qInstallMessageHandler
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest

from flashkort import theme
from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
from flashkort.main_window import MainWindow
from flashkort.storage import Storage
from flashkort.theme import art, style


@pytest.fixture
def themed(qapp):
    """Legger temaet på appen og samler Qt-advarslene. Fjerner temaet etterpå, så
    de andre testene kjører som før."""
    warnings: list[str] = []
    previous = qInstallMessageHandler(lambda mode, context, message: warnings.append(message))
    old_style, old_palette = qapp.style().name(), qapp.palette()
    theme.apply(qapp)
    yield warnings
    qapp.setStyleSheet("")
    qapp.setPalette(old_palette)
    qapp.setStyle(old_style)
    qInstallMessageHandler(previous)


def urls(stylesheet: str) -> list[Path]:
    return [Path(url) for url in re.findall(r'url\("?([^")]+)"?\)', stylesheet)]


@pytest.mark.parametrize("retina", [False, True])
def test_every_image_in_the_stylesheet_exists(retina):
    found = urls(style.stylesheet(retina))
    assert len(found) > 20
    for path in found:
        assert path.exists(), path
        # Bilder Qt henter selv (bakgrunn, pil) trenger en @2x-fil ved siden av.
        if "@2x" not in path.name:
            assert path.with_name(f"{path.stem}@2x.png").exists(), path


def test_nine_slice_uses_retina_file_with_double_cut():
    """Qt måler hjørnene i bildefilens piksler, også i @2x-filer (se style.nine_slice)."""
    corner = art.SLICE["button"] * art.SCALE  # 12 punkter
    assert style.nine_slice("button_normal", retina=False).endswith(
        f'button_normal.png") {corner} {corner} {corner} {corner} repeat repeat; border-width: {corner}px;')
    assert style.nine_slice("button_normal", retina=True).endswith(
        f'button_normal@2x.png") {2 * corner} {2 * corner} {2 * corner} {2 * corner} repeat repeat; '
        f"border-width: {corner}px;")
    assert "primary_hover@2x.png\") 24 " in style.nine_slice("primary_hover", retina=True)  # primary_ = knapp


def test_icon_has_a_sharp_retina_version(qapp):
    size = theme.size_of("check")
    assert size.width() == 7 * art.SCALE  # 7 kunstpiksler
    pixmap = theme.icon("check").pixmap(size, 2.0)
    assert pixmap.devicePixelRatio() == 2.0
    assert pixmap.width() == 2 * size.width()  # @2x-filen, ikke en oppskalert 1x-fil


def test_missing_image_gives_a_clear_error():
    with pytest.raises(FileNotFoundError, match="draw_theme"):
        theme.asset_path("finnes_ikke")


def test_theme_applies_without_warnings(themed, qapp):
    assert {art.BODY_FONT, art.HEADING_FONT} <= set(QFontDatabase.families())
    storage = Storage(":memory:")
    deck = storage.create_deck("Spansk")
    storage.add_card(deck.id, "hund", "perro")
    window = MainWindow(storage)
    window.show()
    window.activateWindow()
    QTest.qWaitForWindowActive(window)
    window.study_selected_deck()
    window.study_view.show_answer()
    window.show_decks()
    for dialog in (AddCardDialog(storage, storage.decks(), deck.id, parent=window),
                   DeckEditorDialog(storage, window.selected_deck(), parent=window)):
        dialog.show()
        qapp.processEvents()
        dialog.close()
    window.close()
    storage.close()
    # F.eks. «Could not parse application stylesheet» eller «Unknown property»
    assert [w for w in themed if "propagateSizeHints" not in w and "font family" not in w] == []


def test_window_keeps_its_size_with_the_pixel_font(themed):
    """Knappelinjene må få plass, ellers vokser vinduet (se fallgruvene i CLAUDE.md)."""
    storage = Storage(":memory:")
    window = MainWindow(storage)
    window.show()
    assert window.width() == 1100
    assert window.minimumSizeHint().width() < 1000
    window.close()
    storage.close()
