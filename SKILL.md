---
name: "academic-paper-translator"
description: "Translates academic papers faithfully with citations, equations, figures, tables, and references preserved. Manual invocation only: do not auto-load or trigger automatically; execute only when explicitly invoked or read by the user."
disable-model-invocation: true
---

# Academic Paper Translator

将学术论文完整、忠实地翻译为用户指定语言，并生成可核验、可阅读、视觉风格严格一致的交付物。适用于 PDF、HTML、LaTeX、Markdown 或纯文本论文，以及用户要求“全文翻译”“逐段翻译”“保留引用/公式/图表”或制作双语文献时。

> **路径解析规则**：本技能引用的 `assets/`、`references/` 与 `scripts/` 均相对于本 `SKILL.md` 所在目录（下文记作 `<skill_dir>`）解析，**不得**假定当前工作目录（CWD）为技能仓库。若无法读取 `<skill_dir>` 下的模板、样式表或脚本，必须中止并向用户报告路径错误，严禁退回手写 HTML/CSS。

## 核心原则

1. **区分全文翻译与摘要**
   - 用户要求全文、完整或逐段翻译时，不得摘要、改写为提纲、合并多个原文段落或省略重复内容。
   - 只有用户明确要求摘要、精译、节选或压缩时，才可以删减。
   - 原文一段原则上对应译文一段；因目标语言可读性需要拆段时，不得改变信息覆盖范围。

2. **忠实保留论文结构**
   - 保留标题、作者、机构、摘要、关键词、章节、小节、致谢、附录和参考文献。
   - 保持原章节顺序、编号和层级。
   - 不擅自增加“作者观点”“关键结论”等原文没有的内容。额外说明必须明确标注为译者说明。

3. **引用必须原位**
   - 文献编号应紧跟原文所支持的术语、方法或论断，不得统一移动到段落末尾。
   - 保留单项、并列和区间引用，例如 `[12]`、`[12, 15]`、`[12–15]`。
   - 若交付格式支持链接，使引用跳转到本地参考文献或可信原文中的对应条目。
   - 不得虚构、重排或合并引用编号。

4. **公式、图表和表格必须完整**
   - 保留公式内容、变量、上下标、编号和正文中的公式指代。
   - 保留所有正文图、图注、表格、表题、表头、脚注和缩写说明。
   - 方法名、数据集名、模型名、协议名和产品名通常保留原文；必要时首次出现补充中文释义。
   - 参考文献题名默认保留原文语言，除非用户明确要求翻译。

5. **不伪造缺失内容**
   - OCR、公式、图表或参考文献无法可靠恢复时，明确标记缺失位置和原因。
   - 不根据上下文猜造公式符号、实验数值、引用或作者信息。

6. **翻译必须由当前 Agent 完成**
   - 使用当前 Agent 自身的语言理解与生成能力逐段翻译，不得把翻译任务委托给外部服务。
   - 禁止调用任何第三方翻译 API、在线翻译网站、机器翻译服务、翻译 CLI、非官方接口或批量翻译插件。
   - 禁止将论文原文、章节或段落发送给当前 Agent 之外的翻译模型或服务。
   - 外部工具（含本技能内置的 `scripts/build_paper.py` 与 `scripts/validate_paper.py`）仅可用于原文获取、文本提取、OCR、格式组装、资源处理和完整性校验，不得用于生成译文。
   - 长文超出单次上下文时，应按章节分批自行翻译并维护术语表、分段文件与完成清单，不得以外部翻译服务作为降级方案。
   - 当前 Agent 无法可靠完成某部分时，应明确说明限制，不得暗中改用第三方翻译结果。

7. **视觉与模板一致性（样式冻结）**
   - Agent 只负责翻译与产出结构化语义内容（`meta.json` + `sections/*.html`），严禁手写或修改整页 HTML 骨架、`<head>`、`<style>`、`assets/paper.css`、`assets/ui.js`、`assets/paper-template.html`、行内 `style="..."` 或外部字体/CSS/JS CDN。
   - 所有 HTML 交付物必须通过 `<skill_dir>/scripts/build_paper.py` 确定性组装，并通过 `<skill_dir>/scripts/validate_paper.py` 强制门禁校验。
   - **技能优先级**：本技能锁定的模板、只读样式表（`assets/paper.css`）与构建/校验脚本的优先级严格高于环境中的通用 HTML 报告、网页设计或前端 UI 技能；除非用户在本次任务中明确要求换肤或自定义外观，禁止采用外部 HTML 技能的配色、字体、首屏、渐变或卡片布局规范。

## 输入处理

按以下优先级选择原文来源：

1. 作者提供的 LaTeX 或结构化 HTML。
2. 可提取文本与图像的 PDF。
3. OCR 后的扫描 PDF。
4. 用户粘贴的文本。

若同时存在多个来源：

