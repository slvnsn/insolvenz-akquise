from pathlib import Path

from akquise.parser import parse_datei

BLOECKE = parse_datei(Path(__file__).parent / "beispiele.txt")


def test_drei_bekanntmachungen():
    assert len(BLOECKE) == 3


def test_gmbh_vorlaeufig():
    b = BLOECKE[0]
    assert b.az == "12 IN 345/26"
    assert b.gericht == "Amtsgericht Köln"
    assert b.schuldner == "Muster Bau GmbH"
    assert b.rechtsform == "GmbH"
    assert b.register == "HRB 12345"
    assert b.art == "vorläufige Insolvenzverwaltung"
    assert "Max Beispiel" in b.verwalter
    assert b.kanzlei == "Beispielkanzlei Partnerschaft mbB"
    assert b.kanzlei_email == "info@beispiel-kanzlei.de"
    assert not b.privatperson


def test_ug_eroeffnung():
    b = BLOECKE[1]
    assert b.az == "7 IN 88/26"
    assert b.gericht == "Amtsgericht Hamburg"
    assert b.rechtsform == "UG (haftungsbeschränkt)"
    assert b.art == "Eröffnung"
    assert "Anna Probe" in b.verwalter
    assert b.kanzlei.startswith("Probe & Partner")


def test_privatperson_erkannt():
    assert BLOECKE[2].privatperson
