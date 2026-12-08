from .base import Quelle
from .ordner import OrdnerQuelle
from .portal import PortalQuelle


def erstelle_quelle(cfg: dict) -> Quelle:
    typ = cfg["quelle"].get("typ", "ordner")
    if typ == "ordner":
        return OrdnerQuelle(cfg)
    if typ == "portal":
        return PortalQuelle(cfg)
    raise ValueError(f"Unbekannte Quelle: {typ}")
