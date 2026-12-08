"""Automatischer Abruf von neu.insolvenzbekanntmachungen.de – bewusst gesperrt.

Stand 12/2026 untersagt die robots.txt des Portals automatisierte Zugriffe, und
§ 2 InsBekV verpflichtet den Betreiber zum Schutz der Daten vor Missbrauch.
Diese Klasse prüft deshalb vor jedem Abruf die robots.txt und bricht ab, wenn
der Zugriff nicht erlaubt ist. Eine Umgehung (Proxy-Rotation, Captcha-Lösen,
falscher User-Agent) ist ausdrücklich nicht vorgesehen.

Alternativen: Ordner-Import (manuelle Suche im Browser) oder ein lizenzierter
Datendienst als eigene Quelle-Klasse.
"""
from __future__ import annotations

from urllib import robotparser

from .base import Quelle

PORTAL = "https://neu.insolvenzbekanntmachungen.de"
SUCHE = PORTAL + "/ap/suche.jsf"
USER_AGENT = "insolvenz-akquise/0.1"


class PortalGesperrt(RuntimeError):
    pass


def abruf_erlaubt(url: str = SUCHE, user_agent: str = USER_AGENT) -> bool:
    rp = robotparser.RobotFileParser(PORTAL + "/robots.txt")
    try:
        rp.read()
    except Exception:
        return False  # im Zweifel nicht abrufen
    return rp.can_fetch(user_agent, url)


class PortalQuelle(Quelle):
    def abrufen(self):
        if not abruf_erlaubt():
            raise PortalGesperrt(
                "robots.txt von insolvenzbekanntmachungen.de erlaubt keinen automatisierten Abruf. "
                "Bitte quelle.typ: ordner verwenden (siehe README)."
            )
        raise NotImplementedError(
            "Portal-Abruf ist nicht implementiert. Erst nach rechtlicher Klärung bzw. Freigabe durch den Betreiber umsetzen."
        )