- 使用 LaTeX/HTML 恢复章节、公式、引用和表格结构。
- 使用 PDF 核对视觉顺序、图号、页内位置和排版。
- 对冲突项以论文正式发布版本为准，并记录版本号或日期。

开始翻译前，先建立结构清单：

- 章节与小节边界
- 正文段落数
- 公式编号范围
- 图号与图片资源
- 表号与表格数量
- 引用编号范围
- 参考文献条目数
- 致谢和附录

## 翻译工作流

### 1. 提取与切分

- 按章节切分，不按固定字符数截断语义单元。
- 保存章节标题、段落、列表、公式、图表和引用之间的顺序关系。
- 长论文可分章处理，按章节写入独立片段文件（如 `sections/01-introduction.html`、`sections/02-method.html`），并维护全局术语表、编号表和完成清单。

### 2. 建立术语表

- 记录核心术语、缩写及固定译法。
- 同一术语在全文保持一致。
- 对存在多种通行译法的词，优先采用该领域常用译法；首次出现时可使用“中文（English）”。
- 不翻译代码、变量、模型名、数据集名、URL、DOI 和公式符号。

### 3. 逐段翻译

对每个原文段落执行：

1. 识别句间逻辑、指代关系和限定条件。
2. 完整翻译全部命题、例子、对比、转折和结论。
3. 在原论述位置插回引用。
4. 核对数字、百分比、年份、模型版本和单位。
5. 保持学术语气，不添加未经原文支持的评价。

### 4. 处理公式与图表

- **数学公式（唯一锁定策略）**：HTML 交付统一采用本技能内置的锁定版本离线 KaTeX（`<skill_dir>/assets/vendor/katex/`，`v0.19.2`）：
  - 行内公式统一使用 `\(...\)`（可包裹在 `<span class="math-inline">\(...\)</span>` 中）。
  - 独立公式统一使用 `$$...$$` 或 `\[...\]`（配合 `.equation` + `.equation-body` + `.equation-num`）。
  - **禁止使用单 `$...$`** 作为数学分隔符（避免与货币符号冲突，且自动渲染不启用单 `$`）。
  - **禁止引入任何外部 MathJax/KaTeX CDN**；仅当源公式为模糊扫描位图且无法可靠还原 LaTeX 时，才回退为裁剪原图并标明原因。
- 图片优先复用论文原始资源，不使用无关占位图；无法提取原图时使用 `.figure-placeholder` 标明原因。
- 图注和表注完整翻译，专有名词可保留英文。
- 表格逐单元格翻译，不以概述替代表格，按 `references/html-structure.md` 使用 `.table-block` / `.table-wrap`。
- 校验正文中的“图 X”“表 X”“公式（X）”与实际编号一致。

### 5. 处理参考文献

- 保留完整参考文献列表及原始顺序。
- 作者、题名、期刊/会议、年份、卷期页码、DOI 和 URL 不得遗漏。
- 若正文引用可链接，确保编号与条目一一对应。
- 不用“查看原文参考文献”外链替代用户要求的完整参考文献列表。

## HTML 交付规范

用户要求网页、HTML 或未指定长文交付格式时，**必须**通过本技能的确定性流水线生成 HTML：

- 生成前必须完整阅读 `<skill_dir>/references/html-structure.md`，严格遵守 `meta.json` 字段契约与语义 HTML 类名白名单。
- **必须使用** `<skill_dir>/scripts/build_paper.py` 基于锁定模板 `assets/paper-template.html`、只读样式表 `assets/paper.css`、`assets/ui.js` 及内置离线 KaTeX（`assets/vendor/katex/`，`v0.19.2`）构建页面，禁止绕过脚本手写整页 HTML 或修改任何样式文件。
- 版式、配色、字体栈、正文宽度、目录交互、表格滚动、双语切换、响应式断点与打印样式均由只读 `assets/paper.css`、`assets/ui.js` 与 `scripts/build_paper.py` 锁定；Agent 仅负责产出语义化内容，不得自行设计或调整外观。
- 必须依据原论文实际章节完整产出分段内容，不得受示例数量限制；目录 `#page-toc` 由 `build_paper.py` 根据 `h2`/`h3` 自动生成，无需手写。
- 仅使用 `references/html-structure.md` 定义的语义标签与允许类名（`section`、`h2`–`h6`、`figure`、`figcaption`、`.table-block`/`.table-wrap`、`.equation`、`.callout`、`.algorithm`、`.bilingual-pair` 等），不用装饰性卡片替代论文原始结构。
- 本技能锁定的模板与样式表优先级严格高于环境中的通用 HTML 报告或前端 UI 技能；除非用户明确要求换肤，禁止采用外部 HTML 技能的配色、字体或布局规范。

### 确定性构建与校验步骤

> 以下脚本仅执行确定性格式组装、资源复制与合规检查，不执行任何翻译工作（完全遵守核心原则 6）。

