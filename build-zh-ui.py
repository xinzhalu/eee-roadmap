#!/usr/bin/env python3
"""
Extract English UI strings from simulator/tool components and build
a JSON map EN->ZH used by a client-side runtime translation layer.

No source rewriting: output is a JSON file consumed by a browser script.
"""
import json, os, re, sys, glob, time, urllib.request

ROOT = '/home/pine/websites/eee-roadmap'
OUT = os.path.join(ROOT, 'public/data/zh-ui.json')
ENDPOINT = 'http://127.0.0.1:3425/v1/chat/completions'
MODEL = 'commandcode/deepseek/deepseek-v4.1-flash-fast'
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
CJK = re.compile(r'[\u4e00-\u9fff]')

SYS = (
    "你是电子工程领域译者，把英文 UI 文案翻译成简体中文。只输出译文，不解释。\n"
    "术语：impedance=阻抗，clearance=间距，trace=走线，via=过孔，crosstalk=串扰，"
    "stackup=叠层，per-unit=标幺值，bus=母线，fault=故障，harmonics=谐波，"
    "convergence=收敛，power flow=潮流，depletion region=耗尽区，"
    "forward bias=正向偏置，reverse bias=反向偏置，doping=掺杂，carrier=载流子，"
    "drift=漂移，diffusion=扩散，saturation=饱和，threshold=阈值，"
    "microstrip=微带线，stripline=带状线，impedance matching=阻抗匹配。\n"
    "单位符号、型号、变量名、公式不译。界面文案要短。\n"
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

# --- extraction -------------------------------------------------------------
NODE_RE = re.compile(r'>([^<>{}]{4,400}?)<')
LIT_RE = re.compile(r"(['\"])((?:(?!\1)[^\\\n]){4,400})\1")

MATHY = re.compile(r'^[\s\d.,:=+\-*/^()%$\\{}·√π≥≤<>_₀-₉a-zA-Z]+$')
BAD_PREFIX = ('http://', 'https://', './', '../', 'data:', '@', '#')

def is_prose(t):
    t = t.strip()
    if len(t) < 4 or CJK.search(t):
        return False
    words = re.findall(r'[A-Za-z]{3,}', t)
    if len(words) < 2:
        return False
    if t.startswith(BAD_PREFIX):
        return False
    if MATHY.match(t) and not re.search(r'[a-z]{3,}\s+[a-z]{3,}', t, re.I):
        return False
    if re.fullmatch(r'[a-z0-9:\-\[\]/\. ]+', t):
        return False
    if re.fullmatch(r'[a-z][a-zA-Z0-9]*([A-Z][a-zA-Z0-9]*)+', t):
        return False
    if re.fullmatch(r'[A-Z0-9_]{2,}', t):
        return False
    return True

SKIP_LINE = [
    r'^\s*import\s', r'^\s*export\s', r'^\s*from\s',
    r'className\s*[=:]', r'\bclass\s*[=:]', r'\bid\s*[=:]', r'\bkey\s*[=:]',
    r'\bhref\s*[=:]', r'\bsrc\s*[=:]', r'\burl\s*[=:]', r'\btype\s*[=:]',
    r'\bdata-[\w-]+\s*=', r'^\s*//', r'^\s*\*', r'console\.',
    r'\bvar\(--', r'^\s*@',
]

def line_skip(l):
    return any(re.search(p, l) for p in SKIP_LINE)

def extract():
    texts = set()
    files = (glob.glob(os.path.join(ROOT, 'src/components/simulators/**/*.tsx'), recursive=True) +
             glob.glob(os.path.join(ROOT, 'src/components/tools/**/*.tsx'), recursive=True) +
             glob.glob(os.path.join(ROOT, 'src/pages/labs/**/*.astro'), recursive=True) +
             glob.glob(os.path.join(ROOT, 'src/data/*/*.json'), recursive=True) +
             glob.glob(os.path.join(ROOT, 'src/data/*/*/*.json'), recursive=True))
    for f in files:
        if '_schema' in f or 'schema.json' in f:
            continue
        src = open(f, encoding='utf-8').read()
        src = re.sub(r'<style[\s\S]*?</style>', '', src)
        for m in NODE_RE.finditer(src):
            t = m.group(1).strip()
            if is_prose(t):
                texts.add(t)
        for li, line in enumerate(src.split('\n')):
            if line_skip(line):
                continue
            for m in LIT_RE.finditer(line):
                t = m.group(2).strip()
                if is_prose(t):
                    texts.add(t)
    return texts

def main():
    texts = sorted(extract())
    print(f'提取 {len(texts)} 条英文 UI 文案', flush=True)

    existing = {}
    if os.path.exists(OUT):
        try:
            existing = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            existing = {}

    todo = [t for t in texts if t not in existing]
    print(f'已有译文 {len(existing)}，待译 {len(todo)}', flush=True)

    B = 25
    for i in range(0, len(todo), B):
        chunk = todo[i:i+B]
        got = call(chunk)
        if not got:
            print(f'  batch {i//B+1} failed', flush=True)
            continue
        for en, zh in zip(chunk, got):
            if isinstance(zh, str) and zh.strip() and CJK.search(zh):
                existing[en] = zh.strip()
        print(f'  batch {i//B+1}/{(len(todo)+B-1)//B} ok', flush=True)
        with open(OUT, 'w', encoding='utf-8') as fh:
            json.dump(existing, fh, ensure_ascii=False, indent=1)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(existing, fh, ensure_ascii=False, indent=1)
    print(f'完成: {len(existing)} 条 -> {OUT}', flush=True)

if __name__ == '__main__':
    main()
