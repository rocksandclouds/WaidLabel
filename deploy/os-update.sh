#!/usr/bin/env bash
# WaidLabel – nightly Debian updates inside the container, then restart.
# Started by waidlabel-os-update.timer (opt-in, see docs/INSTALL.md):
#   systemctl enable --now waidlabel-os-update.timer
# Updates the system packages only; WaidLabel itself is updated with deploy/update.sh.
# If anything fails, the container is not restarted: journalctl -u waidlabel-os-update
set -Eeuo pipefail
export LANG=C.UTF-8 LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a TERM=dumb NO_COLOR=1
cd /
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
trap 'echo "Abbruch in Zeile $LINENO: $BASH_COMMAND – kein Neustart" >&2' ERR
[[ $EUID -eq 0 ]] || { echo "Bitte als root ausführen." >&2; exit 1; }

# vorhandene Konfigurationsdateien behalten, auf ein laufendes apt warten
APT=(apt-get -q -y -o DPkg::Lock::Timeout=900 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)

bash "$APP_DIR/deploy/backup.sh"

dpkg --configure -a
# nachts kann das Netz kurz weg sein; ohne Error-Mode meldet apt fehlende Listen nur als Warnung
for try in 1 2 3; do
  "${APT[@]}" -o APT::Update::Error-Mode=any update && break
  [[ $try -lt 3 ]] || { echo "Paketlisten nicht geladen – kein Neustart" >&2; exit 1; }
  sleep 60
done
# --with-new-pkgs: auch Updates mit neuen Abhängigkeiten, entfernt aber nie Pakete
"${APT[@]}" --with-new-pkgs upgrade
"${APT[@]}" clean

echo "Updates fertig, Neustart …"
systemctl --no-block reboot
