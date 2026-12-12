#!/usr/bin/env bash
# Wrapper installed as /usr/local/bin/waidlabel: runs the CLI as service user.
set -euo pipefail
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
cd "$APP_DIR"
if [[ $EUID -eq 0 ]]; then
  exec runuser -u waidlabel -- "$APP_DIR/.venv/bin/waidlabel" "$@"
fi
exec "$APP_DIR/.venv/bin/waidlabel" "$@"
