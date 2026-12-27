"""Felles for testene: Qt-appen, uten synlige vinduer."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen; må settes før Qt starter

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])
