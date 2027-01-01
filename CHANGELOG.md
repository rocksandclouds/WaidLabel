# Changelog

## v2.0.2 – in Arbeit

- Installation und Update sicherer: Das Frontend wird mit einem eigenen Benutzer ohne Root-Rechte gebaut, der nicht an die
  Datenbank kommt, und ohne Installationsskripte fremder Pakete
- Node.js und Python-Pakete sind auf geprüfte Versionen mit Prüfsumme festgelegt (`requirements.lock`)

## v2.0.1

- Lagerort-Auswahl: Unter dem gewählten Ort steht, zu welchem Lager er gehört („Lager Anna“), auch bei Externen und beim
  Übergeben an andere

## v2.0.0 – 2027-01-01

Enthält auch alles aus den Vorabversionen 1.3.0-beta.1 und beta.2 (Lagerverwaltung, siehe unten).

### Nach dem Update von 1.x
- Einmalig `waidlabel login-link` auf dem Server ausführen und den Link im Browser öffnen: So entsteht der erste
  Administrator. Vorhandene Daten bleiben erhalten, Bestand, Lagerorte, Strecke und Historie gehören danach ihm
- Die feste https-Adresse unter *Einstellungen* oder mit `waidlabel set-url https://…` eintragen, daran hängen Passkeys und
  QR-Codes
- Hinter einem Reverse Proxy `WAIDLABEL_TRUSTED_PROXIES` setzen: Absender-Angaben gelten nur noch von eingetragenen Proxys
- Die API-Dokumentation (`/api/docs`) ist entfallen

### Mehrere Benutzer
- Anmelden mit **Passkey** oder **Passwort und Code-App** (TOTP) samt Wiederherstellungscodes; ein zweiter Faktor ist Pflicht
- Benutzer per **Einladungslink**, sperren, Zugang zurücksetzen; Protokoll der Anmeldungen
- **Mein Konto**: Passkeys, Passwort, angemeldete Geräte
- Einstellungen, Sicherungen, Stammdaten, Rezepte, Templates, Schriften, Logos und Piktogramme ändern nur Administratoren.
  Andere Benutzer sehen Templates und Rezepte samt Rechner und drucken damit
- Historie und individuelle Platzhalter (Betrieb, Adresse) hat jeder Benutzer für sich

### Lager je Benutzer
- Jeder hat ein **eigenes Lager** mit eigenen Orten, anfangs privat. Unter *Lager → Orte* für alle oder einzelne Personen
  freigeben: nur ansehen oder auch entnehmen und einlagern
- **Weitere Lager**, z. B. eine gemeinsame Wildkammer
- Ein Stück oder eine Charge beim Drucken, Erfassen oder Umlagern **an andere übergeben** und so aufteilen, auch ohne
  Freigabe. Wer etwas bekommt, sieht einen Hinweis, bis es eingelagert ist; Buchungen zeigen, wer gebucht hat
- **Strecke** sehen alle, bearbeiten können sie Erfasser und Administratoren. Ganzes Stück, Erlegeort oder einzelne Fotos
  lassen sich auf **privat** stellen

### Sicherheit und Betrieb
- Ohne Anmeldung ist die gesamte API gesperrt; Schutz vor fremden Webseiten (CSRF), Content-Security-Policy, HSTS,
  Obergrenzen für Eingaben und Uploads, Sperre nach Fehlversuchen
- Heruntergeladene Sicherungen enthalten keine Zugangsdaten; Wiederherstellen ändert keine Zugänge. Heikle Aktionen
  verlangen nach 15 Minuten eine erneute Bestätigung
- **Nächtliche Debian-Updates** im Container um 2 Uhr mit anschließendem Neustart, einzuschalten mit
  `systemctl enable --now waidlabel-os-update.timer`

## v1.3.0-beta.2 – 2026-12-30 (Vorabversion zum Testen)

- **In Datei speichern** im Druckschritt: Etiketten ohne Drucker sichern (zählt wie ein Druck, bucht also ein) und
  später über **Aus Datei** drucken, ohne noch einmal zu buchen
- Einstellungen: **Datenbank sichern** (Datei samt Erlegerfotos), **wiederherstellen** (aus Datei oder automatischer
  Sicherung) und **Bewegungsdaten löschen** (Bestand, Strecke, Chargen, Historie – Stammdaten bleiben)
- Einstellungen: Bereiche auf- und zuklappbar, das Gerät merkt sich die offenen
- An Externe abgegebene Packungen sind in Strecke und Chargen ausgegraut wie entnommene
- Kopfzeile am Handy einzeilig; Einstellungen am Handy nicht mehr breiter als der Bildschirm
- Karte in der Strecke: **Luftbild** (weltweit) und **Luftbild Bayern** (offene Daten) als weitere Kartenarten;
  welche Karten angeboten werden und welche zuerst erscheint, steht in den Einstellungen

## v1.3.0-beta.1 – 2026-12-30 (Vorabversion zum Testen)

