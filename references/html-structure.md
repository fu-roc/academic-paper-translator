# 学术论文译文 HTML 骨架与构建契约

本文档定义 `academic-paper-translator` 技能的确定性 HTML 构建输入、语义标记契约、样式冻结边界与强制校验门禁。所有技能内部路径均相对于 `SKILL.md` 所在目录（下文记作 `<skill_dir>`）解析。

## 冻结资产与工具清单

以下文件为技能仓库只读资产，**严禁在翻译任务中修改**：

- `assets/paper-template.html`：锁定的跨语言 HTML 骨架（不含任何内联 CSS/JS）。
- `assets/paper.css`：冻结的暖学术风样式表（包含 73 个允许 CSS 类名、跨平台 CJK 字体栈、响应式断点与打印重置）。
- `assets/ui.js`：冻结的客户端交互脚本（按文档隔离的目录折叠状态、移动端 `1050px` 断点响应、三态双语切换、离线 KaTeX 自动渲染、裸表防御性包裹、打印自动展开 `<details>`）。
- `assets/vendor/katex/`：内置锁定版本离线 KaTeX（`v0.19.2`，含 `katex.min.css`、`katex.min.js`、`contrib/auto-render.min.js`、20 个 `fonts/KaTeX_*.woff2` 字体、`LICENSE` 与 `VERSION.json` SHA-256 清单）。
- `scripts/build_paper.py`：零第三方依赖（Python 3 标准库）确定性页面构建脚本。
- `scripts/validate_paper.py`：零第三方依赖（Python 3 标准库）强制门禁校验脚本。

## 样式冻结规范（CSS Freeze）

为彻底消除跨论文、跨会话的视觉风格漂移，**默认启用严格样式冻结**：

- **禁止修改任何冻结资产**：不得改动 `assets/paper.css`、`assets/ui.js`、`assets/paper-template.html` 或 `assets/vendor/katex/`。
- **禁止修改设计 Token 与断点**：不得调整 `:root` 主题配色（`--bg`、`--paper`、`--accent`、`--accent-alt` 等）、字体栈（`--serif`/`--sans`/`--mono`）、正文最大宽度（`--article-max: 920px`）、目录宽度（`--toc-width: 230px`）或响应式断点（`1050px` 与 `assets/ui.js` 中的 `MOBILE_BREAKPOINT` 强绑定，修改会破坏移动端目录联动）。
- **禁止样式逃逸与外部资源**：
  - 禁止在任意 HTML 标签上写入行内 `style="..."`。
  - 禁止插入额外的 `<style>`、`<script>` 或 `<link rel="stylesheet">`。
  - 禁止在 `<link>`、`<script>`、`<img>`、`<source>`、`<video poster>`、SVG `<image href|xlink:href>`、`@import` 或 CSS `url(...)` 中引用外部 `http://` / `https://` URL（Google Fonts、MathJax/KaTeX CDN 等一律禁止；正常 `<a href="https://...">` 超链接允许）。
  - 禁止使用旧式/不安全标签（`base`、`font`、`center`、`marquee`、`blink`、`iframe`、`object`、`embed`、`form`）及表现属性（`background`、`bgcolor`、`align`、`valign`、`border`、`cellpadding`、`cellspacing`、`color`、`face`）。
- **禁止外部技能样式覆盖**：本规范优先级严格高于环境中任何通用 HTML 报告或前端 UI 技能；不要加入与论文内容无关的营销式首屏、装饰图、渐变背景或嵌套卡片。
- **唯一例外**：仅当用户在当前对话中**明确要求换肤或定制视觉样式**时，才可在向用户说明的前提下做针对性定制；默认翻译任务严禁任何视觉改动。

## 输出模式与目录结构

### 1. 默认链接模式（Linked Mode，推荐）

适用于含论文原图的交付，零样式复制开销且便于核验：

```text
<output-directory>/
├── <paper-name>-<language>.html
└── assets/
    ├── paper.css              # 由 build_paper.py 原样复制
    ├── ui.js                  # 由 build_paper.py 原样复制
    ├── vendor/
    │   └── katex/             # 仅当启用数学公式时由 build_paper.py 自动复制 (v0.19.2)
    ├── figure-01.png          # 可通过 --assets-src 自动复制（不会覆盖冻结资产）
    └── ...
```

### 2. 单文件可分享模式（`--standalone`）

