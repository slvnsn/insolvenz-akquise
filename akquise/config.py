"""Lädt config.yaml und optional config.local.yaml (überschreibt Werte)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

BASIS = Path(__file__).resolve().parent.parent


def _merge(basis: dict, extra: dict) -> dict:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(basis.get(k), dict):
            _merge(basis[k], v)
        else:
            basis[k] = v
    return basis


def lade_config(pfad: str | Path | None = None) -> dict[str, Any]:
    pfad = Path(pfad) if pfad else BASIS / "config.yaml"
    cfg = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    lokal = pfad.with_name("config.local.yaml")
    if lokal.exists():
        _merge(cfg, yaml.safe_load(lokal.read_text(encoding="utf-8")) or {})
    return cfg


def pfad(rel: str) -> Path:
    """Relative Pfade aus der Config beziehen sich auf den Projektordner."""
    p = Path(rel)
    return p if p.is_absolute() else BASIS / p