### Bedienung
- Menü in drei Gruppen (Etiketten, Lager, Verwaltung), Scannen und Lager oben auf der Startseite

### Lagerverwaltung
- Neuer Bereich **Lager** mit **Strecke** (erlegte Stücke: Wildart, Typ, Geschlecht, Erlegedatum, Erleger, Erlegeort,
  Gewicht aufgebrochen; nach Jagdjahr gruppiert), **Chargen** (fortlaufende Nummer je Wursttag) und **Lagerorten**
  mit Alterswarnung sowie externen Empfängern ohne Bestandsführung
- **Strecke** mit Piktogramm der Wildart und **Erlegerfotos** (aufnehmen oder auswählen, mehrere je Stück; werden im
  Browser verkleinert, Ortsdaten entfernt)
- **Karte** in der Strecke: Erlegeort aus den Geodaten des Fotos, per Tippen oder über den eigenen Standort setzen und
  den Pin verschieben; Übersicht aller Stücke, wahlweise als Geländekarte
- **Codes auf den Etiketten**: jede Wildfleisch-Packung bekommt einen eigenen Code, Wurst einen je Charge und Produkt;
  50×70 mit QR-Code, 50×30 nur mit Code (Platzhalter `{code}`, `{qr}`, `{charge}`, `{erlegedatum}`, `{erleger}` …)
- **Einbuchen beim Drucken**: Lagerort wählen (Fleisch je Packung, Wurst nach Mengen aufteilen, auch an Externe);
  ein erneuter Druck bucht nichts doppelt
- **Bestand** als Boxen, gruppiert nach **Wildart** oder **Lagerort** (Anzahl, Gesamtgewicht, Piktogramm; Lagerdauer,
  Antippen zeigt die einzelnen Packungen) oder als Liste; mit Suche, Alterswarnung, Entnehmen/Umlagern samt Rückgängig, Seite je Packung (Ziel des QR-Codes)
- **Scannen** mit der Kamera (oder Code eintippen): Packung zeigen, entnehmen oder umlagern; mit „Für weitere Scans merken“
  wird jede weitere Packung sofort gebucht (Rückgängig je Zeile, endet nach 2 Minuten ohne Scan)
- **Inventur** je Lagerort per Scan: fehlende Packungen ausbuchen, zusätzlich gefundene übernehmen; der Zählstand
  bleibt beim Neuladen erhalten
- Altbestand von Hand erfassen und Etiketten mit gleichem Code nachdrucken
- Stammdaten-Reiter **Wildtypen** (Kitz, Schmalreh, Überläufer … je Tierart)
- Einstellungen: Adresse für QR-Codes und erste Chargennummer

## v1.2.2 – 2026-12-13

### Piktogramme
- **Online suchen** unter Stammdaten → Piktogramme: game-icons.net, freie einfarbige Icon-Sets (über Iconify) und
  Wikimedia Commons durchsuchen und ein Bild mit einem Klick übernehmen, ohne es vorher herunterzuladen;
  Quelle und Lizenz werden mitgespeichert (Tooltip am Bild)