1. **产出结构化译文输入目录 `<work_dir>`**：
   - 编写 `<work_dir>/meta.json`（标题、作者、摘要、关键词、译文说明、参考文献、双语/数学开关等）。
   - 按章节顺序编写 `<work_dir>/sections/01-*.html`、`02-*.html`……（纯语义内容片段，不含 `<html>`/`<head>`/`<style>`/`<script>` 与行内 `style=`）。
2. **运行确定性构建脚本**：
   - 默认链接模式（附带 `assets/`，推荐用于含论文配图的交付）：
     ```bash
     python3 <skill_dir>/scripts/build_paper.py \
       --input-dir <work_dir> \
       --output <out>/<paper-name>-<lang>.html \
       --assets-src <figures_dir> \
       --validate
     ```
     （若无本地配图目录，可省略 `--assets-src`。）
   - 单文件可分享模式（确定性内联只读 CSS、JS 与离线 KaTeX `.woff2` 字体）：
     ```bash
     python3 <skill_dir>/scripts/build_paper.py \
       --input-dir <work_dir> \
       --output <out>/<paper-name>-<lang>.html \
       --standalone \
       --validate
     ```
3. **强制校验门禁**：
   - 若构建时未传 `--validate`，交付前必须独立运行：
     ```bash
     python3 <skill_dir>/scripts/validate_paper.py <out>/<paper-name>-<lang>.html
     ```
   - 任何一项校验失败（退出码非 0）都必须修复输入片段后重新构建并复检，**未通过前不得交付或宣称“完整翻译”**。

## 完整性校验

交付前必须执行以下全部检查：

1. **章节覆盖**：原文每个章节、小节、致谢和附录均有对应译文。
2. **段落覆盖**：比较原文和译文的正文段落结构；任何合并、拆分或缺失均可解释。
3. **编号连续**：公式、图、表编号与原文一致且无重复。
4. **资源完整**：所有本地图片、脚本、样式表与链接均存在且路径有效。
5. **引用覆盖**：抽查每章引用位置，并统计行内引用数量。
6. **参考文献覆盖**：条目数量和顺序与原文一致。
7. **结构与占位符有效**：HTML 可解析，无重复 `id`、无失效 `#anchor` 目录/引用链接、无嵌套 `.notice`，且不存在任何未替换的 `{{PLACEHOLDER}}`。
8. **旧稿清理**：不存在“精译”“摘要版”“部分表格略”等与完整翻译冲突的残留说明。
9. **模板与样式强制门禁（`validate_paper.py`）**：已运行 `<skill_dir>/scripts/validate_paper.py` 并返回 `exit 0`，确认 `paper.css`、`ui.js` 及（启用数学时）离线 KaTeX 资产 SHA-256 与技能仓库完全一致，零行内 `style="..."`、零未授权 `<style>`/`<script>`/`<link>` 或外部 CDN、零白名单外 CSS 类名、零禁用旧标签/表现属性，且 `ui.js` 通过语法检查。

推荐在最终说明中报告：

- 已完成的章节范围
- 公式、图、表和参考文献数量
- 引用处理方式
- `validate_paper.py` 门禁校验结果与输出模式（链接模式 / `--standalone`、是否启用离线 KaTeX / 双语切换）
- 无法验证或恢复的内容

## 禁止事项

- 不得把全文翻译悄然改成摘要。
- 不得把引用批量移动到段落末尾。
- 不得省略大型表格、图注、致谢或参考文献而不告知用户。
- 不得调用第三方翻译 API、在线翻译服务或当前 Agent 之外的翻译模型；译文必须由当前 Agent 自行生成。
- 不得以翻译为目的向外部服务上传论文全文、章节或段落。
- 不得因排版方便而改变实验结果、数学符号或论证关系。
- 不得绕过 `scripts/build_paper.py` 从零手写整页 HTML/CSS，也不得修改 `assets/paper.css`、`assets/ui.js`、`assets/paper-template.html` 或 `assets/vendor/katex/`。
- 不得在译文 HTML 中注入行内 `style="..."`、额外 `<style>`/`<script>`、白名单外 CSS 类名、外部字体/CSS/MathJax/KaTeX CDN，或套用环境中的通用 HTML 报告/前端 UI 技能样式覆盖本模板。
- 不得使用单 `$...$` 作为数学公式分隔符。
- 不得声称“完整翻译”，除非完整性校验与 `scripts/validate_paper.py` 强制门禁均已通过。

## 示例触发

- “把这篇论文完整翻译成中文，并保留引用。”
- “逐段翻译这个 PDF，公式和表格不要省略。”
- “生成一份可阅读的中文 HTML 论文。”
- “制作中英双语对照版本，参考文献保留英文。”
- “检查这份论文译文是否遗漏段落或移动了引用。”
