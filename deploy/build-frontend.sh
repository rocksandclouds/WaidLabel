#!/usr/bin/env bash
# Builds the Svelte frontend into waidlabel/web/dist.
# Uses a portable Node.js in $APP_DIR/.node (no system package); skipped when the
# code already contains a built frontend (e.g. release archive) and frontend/ is unchanged.
set -Eeuo pipefail
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
NODE_VERSION="${WAIDLABEL_NODE_VERSION:-22.12.0}"
NODE_DIR="$APP_DIR/.node"
DIST="$APP_DIR/waidlabel/web/dist"
STAMP="$DIST/.source-hash"

info() { echo -e "\e[1;34m[WaidLabel]\e[0m $*"; }

hash="$(cd "$APP_DIR/frontend" && find src public index.html package.json package-lock.json vite.config.ts svelte.config.js tsconfig.json -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)"
if [[ "${WAIDLABEL_FORCE_BUILD:-0}" != "1" && -f "$DIST/index.html" && -f "$STAMP" && "$(cat "$STAMP")" == "$hash" ]]; then
  info "Frontend ist aktuell ($hash)"
  exit 0
fi

case "$(uname -m)" in
  x86_64) arch=x64 ;;
  aarch64) arch=arm64 ;;
  *) echo "Nicht unterstützte Architektur: $(uname -m)" >&2; exit 1 ;;
esac

if [[ ! -x "$NODE_DIR/bin/node" || "$("$NODE_DIR/bin/node" -v)" != "v$NODE_VERSION" ]]; then
  info "Lade Node.js $NODE_VERSION (nur für den Build) …"
  rm -rf "$NODE_DIR"
  mkdir -p "$NODE_DIR"
  curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.xz" |
    tar -xJ -C "$NODE_DIR" --strip-components=1
fi
export PATH="$NODE_DIR/bin:$PATH"

info "Baue Frontend (dauert 1–3 Minuten) …"
cd "$APP_DIR/frontend"
npm ci --no-audit --no-fund --loglevel=error
npx vite build --logLevel warn
echo "$hash" >"$STAMP"
# node_modules wird nur zum Bauen gebraucht (~300 MB)
rm -rf node_modules
info "Frontend gebaut ($hash)"