### iPhone & Dokumentation
- Hinweis auf der Startseite empfiehlt für iPhone/iPad Safari mit der Erweiterung
  [beacio](https://apps.apple.com/de/app/beacio/id6761301368) (statt Bluefy)
- README überarbeitet: Screenshots, Funktionen nach Bereichen, unterstützte Geräte, iOS mit beacio,
  Update & Backup, erste Schritte, Platzhalter, Datenschutz

## v1.2.1 – 2026-12-13

### Haushalt
- **Abgefüllt** und **MHD** je Label (Monat/Jahr, MHD-Schnellwahl +3 M/+6 M/+1 J/+2 J, Knopf „Abgefüllt: alle diesen
  Monat“); nur befüllte Angaben werden gedruckt. Platzhalter `{abfuellung}`, `{mhd}` und `{datumszeile}`
- Haushalt-Templates mit Datumszeile unten (unbearbeitete Standard-Templates werden beim Update angepasst)

## v1.2.0 – 2026-12-13

### Haushalt
- Neuer Bereich **Haushalt** (Startseite, Menü, `#/haushalt`) zum Beschriften von Behältern, Dosen und Vorräten:
  mehrere Labels in einer Liste mit Inhalt, optionalem Zusatz (z. B. „Type 405“) und Anzahl, auch Nachdruck aus der Historie
- Stammdaten-Reiter **Haushalt** mit Gruppen (Backen, Vorrat, Frühstück, Gewürze & Kräuter, Nüsse & Saaten) als Schnellauswahl
- 24 Haushalt-**Piktogramme** (game-icons.net, CC BY 3.0); Piktogramme haben jetzt eine Verwendung (Wild/Haushalt),
  damit z. B. „Salz“ nicht auf Bratwurst-Labels erscheint
- Templates **Haushalt 50×30** und **Haushalt 50×30 mit Piktogramm**, Platzhalter `{inhalt}` und `{zusatz}`
- Bestehende Installationen bekommen Templates und Piktogramme einmalig nachgetragen

### Templates
- Übersicht nach Verwendungszweck gruppiert (Wildfleisch, Bratwurst, Haushalt, Universell)

### Rezepte
- Knopf **Auf 1 kg normieren**: Rezept mit den tatsächlichen Mengen eingeben (auch „2,5 kg“) und auf 1 kg umrechnen
- Grammangaben in Rezepten, Rechner und Mengen-Schritt in ganzen Gramm (kleine Mengen mindestens 1 g);
  Hausrezepte (Seed) gerundet

## v1.1.2 – 2026-12-13

### Rezepte
- Schweinerückenfett/-speck mit **100 % Fett** (statt 85 %); bestehende Rezepte mit dem bisherigen Wert 85 % werden
  per Migration `0004` angepasst, eigene Werte bleiben
- Käse in den Hausrezepten ohne „(Milch)“ (auch in den Beispielrezepten)
- Beispielrezepte „Nürnberger Art“ und „Nürnberger mit Gouda“ entfernt (bestehende Installationen behalten sie)

## v1.1.1 – 2026-12-13

### Rezepte
- Hausrezepte **Merguez**, **Nürnberger**, **Gyros** und **Feuerwurst** (auf 1 kg Gesamtmasse umgerechnet,
  Reh als `{sorte}`, Gewürzmischungen/Chili/Paprika unter „Gewürze“). Bestehende Installationen bekommen sie per
  Migration `0003` vor die vorhandenen Zubereitungen, sofern es den Namen noch nicht gibt

## v1.1.0 – 2026-12-13

### Rezepte
- Neue Seite **Rezepte** (statt Reiter „Zubereitungen“ unter Stammdaten): Rezept je 1 kg als Tabelle mit
  Zutat, g je kg, **% drucken**, **Label-Gruppe** und **Fett %**; Vorschau der Zutatenliste
- **Label-Gruppen:** Einzelgewürze werden für das Etikett zu „Gewürze“ zusammengefasst (nach Gesamtgewicht
  einsortiert), im Rezept bleiben sie einzeln
- Prozentangabe je Zutat abwählbar (z. B. Salz, Wasser, Gewürze)
- **Fettgehalt** aus Zutaten mit Fettanteil (z. B. Rückenspeck 85 %) im Rezept, Rechner und Mengen-Schritt
- **Rechner:** „Ich habe 2 kg Reh“ oder Gesamtmenge → alle Mengen der Charge, optional mit Sorte
  (Mischsorten hälftig)
- Bratwurst-Wizard (Mengen): Haken „%“ je Zeile, Gruppen-Hinweis, Fettgehalt
- Beispielrezepte mit aufgeschlüsselten Gewürzen. Bestehende Installationen behalten ihre Rezepte; die neuen
  Beispiele über Rezepte → „Standard wiederherstellen“ (ersetzt alle Zubereitungen)

## v1.0.0 – 2026-12-13

Erste stabile Version.

### Etiketten
- **Wildfleisch-Wizard:** Template → Tierart → Produktionsdatum → Labelliste (Schnellauswahl gängiger
  Zuschnitte, Freitext, Gewicht in g/kg, Anzahl) → Vorschau & Druck
- **Bratwurst-Wizard:** Template → Sorte → Zubereitung → **Mengen** → Angaben → Druck. Rezepte je 1 kg
  werden auf die Gesamtmenge der Charge hochgerechnet; Anteile absteigend nach Gewicht (LMIV), Zutaten
  ohne Menge ohne Prozent. Mischsorten (Reh/Wildschwein) werden aufgeteilt
- **Historie** mit Nachdruck (Datum anpassen), inkl. Mengen der Charge
- **Piktogramme** je Tierart bzw. aus den Zutaten (`{piktogramme|9mm}`)

### Templates
- Eingebauter Designer (niimblue), Platzhalter, Import/Export im niimblue-Format
- Start-Templates 50×30 und 50×70 quer mit Produktlogos WAIDFLEISCH / WAIDWURSCHT, Schrift Josefin Sans
- Auflösung je Template (203/300 dpi); beim Druck automatische Umrechnung auf den Drucker (z. B. B1 Pro)
- Automatische Vorschaubilder, „Standard wiederherstellen“

### Verwaltung
- Stammdaten (Tierarten, Zuschnitte, Wurstsorten, Zubereitungen mit Rezept, Piktogramme) mit
  Mehrfachauswahl, Löschen und „Standard wiederherstellen“
- Eigene Schriften und Logos zentral für alle Geräte, individuelle Platzhalter
- Druckerstatus mit Etiketten-Verbrauch (RFID) und Papierformat
- Hell-/Dunkelmodus, Versionsanzeige

### Betrieb
- Proxmox-LXC-Installer (Einzeiler), Update-Skript, tägliches SQLite-Backup, systemd
- Drucken per Web Bluetooth/Serial im Browser (HTTPS erforderlich)
