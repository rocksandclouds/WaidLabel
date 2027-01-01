# CLAUDE.md – WaidLabel

Leitfaden für Claude-Code-Sitzungen. **Bei Änderungen an Architektur, Datenmodell oder
Konventionen diese Datei mit aktualisieren.**

## Was ist WaidLabel?

Selbst gehostete Web-App für Etiketten (Wildfleisch, Wildbratwurst) auf NIIMBOT-Druckern.
Betrieb im Heimnetz auf Proxmox in **einem** LXC (Debian 12/13), analog zu
[exaMaru](https://github.com/rocksandclouds/exaMaru). Sprache der Oberfläche: Deutsch.

## Architektur-Entscheidungen

| Thema | Entscheidung | Grund |
|---|---|---|
| Druck | **Im Browser** (Web Bluetooth/Serial via `@mmote/niimbluelib`), Server druckt nicht | wie niimblue; braucht HTTPS (Reverse Proxy) |
| Fachlogik | Im Frontend (`frontend/src/app/core`): Platzhalter, Formatierung, Rendering; Server = Ablage | spätere Standalone-App (Capacitor/iOS) möglich |
| Datenschicht | Interface `DataStore` (`core/datastore.ts`), aktuell `HttpDataStore` | austauschbar (z. B. lokale DB in einer App) |
| Backend | Python ≥ 3.11, FastAPI, SQLAlchemy 2, Alembic (`waidlabel/migrations`), **SQLite** | einfach zu sichern; `WAIDLABEL_DATABASE_URL` erlaubt anderes |
| Anmeldung | `waidlabel/auth.py` (Argon2, TOTP, Sitzungen, Sperren), `web/routes_auth.py`, Passkeys per `webauthn`. Passkey (mit Benutzerprüfung) **oder** Passwort + TOTP, nie Passwort allein. Keine Registrierung: Einladungs-/Rücksetz-Link (`login_links`), erster Administrator nur per `waidlabel login-link`. Sitzung = Cookie `__Host-waidlabel`, in der DB nur Hashes. Offene Passkey-Anfragen und Sperren im Arbeitsspeicher → **ein** Prozess. Passkeys hängen am Setting `public_url` | Instanz im Internet, ein Revier je Installation |
| Zugriffsschutz | `web/security.py`: Middleware sperrt jede `/api/`-Route außer `PUBLIC` (vor dem Einlesen des Inhalts), verlangt bei Änderungen den Header `X-WaidLabel: 1` (CSRF), begrenzt Größen, setzt CSP. **Neuer externer Dienst im Browser → `CSP` ergänzen.** Dependencies `current_login`, `require_admin` (auch für **alle Änderungen an gemeinsamen Daten**: Stammdaten, Rezepte, Templates, Assets; im Frontend `auth.isAdmin`, sonst nur lesen), `require_fresh` (Bestätigung ≤ 15 min alt; Frontend fragt automatisch über `core/api.ts` + `ConfirmLogin`). **Neuer Router → `APIRouter(route_class=SafeRoute)`** (`web/safejson.py`: lehnt NaN, zu große Zahlen und einzelne Surrogate ab, sonst wären Listen dauerhaft kaputt). `tests/test_auth.py` ruft alle Routen ohne Anmeldung auf, `tests/test_hardening.py` prüft Angriffe angemeldeter Benutzer | |
| Frontend | Svelte 5 + Vite + Bootstrap; **niimblue-Quellcode vendored** unter `frontend/src` (MIT) | Designer/Druckdialog wiederverwenden |
| Templates | niimblue-Format `ExportedLabelTemplate` (`canvas` = Fabric-JSON, `label` = Größe/Druckrichtung) | Import/Export mit niim.blue |
| Build | Frontend wird **im Container** gebaut (`deploy/build-frontend.sh`, portables Node in `.node/` mit fester Prüfsumme; als root läuft der Build als Benutzer `waidlabel-build` in `/var/tmp`, ohne Paketskripte und ohne Zugriff auf `data`); Ausgabe `waidlabel/web/dist` (nicht im Git) | keine Release-Pipeline nötig |
| Assets | Schriften/Icons (niimblue-Stores `userFonts`/`userIcons`) + Piktogramme in `settings` (`assets_*`), Sync in `core/assetSync.ts` (Server gewinnt) | auf allen Geräten gleich |
| Schrift | **Josefin Sans** (`@fontsource-variable/josefin-sans`, Familie `Josefin Sans Variable`) für Labels/Logos, Standard für neue Textfelder (`defaults.ts` `BUNDLED_FONTS`); wird in `index.ts` vor dem Mount geladen (Canvas braucht geladene Schriften) | Wunsch Nutzer |
| Logos | `tools/logos.py` erzeugt SVGs mit Josefin Sans als Pfaden (fonttools, nur Werkzeug): Produktlogos `waidlabel/logos/` (Rehbock-Kopf `tools/roe-head.txt` + „WAID“ dünn/Produkt fett, clean, ohne Rahmen/Unterzeile), App-Schriftzug `frontend/src/app/components/wordmark.svg`, `docs/logo*.svg` | einfarbig für Thermodruck |
| Auflösung | Label speichert `label.dpmm` (8 = 203 dpi, 11.81 = 300 dpi; fehlt = 8). Editor zeigt mm in dieser Auflösung; DPI-Wechsel im Designer skaliert Objekte (Text über fontSize/Breite, px-Werte in `{piktogramme|N}`). **Druck rechnet auf die Druckerauflösung um** (`printerMeta.dpi` / `resolutionClass`, `toCanvasElement(dpiScale)` in PrintPreview) → ein 203-dpi-Template druckt auf dem B1 Pro (300 dpi) in richtiger Größe | niimblue kennt die Auflösung eines Labels nicht |
| Theme | Hell/Dunkel folgt dem System, Umschalter in der Navigation (`core/theme.svelte.ts`, localStorage). Dunkel-Farben in `app.scss` unter `[data-bs-theme="dark"]` – dort auch `--bs-body-color` setzen! | |
| Vorschaubilder | Werden im Browser gerendert (`core/render.ts#renderThumbnail`, Beispielwerte je Art aus `sampleVariables`): fehlende beim Öffnen der Template-Liste, sonst beim Speichern im Designer; `PUT /api/templates/{id}/thumbnail` lässt `is_default` unverändert | Server rendert nicht |
| Icons | Menü-Icons Fleisch/Bratwurst/Haushalt: `components/FoodIcon.svelte` (game-icons.net, CC BY 3.0); sonst Material Icons (`MdIcon`) | |
| Verwendungen | `meat`/`sausage`/`household` (+ `any` für Templates); Anzeige/Routen zentral in `core/kinds.ts`, Templates-Seite gruppiert danach | |
| Lager je Benutzer | `waidlabel/access.py`: jede Abfrage von Bestand, Strecke und Orten läuft über `Access` (Dependency `get_access`), Stufen je Lager `own`/`take`/`view`/`give` (nicht einsehbar, aber Übergeben an das Hauptlager geht immer). Hauptlager entsteht mit der ersten Anfrage, der erste Administrator bekommt dabei die Daten aus 1.x (`claim`, auch nach dem Wiederherstellen). **Platz-Nummer** in der API: > 0 = Lagerort, `null` = im eigenen Hauptlager nicht eingelagert, negativ = im Lager mit dieser ID nicht eingelagert; `listLocations` liefert sie mit `store_name`, `level`, `can_put`, Gliederung in `core/stock.ts` (`placeGroups`, `placeName`, `canTake`). Was in nicht freigegebenen Lagern liegt, erscheint nur als Anzahl `elsewhere`. Aufteilen auf Personen = Platz „An andere übergeben“ in `LocationSelect`/`SplitInput` (kein eigener Schritt, Wunsch Nutzer); `Placement.given_by` bis zum Einlagern → Hinweis `components/GivenNotice.svelte`. Gleichzeitige Buchungen: `stock_placements.version` → 409 | Besitz hängt am Platz, nicht an der Packung |
| Privates | Ganzes Stück, Erlegeort oder einzelnes Foto: sieht nur der Erfasser, **auch Administratoren nicht** (nur über die Sicherung); `_animal_out` in `routes_stock.py` filtert, auch für das Stück an einer Packung. Bearbeiten: Erfasser + Administratoren. Historie, Betriebsfelder und Druckvorgaben hat jeder Benutzer für sich (`access.PERSONAL`) | Wunsch Nutzer |
| Haushalt | Wizard `pages/HouseholdWizard.svelte` (`#/haushalt`): Liste `{name, extra, quantity, filled?, best_before?}` (Abfüllung/MHD je Label als `YYYY-MM`, Ausgabe Monat/Jahr, leer = nicht gedruckt), Schnellauswahl aus Stammdaten `household_item` (mit Gruppen) | Behälter/Dosen beschriften |
| Lager | `#/lager/{bestand,strecke,chargen,orte,neu,druck}` (`pages/Stock.svelte`, Hilfen `core/stock.ts`, API `routes_stock.py`). Wildfleisch: Packung ↔ erlegtes Stück; Wurst: Charge = ein Wursttag mit mehreren Produkten, **kein** Bezug zum Stück; Haushalt nicht im Lager. Strecke gruppiert nach Jagdjahr (1.4.–31.3.). Ablauf: `BookStep` holt Codes **vor** dem Druck (`POST /api/stock/codes`), nach erfolgreichem Druck `POST /api/stock/book` (Bestand + Historie in einer Transaktion); `BookSession` im Wizard verhindert Doppelbuchung beim Zurückblättern/erneuten Druck. Fleisch: Code je Packung; Wurst: Code je Charge+Produkt (`sameProduct`: Sorte, Zubereitung, Bezeichnung, Packungsgröße), gleiche Produkte werden dazugebucht. QR = `{public_url}/#/s/CODE` (`pages/StockItemPage.svelte`). `StockPrint` = Ersatz-Etiketten mit gleichem Code, ohne Buchung/Historie | Wunsch Nutzer |
| Bestandsansicht | `components/StockList.svelte`: Boxen je Teilstück/Produkt nach Wildart oder Lagerort (`groupStock` in `core/stock.ts`), sonst Liste nach Alter; Auswahl in localStorage `waidlabel.stockView` | Wunsch Nutzer |
| Erlegerfotos | `core/photo.ts` verkleinert im Browser (JPEG, EXIF fällt weg, < 1 MB wegen Reverse Proxy); Ablage als Dateien `data/photos/{name}.jpg` + `-t.jpg` (`waidlabel/photos.py`), unveränderlich. Gelöschte Dateien entfernt erst `waidlabel backup` nach `backup_keep_days`, damit zurückgespielte Sicherungen vollständig sind; DB-Sicherung enthält die Bilder **nicht** | sonst wächst jede Tagessicherung |
| Karte (Strecke) | Leaflet (`core/map.ts`, `components/{PositionPicker,AnimalMap}.svelte`), Kacheln von OpenStreetMap/OpenTopoMap/Esri World Imagery (ohne Schlüssel)/Luftbild Bayern (CC BY 4.0), Liste `MAP_LAYERS`, Auswahl zentral im Setting `map_layers` (erste = Startkarte; neue Art auch in `schemas.MapLayer`) direkt im Browser, geladen erst wenn die Karte offen ist. Position je Stück (`animals.lat/lon`), aus dem Foto per `exifr` im Browser vor dem Verkleinern (`PreparedPhoto.position`), überschreibt nie einen vorhandenen Pin ohne Rückfrage | Wunsch Nutzer |
| Navigation | Gruppen in `App.svelte` `NAV`; ab lg Aufklappmenüs, darunter zweispaltig mit Überschriften | |
| Druckdatei | `core/printFile.ts` (`format: "waidlabel-print"`, Template + ausgefüllte Seiten samt Codes, gerendert erst beim Druck). „In Datei speichern“ in `PrintStep` zählt wie ein Druck (erst buchen/Historie, dann Download); `#/druckdatei` (`pages/PrintFromFile.svelte`) druckt ohne Buchung | Test ohne Drucker |
| Einstellungen | Jeder Bereich in `components/SettingsSection.svelte` (`<details>`, anfangs zu, offene in localStorage `waidlabel.settingsOpen`) | Wunsch Nutzer |
| Sicherung in der App | Einstellungen (`components/DataSettings.svelte`, `web/routes_backup.py`, `waidlabel/archive.py`): ZIP aus DB + verwendeten Fotos; Wiederherstellen aus ZIP/DB oder Server-Sicherung im laufenden Betrieb (Kopie prüfen und migrieren, erst dann einspielen). Bewegungsdaten löschen: Bestand, Strecke, Chargen, Historie; **neue Bewegungstabellen dort ergänzen**. Vorher immer `run_backup("vor-…")`. Zugangsdaten (`models.SECRET_TABLES`) stehen nie im ZIP, beim Wiederherstellen gelten die der laufenden Installation (`_keep_logins`); **neue Tabellen mit Geheimnissen dort eintragen** | Wunsch Nutzer |
| Scanner | `#/scan` (`pages/Scan.svelte`), `components/Scanner.svelte` (Kamera via getUserMedia, nur HTTPS/localhost; sonst Code eintippen), `core/scanner.ts` (`parseCode`: nur der Code zählt, nicht die Adresse; `ScanGate`: gleicher Code erst nach 1,5 s außer Sicht erneut). `jsqr` wird erst beim Scannen geladen. Serie („Für weitere Scans merken“) bucht sofort, endet nach 2 min ohne Scan | funktioniert auch in iOS Safari (kein BarcodeDetector) |
| Inventur | `#/inventur` (`pages/Inventory.svelte`), Zählstand in localStorage `waidlabel.inventory`; `POST /api/stock/inventory` setzt einen Ort auf die gezählten Mengen: Fehlendes `take` an „Inventur“, Überzähliges erst von anderen Orten umgelagert (Wurst nie von Externen), Rest `add` von „Inventur“ | |
| Druckerstatus | `components/PrinterStatus.svelte`: RFID-Verbrauch (`usedPaper/allPaper`) und Papierformat aus `rfidInfo` (Navigation ab xl + Karte auf der Startseite), nach Druck neu gelesen | |
| Zeiten | DB speichert UTC; SQLite liefert sie ohne Zeitzone → `schemas.UTCDateTime` hängt UTC an | sonst falsche Ortszeit im Browser |
| Deployment | `deploy/pve/waidlabel-lxc.sh` (Host, Community-Scripts-Stil, aus exaMaru übernommen), `deploy/install.sh` (idempotent = Update), `update.sh`, `backup.sh`, systemd-Units; `os-update.sh` + `waidlabel-os-update.timer` (nachts 2 Uhr Debian-Updates + Neustart, wird installiert, aber nicht eingeschaltet) | |

## Änderungen am vendored niimblue-Code (bei niimblue-Updates nachziehen!)

Markiert mit `WaidLabel` im Code:
* `components/dialogs/PrintPreview.svelte`: Props `pages` (Liste `{variables, quantity}`) und
  `onPrinted`; Anzahl je Seite; `applyPictograms` nach `canvasPreprocess`; DPI-Umrechnung (`dpiScale`).
* `components/dialogs/LabelPropsEditor.svelte`: `dpmm` aus/in LabelProps, mm auf 1 Nachkommastelle, Runden statt Abschneiden.
* `utils/canvas_preprocess.ts`: QR-/Barcode ohne Inhalt wird ausgeblendet statt als Fehler gezeichnet.
* `fabric-object/custom_canvas.ts`: `getLabelProps()`. `defaults.ts`: `BUNDLED_FONTS`; FontFamilyPicker nutzt sie.
* `components/LabelDesigner.svelte`: Props `initialLabel`, `onSave`, `previewVariables`,
  `extraVariables` (eingebetteter Modus: Speichern-Button statt localStorage-Menü, kein Hash-Import);
  `rescaleForDpmm` bei DPI-Wechsel.
* `components/designer-controls/VariableInsertControl.svelte`: WaidLabel-Platzhalter einfügen.
* `components/PrinterConnector.svelte`: am Handy nur Symbole (Kopfzeile einzeilig), Titel/aria-label.
* `utils/i18n.ts`: Standardsprache Deutsch; `locale/dicts/de.json`: „Druckprotokoll“ statt „Drucker“
  (D110M_V4 ist das Protokoll u. a. des B1 Pro, kein Modell). `types.ts`: Typ `PrintPage`.
* `App.svelte`, `index.ts`, `index.html`, `vite.config.ts` (outDir, Dev-Proxy) ersetzt/angepasst;
  `MainPage.svelte` ungenutzt. Fehlende Bootstrap-Teile in `src/app/app.scss`.

## Datenmodell (`waidlabel/models.py`)

* `master_items` – kind (`species`/`cut`/`sausage_type`/`sausage_style`/`household_item`/`animal_type`), name, sort, active, group (Gruppe bei Zuschnitt/Haushalt, Tierart bei `animal_type`),
  recipe (nur Zubereitungen: JSON `[{name, grams|null, show_percent, label_group|null, fat_percent|null}]` in g
  **je 1 kg** Wurstmasse, `{sorte}` = Wurstsorte; gepflegt auf der Seite **Rezepte** (`pages/Recipes.svelte`, inkl. Rechner),
  nicht unter Stammdaten)
* `templates` – name, kind (`meat`/`sausage`/`household`/`any`), width_mm/height_mm (aus px / 8), label (JSON), thumbnail, is_default
* `print_jobs` – user_id, kind, title, template_id (SET NULL), template_name, production_date (YYYY-MM-DD), data (JSON), label_count, reprint_of
  * meat: `{species, items: [{cut, weight_g, quantity}]}`
  * sausage: `{sausage_type, sausage_style, title, ingredients, weight, quantity, amounts?}`
    (`amounts` = Mengen der Charge, Zeilen wie im Rezept, aus dem Mengen-Schritt)
  * household: `{items: [{name, extra, quantity, filled?, best_before?}]}` (production_date leer)
* `animals` – erlegte Stücke: species, sex (`m`/`w`/NULL), animal_type (Text), harvested_on, hunter, place, dressed_weight_g (aufgebrochen; Eingabe immer in kg), lat/lon (Erlegeort, beide oder keine), created_by, private, place_private
* `animal_photos` – animal_id (CASCADE), name (Dateiname ohne Endung), private
* `batches` – Wurst-Chargen: number (eindeutig, fortlaufend ab Setting `batch_start`), produced_on, note
* `stores` – Lager: name, owner_id (NULL = aus 1.x, noch nicht übernommen), main (Hauptlager, genau eines je Benutzer), share_all (`view`/`take`/NULL); `store_shares` – Freigabe je Benutzer (level)
* `user_settings` – Einstellungen je Benutzer (user_id, key, value)
* `locations` – store_id; Lagerorte (`external` = false, `max_age_days` = Alterswarnung) und externe Empfänger (`external` = true, ohne Bestandsführung)
* `stock_items` – code (6 Zeichen ohne 0/O/1/I/L, eindeutig), kind (`meat`/`sausage`), title, data (`{species, cut, weight_g}` bzw. SausageJobData ohne quantity/amounts), produced_on, animal_id | batch_id (verwendete Stücke/Chargen/Orte lassen sich nicht löschen → 409)
* `stock_placements` – Menge je Lager und Ort (store_id; location_id NULL = nicht eingelagert), `since` = liegt dort seit (erstes Einlagern: Produktionsdatum, Umlagern: heute)
* `stock_moves` – Buchungen `add`/`take`/`move`, Ortsnamen als Text, from_store/to_store, by_id/by_name (wer); `undo` löscht die Buchung und stellt `since` wieder her
* `users` – id (zufällig, 32 Hex), username, display_name, role (`admin`/`user`), active, last_login; Zugangsdaten getrennt: `password_logins` (Hash, TOTP, Wiederherstellungscodes), `passkeys`, `login_sessions`, `login_links`; `auth_events` = Protokoll (180 Tage). Zeiten dort als Unix-Zeit
* `settings` – key/JSON: `public_url` (Adresse für QR-Codes, leer = aktuelle), `batch_start`, `map_layers`, `business_fields` (`[{key,label,value}]`), `print_defaults` (beide nur noch Vorgabe bis zur Übernahme, sonst `user_settings`), `assets_fonts`, `assets_icons` (`[{name, data: SVG}]`, Start: Produktlogos), `assets_pictograms` (`[{name, keywords, data, kinds?}]`,
  `kinds` fehlt = Wild, `["household"]` = Haushalt), `seeded` (nachgetragene Funktionen, s. u.)

Seeds (`waidlabel/seed.py`, `MASTER_DEFAULTS`, `DEFAULT_TEMPLATES`: 50×30 und 50×70 quer mit Druckrichtung `left`, Haushalt nur 50×30) nur in leere Bereiche;
neue Funktionen (`FEATURE_TEMPLATES`/`FEATURE_PICTOGRAMS`, z. B. `household`) werden in bestehende Installationen einmalig nachgetragen (Setting `seeded`, Gelöschtes kommt nicht wieder); Ausnahme: nie bearbeitete Standard-Templates (`is_default`, PATCH setzt es auf false) werden aktualisiert; `POST /api/templates/restore-defaults` (Knopf unter Templates) setzt sie gezielt zurück. Stammdaten: `POST /api/master/{kind}/restore-defaults`, Mehrfach-Löschen `POST /api/master/{kind}/delete`, Piktogramme: `POST /api/assets/pictograms/restore-defaults` (je Reiter „Standard wiederherstellen“, ersetzt alles).

**Migrationen:** Seit v1.0.0 nur noch neue Revisionen (`0002_style_recipe`: Zutatentext → Rezept), nie bestehende ändern; jede Migration mit Test (alembic upgrade auf Zwischenstand, Daten einfügen, upgrade head). `waidlabel init` = migrate + seed.

## Platzhalter (`frontend/src/app/core/placeholders.ts`)

`{bezeichnung} {tier} {datum} {gewicht} {teilstueck} {gewicht_g} {gewicht_kg} {nr} {sorte}
{zubereitung} {zutaten} {anzahl}`, Lager `{code} {qr}` (Vorschau: Code `MUSTER`), Fleisch `{wildtyp} {erlegedatum} {erleger} {erlegeort}`,
Wurst `{charge}` („Charge #5“) `{chargennr}`, Haushalt `{inhalt} {zusatz} {abfuellung} {mhd} {datumszeile}`
(`{datumszeile}` = „Abgefüllt: 12/2026 · MHD: 06/2027“, nur befüllte Teile) + Betriebsfelder (`settings.business_fields`) + niimblue `{dt|FORMAT}`.
Gewicht: Eingabe `885`, `885 g`, `1,24 kg`, `1,24` (= kg); Ausgabe < 1 kg in g, sonst kg.

**Piktogramme:** Textfeld mit `{piktogramme}` / `{piktogramme|9mm}` / `{piktogramme|60}` (Höhe)
wird in `core/pictograms.ts#applyPictograms` durch Bilder ersetzt (Breite/Ausrichtung vom Textfeld).
Zuordnung `matchPictograms`: Text an `, ; / + & ( ) und mit` trennen, je Teil längster passender
Suchbegriff, nur unter den Piktogrammen der Verwendung (`pictogramsFor`, sonst landet „Salz“ auf Bratwurst-Labels). Fleisch: Tierart; Wurst: Zutaten, sonst Sorte; Haushalt: Inhalt, sonst Zusatz. Bilder kommen als JSON in der
Variable `__piktogramme`. SVGs ohne width/height werden beim Upload normalisiert.
Online-Suche (`core/pictogramSearch.ts`, `components/PictogramSearch.svelte`) direkt im Browser (CORS): Iconify-API
(game-icons bzw. alle Sets mit `palette: false`; Icon-Daten **gebündelt** je Set über `/{prefix}.json?icons=…` und SVG
lokal gebaut – Einzelabrufe je Vorschaubild führen zu HTTP 429) und Wikimedia Commons (`filetype:drawing`, nur SVG ≤ 1 MB).
Herkunft im optionalen Feld `source: {site, author, license, url}` des Piktogramms.

**Mengen → Zutatenliste** (`core/recipe.ts`): Bratwurst-Wizard-Schritt „Mengen“; Rezept (je 1 kg) wird auf die
Gesamtmenge hochgerechnet (`expandRecipe`, `{sorte}` bei Mischsorten hälftig in Einzelzeilen); „Als Rezept speichern“
rechnet auf 1 kg zurück (`recipeFromRows`, Sorten-Zeilen → eine `{sorte}`-Zeile). Rezeptseite: „Auf 1 kg normieren“
(`normalizeRecipe`); Gramm immer ganzzahlig (`roundGrams`, > 0 → mind. 1 g, Rest auf größte Zeile). Anteile = Menge/Gesamt,
absteigend nach Gewicht (LMIV), Zutaten ohne Menge danach ohne Prozent; ganze Prozent, unter 1 % und
zwischen 99 und 100 % eine Nachkommastelle (nie „100%“ bei weiteren Zutaten).
`show_percent: false` → nur Name; gleiche `label_group` → ein Eintrag mit Gruppennamen (Gramm summiert, danach
einsortiert). `fatContent` = Σ Gramm·Fett%/100 (nur Zeilen mit `fat_percent`, z. B. Speck). Rechner:
`totalForIngredient` („Ich habe 2 kg Reh“ → Gesamtmenge). Neue Felder liegen im Rezept-JSON → keine Migration.

## Projektstruktur

```
waidlabel/            config, db, models, schemas, auth, access, seed, backup, archive, photos, cli, migrations/, pictograms/
  web/                app.py (SPA + /api), security.py, safejson.py, routes_{auth,master,templates,history,settings,assets,stock,backup}.py
frontend/src/         niimblue (vendored) + app/ (WaidLabel: core/, pages/, components/, app.scss)
deploy/               install.sh, build-frontend.sh, update.sh (git oder GitHub-Archiv), backup.sh, os-update.sh, waidlabel-cli.sh, systemd/, pve/
tools/                logos.py, textpath.py, fonts/ (Josefin Sans TTF), Pfad-Bausteine (Gehörn, Rehkopf)
tests/                pytest (API); frontend: vitest (*.test.ts), svelte-check
docs/                 INSTALL.md, Logos
```

## Version & Release

Version in `waidlabel/__init__.py`, `pyproject.toml`, `frontend/package.json` (alle gleich halten); Anzeige in der
Fußzeile (`__WAIDLABEL_VERSION__` aus package.json, Hinweis bei abweichender Server-Version). Änderungen in
`CHANGELOG.md`, Release = Git-Tag `vX.Y.Z`.

Installiert werden nur die Python-Versionen aus `requirements.lock` (mit Prüfsummen, nur Wheels). Nach Änderungen an den
Abhängigkeiten in `pyproject.toml` und vor jedem Release neu erzeugen (`-U` = neueste Versionen), dann Tests:
`echo 'setuptools>=77' | uv pip compile pyproject.toml - -U --universal --python-version 3.11 --generate-hashes --no-annotate --custom-compile-command "siehe CLAUDE.md, Version & Release" -o requirements.lock`.
Lücken prüfen: `pip-audit -r requirements.lock --disable-pip`, `npm audit --omit=dev`. Node-Version samt Prüfsummen in `deploy/build-frontend.sh`.

## Tests

`.venv/bin/pytest`, `.venv/bin/pyflakes waidlabel tests`, `cd frontend && npm test && npx svelte-check`.
UI-Tests: Playwright gegen `waidlabel serve` (Chromium im Container: `/usr/bin/chromium`).
Orientierung im Code: graphify (`graphify query "…"`, Graph in `graphify-out/`, nicht im Git).
