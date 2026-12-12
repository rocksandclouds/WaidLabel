#!/usr/bin/env bash
# WaidLabel – update: backup, fetch code, build frontend, install, migrate, restart.
#   bash /opt/waidlabel/deploy/update.sh            # newest commit of the current branch
#   WAIDLABEL_REF=v0.2.0 bash /opt/waidlabel/deploy/update.sh
#   WAIDLABEL_SKIP_FETCH=1 …   code was already replaced (deploy/pve/waidlabel-lxc.sh update)
set -Eeuo pipefail
export LANG=C.UTF-8 LC_ALL=C.UTF-8 LANGUAGE=
cd /
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"

info() { echo -e "\e[1;34m[WaidLabel]\e[0m $*"; }
trap 'echo -e "\e[1;31m[FEHLER]\e[0m Abbruch in Zeile $LINENO: $BASH_COMMAND" >&2' ERR
[[ $EUID -eq 0 ]] || { echo "Bitte als root ausführen." >&2; exit 1; }

info "Backup vor dem Update …"
bash "$APP_DIR/deploy/backup.sh"

if [[ "${WAIDLABEL_SKIP_FETCH:-0}" != "1" && -d "$APP_DIR/.git" ]]; then
  REF="${WAIDLABEL_REF:-$(git -C "$APP_DIR" rev-parse --abbrev-ref HEAD)}"
  OLD="$(git -C "$APP_DIR" rev-parse --short HEAD)"
  info "Hole Code ($REF) …"
  git -C "$APP_DIR" fetch -q --tags origin "$REF"
  git -C "$APP_DIR" checkout -q -B "$REF" FETCH_HEAD 2>/dev/null || git -C "$APP_DIR" checkout -q "$REF"
  info "Version $OLD → $(git -C "$APP_DIR" rev-parse --short HEAD)"
fi

# install.sh ist idempotent und erledigt den Rest
WAIDLABEL_SKIP_FETCH=1 bash "$APP_DIR/deploy/install.sh"
