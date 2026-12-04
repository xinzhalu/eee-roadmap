#!/bin/bash
# Build bilingual eee-roadmap:
#   /      -> English (content/)
#   /zh/   -> Chinese (content-zh/)
# Strategy: build EN, save data json; build ZH by swapping only the GENERATED
# json files (never touch handwritten src/data/index.ts, circuits/, pcb/, ...)
set -e
cd /home/pine/websites/eee-roadmap
DIST_ROOT="$PWD"

# generated json files (safe to overwrite)
GEN_JSON="advanced.json advanced-power-system-analysis.json concept-library.json core.json
distributed-generation.json fundamentals.json _glossary.json graph-data.json
power-system-fundamentals.json search-index.json standards-index.json"

snapshot() {  # $1 = target dir
  local d="$1"; rm -rf "$d"; mkdir -p "$d"
  for f in $GEN_JSON; do [ -f "src/data/$f" ] && cp "src/data/$f" "$d/"; done
  # public/data is also generated (client-side fetch payloads)
  mkdir -p "$d/public"
  for f in concept-library.json standards.json; do
    [ -f "public/data/$f" ] && cp "public/data/$f" "$d/public/"
  done
}
restore() {   # $1 = source dir
  local s="$1"
  for f in $GEN_JSON; do [ -f "$s/$f" ] && cp "$s/$f" "src/data/"; done
  mkdir -p public/data
  for f in concept-library.json standards.json; do
    [ -f "$s/public/$f" ] && cp "$s/public/$f" "public/data/"
  done
}

echo "== 1/7 build ZH data =="
mv content content-en
cp -r content-zh content
npm run build:data > /tmp/eee-datazh.log 2>&1 || { echo "ZH data FAILED"; rm -rf content; mv content-en content; exit 1; }
snapshot /tmp/eee-data-zh
echo "  ZH data saved"

echo "== 2/7 restore EN content + rebuild EN data =="
rm -rf content && mv content-en content
npm run build:data > /tmp/eee-dataen.log 2>&1 || { echo "EN data FAILED"; exit 1; }
snapshot /tmp/eee-data-en
echo "  EN data saved"

echo "== 3/7 astro build EN =="
rm -rf dist dist-en dist-zh
npx astro build > /tmp/eee-build-en.log 2>&1 || { echo "EN build FAILED"; tail -15 /tmp/eee-build-en.log; exit 1; }
mv dist dist-en
echo "  EN pages: $(find dist-en -name 'index.html' | wc -l)"

echo "== 4/7 astro build ZH (base=/zh) =="
restore /tmp/eee-data-zh
mv content content-en
cp -r content-zh content
npx astro build --base /zh > /tmp/eee-build-zh.log 2>&1 || { echo "ZH build FAILED"; tail -15 /tmp/eee-build-zh.log; rm -rf content; mv content-en content; exit 1; }
mv dist dist-zh
rm -rf content && mv content-en content
echo "  ZH pages: $(find dist-zh -name 'index.html' | wc -l)"

echo "== 5/7 restore EN data =="
restore /tmp/eee-data-en

echo "== 6/7 merge =="
cp -r dist-en dist
mkdir -p dist/zh
cp -r dist-zh/. dist/zh/
rm -rf dist-en dist-zh
echo "  merged pages: $(find dist -name 'index.html' | wc -l)"

echo "== 7/7 verify =="
python3 - <<'PY'
import re
def cjk(p):
    try:
        return len(re.findall(r'[\u4e00-\u9fff]', open(p,encoding='utf-8').read()))
    except FileNotFoundError:
        return -1
print(f"  /learn/pcb/     cjk={cjk('dist/learn/pcb/index.html')}  (expect ~0)")
print(f"  /zh/learn/pcb/  cjk={cjk('dist/zh/learn/pcb/index.html')}  (expect >0)")
PY
echo "== 8/8 restart nginx (dist inode changed) =="
docker restart eee-roadmap >/dev/null 2>&1 && echo "  container restarted"
echo "DONE"
