# Academic Paper Translator

一个面向学术论文的完整翻译技能，强调逐段忠实翻译，保留原文的引用位置、公式、图片、表格、致谢、附录和参考文献，并通过**只读冻结样式表 + 确定性构建脚本 + 强制门禁校验**保证每篇译文网页具有完全一致的学术排版视觉风格。

## 适用场景

- 完整翻译 PDF、HTML、LaTeX、Markdown 或纯文本论文
- 生成视觉风格统一、适合长文阅读与打印的中文或其他目标语言 HTML 网页
- 使用内置离线 KaTeX（`v0.19.2`）高保真渲染复杂数学公式（零外部 CDN 依赖）
- 制作支持「双语对照 / 仅译文 / 仅原文」三态切换的双语论文版本
- 输出链接式目录交付包或单文件可离线分享的 `--standalone` HTML
- 检查译文是否遗漏段落、移动引用、删减图表或偏离模板样式规范

## 核心约束

- 全文任务不得擅自摘要、合并段落或省略重复内容
- 引用必须保留在原论述对应位置，不能统一移动到段落末尾
- 公式、图、表及编号必须与原文一致；HTML 数学公式统一使用内置离线 KaTeX（`\(...\)` / `$$...$$` / `\[...\]`），禁止单 `$` 与外部数学 CDN
- 参考文献列表必须完整保留
- 译文必须由当前 Agent 自行生成，不调用第三方翻译 API、在线翻译服务或其他翻译模型
- 外部工具（含本仓库的构建与校验脚本）仅用于原文获取、OCR、格式组装、资源处理和完整性校验，不得承担翻译工作
- 不以翻译为目的向外部服务上传论文全文、章节或段落
- **视觉与模板一致性锁定**：HTML 版式、配色、字体、响应式断点与打印样式由只读 `assets/paper.css`、`assets/ui.js` 与 `assets/paper-template.html` 冻结；Agent 仅负责产出语义化内容（`meta.json` + `sections/*.html`），严禁手写或修改 CSS、行内 `style="..."`、引入外部字体/样式 CDN 或套用外部 HTML 报告技能样式覆盖本模板
- 未通过完整性检查与 `scripts/validate_paper.py` 强制门禁校验（`exit 0`）时，不得交付或声称译文完整

## 仓库结构

```text
academic-paper-translator/
├── README.md
├── SKILL.md
├── assets/
│   ├── paper.css                  # 冻结的暖学术风样式表（73 个语义类、CJK 字体栈、响应式与打印样式）
│   ├── paper-template.html        # 锁定的跨语言 HTML 骨架（零内联 CSS/JS）
│   ├── ui.js                      # 冻结的交互脚本（目录折叠、双语切换、离线 KaTeX 自动渲染等）
│   └── vendor/
│       └── katex/                 # 内置锁定版本离线 KaTeX v0.19.2（零 CDN 依赖）
│           ├── VERSION.json       # 版本、分隔符与 24 个文件的 SHA-256 清单
│           ├── LICENSE
│           ├── katex.min.css
│           ├── katex.min.js
│           ├── contrib/
│           │   └── auto-render.min.js
│           └── fonts/
│               └── KaTeX_*.woff2  # 20 个 woff2 数学字体
├── references/
│   └── html-structure.md          # CSS Freeze 规范、meta.json schema、语义标记契约与门禁说明
├── scripts/
│   ├── build_paper.py             # Python 3 标准库确定性 HTML 构建器（支持链接模式与 --standalone）
│   └── validate_paper.py          # Python 3 标准库强制门禁校验器（SHA-256、类名白名单、结构检查）
└── tests/
    └── test_pipeline.py           # 端到端构建与负向门禁单元测试套件
```

> `scripts/build_paper.py`、`scripts/validate_paper.py` 与 `tests/test_pipeline.py` 全部仅依赖 Python 3 标准库，无需安装任何第三方 `pip` 依赖。

## 安装

本仓库使用通用的项目级 Agent Skills 目录 `.agents/skills/`。在目标工作区根目录执行：

```bash
mkdir -p .agents/skills
git clone https://github.com/fu-roc/academic-paper-translator.git \
  .agents/skills/academic-paper-translator
```

更新技能：

```bash
git -C .agents/skills/academic-paper-translator pull --ff-only
```

