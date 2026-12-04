#!/usr/bin/env python3
"""Parallel YAML translator: EN -> zh-CN via local magpie, 6 workers."""
import json, os, re, sys, time, glob, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
import yaml

ROOT = '/home/pine/websites/eee-roadmap'
ENDPOINT = 'http://127.0.0.1:3425/v1/chat/completions'
MODEL = 'commandcode/deepseek/deepseek-v4.1-flash-fast'
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
WORKERS = 6

SKIP_KEYS = {
    'ref', 'id', 'slug', 'icon', 'url', 'href', 'href_base', 'code', 'lang',
    'color', 'svg', 'key', 'type', 'kind', 'tags', 'prerequisites',
    'filename', 'file', 'path', 'src', 'image', 'logo', 'emoji', 'symbol',
    'category', 'order', 'weight', 'level', 'status', 'version', 'date',
    'license', 'author', 'domain', 'tag', 'clause', 'number', 'pages',
    'source', 'pdf', 'doi', 'isbn', 'anchor', 'css', 'class', 'value',
    'unit', 'formula', 'latex',
}
CJK = re.compile(r'[\u4e00-\u9fff]')
LATIN = re.compile(r'[A-Za-z]{3,}')

def needs(s):
    if not isinstance(s, str): return False
    t = s.strip()
    if len(t) < 3 or CJK.search(t) or not LATIN.search(t): return False
    if re.fullmatch(r'[\w./:@\-]+', t): return False
    return True

def collect(obj, path=(), out=None):
    if out is None: out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SKIP_KEYS: continue
            collect(v, path + (k,), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            collect(v, path + (i,), out)
    elif isinstance(obj, str):
        if needs(obj): out.append((path, obj))
    return out

def setp(root, path, val):
    cur = root
    for p in path[:-1]: cur = cur[p]
    cur[path[-1]] = val

SYS = (
    "你是电子工程领域的专业译者，把英文翻译成简体中文。严格规则：\n"
    "1. 只输出译文，不解释、不加注。\n"
    "2. 完整保留 Markdown 语法（标题、列表、表格、**粗体**、`代码`、公式 $...$）。\n"
    "3. 代码标识符、文件路径、URL、单位符号（Ω、µF、kHz）、器件型号（LM7805、IRF540）不翻译。\n"
    "4. 专业术语用国内通行译法：impedance=阻抗，crosstalk=串扰，decoupling=去耦，"
    "stackup=叠层，via=过孔，trace=走线，footprint=封装，ground plane=地平面，"
    "power delivery=供电，slew rate=压摆率，op-amp=运放，bandgap=带隙。\n"
    "5. 表格必须保持列数与分隔行不变。\n"
    "6. 技术文档风格，简洁准确。\n"
    "输入是 JSON 数组，输出必须是同样长度的 JSON 数组，只含译文字符串。"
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

def do_file(f):
    rel = os.path.relpath(f, ROOT)
    try:
        doc = yaml.safe_load(open(f, encoding='utf-8'))
    except Exception as e:
        return rel, 0, 0, f'parse: {e}'
    items = collect(doc)
    if not items:
        return rel, 0, 0, 'no-english'

    BATCH_CHARS, pages = 2000, []
    cur, curlen = [], 0
    for path, text in items:
        if cur and curlen + len(text) > BATCH_CHARS:
            pages.append(cur); cur, curlen = [], 0
        cur.append((path, text)); curlen += len(text)
    if cur: pages.append(cur)

    def worker(page):
        got = call([t for _, t in page])
        return page, got

    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(worker, p) for p in pages]
        for fu in as_completed(futs):
            page, got = fu.result()
            if got is None:
                continue
            for (path, _), zh in zip(page, got):
                if isinstance(zh, str) and zh.strip():
                    setp(doc, path, zh); done += 1

    class D(yaml.SafeDumper): pass
    def rep(dumper, data):
        if '\n' in data:
            return dumper.represent_scalar('tag:yaml.org,2002:str', data, style='|')
        return dumper.represent_scalar('tag:yaml.org,2002:str', data)
    D.add_representer(str, rep)
    with open(f, 'w', encoding='utf-8') as fh:
        yaml.dump(doc, fh, Dumper=D, allow_unicode=True, sort_keys=False,
                  default_flow_style=False, width=1000)
    return rel, len(items), done, 'ok'

def main():
    files = sorted(glob.glob(os.path.join(ROOT, 'content/**/*.yaml'), recursive=True))
    todo = []
    for f in files:
        t = open(f, encoding='utf-8', errors='ignore').read()
        # already translated? >40% CJK lines -> skip
        cjk_lines = sum(1 for ln in t.split('\n') if CJK.search(ln))
        total = sum(1 for ln in t.split('\n') if ln.strip())
        if total and cjk_lines / total > 0.35:
            print(f'  skip {os.path.relpath(f,ROOT)} (already zh)', flush=True)
            continue
        todo.append(f)
    print(f'待翻译 {len(todo)} 个文件', flush=True)

    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(do_file, f): f for f in todo}
        for fu in as_completed(futs):
            rel, n, done, msg = fu.result()
            print(f'  {rel}: {done}/{n} ({msg})', flush=True)

if __name__ == '__main__':
    main()
