#!/bin/bash
# Translate remaining content-zh YAML files one at a time (resumable).
cd /home/pine/websites/eee-roadmap
export PYTHONUNBUFFERED=1

for f in content-zh/tracks/*.yaml content-zh/concepts/*.yaml content-zh/standards/*.yaml content-zh/_glossary.yaml content-zh/sample.yaml; do
  [ -f "$f" ] || continue
  # skip if already >25% CJK
  pct=$(python3 -c "
import re,sys
t=open('$f',encoding='utf-8',errors='ignore').read()
body=[l for l in t.split('\n') if l.strip()]
if not body: print(0); sys.exit()
zh=sum(1 for l in body if re.search(r'[\u4e00-\u9fff]',l))
print(int(100*zh/len(body)))
")
  if [ "$pct" -ge 25 ]; then
    echo "skip $f (${pct}% zh)"
    continue
  fi
  echo "=== translating $f (${pct}% zh) ==="
  python3 -u -c "
import sys
sys.argv=['x']
import translate_fast as T
print('RESULT', T.do_file('$f'), flush=True)
" || echo "  FAILED $f"
done
echo "ALL DONE"
