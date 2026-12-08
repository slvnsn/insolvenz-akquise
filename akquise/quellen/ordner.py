"""Liest Bekanntmachungen aus einem Ordner: .txt, .html/.htm oder .pdf.

Workflow: Die tägliche Suche im Portal im Browser ausführen und die Treffer
(Text kopieren, Seite speichern oder als PDF drucken) in daten/eingang/ ablegen.
Mehrere Bekanntmachungen in einer .txt-Datei mit einer Zeile '---' trennen.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from ..config import pfad
from ..parser import parse_datei
from .base import Quelle

ENDUNGEN = {".txt", ".html", ".htm", ".pdf"}


class OrdnerQuelle(Quelle):
    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.eingang = pfad(cfg["quelle"].get("eingang", "daten/eingang"))
        self.archiv = pfad(cfg["quelle"].get("archiv", "daten/archiv"))
        self.eingang.mkdir(parents=True, exist_ok=True)
        self._dateien: set[Path] = set()

    def abrufen(self):
        for datei in sorted(self.eingang.iterdir()):
            if datei.suffix.lower() in ENDUNGEN and datei.is_file():
                self._dateien.add(datei)
                yield from parse_datei(datei)

    def archivieren(self) -> None:
        self.archiv.mkdir(parents=True, exist_ok=True)
        for datei in self._dateien:
            if datei.exists():
                shutil.move(str(datei), self.archiv / datei.name)
        self._dateien.clear()