让 Agent 扫描 `.agents/skills/` 即可发现该技能。若某个 Agent 只识别自己的专用目录，请按照该产品文档配置技能搜索路径，或从其专用目录创建指向 `.agents/skills/academic-paper-translator` 的符号链接。不要维护多份彼此独立的技能副本。

> **触发方式（默认不自动加载）**：`SKILL.md` 已在 frontmatter 中配置 `disable-model-invocation: true`，默认不自动加载或触发，仅在用户通过 `/academic-paper-translator` 或明确要求读取该技能时才执行。

## 使用示例

由于本技能设置为按需手动调用，请在提示中通过 `/academic-paper-translator` 或明确要求读取该技能来触发：

- “`/academic-paper-translator` 把这篇论文完整翻译成中文，并保留引用。”
- “`/academic-paper-translator` 逐段翻译这个 PDF，公式和表格不要省略。”
- “请读取 `academic-paper-translator` 技能，生成一份可阅读的中文 HTML 论文。”
- “`/academic-paper-translator` 制作中英双语对照版本，参考文献保留英文。”
- “请读取 `academic-paper-translator` 技能，检查这份论文译文是否遗漏段落或移动了引用。”

## HTML 交付与确定性构建

为彻底消除跨次生成的样式漂移，HTML 交付采用**“翻译内容”与“视觉呈现”彻底解耦**的三步流水线（详见 `references/html-structure.md`）：

1. **Agent 产出语义内容**：按章节翻译并生成 `<work-dir>/meta.json` 与 `<work-dir>/sections/01-*.html`、`02-*.html`……（严格使用 `assets/paper.css` 允许的语义类名，不写任何 CSS 或整页骨架）。
2. **确定性构建页面**：运行 `<skill_dir>/scripts/build_paper.py` 自动完成目录生成、界面文案本地化、按需启用离线 KaTeX `v0.19.2`、可选双语三态切换按钮组装，以及冻结资产复制或内联：
   ```bash
   # 默认链接模式（推荐用于含论文配图的交付）
   python3 .agents/skills/academic-paper-translator/scripts/build_paper.py \
     --input-dir <work-dir> \
     --output <output-directory>/<paper-name>-<language>.html \
     --assets-src <figures-dir> \
     --validate

   # 单文件可分享模式（确定性内联 paper.css、ui.js 与离线 KaTeX + base64 woff2 字体）
   python3 .agents/skills/academic-paper-translator/scripts/build_paper.py \
     --input-dir <work-dir> \
     --output <output-directory>/<paper-name>-<language>.html \
     --standalone \
     --validate
   ```
3. **强制门禁校验**：可随构建传 `--validate`，也可独立运行校验器（返回 `exit 0` 方可交付）：
   ```bash
   python3 .agents/skills/academic-paper-translator/scripts/validate_paper.py \
     <output-directory>/<paper-name>-<language>.html
   ```

默认链接模式的推荐输出目录：

```text
<output-directory>/
├── <paper-name>-<language>.html
└── assets/
    ├── paper.css
    ├── ui.js
    ├── vendor/
    │   └── katex/           # 仅当论文含数学公式时自动复制
    ├── figure-01.png
    └── ...
```

### 交付前强制检查清单

1. 章节、小节、致谢和附录完整覆盖，原文与译文段落结构对应
2. 公式、图、表编号连续且与正文指代一致；数学公式统一采用 `\(...\)` / `$$...$$` / `\[...\]`
3. 行内引用保留在原论述位置，参考文献条目数量与顺序与原文一致
4. `validate_paper.py` 强制门禁返回 `exit 0`：
   - `paper.css`、`ui.js` 与（启用数学时）离线 KaTeX 资产 SHA-256 完整匹配
   - 零行内 `style="..."`、零未授权 `<style>`/`<script>`/`<link>` 或外部 CDN
   - 全部 CSS 类名均在 `assets/paper.css` 白名单内，零禁用旧标签或表现属性
   - 零残留 `{{PLACEHOLDER}}`，所有目录/引用 `#anchor` 有效且无重复 `id`，本地图片路径存在，无嵌套 `.notice`，`ui.js` 通过语法检查

### 运行仓库自测

在技能仓库根目录执行：

```bash
python3 -m unittest discover -s tests -v
```