添加 `--standalone` 参数时，`build_paper.py` 将冻结的 `paper.css`、`ui.js` 以及（启用数学时）内嵌 20 个 base64 `.woff2` 字体的 `katex.min.css`、`katex.min.js`、`auto-render.min.js` 确定性写入带 SHA-256 校验注释的 `@frozen-asset` 块中，生成零外部依赖的单个可离线打开 HTML（若论文含本地位图配图，仍需保留相对图片目录）。**严禁由 Agent 手动内联或编辑 `@frozen-asset` 块。**

## 构建输入与 `meta.json` 规范

Agent 在工作目录 `<work-dir>` 中仅产出语义数据，不接触整页 HTML 模板：

```text
<work-dir>/
├── meta.json
└── sections/
    ├── 01-introduction.html
    ├── 02-related-work.html
    ├── 03-method.html
    └── ...
```

### `meta.json` 字段定义

所有纯文本字段（`title`、`subtitle`、`page_title`、`topbar_brand`、`eyebrow`、`authors`、`meta_items`、`keywords`、`source_url`、`source_label`、`doc_id`）均由 `build_paper.py` 自动进行 `html.escape` 转义；所有可选字段留空或省略时，构建脚本自动干净省略对应区块，不会留下空容器或未替换占位符。

| 字段 | 类型 | 必填 | 默认值 / 说明 |
| --- | --- | --- | --- |
| `lang` | `string` | 否 | 默认 `"zh-CN"`。写入 `html[lang]` 并驱动界面本地化（`zh*` 中文、`ja*` 日文、`en*` 及其他默认英文，涵盖目录标题/按钮、双语按钮、原文链接默认文字、译文说明前缀及各标准区块默认标题）。 |
| `doc_id` | `string` | 否 | 写入 `html[data-doc-id]`，用于隔离单篇论文的 `localStorage` 目录折叠偏好；缺省时由构建脚本确定性生成 slug。 |
| `bilingual` | `boolean` | 否 | 默认 `false`。设为 `true` 时写入 `data-bilingual="true" data-bilingual-mode="both"` 并在顶栏渲染 `#bilingual-toggle` 三态切换按钮。 |
| `math` | `"auto"` \| `boolean` | 否 | 默认 `"auto"`。`"auto"` 时若任意 HTML 片段检测到 `$$`、`\[`、`\(`、`class="math-inline"` 或 `class="equation-body"` 自动启用离线 KaTeX `v0.19.2`；纯文本论文不复制也不加载 KaTeX。 |
| `page_title` | `string` | 否 | `<title>` 页面标题，缺省回退为 `title`。 |
| `topbar_brand` | `string` | 否 | 顶栏 `.brand` 简短标题（超长自动单行省略），缺省回退为 `title`。 |
| `eyebrow` | `string` | 否 | 标题上方眉标（如会议/期刊/卷期或 `ARXIV PREPRINT`）。 |
| `title` | `string` | **是** | 论文译文主标题（`<h1>`）。 |
| `subtitle` | `string` | 否 | 副标题或英文原标题（`.paper-subtitle`）。 |
| `authors` | `string` \| `string[]` | 否 | 作者与所属机构，支持字符串数组或单字符串，渲染在 `.meta` 内。 |
| `meta_items` | `string[]` | 否 | 附加元信息行（发表日期、DOI、源版本等），每项渲染为 `.meta-line`。 |
| `source_url` | `string` | 否 | 原文 URL；本地 PDF 或粘贴文本无链接时省略，顶栏不显示 `.source-link`。 |
| `source_label` | `string` | 否 | 原文链接文字（缺省按 `lang` 本地化，如 `查看原文` / `View Source`）。 |
| `translation_notice` | `string` | 否 | 译文说明正文（纯文本或行内 HTML）。**切勿自行包裹 `<div class="notice">` 或重复写“译文说明：”前缀**，`build_paper.py` 会自动包裹单层 `.notice` 并加本地化前缀（嵌套 `.notice` 会被门禁拦截）。仅当完成全部完整性校验后才可使用“完整翻译”措辞。 |
| `abstract_heading` | `string` | 否 | 摘要标题，缺省按 `lang` 本地化（如 `摘要` / `Abstract`）。 |
| `abstract_html` | `string` | 否 | 摘要正文 HTML 片段（如 `<p>...</p>` 或 `.bilingual-pair`，不含外层 `<section class="abstract">`）。 |
| `keywords` | `string[]` | 否 | 关键词字符串数组，渲染为 `.keywords` + `.keyword-tag` 胶囊列表。 |
| `sections` | `string[]` | 否 | `sections/` 下片段文件的显式顺序列表；缺省时按文件名字典序读取全部 `*.html`。 |
| `acknowledgments_heading` | `string` | 否 | 致谢标题，缺省按 `lang` 本地化（如 `致谢` / `Acknowledgments`）。 |
| `acknowledgments_html` | `string` | 否 | 致谢正文 HTML 片段（不含外层 `<section>`）。 |
| `footnotes_heading` | `string` | 否 | 脚注区标题，缺省按 `lang` 本地化（如 `脚注` / `Footnotes`）。 |
| `footnotes_html` | `string` | 否 | 脚注 HTML 片段（通常为 `<ol><li id="fn-1">...</li></ol>`，不含外层 `<section class="footnotes">`）。 |
| `references_heading` | `string` | 否 | 参考文献标题，缺省按 `lang` 本地化（如 `参考文献` / `References`）。 |
| `references_html` | `string` | 否 | 完整参考文献 HTML 片段（`<ol class="paper-bibliography">` 或 `<ul class="paper-bibliography--unnumbered">`）。 |
| `footer_note` | `string` | 否 | 页脚来源与版权说明，渲染在 `.paper-footer` 内。 |

