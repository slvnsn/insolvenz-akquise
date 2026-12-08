from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable

from ..models import Bekanntmachung


class Quelle(ABC):
    """Austauschbare Datenquelle. Neue Quellen (z. B. lizenzierter Datendienst)
    implementieren nur `abrufen()`."""

    def __init__(self, cfg: dict):
        self.cfg = cfg

    @abstractmethod
    def abrufen(self) -> Iterable[Bekanntmachung]:
        ...

    def abschliessen(self, b: Bekanntmachung) -> None:
        """Wird nach erfolgreicher Verarbeitung aufgerufen (z. B. Datei archivieren)."""
