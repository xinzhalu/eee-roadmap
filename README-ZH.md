# EEE Roadmap — 本机双语言部署

上游仓库：https://github.com/Muhammad-Hazimi-Yusri/eee-roadmap
（MIT 许可，作者 Muhammad Hazimi Yusri）

## 访问

- 英文：http://192.168.6.158:8082/
- 中文：http://192.168.6.158:8082/zh/
- 页头有语言切换按钮（中文 / EN），切换会保留当前页面路径

## 目录结构

```
/home/pine/websites/eee-roadmap
├── content/          # 英文内容（与上游一致）
├── content-zh/       # 中文内容（LLM 翻译，保留 Markdown/表格/公式）
├── src/              # Astro 源码（已加 LangSwitch 双语化）
├── dist/             # 构建产物：/ = 英文, /zh/ = 中文
└── build-bilingual.sh
```

## 重新构建

```bash
cd /home/pine/websites/eee-roadmap
systemctl --user reset-failed eee-build.service 2>/dev/null
systemd-run --user --unit=eee-build --collect \
  --property=WorkingDirectory=/home/pine/websites/eee-roadmap \
  ./build-bilingual.sh
journalctl --user -u eee-build.service -f
```

构建完成后需要重启容器（nginx 绑定的是目录 inode）：

```bash
docker restart eee-roadmap
```

## 翻译流水线

- `translate_fast.py` — YAML 内容翻译（并行 6 路，调本机 magpie）
- `translate-remaining.sh` — 断点续跑，跳过已翻译文件
- `fix-titles.py` — 补翻 title/name 字段（这些字段在 SKIP_KEYS 里）

翻译模型：`commandcode/deepseek/deepseek-v4.1-flash-fast`（http://127.0.0.1:3425）
注意：必须带浏览器 User-Agent，否则上游 Cloudflare 返回 403。

## 部署

- Docker：`/home/pine/docker-compose/eee-roadmap/`（nginx:alpine，8082:80）
- homepage 入口：「学习资源」分组 → EEE 路线图（中英）

## 仿真器与工具界面的中文（运行时替换层）

`src/components/simulators/**` 和 `src/components/tools/**` 里的文案是硬编码在
编译后的 React bundle 里的。**不重写源码**（会破坏 TS 类型和字符串字面量），
改用运行时替换：

```
build-zh-ui.py          # 从 .tsx / .astro / src/data/*.json 抽取英文 UI 文案
  ↓ 调 magpie 翻译
public/data/zh-ui.json  # EN -> ZH 词典（682 条）
  ↓
public/zh-ui.js         # 浏览器端：仅在 lang=zh 时加载，替换文本节点和
                        # placeholder/title/aria-label/alt，并监听 DOM 变化
```

`src/layouts/Layout.astro` 只在中文构建里注入该脚本。

重新生成词典：

```bash
systemd-run --user --unit=eee-zhui --collect \
  --property=WorkingDirectory=/home/pine/websites/eee-roadmap \
  ./build-zhui.sh
journalctl --user -u eee-zhui.service -f
```

> 已尝试过直接改写 .tsx 源码（注入 `L(en, zh)`），但会误伤类型联合
> `'physical' | 'pu'` 和多行 JSX 文本节点，导致构建失败。运行时层是唯一
> 不破坏编译的方案。
