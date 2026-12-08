# Insolvenz-Akquise (Grundgerüst)

Liest Insolvenzbekanntmachungen ein, zieht die wichtigen Angaben heraus (Aktenzeichen,
Gericht, Schuldner, Rechtsform, bestellter Verwalter und Kanzlei), filtert nach den
Kriterien in `config.yaml`, ergänzt Recherche-Links und zeigt alles in einer
**Freigabeliste im Browser**. Ein Klick auf „Freigeben & senden“ erzeugt die
Akquise-Mail mit Flyer und übergibt sie an Outlook.

> Stand: Grundgerüst. Filter, Anschreiben und Flyer sind Platzhalter und werden im
> nächsten Schritt verfeinert. Standardmäßig wird **nichts versendet** (Testmodus).

## Einrichtung in PyCharm (Windows)

1. Repo klonen: *File → Project from Version Control* → Repo-URL.
2. Interpreter: *Settings → Project → Python Interpreter → Add → Virtualenv* (Python 3.11+).
3. Im Terminal: `pip install -r requirements.txt`
4. Test: `python -m pytest`

## Datenquelle: Insolvenz-Radar API (Standard)

1. Bei https://insolvenz-radar.de ein Konto anlegen (kostenlose Testversion, 7 Tage) und
   den API-Key unter den API-Einstellungen kopieren.
2. Key **nicht** in den Code schreiben, sondern entweder
   - Umgebungsvariable `INSOLVENZ_RADAR_API_KEY` setzen (in PyCharm: *Run Configuration →
     Environment variables*), oder
   - `config.local.yaml` anlegen:
     ```yaml
     insolvenz_radar:
       api_key: "DEIN-KEY"
     ```
3. `python -m akquise api-test` prüft Key und Restkontingent.
4. `python -m akquise web` starten, http://127.0.0.1:5000 öffnen, „Neue Einträge abrufen“.

Einstellungen unter `insolvenz_radar` in `config.yaml`: Verfahrensarten (`typen`),
Zeitraum (`tage_zurueck`), `per_page` (Testversion: 3), `max_abrufe` pro Lauf und
zusätzliche API-Filter (z. B. Gericht, Sitz). Die API liefert Verwalter mit Kanzlei,
Adresse, Telefon und E-Mail; der Bekanntmachungstext (`message`), Branche und
Kennzahlen gibt es erst ab dem Business-Tarif. Bei erreichtem Tageslimit (429) wird
der Lauf mit den bis dahin geladenen Treffern sauber beendet.

## Fallback: Ordner-Import (`quelle.typ: ordner`)

1. Auf https://neu.insolvenzbekanntmachungen.de die Suche ausführen (z. B. Datum = gestern,
   Gegenstand „Sicherungsmaßnahmen“ und „Eröffnungen“).
2. Die Treffer in `daten/eingang/` ablegen, als
   - `.txt` (Text kopieren; mehrere Bekanntmachungen durch eine Zeile `---` trennen),
   - `.html` (Seite speichern) oder
   - `.pdf` (als PDF drucken).
3. `python -m akquise web` starten, http://127.0.0.1:5000 öffnen, „Neue Einträge abrufen“ klicken. Einträge prüfen, „Vorschau“ ansehen,
   „Freigeben & senden“ oder „Ablehnen“.

Weitere Befehle: `python -m akquise lauf` (nur einlesen), `python -m akquise liste`,
`python -m akquise senden` (alle Freigegebenen versenden).

## Konfiguration (`config.yaml`)

Eigene Werte am besten in `config.local.yaml` (gleiche Struktur, wird nicht eingecheckt).

| Bereich | Wofür |
|---|---|
| `filter` | Verfahrensarten, Rechtsformen, Gerichte, Ausschluss- und Bonus-Stichworte, Mindest-Score |
| `versand.modus` | `dry_run` = .eml-Dateien in `daten/ausgang/`; `outlook_entwurf` = Entwurf in Outlook; `outlook_senden` = echter Versand (zusätzlich `echt_senden: true` nötig) |
| `versand.vorlage` | Anschreiben `vorlagen/anschreiben.html.j2` (Platzhalter) |
| `versand.flyer` | `vorlagen/flyer.pdf` (hier den echten Flyer ablegen) |
| `versand.nur_mit_einwilligung` | Mail nur an Kanzleien mit Einwilligung/Bestandskontakt |
| `absender` | Signatur |

`vorlagen/kanzleien.csv` ist das Kanzleiverzeichnis: E-Mail, Einwilligung (`ja/nein`),
Sperre (`ja` = keine Werbung mehr), Notiz. Die Bekanntmachungen enthalten oft keine
E-Mail-Adresse; dann wird sie hier ergänzt.

## Aufbau

```
akquise/
  quellen/      austauschbare Datenquellen (insolvenz_radar = API, ordner = Import, portal = gesperrt)
  parser.py     Textanalyse der Bekanntmachung (auch PDF/HTML)
  filter.py     Filter + Score
  recherche.py  Firmenrecherche (Platzhalter: Such-Links; später API anbinden)
  kanzleien.py  Kanzleiverzeichnis, Einwilligung, Sperrliste
  versand.py    Mail bauen, Outlook (pywin32) oder .eml-Testmodus
  web.py        Freigabeliste (Flask, nur lokal)
  pipeline.py   Tageslauf
  db.py         SQLite: Status, Doppelversandschutz, Versandprotokoll
```

## Rechtliches (bitte prüfen, keine Rechtsberatung)

**Automatischer Abruf des Portals:** Die `robots.txt` von neu.insolvenzbekanntmachungen.de
untersagt automatisierte Zugriffe (Stand 12/2026), und § 2 InsBekV verpflichtet den Betreiber,
die Daten vor Missbrauch zu schützen. Die Portal-Quelle prüft deshalb die robots.txt und
bricht ab. Bis zur Klärung (z. B. Anfrage beim Betreiber oder lizenzierter Datendienst)
läuft die Datenbeschaffung über die Insolvenz-Radar API bzw. den Ordner-Import.

**E-Mail-Werbung (UWG § 7 Abs. 2 Nr. 2):** Werbe-Mails brauchen auch gegenüber Kanzleien
(B2B) grundsätzlich eine vorherige ausdrückliche Einwilligung; Ausnahme ist im Wesentlichen
der Bestandskunde nach § 7 Abs. 3 UWG. Deshalb ist `nur_mit_einwilligung: true`
voreingestellt. Für Kanzleien ohne Einwilligung bietet sich ein Brief per Post an
(geplante Erweiterung: Serienbrief-PDF).

**DSGVO:** Verwaltername und Kanzleidaten sind personenbezogen. Speicherung nur zum Zweck
der Akquise, Widerspruch/Abmeldung sofort in `kanzleien.csv` als Sperre eintragen,
Hinweis im Anschreiben (ist in der Vorlage enthalten). Verfahren gegen Privatpersonen
werden automatisch aussortiert.