### `meta.json` 最小完整示例

```json
{
  "lang": "zh-CN",
  "doc_id": "attention-is-all-you-need-zh",
  "bilingual": false,
  "math": "auto",
  "eyebrow": "NeurIPS 2017 · 完整中文译文",
  "title": "注意力即你所需",
  "subtitle": "Attention Is All You Need",
  "topbar_brand": "注意力即你所需",
  "authors": [
    "Ashish Vaswani, Noam Shazeer, Niki Parmar 等（Google Brain / Google Research）"
  ],
  "meta_items": [
    "原文版本：arXiv:1706.03762v7（2023-08-02）",
    "译文语言：简体中文（参考文献保留英文原文）"
  ],
  "source_url": "https://arxiv.org/abs/1706.03762",
  "translation_notice": "本页面依据论文原文逐段完整翻译与编校，保留原章节层级、公式编号、图表、表格和原位引用。正式引用请以原文为准。",
  "abstract_html": "<p>主流序列转导模型均基于复杂的循环或卷积神经网络……</p>",
  "keywords": ["Transformer", "自注意力机制", "序列转导"],
  "sections": [
    "01-introduction.html",
    "02-background.html",
    "03-model-architecture.html"
  ],
  "acknowledgments_html": "<p>感谢所有参与讨论与评审的研究人员。</p>",
  "footnotes_html": "<ol><li id=\"fn-1\">同等贡献作者，按随机顺序排列。<a class=\"footnote-back\" href=\"#fnref-1\" aria-label=\"返回正文\">↩</a></li></ol>",
  "references_html": "<ol class=\"paper-bibliography\"><li id=\"reference-1\">Bahdanau, D., Cho, K., &amp; Bengio, Y. (2015). Neural machine translation by jointly learning to align and translate. ICLR.</li></ol>",
  "footer_note": "原文版权归原作者与出版方所有；本译文仅供学习与研究参考。"
}
```

## 正文语义 HTML 规范（`sections/*.html`）

片段文件仅包含语义内容节点，**严禁**包含 `<!DOCTYPE>`、`<html>`、`<head>`、`<body>`、`<style>`、`<script>`、行内 `style="..."` 或 `assets/paper.css` 白名单之外的任何 CSS 类名。

### 1. 章节、标题层级与自动目录

- 每个一级章节用 `<section id="...">` 包裹，内部按原文层级使用 `h2`–`h6`：

```html
<section id="methods">
  <h2>3. 方法</h2>
  <p>本节介绍模型整体结构与训练目标。</p>

  <h3 id="methods-architecture">3.1 模型架构</h3>
  <p>编码器由若干结构相同的层堆叠而成。</p>

  <h4 id="methods-attention">3.1.1 缩放点积注意力</h4>
  <p>……</p>
</section>
```

- **ID 命名规则**：使用稳定、简短的 ASCII kebab-case，不使用标题全文或模板示例式泛化编号（如 `section-1`）：
  - 一级章节：`introduction`、`related-work`、`methods`、`experiments`、`discussion`、`conclusion`
  - 二级小节：`methods-data`、`methods-training`、`experiments-ablation`
  - 特殊章节：`abstract`、`acknowledgments`、`footnotes`、`appendix-a`、`references`
