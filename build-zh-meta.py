#!/usr/bin/env python3
"""
Build a server-side ZH map for tool/lab metadata (titles, descriptions,
category labels) so the Astro pages can render them in Chinese at build time.

Output: src/data/zh-meta.json   { "<english>": "<chinese>" }
Lives outside src/data/ so the data build scripts ignore it.
Used by tools/index.astro, labs pages, and tool detail pages.
"""
import json, os, re, sys, glob, time, urllib.request

ROOT = '/home/pine/websites/eee-roadmap'
OUT = os.path.join(ROOT, 'src/i18n/zh-meta.json')
ENDPOINT = 'http://127.0.0.1:3425/v1/chat/completions'
MODEL = 'commandcode/deepseek/deepseek-v4.1-flash-fast'
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
CJK = re.compile(r'[\u4e00-\u9fff]')

SYS = (
    "你是电子工程领域译者，把英文技术文案翻译成简体中文。只输出译文，不解释。\n"
    "术语：per-unit=标幺值，bus=母线，fault=故障，harmonics=谐波，power flow=潮流，"
    "anonymiser=匿名化工具，drop=拖入，upload=上传，solver=求解器，"
    "waveform=波形，cleaner=清洗工具，plot=绘图，CSV=CSV。\n"
    "工具名保持简洁，不要加书名号。单位、型号、文件名不译。\n"
    "输入 JSON 字符串数组，输出等长 JSON 字符串数组。"
)

def call(batch, retries=3):
    payload = {"model": MODEL,
               "messages": [{"role": "system", "content": SYS},
                            {"role": "user", "content": json.dumps(batch, ensure_ascii=False)}],
               "temperature": 0.1}
    data = json.dumps(payload, ensure_ascii=False).encode()
    for a in range(retries):
        try:
            req = urllib.request.Request(
                ENDPOINT, data=data,
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer sk-placeholder",
                         "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=240) as r:
                txt = json.load(r)['choices'][0]['message']['content'].strip()
            txt = re.sub(r'^```(?:json)?\s*', '', txt)
            txt = re.sub(r'\s*```$', '', txt)
            got = json.loads(txt)
            if isinstance(got, list) and len(got) == len(batch):
                return got
        except Exception:
            pass
        time.sleep(1.5 * (a + 1))
    return None

def collect():
    out = set()
    for f in glob.glob(os.path.join(ROOT, 'src/data/tools/*.json')):
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        for k in ('title', 'description', 'name'):
            v = d.get(k)
            if isinstance(v, str) and len(v) > 3 and not CJK.search(v):
                out.add(v)
        for c in (d.get('categories') or []):
            if isinstance(c, str) and not CJK.search(c): out.add(c)
    # labs / circuits 元数据
    for pat in ('src/data/circuits/**/*.json', 'src/data/pcb/*.json',
                'src/data/digital/*.json', 'src/data/power-systems/*.json',
                'src/data/semiconductor/*.json', 'src/data/power-networks/**/*.json'):
        for f in glob.glob(os.path.join(ROOT, pat), recursive=True):
            if '_schema' in f: continue
            try: d = json.load(open(f, encoding='utf-8'))
            except Exception: continue
            def walk(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k in ('title', 'description', 'label', 'name', 'summary', 'blurb',
                                 'instruction', 'hint', 'explanation', 'text', 'note',
                                 'question', 'answer', 'body') \
                           and isinstance(v, str) and len(v) > 3 and not CJK.search(v):
                            out.add(v)
                        else:
                            walk(v)
                elif isinstance(o, list):
                    for x in o: walk(x)
            walk(d)
    return sorted(out)

def main():
    texts = collect()
    print(f'提取 {len(texts)} 条元数据', flush=True)
    existing = {}
    if os.path.exists(OUT):
        try: existing = json.load(open(OUT, encoding='utf-8'))
        except Exception: existing = {}
    todo = [t for t in texts if t not in existing]
    print(f'已有 {len(existing)}，待译 {len(todo)}', flush=True)

    B = 25
    for i in range(0, len(todo), B):
        chunk = todo[i:i+B]
        got = call(chunk)
        if not got:
            print(f'  batch {i//B+1} failed', flush=True); continue
        for en, zh in zip(chunk, got):
            if isinstance(zh, str) and zh.strip() and CJK.search(zh):
                existing[en] = zh.strip()
        print(f'  batch {i//B+1}/{(len(todo)+B-1)//B} ok', flush=True)
        json.dump(existing, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    json.dump(existing, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'完成: {len(existing)} 条 -> {OUT}', flush=True)

if __name__ == '__main__':
    main()
