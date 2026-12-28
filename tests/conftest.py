"""Felles for testene: Qt-appen, uten synlige vinduer."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen; må settes før Qt starter

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from helpers import ARTICLE, make_pdf
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def server(tmp_path):
    """En liten nettserver med noen faste sider. Gir adressen, f.eks. http://127.0.0.1:54321."""
    pages = {
        "/celle": ("text/html; charset=utf-8", ARTICLE.encode()),
        "/latin1": ("text/html; charset=iso-8859-1", "<title>Øl</title><p>Brød og øl</p>".encode("latin-1")),
        "/notater.pdf": ("application/pdf", make_pdf(tmp_path / "notater.pdf", 3).read_bytes()),
        "/bilde.png": ("image/png", b"\x89PNG"),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in pages:
                self.send_error(404, "Not Found")
                return
            content_type, body = pages[self.path]
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # ikke skriv hver forespørsel til terminalen
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port 0 = en ledig port
    # poll_interval: hvor ofte serveren sjekker om den skal stoppe (standard 0,5 s gjør hver test treg)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()
