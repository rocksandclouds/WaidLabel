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
Node.js nach `/opt/waidlabel/.node`, kein Systempaket), richtet SQLite-Datenbank, systemd-Dienst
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

## Befehle

```bash
waidlabel backup                  # Sicherung sofort
systemctl stop waidlabel && waidlabel restore /opt/waidlabel/data/backups/<datei>.db && systemctl start waidlabel
bash /opt/waidlabel/deploy/update.sh               # Update (Backup → Code → Build → Migration → Neustart)
journalctl -u waidlabel -f                          # Log
```

Sichern, Wiederherstellen und das Löschen der Bewegungsdaten (Bestand, Strecke, Chargen, Historie) geht auch in der
App unter **Einstellungen**. Vor dem Wiederherstellen und Löschen wird automatisch eine Sicherung angelegt. Da es
keinen Login gibt, kann das jeder, der die App erreicht.

## Drucken

1. WaidLabel in Chrome/Edge (Desktop oder Android) über HTTPS öffnen. Auf iPhone/iPad: Safari mit der
   Erweiterung [beacio](https://apps.apple.com/de/app/beacio/id6761301368) (nur Bluetooth, siehe README).
2. Oben rechts Bluetooth (oder USB) wählen und verbinden.
3. Wizard durchlaufen, im letzten Schritt „Drucken“. Druckdichte, Etikettentyp usw. stehen
   unter „Vorschau & Druckeinstellungen“ (mit dem Schloss-Symbol pro Gerät merken).