- **目录自动生成**：`build_paper.py` 会自动扫描摘要、正文各节、致谢、脚注和参考文献中的 `h2`/`h3`（及其外层 `<section id>`），自动补全缺失 `id` 并生成 `#page-toc`（`.toc-main` / `.toc-subgroup` / `.toc-sub`）。Agent **不要**手写目录节点。

### 2. 双语对照模式（Bilingual Mode）

在 `meta.json` 中启用 `"bilingual": true` 后，顶栏自动出现 `#bilingual-toggle` 按钮，支持在 **双语对照（`both`）→ 仅译文（`target`）→ 仅原文（`source`）** 间切换。正文与 `abstract_html` 中的双语段落统一使用 `.bilingual-pair`：

```html
<div class="bilingual-pair">
  <div class="bilingual-source">
    <span class="bilingual-label">Original</span>
    <p>The dominant sequence transduction models are based on complex recurrent or convolutional neural networks.</p>
  </div>
  <div class="bilingual-target">
    <span class="bilingual-label">译文</span>
    <p>主流序列转导模型均基于复杂的循环或卷积神经网络。</p>
  </div>
</div>
```

> 说明：`<span class="bilingual-label">` 应作为 `.bilingual-source` / `.bilingual-target` 的直接子元素，以便在“仅译文”模式下自动隐藏标签并恢复纯译文连续阅读排版。

### 3. 数学公式（内置离线 KaTeX `v0.19.2`）

- **唯一允许的分隔符**（与 `assets/vendor/katex/VERSION.json` 和 `assets/ui.js` 一致）：
  - 行内公式：`\(x \in \mathbb{R}^d\)` 或 `<span class="math-inline">\(x \in \mathbb{R}^d\)</span>`
  - 独立公式：`$$...$$` 或 `\[...\]`
  - **严禁使用单 `$...$`**（避免与货币符号误触发，且不会渲染）。
- **编号公式**（支持 `id` 锚点跳转与右对齐编号）：

```html
<div class="equation" id="eq-1">
  <div class="equation-body">
    $$\mathcal{L}(\theta) = -\sum_{i=1}^{N} \log p_\theta(y_i \mid x_i)$$
  </div>
  <div class="equation-num">(1)</div>
</div>
```

- **多行推导公式**（使用 `aligned` 环境，窄屏下自动在 `.equation-body` 内横向滚动）：

```html
<div class="equation" id="eq-2">
  <div class="equation-body">
    $$\begin{aligned}
    \alpha_t &= \mathrm{softmax}\!\left(\frac{QK^\top}{\sqrt{d_k}}\right) \\
    \mathrm{Attention}(Q, K, V) &= \alpha_t V
    \end{aligned}$$
  </div>
  <div class="equation-num">(2)</div>
</div>
```

- 无编号独立公式可省略 `.equation-num`。若源 PDF 公式为不可识别的扫描位图，改为插入裁剪公式图 `<figure>` 或使用 `.callout.callout-warning` 标明缺失。

### 4. 代码块与算法伪代码

- 行内代码使用 `<code>...</code>`，多行代码使用 `<pre><code>...</code></pre>`（注意转义 `<`、`>`、`&`）。
- 论文算法框统一使用 `.algorithm`：

```html
<div class="algorithm" id="alg-1">
  <div class="algorithm-title">算法 1：随机梯度下降</div>
  <div class="algorithm-body">
    <p><strong>输入：</strong>训练集 \(D\)，学习率 \(\eta\)，总步数 \(T\)</p>
    <p><strong>输出：</strong>收敛参数 \(\theta_T\)</p>
    <ol class="algorithm-steps">
      <li>随机初始化参数 \(\theta_0\)</li>
      <li>对于 \(t = 0, \dots, T-1\)：采样小批量 \(B_t \subset D\)</li>
      <li>更新 \(\theta_{t+1} \leftarrow \theta_t - \eta \nabla \mathcal{L}_{B_t}(\theta_t)\)</li>
    </ol>
  </div>
</div>
```

### 5. 引语、定理/证明、译者说明、缺失标注与折叠块

