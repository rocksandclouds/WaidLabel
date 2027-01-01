#!/usr/bin/env bash
# WaidLabel – installation in a fresh Debian 12/13 LXC container (SQLite + app).
#
# Run as root inside the container:
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/rocksandclouds/WaidLabel/main/deploy/install.sh)"
# or from a checkout:
#   bash deploy/install.sh
#
# Running it again updates the installation (code, venv, frontend, migrations, systemd).
#
# Optional environment variables:
#   WAIDLABEL_REPO         git URL            (default: https://github.com/rocksandclouds/WaidLabel.git)
#   WAIDLABEL_REF          branch/tag         (default: main)
#   WAIDLABEL_DIR          install directory  (default: /opt/waidlabel)
#   WAIDLABEL_PORT         HTTP port          (default: 8080)
#   WAIDLABEL_SKIP_FETCH=1 use the code already in WAIDLABEL_DIR (no git clone/fetch),
#                          e.g. when it was copied in by deploy/pve/waidlabel-lxc.sh
set -Eeuo pipefail

REPO="${WAIDLABEL_REPO:-https://github.com/rocksandclouds/WaidLabel.git}"
REF="${WAIDLABEL_REF:-main}"
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
PORT="${WAIDLABEL_PORT:-8080}"
APP_USER="waidlabel"

info() { echo -e "\e[1;34m[WaidLabel]\e[0m $*"; }
ok() { echo -e "\e[1;32m[ OK ]\e[0m $*"; }
die() {
  echo -e "\e[1;31m[FEHLER]\e[0m $*" >&2
  exit 1
}
trap 'die "Abbruch in Zeile $LINENO: $BASH_COMMAND"' ERR

[[ $EUID -eq 0 ]] || die "Bitte als root ausführen."
# shellcheck source=/dev/null
. /etc/os-release
[[ "${ID:-}" == "debian" ]] || info "Achtung: getestet für Debian 12/13, gefunden: ${PRETTY_NAME:-unbekannt}"

export LANG=C.UTF-8 LC_ALL=C.UTF-8
cd /

info "Installiere Systempakete …"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv git curl xz-utils ca-certificates sqlite3 >/dev/null
ok "Systempakete installiert"

if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

if [[ "${WAIDLABEL_SKIP_FETCH:-0}" == "1" ]]; then
  [[ -f "$APP_DIR/pyproject.toml" ]] || die "WAIDLABEL_SKIP_FETCH=1, aber kein Code in $APP_DIR"
  info "Verwende vorhandenen Code in $APP_DIR"
elif [[ -d "$APP_DIR/.git" ]]; then
  info "Lade WaidLabel ($REF) …"
  git -C "$APP_DIR" fetch -q origin "$REF"
  git -C "$APP_DIR" checkout -q -B "$REF" FETCH_HEAD
else
  info "Lade WaidLabel ($REF) …"
  mkdir -p "$APP_DIR"
  git clone -q --branch "$REF" "$REPO" "$APP_DIR"
fi
[[ -d "$APP_DIR/.git" ]] && git config --system --add safe.directory "$APP_DIR" 2>/dev/null || true
chmod 755 "$APP_DIR"
ok "Quellcode in $APP_DIR"

if [[ ! -f "$APP_DIR/.env" ]]; then
  info "Schreibe $APP_DIR/.env …"
  cat >"$APP_DIR/.env" <<ENV
WAIDLABEL_DATA_DIR=${APP_DIR}/data
WAIDLABEL_HOST=0.0.0.0
WAIDLABEL_PORT=${PORT}
WAIDLABEL_BACKUP_KEEP_DAYS=14
# IP des Reverse Proxys (mehrere mit Komma): nur dann sieht WaidLabel die echten Absender-Adressen
#WAIDLABEL_TRUSTED_PROXIES=192.168.1.10
ENV
fi
chown root:"$APP_USER" "$APP_DIR/.env"
chmod 640 "$APP_DIR/.env"
mkdir -p "$APP_DIR/data"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/data"
# Datenbank und Sicherungen enthalten Zugangsdaten
chmod 700 "$APP_DIR/data"

bash "$APP_DIR/deploy/build-frontend.sh"

info "Installiere Python-Abhängigkeiten (venv) …"
[[ -x "$APP_DIR/.venv/bin/python" ]] || python3 -m venv "$APP_DIR/.venv"
# nur die Versionen aus requirements.lock, gegen die Prüfsumme geprüft und ohne fremden Code beim Installieren auszuführen
"$APP_DIR/.venv/bin/pip" install -q --disable-pip-version-check --require-hashes --only-binary :all: -r "$APP_DIR/requirements.lock"
# Nicht editierbar: das gebaute Frontend (waidlabel/web/dist) wird mit ins Paket kopiert
"$APP_DIR/.venv/bin/pip" install -q --disable-pip-version-check --force-reinstall --no-deps --no-build-isolation "$APP_DIR"
"$APP_DIR/.venv/bin/pip" check >/dev/null || die "Python-Pakete passen nicht zusammen: $APP_DIR/.venv/bin/pip check"
ok "Python-Umgebung bereit"

info "Datenbank (Migrationen + Startdaten) …"
(cd "$APP_DIR" && runuser -u "$APP_USER" -- "$APP_DIR/.venv/bin/waidlabel" init)
ok "Datenbank aktuell"

info "Richte Dienste ein …"
install -m 644 "$APP_DIR"/deploy/systemd/waidlabel*.service "$APP_DIR"/deploy/systemd/waidlabel*.timer /etc/systemd/system/
install -m 755 "$APP_DIR/deploy/waidlabel-cli.sh" /usr/local/bin/waidlabel
systemctl daemon-reload
systemctl enable -q waidlabel.service waidlabel-backup.timer
systemctl restart waidlabel.service
systemctl start waidlabel-backup.timer
sleep 2
systemctl is-active --quiet waidlabel.service || die "Dienst startet nicht: journalctl -u waidlabel -n 50"
ok "Dienst waidlabel und tägliches Backup aktiv"

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
ok "Fertig! WaidLabel läuft auf http://${IP:-<container-ip>}:${PORT}"
echo "   Wichtig: Drucken per Bluetooth/USB geht nur über HTTPS (Reverse Proxy) oder localhost."
# solange es noch keinen Zugang gibt: Link für den ersten Administrator
/usr/local/bin/waidlabel login-link --first
echo "   Update:        bash $APP_DIR/deploy/update.sh"
echo "   Backup sofort: systemctl start waidlabel-backup.service"
