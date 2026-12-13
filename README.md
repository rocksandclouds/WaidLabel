<p align="center"><img src="docs/logo-stacked.svg" alt="WaidLabel" width="300"></p>

# WaidLabel

Selbst gehostete Web-App zum Drucken von Etiketten für **Wildfleisch** und **Wildbratwurst**
auf NIIMBOT-Etikettendruckern (B1, B21, B3S …). Gedruckt wird direkt aus dem Browser per
Bluetooth oder USB – auf Basis von [niimblue](https://github.com/MultiMote/niimblue) /
[niimbluelib](https://github.com/MultiMote/niimbluelib).

## Funktionen

* **Wildfleisch-Wizard:** Template → Tierart → Produktionsdatum → Liste der Labels
  (Schnellauswahl gängiger Zuschnitte + Freitext, Gewicht, Anzahl) → Vorschau & Druck
* **Bratwurst-Wizard:** Template → Sorte → Zubereitung → Bezeichnung, Zutaten (aus Rezepten),
  Datum, Inhalt, Anzahl → Vorschau & Druck
* **Templates** mit Platzhaltern (`{tier}`, `{teilstueck}`, `{gewicht}`, `{datum}`, `{zutaten}` …),
  gestaltet im eingebauten niimblue-Designer; Import/Export im niimblue-JSON-Format
* **Piktogramme** je Tierart bzw. aus den Zutaten (`{piktogramme|9mm}`), z. B.
  „30% Reh, 30% Wildschwein, 30% Schweinerückenspeck“ → Reh, Wildschwein, Hausschwein
* **Historie** aller Druckaufträge, Nachdruck mit geändertem Datum per Klick
* **Stammdaten** (Tierarten, Zuschnitte, Wurstsorten, Zubereitungen, Rezepte, Piktogramme) und
  feste Angaben (Betrieb, Adresse, Lagerhinweis) pflegbar
* Eigene **Schriftarten** und **Logos/Icons**, zentral für alle Geräte; mitgeliefert: Schrift
  **Josefin Sans** und die Produktlogos **WAIDFLEISCH** / **WAIDWURSCHT** (`waidlabel/logos/`)

## Installation (Proxmox VE, LXC)

Auf dem PVE-Host als root:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/pve/waidlabel-lxc.sh)"
```

Oder in einem vorhandenen Debian-12/13-Container:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/install.sh)"
```

Details, HTTPS und Updates: [docs/INSTALL.md](docs/INSTALL.md)

> **Wichtig:** Browser erlauben Bluetooth/USB nur in einem sicheren Kontext – WaidLabel also
> über **HTTPS** (Reverse Proxy) aufrufen. Unterstützt: Chrome/Edge auf Desktop und Android.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/waidlabel init && .venv/bin/waidlabel serve --port 8080   # API + gebautes Frontend
cd frontend && npm ci && npm run dev                                  # Vite-Dev-Server (Proxy /api)
.venv/bin/pytest && (cd frontend && npm test && npx svelte-check)
```

## Lizenz

MIT. Enthält Code aus [niimblue](https://github.com/MultiMote/niimblue) (MIT, © MultiMote) unter
`frontend/` (siehe `frontend/LICENSE.niimblue`). Start-Piktogramme und Menü-Icons
(Steak, Bratwurst) von [game-icons.net](https://game-icons.net), CC BY 3.0 (siehe `waidlabel/pictograms/LICENSE.md`).
Schrift Josefin Sans: SIL Open Font License (`tools/fonts/OFL.txt`).