- 原文引用块：`<blockquote><p>引文内容……</p></blockquote>`。
- 结构化 Callout（`.callout` + `.callout-title` + 语义修饰类）：
  - `.callout-theorem`：定理 / 引理 / 命题 / 推论 / 定义
  - `.callout-proof`：证明
  - `.callout-example`：示例 / 案例分析
  - `.callout-note`：正文行内**译者说明**（区分译者补充与论文原文）
  - `.callout-warning`：**原文缺失 / OCR 不可恢复 / 数据异常说明**

```html
<div class="callout callout-theorem" id="thm-1">
  <div class="callout-title">定理 1（泛化误差界）</div>
  <p>在独立同分布假设下，以至少 \(1 - \delta\) 的概率有……</p>
</div>

<div class="callout callout-proof">
  <div class="callout-title">证明</div>
  <p>由 Hoeffding 不等式直接可得……</p>
</div>

<div class="callout callout-note">
  <div class="callout-title">译者说明</div>
  <p>原文 “inductive bias” 在全文统一译为“归纳偏置”。</p>
</div>

<div class="callout callout-warning">
  <div class="callout-title">缺失内容说明</div>
  <p>源扫描 PDF 第 11 页附录公式（A.4）污损严重，无法可靠识别，已保留位置标记。</p>
</div>
```

- 折叠补充材料（打印时由 `assets/ui.js` 自动展开）：

```html
<details>
  <summary>展开查看附录 A 详细超参数列表</summary>
  <p>……</p>
</details>
```

- 正文如需独立提示框可使用单层 `<div class="notice">...</div>`，但**严禁**嵌套 `.notice`（`meta.json` 中的 `translation_notice` 已由 `build_paper.py` 自动包裹 `.notice`，勿重复嵌套）。

### 6. 图片、多图网格与缺失图占位

- 默认 `<figure>` 中的 `<img>` 按原图比例居中展示（`max-width: 100%`、`max-height: 75vh`），不强行拉伸窄图；支持内联 `<svg>`。
- 宽度修饰类：`.figure-full`（宽幅全景图占满正文宽）、`.figure-compact`（紧凑图最大 `540px`）。
- 多子图网格：`.figure-grid`（2 列）与 `.figure-grid-3`（3 列，窄屏自动降列）。
- 缺失原图占位：`.figure-placeholder`（绝不使用无关装饰图替代）。

```html
<figure id="fig-1">
  <img src="assets/figure-01.png" alt="Transformer 编码器与解码器整体结构图">
  <figcaption><strong>图 1：</strong>Transformer 整体模型架构。</figcaption>
</figure>

<figure class="figure-compact" id="fig-2">
  <img src="assets/figure-02.png" alt="缩放点积注意力与多头注意力对比">
  <figcaption><strong>图 2：</strong>缩放点积注意力（左）与多头注意力（右）。</figcaption>
</figure>

<div class="figure-grid" id="fig-3">
  <figure>
    <img src="assets/figure-03a.png" alt="训练损失曲线">
    <figcaption>(a) 训练损失变化</figcaption>
  </figure>
  <figure>
    <img src="assets/figure-03b.png" alt="验证集 BLEU 曲线">
    <figcaption>(b) 验证集 BLEU 分数</figcaption>
  </figure>
</div>

<figure id="fig-4">
  <div class="figure-placeholder">
    <p>[原图缺失] 源文件中图 4 为损坏对象，暂无法提取原始图像。</p>
  </div>
  <figcaption><strong>图 4：</strong>原始图注的完整译文。</figcaption>
</figure>
```

### 7. 表格规范

统一采用 `.table-block` 包裹外部表题 `.table-caption`、滚动容器 `.table-wrap` 与下方表注 `.table-note`，避免表题随宽表横向滚出视口：

```html
<div class="table-block" id="table-1">
  <div class="table-caption">表 1：WMT 2014 机器翻译任务评测结果（BLEU）</div>
  <div class="table-wrap table-wide">
    <table>
      <thead>
        <tr>
          <th>模型</th>
          <th class="num">EN-DE</th>
          <th class="num">EN-FR</th>
          <th class="center">训练开销</th>
        </tr>
      </thead>
      <tbody>
        <tr class="row-group">
          <td colspan="4">基线与对比模型</td>
        </tr>
        <tr>
          <td>ConvS2S</td>
          <td class="num">25.16</td>
          <td class="num second">40.46</td>
          <td class="center">高</td>
        </tr>
        <tr>
          <td>Transformer (big)</td>
          <td class="num best">28.40</td>
          <td class="num best">41.80</td>
          <td class="center">低</td>
        </tr>
      </tbody>
      <tfoot>
        <tr>
          <td>最优提升</td>
          <td class="num">+3.24</td>
          <td class="num">+1.34</td>
          <td class="center">—</td>
        </tr>
      </tfoot>
    </table>
  </div>
  <p class="table-note">注：加粗表示最优结果，下划线表示次优结果。</p>
</div>
```

