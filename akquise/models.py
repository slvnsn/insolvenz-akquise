from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass
class Bekanntmachung:
    quelle_id: str                 # eindeutige Kennung (z. B. Dateiname oder Portal-ID)
    text: str
    az: str = ""                   # Aktenzeichen, z. B. "12 IN 345/26"
    gericht: str = ""
    datum: str = ""
    art: str = ""                  # z. B. "vorläufige Insolvenzverwaltung"
    schuldner: str = ""
    rechtsform: str = ""
    sitz: str = ""
    register: str = ""             # z. B. "HRB 12345"
    verwalter: str = ""
    verwalter_titel: str = ""      # z. B. "vorläufiger Insolvenzverwalter"
    kanzlei: str = ""
    kanzlei_adresse: str = ""
    kanzlei_email: str = ""
    kanzlei_telefon: str = ""
    privatperson: bool = False

    def als_dict(self) -> dict:
        return asdict(self)


@dataclass
class Kandidat:
    id: int
    bekanntmachung: Bekanntmachung
    score: int = 0
    status: str = "neu"            # neu | freigegeben | abgelehnt | versendet | fehler
    recherche: dict = field(default_factory=dict)
    hinweis: str = ""
