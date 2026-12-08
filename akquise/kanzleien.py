"""Kanzleiverzeichnis (vorlagen/kanzleien.csv): E-Mail, Einwilligung, Sperre.

Die Bekanntmachungen enthalten oft keine E-Mail. Das Verzeichnis ergänzt sie und
hält fest, ob für eine Kanzlei eine Einwilligung oder ein Bestandskontakt besteht
(UWG § 7) bzw. ob sie keine Werbung möchte (Sperre/Abmeldung).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .config import pfad
from .models import Bekanntmachung

DATEI = "vorlagen/kanzleien.csv"


@dataclass
class Kanzlei:
    kanzlei: str
    verwalter: str
    email: str
    einwilligung: bool
    sperre: bool
    notiz: str = ""


def _ja(s: str) -> bool:
    return (s or "").strip().lower() in {"ja", "j", "true", "1", "x"}


def lade(datei: str | Path = DATEI) -> list[Kanzlei]:
    p = pfad(str(datei))
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return [Kanzlei(r.get("kanzlei", ""), r.get("verwalter", ""), r.get("email", ""),
                        _ja(r.get("einwilligung", "")), _ja(r.get("sperre", "")), r.get("notiz", ""))
                for r in csv.DictReader(fh, delimiter=";")]


def finde(b: Bekanntmachung, verzeichnis: list[Kanzlei]) -> Kanzlei | None:
    def norm(s: str) -> str:
        return " ".join((s or "").lower().replace("dr.", "").split())
    for k in verzeichnis:
        if b.kanzlei_email and k.email and k.email.lower() == b.kanzlei_email.lower():
            return k
    for k in verzeichnis:
        if k.verwalter and norm(k.verwalter) and norm(k.verwalter) in norm(b.verwalter):
            return k
        if k.kanzlei and b.kanzlei and norm(k.kanzlei) == norm(b.kanzlei):
            return k
    return None
