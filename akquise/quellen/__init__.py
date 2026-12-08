from .base import Quelle
from .insolvenz_radar import InsolvenzRadarQuelle
from .ordner import OrdnerQuelle
from .portal import PortalQuelle


def erstelle_quelle(cfg: dict) -> Quelle:
    typ = cfg["quelle"].get("typ", "ordner")
    if typ == "ordner":
        return OrdnerQuelle(cfg)
    if typ == "insolvenz_radar":
        return InsolvenzRadarQuelle(cfg)
    if typ == "portal":
        return PortalQuelle(cfg)
    raise ValueError(f"Unbekannte Quelle: {typ}")