- **宽表**：列数较多时在 `.table-wrap`（或 `<table>`）上加 `.table-wide`（启用 `min-width: 680px` 横向滚动）；2–3 列窄表无需添加。
- **多行合并表头**：含 `rowspan`/`colspan` 的多行 `<thead>` 应添加 `.table-multirow`（禁用粘性表头以防止多行遮挡）。
- **单元格修饰**：`.num`（右对齐等宽数字）、`.center`（居中）、`.best`（最优加粗高亮）、`.second`（次优下划线）、`.row-group`（分组小标题行）、`.small`（辅助小字说明）。

### 8. 原位引用、脚注、术语表与参考文献

- **行内引用**（必须紧跟原文所支持的论断，禁止批量移至段末）：
  - 单项引用：`该方法显著降低了训练时间<a class="paper-cite" href="#reference-12">[12]</a>。`
  - 并列引用（**统一规范**：为每个引用编号提供独立链接，保持原顺序）：
    `相关研究已探索类似机制<a class="paper-cite" href="#reference-12">[12]</a><a class="paper-cite" href="#reference-15">[15]</a>。`
  - 区间引用（链接到该区间首项并保留完整区间编号文本）：
    `早期序列模型普遍采用循环结构<a class="paper-cite" href="#reference-3">[3–6]</a>。`
- **脚注**：
  - 正文锚点：`提出多头注意力机制<sup><a class="footnote-ref" id="fnref-1" href="#fn-1">1</a></sup>。`
  - 脚注内容填入 `meta.json` 的 `footnotes_html`：
    ```html
    <ol>
      <li id="fn-1">每个注意力头在低维子空间独立计算。<a class="footnote-back" href="#fnref-1" aria-label="返回正文">↩</a></li>
    </ol>
    ```
- **缩写与符号/术语表**：使用原生 `<abbr title="Multi-Head Attention">MHA</abbr>`、`<dl><dt>...</dt><dd>...</dd></dl>` 与 `<hr>`。
- **参考文献**（填入 `meta.json` 的 `references_html`，保留原文完整顺序与字段）：
  - 编号制（`<ol class="paper-bibliography">`）：
    ```html
    <ol class="paper-bibliography">
      <li id="reference-1">Author A. Title. Venue, 2024.</li>
      <li id="reference-2">Author B. Title. Venue, 2025.</li>
    </ol>
    ```
  - 作者-年份无编号制（`<ul class="paper-bibliography--unnumbered">`，自动悬挂缩进）：
    ```html
    <ul class="paper-bibliography--unnumbered">
      <li id="ref-vaswani-2017">Vaswani, A., et al. (2017). Attention is all you need. NeurIPS.</li>
    </ul>
    ```

### 9. 允许 CSS 类名速查（以 `assets/paper.css` 为唯一真源）

- **正文可用语义类名**：
  - 通用与提示：`small`、`notice`
  - 公式：`equation`、`equation-body`、`equation-num`、`math-inline`
  - 算法：`algorithm`、`algorithm-title`、`algorithm-body`、`algorithm-steps`
  - Callout：`callout`、`callout-title`、`callout-theorem`、`callout-proof`、`callout-example`、`callout-note`、`callout-warning`
  - 图片：`figure-full`、`figure-compact`、`figure-grid`、`figure-grid-3`、`figure-placeholder`
  - 表格：`table-block`、`table-caption`、`table-wrap`、`table-note`、`table-wide`、`table-multirow`、`num`、`center`、`best`、`second`、`row-group`
  - 引用、脚注与文献：`paper-cite`、`footnote-ref`、`footnote-back`、`paper-bibliography`、`paper-bibliography--unnumbered`
  - 双语：`bilingual-pair`、`bilingual-source`、`bilingual-target`、`bilingual-label`
