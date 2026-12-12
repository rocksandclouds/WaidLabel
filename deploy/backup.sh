#!/usr/bin/env bash
# WaidLabel – SQLite backup (consistent while running) to /opt/waidlabel/data/backups,
# old backups are removed after WAIDLABEL_BACKUP_KEEP_DAYS (default 14).
set -euo pipefail
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
[[ -x "$APP_DIR/.venv/bin/waidlabel" ]] || { echo "Noch nicht installiert – kein Backup."; exit 0; }
[[ -f "$APP_DIR/data/waidlabel.db" ]] || { echo "Noch keine Datenbank – kein Backup."; exit 0; }
cd "$APP_DIR"
exec runuser -u waidlabel -- "$APP_DIR/.venv/bin/waidlabel" backup
