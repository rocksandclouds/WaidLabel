# Installation & Betrieb

## Variante 1: Einzeiler auf dem Proxmox-Host

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/pve/waidlabel-lxc.sh)"
```

Legt einen unprivilegierten Debian-LXC an (Standard: 2 CPU, 2 GB RAM, 6 GB Disk, DHCP, Port 8080)
und installiert WaidLabel. Variablen im Stil der Community Scripts, z. B.
`var_ctid=120 var_net=192.168.1.60/24 var_gateway=192.168.1.1 var_defaults=1 bash -c "$(curl …)"`.
Privates Repository: `WAIDLABEL_GITHUB_TOKEN=<token>`. Aus einem lokalen Checkout:
`bash deploy/pve/waidlabel-lxc.sh` (nimmt `git archive HEAD`).

## Variante 2: In einem vorhandenen Container

Als root im Debian-12/13-LXC:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/install.sh)"
```

Das Skript installiert Python/venv, baut das Frontend (lädt dafür einmalig ein portables
Node.js nach `/opt/waidlabel/.node`, kein Systempaket; gebaut wird ohne Root-Rechte als Benutzer `waidlabel-build`), richtet SQLite-Datenbank, systemd-Dienst
`waidlabel` und ein tägliches Backup ein. Erneut ausführen = Update.

| Pfad | Inhalt |
|---|---|
| `/opt/waidlabel` | Code, venv, `.env` |
| `/opt/waidlabel/data/waidlabel.db` | Datenbank (SQLite) |
| `/opt/waidlabel/data/backups/` | tägliche Sicherungen der Datenbank (14 Tage) |
| `/opt/waidlabel/data/photos/` | Erlegerfotos – **nicht** in den Datenbank-Sicherungen enthalten, bei eigener Sicherung mitkopieren (oder *Einstellungen → Sicherung herunterladen*, enthält beides) |

## HTTPS (erforderlich zum Drucken)

Web Bluetooth/Web Serial funktionieren nur über HTTPS oder `localhost`. WaidLabel selbst spricht
HTTP auf Port 8080 – davor gehört ein Reverse Proxy mit Zertifikat, z. B. NGINX Proxy Manager,
Traefik oder Caddy:

```
waidlabel.example.lan {
    reverse_proxy 192.168.1.60:8080
}
```

**Nur zum Testen** ohne Proxy: in Chrome `chrome://flags/#unsafely-treat-insecure-origin-as-secure`
öffnen, `http://<container-ip>:8080` eintragen und Chrome neu starten.

## Anmeldung

Ohne Anmeldung ist nichts erreichbar. Den ersten Zugang legst du auf dem Server an (auch nach dem Update von 1.x,
vorhandene Daten bleiben):

```bash
waidlabel login-link              # zeigt einen Link, im Browser öffnen und Zugang einrichten
```

- **Passkey** (empfohlen): Fingerabdruck, Gesicht oder PIN. Passkeys gelten nur unter der festen https-Adresse
  (*Einstellungen → Lagerverwaltung → Adresse für QR-Codes und Passkeys*). Wird sie geändert, müssen alle ihre Passkeys
  neu anlegen.
- **Passwort + Code-App** (TOTP) für Geräte ohne Passkey, mit Wiederherstellungscodes.

Was es vor Version 2 schon gab (Bestand, Lagerorte, Strecke, Historie), gehört danach dem ersten Administrator. Privates in
der Strecke sehen auch Administratoren nicht in der App, es steht aber in jeder Sicherung.

### Bevor die Installation im Internet steht

- Nur den Reverse Proxy freigeben, nie Port 8080. Im Heimnetz Port 8080 per Firewall auf den Proxy beschränken.
- `WAIDLABEL_TRUSTED_PROXIES` setzen (siehe unten). Steht vor dem Proxy noch ein weiterer oder ein NAT, erscheinen alle
  Benutzer mit derselben Adresse; dann teilen sie sich auch die Sperre nach Fehlversuchen.
- Debian im Container aktuell halten, am besten automatisch: `systemctl enable --now waidlabel-os-update.timer`. Jede Nacht
  um 2 Uhr (deutsche Zeit) werden die Datenbank gesichert, die Debian-Updates installiert und der Container neu gestartet.
  Geht dabei etwas schief, bleibt er ohne Neustart an: `journalctl -u waidlabel-os-update`. Andere Uhrzeit:
  `systemctl edit waidlabel-os-update.timer` mit `[Timer]`, einer leeren Zeile `OnCalendar=` und der neuen Zeit darunter.
  WaidLabel selbst wird dabei nicht aktualisiert.
- SSH nur mit Schlüssel (`PasswordAuthentication no`) oder ganz aus: `systemctl disable --now ssh`. Die Konsole in Proxmox
  und `pct enter` gehen weiterhin.
- Container **unprivilegiert** lassen (macht der Installer so) und keine Host-Ordner oder Geräte hineinreichen. Den
  Proxmox-Host selbst aktuell halten, denn alle Container teilen sich seinen Kernel.

Weitere Benutzer lädt ein Administrator unter *Verwaltung → Benutzer* per Link ein. Zugang verloren: Dort einen neuen
Link erstellen, oder als letzter Administrator auf dem Server `waidlabel login-link --user NAME`.

**Reverse Proxy eintragen:** Damit die Sperre nach Fehlversuchen den richtigen Absender trifft, in
`/opt/waidlabel/.env` die IP des Proxys angeben und den Dienst neu starten (`systemctl restart waidlabel`):

```
WAIDLABEL_TRUSTED_PROXIES=192.168.1.10
```

Der Proxy muss `X-Forwarded-For` und `X-Forwarded-Proto` setzen. Fehlt der Eintrag, steht unter *Benutzer* ein Hinweis
mit der passenden IP. Fehlgeschlagene Anmeldungen stehen im Log als `Anmeldung fehlgeschlagen ip=… name=…` (z. B. für
fail2ban).

## Befehle

```bash
waidlabel backup                  # Sicherung sofort
systemctl stop waidlabel && waidlabel restore /opt/waidlabel/data/backups/<datei>.db && systemctl start waidlabel
bash /opt/waidlabel/deploy/update.sh               # Update (Backup → Code → Build → Migration → Neustart)
journalctl -u waidlabel -f                          # Log
```

Sichern, Wiederherstellen und das Löschen der Bewegungsdaten (Bestand, Strecke, Chargen, Historie) geht auch in der
App unter **Einstellungen** (nur Administratoren). Vor dem Wiederherstellen und Löschen wird automatisch eine Sicherung
angelegt. Die heruntergeladene Datei enthält keine Zugangsdaten; die Sicherungen auf dem Server schon. Beim
Wiederherstellen in der App bleiben die Zugänge der laufenden Installation erhalten, `waidlabel restore` ersetzt auch sie.

## Drucken

1. WaidLabel in Chrome/Edge (Desktop oder Android) über HTTPS öffnen. Auf iPhone/iPad: Safari mit der
   Erweiterung [beacio](https://apps.apple.com/de/app/beacio/id6761301368) (nur Bluetooth, siehe README).
2. Oben rechts Bluetooth (oder USB) wählen und verbinden.
3. Wizard durchlaufen, im letzten Schritt „Drucken“. Druckdichte, Etikettentyp usw. stehen
   unter „Vorschau & Druckeinstellungen“ (mit dem Schloss-Symbol pro Gerät merken).