- **模板与脚本托管类名（由 `build_paper.py` / `ui.js` / KaTeX 自动产出，无需手写）**：
  `topbar`、`topbar-inner`、`toc-toggle`、`toc-toggle-icon`、`toc-toggle-text`、`brand`、`topbar-actions`、`mode-toggle`、`source-link`、`shell`、`toc`、`toc-title`、`toc-main`、`toc-subgroup`、`toc-sub`、`toc-sub-deep`、`toc-hidden`、`paper-main`、`paper-article`、`paper-header`、`eyebrow`、`paper-subtitle`、`meta`、`meta-line`、`keywords`、`keyword-tag`、`abstract`、`paper-body`、`footnotes`、`paper-footer`、`katex-display`。

## 强制交付校验（Mandatory Gate）

每次生成 HTML 后，**必须**执行构建与门禁校验，严禁跳过。

### 构建与校验命令

```bash
# 1. 默认链接模式构建并自动执行强制门禁校验
python3 <skill_dir>/scripts/build_paper.py \
  --input-dir <work-dir> \
  --output <output-directory>/<paper-name>-<language>.html \
  --assets-src <figures-dir> \
  --validate

# 如需显式指定 meta 与 sections 路径，可用 --meta <file> --sections <dir> 覆盖 --input-dir
# 如需单文件可分享版，追加 --standalone

# 2. 单独执行门禁校验（支持 --json 输出结构化报告；exit 0 = PASS，exit 1 = FAIL）
python3 <skill_dir>/scripts/validate_paper.py <output-directory>/<paper-name>-<language>.html
python3 <skill_dir>/scripts/validate_paper.py <output-directory>/<paper-name>-<language>.html --json
```

### `validate_paper.py` 强制门禁检查项

1. **冻结资产 SHA-256 完整性**：
   - 链接模式：校验 `<out_dir>/assets/paper.css`、`assets/ui.js` 存在且与 `<skill_dir>/assets/` SHA-256 完全一致；若引入 KaTeX，则逐一校验 `katex.min.css`、`katex.min.js`、`contrib/auto-render.min.js` 及全部 20 个 `fonts/*.woff2` 与 `assets/vendor/katex/VERSION.json` 完全一致。
   - `--standalone` 模式：校验每个 `@frozen-asset` 注释块的字节内容与声明 SHA-256 均与技能仓库冻结资产（含确定性 base64 `.woff2` 转换后的 KaTeX CSS）完全一致。
2. **零样式逃逸**：
   - 拒绝任意标签上的行内 `style="..."` 属性。
   - 拒绝任何非冻结/非规范的 `<style>`、`<script>` 或 `<link rel="stylesheet">`。
   - 拒绝 `<link>`、`<script>`、`<img>`、`<source>`、`<video poster>`、SVG `<image href|xlink:href>`、`@import` 或 CSS `url(...)` 中的外部 `http://` / `https://` URL（允许正常 `<a href="https://...">` 超链接）。
3. **严格 CSS 类名白名单**：动态解析 `<skill_dir>/assets/paper.css` 的全部类选择器，页面中出现任何未定义类名即失败。
4. **禁止旧式/不安全标签与表现属性**：拒绝 `base`、`font`、`center`、`marquee`、`blink`、`iframe`、`object`、`embed`、`form` 标签，以及 `background`、`bgcolor`、`align`、`valign`、`border`、`cellpadding`、`cellspacing`、`color`、`face` 属性。
5. **模板与结构完整性**：
   - 拒绝任何残留的 `{{PLACEHOLDER}}` 占位符。
   - 校验必需地标节点存在：`header.topbar`、`nav#page-toc`、`main.paper-main`、`article.paper-article`、`div.paper-body`、`#toc-toggle`、`html[lang]`、`html[data-doc-id]`。
   - 校验所有内部 `#anchor` 链接均有对应 `id`，且全页无重复 `id`。
   - 校验所有本地 `<img src="...">` 文件相对路径真实存在。
   - 拒绝嵌套 `.notice`（`.notice` 内再包含 `.notice`）。
   - 链接模式下若环境存在 `node`，自动运行 `node --check` 校验 `assets/ui.js` 语法。

### 内容忠实度人工/结构复核（与门禁并行完成）

1. 原文全部章节、小节、致谢与附录无遗漏。
2. 原文与译文段落结构对应，无暗中摘要或删减。
3. 公式、图、表编号与正文指代连续一致。
4. 行内引用保留在原论述位置，参考文献条目数与顺序与原文一致。
5. 无“精译”“摘要版”“部分表格略”等残留说明。
