#!/usr/bin/env bash
# Builds the Svelte frontend into waidlabel/web/dist.
# Uses a portable Node.js in $APP_DIR/.node (no system package); skipped when the
# code already contains a built frontend (e.g. release archive) and frontend/ is unchanged.
# As root the build itself runs as the user waidlabel-build in a temporary directory: it executes code of several
# hundred npm packages, which must neither get root rights nor see the database.
set -Eeuo pipefail
APP_DIR="${WAIDLABEL_DIR:-/opt/waidlabel}"
# Neue Version: Prüfsummen aus https://nodejs.org/dist/vX.Y.Z/SHASUMS256.txt mit eintragen
NODE_VERSION="22.24.0"
SHA_x64="d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2"
SHA_arm64="2c80687029b236cb3db838be270e061391b6cee0bf32ac9aa303a3f15c405152"
NODE_DIR="$APP_DIR/.node"
DIST="$APP_DIR/waidlabel/web/dist"
STAMP="$DIST/.source-hash"
BUILD_USER="waidlabel-build"

info() { echo -e "\e[1;34m[WaidLabel]\e[0m $*"; }
die() {
  echo -e "\e[1;31m[FEHLER]\e[0m $*" >&2
  exit 1
}

hash="$(cd "$APP_DIR/frontend" && find src public index.html package.json package-lock.json vite.config.ts svelte.config.js tsconfig.json -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)"
if [[ "${WAIDLABEL_FORCE_BUILD:-0}" != "1" && -f "$DIST/index.html" && -f "$STAMP" && "$(cat "$STAMP")" == "$hash" ]]; then
  info "Frontend ist aktuell ($hash)"
  exit 0
fi

case "$(uname -m)" in
  x86_64) arch=x64 sha="$SHA_x64" ;;
  aarch64) arch=arm64 sha="$SHA_arm64" ;;
  *) die "Nicht unterstützte Architektur: $(uname -m)" ;;
esac

TMP="$(mktemp -d /var/tmp/waidlabel-build.XXXXXX)"
cleanup() {
  # nichts aus dem Build darf weiterlaufen
  [[ $EUID -ne 0 ]] || pkill -KILL -u "$BUILD_USER" 2>/dev/null || true
  rm -rf "$TMP"
}
trap cleanup EXIT

if [[ ! -x "$NODE_DIR/bin/node" || "$(cat "$NODE_DIR/.sha256" 2>/dev/null)" != "$sha" ]]; then
  info "Lade Node.js $NODE_VERSION (nur für den Build) …"
  curl -fsSL -o "$TMP/node.tar.xz" "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.xz"
  echo "$sha  $TMP/node.tar.xz" | sha256sum -c --status - || die "Prüfsumme von Node.js stimmt nicht."
  rm -rf "$NODE_DIR"
  mkdir -p "$NODE_DIR"
  tar -xJf "$TMP/node.tar.xz" -C "$NODE_DIR" --strip-components=1 --no-same-owner
  rm "$TMP/node.tar.xz"
  echo "$sha" >"$NODE_DIR/.sha256"
fi

info "Baue Frontend (dauert 1–3 Minuten) …"
WORK="$TMP/work"
mkdir -p "$WORK/home" "$WORK/waidlabel/web"
(cd "$APP_DIR" && tar -c --exclude=node_modules frontend) | tar -x -C "$WORK" --no-same-owner
as_build=(env -i)
if [[ $EUID -eq 0 ]]; then
  id "$BUILD_USER" >/dev/null 2>&1 || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$BUILD_USER"
  chmod 711 "$TMP"
  chown -R "$BUILD_USER:" "$WORK"
  as_build=(runuser -u "$BUILD_USER" -- env -i)
fi
# ohne Installationsskripte der Pakete; npm prüft jedes Paket gegen die Prüfsumme in package-lock.json
# shellcheck disable=SC2016  # $1 füllt erst die innere Shell
"${as_build[@]}" HOME="$WORK/home" LANG=C.UTF-8 PATH="$NODE_DIR/bin:/usr/bin:/bin" bash -euc '
  cd "$1/frontend"
  npm ci --ignore-scripts --no-audit --no-fund --no-update-notifier --loglevel=error
  node node_modules/vite/bin/vite.js build --logLevel error
' build "$WORK" </dev/null

OUT="$WORK/waidlabel/web/dist"
if [[ $EUID -eq 0 ]]; then
  pkill -KILL -u "$BUILD_USER" 2>/dev/null || true
  chown -hR root:root "$WORK"
fi
[[ -f "$OUT/index.html" ]] || die "Build unvollständig."
[[ -z "$(find "$OUT" ! -type f ! -type d -print -quit)" ]] || die "Unerwartete Dateien im Build."
rm -rf "$DIST"
mkdir -p "$DIST"
cp -r "$OUT/." "$DIST/"
chmod -R u=rwX,go=rX "$DIST"
echo "$hash" >"$STAMP"
rm -rf "$APP_DIR/frontend/node_modules"
info "Frontend gebaut ($hash)"
