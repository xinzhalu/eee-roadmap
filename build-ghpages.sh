#!/bin/bash
# Build the bilingual site for GitHub Pages.
#
# Usage:
#   ./build-ghpages.sh <base-path> [site-url]
#
# Examples:
#   # project page:  https://<user>.github.io/<repo>/
#   ./build-ghpages.sh /eee-roadmap/ https://<user>.github.io
#
#   # user/org page: https://<user>.github.io/
#   ./build-ghpages.sh / https://<user>.github.io
#
#   # custom domain: https://example.com/
#   ./build-ghpages.sh / https://example.com
#
# Output: ./dist-ghpages  (push this to the gh-pages branch)
set -e
cd "$(dirname "$0")"

BASE="${1:-/}"
SITE="${2:-}"

# normalise: ensure leading and trailing slash
[[ "$BASE" == /* ]] || BASE="/$BASE"
[[ "$BASE" == */ ]] || BASE="$BASE/"

# ---- EN base = BASE ; ZH base = BASE + zh/ ----
ZH_BASE="${BASE}zh/"
if [ "$BASE" = "/" ]; then ZH_BASE="/zh/"; fi

echo "== EN base: $BASE"
echo "== ZH base: $ZH_BASE"

DIST_ROOT=dist-ghpages
rm -rf "$DIST_ROOT" dist-en dist-zh-gp

# ---------------- EN ----------------
echo "== build data (EN) =="
npm run build:data > /tmp/gp-data-en.log 2>&1 || { tail -20 /tmp/gp-data-en.log; exit 1; }
rm -rf /tmp/gp-data-en-snap && cp -r src/data /tmp/gp-data-en-snap

echo "== astro build EN =="
ARGS=(build --base "$BASE")
[ -n "$SITE" ] && ARGS+=(--site "$SITE")
npx astro "${ARGS[@]}" > /tmp/gp-en.log 2>&1 || { tail -20 /tmp/gp-en.log; exit 1; }
mv dist dist-en
echo "   EN pages: $(find dist-en -name 'index.html' | wc -l)"

# ---------------- ZH ----------------
echo "== build data (ZH) =="
mv content content-en-swap
cp -r content-zh content
npm run build:data > /tmp/gp-data-zh.log 2>&1 || { mv content-en-swap content; tail -20 /tmp/gp-data-zh.log; exit 1; }
rm -rf /tmp/gp-data-zh-snap && cp -r src/data /tmp/gp-data-zh-snap

echo "== astro build ZH =="
ARGS=(build --base "$ZH_BASE")
[ -n "$SITE" ] && ARGS+=(--site "$SITE")
npx astro "${ARGS[@]}" > /tmp/gp-zh.log 2>&1 || { mv content-en-swap content; tail -20 /tmp/gp-zh.log; exit 1; }
mv dist dist-zh-gp
rm -rf content && mv content-en-swap content
echo "   ZH pages: $(find dist-zh-gp -name 'index.html' | wc -l)"

# restore EN data
rm -rf src/data && cp -r /tmp/gp-data-en-snap src/data

# ---------------- merge ----------------
echo "== merge =="
mkdir -p "$DIST_ROOT"
cp -r dist-en/. "$DIST_ROOT"/
ZH_SUB="$DIST_ROOT/zh"
mkdir -p "$ZH_SUB"
cp -r dist-zh-gp/. "$ZH_SUB"/

# GitHub Pages: no Jekyll processing
touch "$DIST_ROOT/.nojekyll"

# 404 page (use EN one so deep links show something)
if [ -f "$DIST_ROOT/404.html" ]; then :; fi

rm -rf dist-en dist-zh-gp
echo "   total pages: $(find "$DIST_ROOT" -name 'index.html' | wc -l)"
echo "   output: $PWD/$DIST_ROOT"
echo DONE
