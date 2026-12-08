"""Filter und Bewertung (Score) der Bekanntmachungen anhand config.yaml -> filter."""
from __future__ import annotations

from .models import Bekanntmachung


def bewerte(b: Bekanntmachung, f: dict) -> tuple[bool, int, str]:
    """Gibt (behalten, score, begründung) zurück."""
    text = b.text.lower()

    if f.get("privatpersonen_ausschliessen", True) and b.privatperson:
        return False, 0, "Privatperson/Verbraucher"
    for wort in f.get("ausschluss_stichworte") or []:
        if wort.lower() in text:
            return False, 0, f"Ausschluss-Stichwort: {wort}"
    arten = [a.lower() for a in f.get("arten") or []]
    if arten and not any(a in text or a in b.art.lower() for a in arten):
        return False, 0, f"Art nicht gesucht ({b.art or 'unbekannt'})"
    rechtsformen = f.get("rechtsformen") or []
    if rechtsformen and not any(rf.lower() in b.rechtsform.lower() for rf in rechtsformen if b.rechtsform):
        return False, 0, f"Rechtsform nicht gesucht ({b.rechtsform or 'keine'})"
    gerichte = [g.lower() for g in f.get("gerichte") or []]
    if gerichte and b.gericht.lower() not in gerichte:
        return False, 0, f"Gericht nicht gesucht ({b.gericht})"

    score = 10
    gruende = []
    if "vorläufig" in b.art.lower() or "sicherung" in b.art.lower():
        score += 20; gruende.append("frühes Verfahrensstadium")
    if b.kanzlei_email:
        score += 10; gruende.append("E-Mail in Bekanntmachung")
    if b.register:
        score += 5
    for wort in f.get("bevorzugte_stichworte") or []:
        if wort.lower() in text:
            score += 5; gruende.append(wort)
    if score < int(f.get("mindest_score", 0)):
        return False, score, "Score zu niedrig"
    return True, score, ", ".join(gruende)
