<p align="center"><img src="docs/logo-stacked.svg" alt="WaidLabel" width="300"></p>

<p align="center">
  <b>Etiketten für Wildfleisch, Wildbratwurst und den Vorratsschrank – gedruckt auf NIIMBOT, direkt aus dem Browser.</b>
</p>

<p align="center">
  <a href="https://github.com/rocksandclouds/WaidLabel/releases/latest"><img src="https://img.shields.io/github/v/release/rocksandclouds/WaidLabel?label=Version" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-MIT-green" alt="Lizenz: MIT"></a>
  <img src="https://img.shields.io/badge/Proxmox-LXC-orange" alt="Proxmox LXC">
</p>

# WaidLabel

WaidLabel ist eine selbst gehostete Web-App für Jäger und Hobby-Wurster: Teilstücke nach dem
Zerwirken, Bratwurst-Chargen und Vorratsdosen in wenigen Klicks beschriften. Gedruckt wird auf
NIIMBOT-Etikettendruckern (B1, B1 Pro, B21, B3S …) per **Bluetooth oder USB direkt aus dem Browser** –
auf Basis von [niimblue](https://github.com/MultiMote/niimblue). Der Server speichert nur Templates,
Stammdaten, Lager und die Historie. Zugang nur mit Anmeldung: Passkey oder Passwort mit Code-App, Einladung per Link.
Jeder Benutzer hat sein eigenes Lager und gibt es auf Wunsch für andere frei.

<p align="center"><img src="docs/screenshots/start.png" alt="Startseite" width="800"></p>

## Funktionen

### Etiketten
* **Wildfleisch:** Template → Tierart → Produktionsdatum → Labelliste. Gängige Zuschnitte per
  Schnellauswahl (Keule, Rücken, Schulter, Innereien …) oder Freitext, Gewicht als `885`, `885 g` oder
  `1,24 kg`, Anzahl je Label. Mehrere Teilstücke laufen in einem Druckauftrag.
* **Wildbratwurst:** Template → Sorte (Reh, Wildschwein, gemischt …) → Zubereitung → **Mengen** →
  Angaben → Druck. Aus dem Rezept entsteht automatisch die Zutatenliste mit Prozentangaben, absteigend
  nach Gewicht.
* **Haushalt:** Behälter, Dosen und Vorräte beschriften (z. B. „Weizenmehl – Type 405“), optional mit
  **Abgefüllt** und **MHD**.
* **Historie:** Jeder Druckauftrag wird gespeichert und lässt sich per Klick nachdrucken, auch mit
  neuem Datum.

<p align="center">
  <img src="docs/screenshots/wildfleisch-labels.png" alt="Wildfleisch: Labelliste mit Vorschau" width="49%">
  <img src="docs/screenshots/wildfleisch-druck.png" alt="Wildfleisch: Druckvorschau" width="49%">
</p>

### Lager & Strecke
* **Bestand** mit QR-Code auf jedem Etikett: scannen, entnehmen, umlagern, Inventur. Gebucht wird beim Drucken.
* **Strecke:** erlegte Stücke mit Fotos und Karte, nach Jagdjahr gruppiert und mit den Packungen verknüpft.
* **Chargen** für Wursttage, Lagerorte mit Alterswarnung.

### Mehrere Benutzer
* Anmeldung mit **Passkey** oder Passwort und Code-App, Einladung per Link, Rollen für Administratoren und Benutzer.
* Jeder hat ein **eigenes Lager** und gibt es auf Wunsch frei (ansehen oder auch entnehmen). Gemeinsame Lager sind möglich.
* Ein Stück beim Drucken auf mehrere Personen **aufteilen**.
* Stücke, Erlegeorte und einzelne Fotos lassen sich auf **privat** stellen.

### Rezepte & Rechner
* Rezepte je **1 kg Wurstmasse**: Zutat, Gramm, Prozentangabe ja/nein, Label-Gruppe (z. B. alle
  Einzelgewürze → „Gewürze“) und Fettanteil.
* **Rechner:** „Ich habe 2 kg Reh“ → alle Mengen für die Charge, inklusive Fettgehalt.
* **Auf 1 kg normieren:** Rezept einfach so eingeben, wie es gemacht wurde (z. B. 3 kg Fleisch,
  45 g Salz), WaidLabel rechnet es um.
* Mitgelieferte Hausrezepte (Merguez, Nürnberger, Gyros, Feuerwurst u. a.) als Ausgangspunkt.

<p align="center"><img src="docs/screenshots/rezepte.png" alt="Rezepte mit Rechner" width="700"></p>

### Templates & Piktogramme
* Eingebauter **Label-Designer** (niimblue) mit Platzhaltern; Import/Export im niimblue-JSON-Format.
* Start-Templates in 50×30 und 50×70 mm mit den Produktlogos **WAIDFLEISCH** / **WAIDWURSCHT** und
  der Schrift Josefin Sans.
* Auflösung je Template (203 oder 300 dpi); beim Druck wird automatisch auf den Drucker umgerechnet
  (z. B. 203-dpi-Template auf dem B1 Pro).
* **Piktogramme** werden automatisch passend gewählt: beim Fleisch nach Tierart, bei der Wurst aus den
  Zutaten („30 % Reh, 30 % Wildschwein, 30 % Speck“ → Reh, Wildschwein, Hausschwein). Neue Piktogramme
  lassen sich hochladen oder **online suchen und direkt übernehmen** (game-icons.net, freie Icon-Sets,
  Wikimedia Commons).

<p align="center"><img src="docs/screenshots/templates.png" alt="Templates nach Verwendung" width="700"></p>

### Verwaltung
* Stammdaten (Tierarten, Zuschnitte, Wurstsorten, Haushalt-Artikel) mit Gruppen, Mehrfachauswahl und
  „Standard wiederherstellen“.
* Feste Angaben wie Betrieb, Adresse oder Lagerhinweis als eigene Platzhalter.
* Eigene Schriften und Logos, zentral für alle Geräte.
* Druckerstatus mit Etiketten-Verbrauch (RFID) und Papierformat, Hell-/Dunkelmodus.

## Unterstützte Geräte

Drucken funktioniert nur in Browsern mit **Web Bluetooth** bzw. **Web Serial** und nur über **HTTPS**
(siehe [Installation](#installation-proxmox-ve-lxc)).

| Gerät | Browser | Bluetooth | USB |
|---|---|:---:|:---:|
| Windows, macOS, Linux | Chrome, Edge | ✅ | ✅ |
| Android | Chrome | ✅ | – |
| iPhone / iPad | Safari mit **[beacio](https://apps.apple.com/de/app/beacio/id6761301368)** (ab iOS 18) | ✅ | – |
| beliebig | Firefox, Safari ohne Erweiterung | ❌ | ❌ |

### iPhone & iPad mit beacio

Safari auf iOS kann von Haus aus kein Web Bluetooth. Die App
**[beacio](https://apps.apple.com/de/app/beacio/id6761301368)** rüstet es als Safari-Erweiterung nach:

1. beacio aus dem [App Store](https://apps.apple.com/de/app/beacio/id6761301368) installieren und einmal öffnen.
2. **Einstellungen → Apps → Safari → Erweiterungen → beacio** aktivieren und für die WaidLabel-Adresse
   erlauben.
3. WaidLabel in Safari über HTTPS öffnen und oben rechts den Drucker per Bluetooth verbinden.

> Tipp: Über „Teilen → Zum Home-Bildschirm“ liegt WaidLabel wie eine App auf dem Home-Bildschirm.

## Installation (Proxmox VE, LXC)

Auf dem PVE-Host als root – legt einen Debian-Container an und installiert alles:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/pve/waidlabel-lxc.sh)"
```

Oder in einem vorhandenen Debian-12/13-Container:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/install.sh)"
```

WaidLabel läuft danach auf Port **8080**. Weil Browser Bluetooth/USB nur über HTTPS erlauben,
gehört davor ein Reverse Proxy mit Zertifikat (NGINX Proxy Manager, Traefik, Caddy …).

Details zu Optionen, HTTPS und Pfaden: **[docs/INSTALL.md](docs/INSTALL.md)**

### Update & Backup

```bash
bash /opt/waidlabel/deploy/update.sh   # Sicherung → neuer Code → Frontend bauen → Migration → Neustart
waidlabel backup                       # Sicherung sofort (täglich automatisch, 14 Tage aufbewahrt)
```

Eine Sicherung samt Erlegerfotos gibt es in der App unter **Einstellungen**, dort lässt sie sich auch wiederherstellen.

Die Datenbank ist eine einzelne SQLite-Datei unter `/opt/waidlabel/data/waidlabel.db`.
Änderungen je Version stehen im **[CHANGELOG](CHANGELOG.md)**.

## Erste Schritte

1. **Zugang anlegen:** Auf dem Server `waidlabel login-link` ausführen und den Link im Browser öffnen.
2. **Einstellungen:** Betriebsdaten (Name, Adresse …) eintragen – sie stehen als Platzhalter in den
   Templates zur Verfügung.
3. **Drucker verbinden:** Oben rechts Bluetooth oder USB wählen und auf den Stecker klicken.
4. **Wizard starten:** Auf der Startseite Wildfleisch, Wildbratwurst oder Haushalt wählen und den
   Schritten folgen. Druckdichte und Etikettentyp stehen unter „Vorschau & Druckeinstellungen“.
5. **Anpassen:** Templates im Designer ändern oder kopieren, Stammdaten und Rezepte nach eigenem
   Bedarf pflegen.

### Platzhalter

| Platzhalter | Inhalt |
|---|---|
| `{tier}`, `{teilstueck}`, `{gewicht}`, `{datum}` | Wildfleisch: Tierart, Zuschnitt, Gewicht (< 1 kg in g, sonst kg), Produktionsdatum |
| `{bezeichnung}`, `{sorte}`, `{zubereitung}`, `{zutaten}`, `{anzahl}` | Bratwurst |
| `{inhalt}`, `{zusatz}`, `{abfuellung}`, `{mhd}`, `{datumszeile}` | Haushalt |
| `{piktogramme}`, `{piktogramme\|9mm}` | Passende Piktogramme in Höhe des Textfelds bzw. in fester Höhe |
| `{dt\|FORMAT}` | Datum/Uhrzeit (niimblue) |
| `{betrieb}`, `{adresse}`, `{lagerung}`, eigene | Feste Angaben aus den Einstellungen |

## Datenschutz

WaidLabel läuft komplett im eigenen Netz und sendet keine Daten nach außen. Zwei Ausnahmen: Die
Online-Suche nach Piktogrammen fragt – nur wenn du sie benutzt – direkt aus dem Browser bei
[Iconify](https://iconify.design) bzw. [Wikimedia Commons](https://commons.wikimedia.org) an. Die Karte in der Strecke lädt
ihre Kacheln von [OpenStreetMap](https://www.openstreetmap.org) bzw. [OpenTopoMap](https://opentopomap.org),
Luftbilder von [Esri](https://www.esri.com) bzw. der
[Bayerischen Vermessungsverwaltung](https://www.geodaten.bayern.de); diese Dienste sehen den aufgerufenen Kartenausschnitt.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/waidlabel init && .venv/bin/waidlabel serve --port 8080   # API + gebautes Frontend
cd frontend && npm ci && npm run dev                                  # Vite-Dev-Server (Proxy /api)
.venv/bin/pytest && (cd frontend && npm test && npx svelte-check)     # Tests
```

Aufbau in Kürze: **FastAPI + SQLAlchemy + SQLite** (Migrationen mit Alembic) als Ablage,
**Svelte 5 + Vite + Bootstrap** im Frontend. Die Fachlogik (Platzhalter, Rezepte, Rendering, Druck)
liegt im Browser unter `frontend/src/app/core`. Architektur und Konventionen: [CLAUDE.md](CLAUDE.md).

## Lizenz & Danksagung

MIT. WaidLabel baut auf großartigen freien Projekten auf:

* [niimblue](https://github.com/MultiMote/niimblue) / [niimbluelib](https://github.com/MultiMote/niimbluelib)
  von MultiMote (MIT) – Designer und Druckprotokoll, unter `frontend/` (siehe `frontend/LICENSE.niimblue`)
* Piktogramme und Menü-Icons von [game-icons.net](https://game-icons.net) (CC BY 3.0, siehe
  `waidlabel/pictograms/LICENSE.md`); online übernommene Piktogramme speichern Quelle und Lizenz mit
* Schrift [Josefin Sans](https://fonts.google.com/specimen/Josefin+Sans) (SIL Open Font License, `tools/fonts/OFL.txt`)
* [beacio](https://apps.apple.com/de/app/beacio/id6761301368) für Web Bluetooth auf iOS (externe App, nicht Teil von WaidLabel)
