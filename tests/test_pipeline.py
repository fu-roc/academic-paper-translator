#!/usr/bin/env python3
"""Comprehensive stdlib unittest suite for Academic Paper Translator build & validation pipeline."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = REPO_ROOT / "scripts" / "build_paper.py"
VALIDATE_SCRIPT = REPO_ROOT / "scripts" / "validate_paper.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import build_paper as bp  # noqa: E402
import validate_paper as vp  # noqa: E402

# Minimal valid 1x1 transparent PNG bytes
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _create_rich_paper_fixture(work_dir: Path) -> tuple[Path, Path]:
    """Create a rich bilingual academic paper fixture with math, figures, tables, callouts, etc."""
    sections_dir = work_dir / "sections"
    figures_dir = work_dir / "figures"
    sections_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    (figures_dir / "fig1.png").write_bytes(TINY_PNG)
    (figures_dir / "sub" / "fig2.png").parent.mkdir(parents=True, exist_ok=True)
    (figures_dir / "sub" / "fig2.png").write_bytes(TINY_PNG)

    meta = {
        "lang": "zh-CN",
        "doc_id": "attention-demo-2017",
        "bilingual": True,
        "math": "auto",
        "eyebrow": "NeurIPS 2017 · 论文译文",
        "title": "注意力机制就是你所需要的一切",
        "subtitle": "Attention Is All You Need",
        "topbar_brand": "Attention Is All You Need",
        "authors": ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar"],
        "meta_items": ["arXiv:1706.03762v7", "Google Brain & Google Research"],
        "source_url": "https://arxiv.org/abs/1706.03762",
        "translation_notice": '本页面依据 <a href="https://arxiv.org/abs/1706.03762">arXiv 原文</a> 逐段翻译。',
        "abstract_html": (
            "<p>主流序列转换模型依赖复杂的循环或卷积神经网络。"
            '本文提出完全基于注意力机制的 Transformer 架构<a class="paper-cite" href="#ref-1">[1]</a>。'
            r"模型复杂度满足 \(O(n^2 \cdot d)\)。</p>"
        ),
        "keywords": ["Transformer", "自注意力", "神经机器翻译"],
        "acknowledgments_html": "<p>感谢研究团队在 TPU 实验与审稿阶段的支持。</p>",
        "footnotes_html": (
            '<ol><li id="fn-1">同等贡献作者。'
            '<a class="footnote-back" href="#fnref-1">↩</a></li></ol>'
        ),
        "references_html": (
            '<ol class="paper-bibliography">'
            '<li id="ref-1">Bahdanau et al. Neural Machine Translation by Jointly Learning to Align and Translate. ICLR 2015.</li>'
            '<li id="ref-2">Hochreiter &amp; Schmidhuber. Long Short-Term Memory. Neural Computation, 1997.</li>'
            "</ol>"
        ),
        "footer_note": '译文整理自 <a href="https://arxiv.org/abs/1706.03762">arXiv:1706.03762</a>。',
    }
    (work_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    sec1 = """<section id="introduction">
  <h2>1. 引言</h2>
  <div class="bilingual-pair">
    <div class="bilingual-source">
      <span class="bilingual-label">Original</span>
      <p>Recurrent neural networks have been firmly established as state of the art<a class="paper-cite" href="#ref-2">[2]</a>.</p>
    </div>
    <div class="bilingual-target">
      <span class="bilingual-label">译文</span>
      <p>循环神经网络已被牢固确立为序列建模的主流方法<a class="paper-cite" href="#ref-2">[2]</a><a class="footnote-ref" id="fnref-1" href="#fn-1">[1]</a>。</p>
    </div>
  </div>
  <h3>1.1 研究动机</h3>
  <p>我们在正文中使用行内公式 <span class="math-inline">\\(d_k = d_{\\text{model}} / h\\)</span> 以及包含双花括号的 LaTeX 表达 \\(\\frac{{a}}{{b}}\\)，并在代码片段中保留模板样例 <code>{{x}}</code>。</p>
  <figure id="fig-1">
    <img src="assets/fig1.png" alt="Transformer 架构图">
    <figcaption>图 1：Transformer 编码器-解码器架构。</figcaption>
  </figure>
  <div class="figure-grid">
    <figure id="fig-2a">
      <img class="figure-compact" src="assets/sub/fig2.png" alt="缩放点积注意力">
      <figcaption>图 2a：缩放点积注意力。</figcaption>
    </figure>
    <figure id="fig-2b">
      <div class="figure-placeholder"><p>补充示意图占位说明。</p></div>
      <figcaption>图 2b：多头注意力示意。</figcaption>
    </figure>
  </div>
</section>
"""
    sec2 = """<section id="method">
  <h2>2. 模型方法</h2>
  <div class="equation" id="eq-1">
    <div class="equation-body">$$\\mathrm{Attention}(Q, K, V) = \\mathrm{softmax}\\left(\\frac{QK^\\top}{\\sqrt{d_k}}\\right)V$$</div>
    <div class="equation-num">(1)</div>
  </div>
  <div class="callout callout-theorem" id="thm-1">
    <div class="callout-title">定理 1（路径长度）</div>
    <p>自注意力层任意两位置间最大路径长度为 \\(O(1)\\)。</p>
  </div>
  <div class="callout callout-proof">
    <div class="callout-title">证明</div>
    <p>每一位置在单层内直接与全部位置计算点积注意力。</p>
  </div>
  <div class="algorithm" id="alg-1">
    <div class="algorithm-title">Algorithm 1: Scaled Dot-Product Attention</div>
    <div class="algorithm-body">
      <ol class="algorithm-steps">
        <li>Compute scores S = QK^T / sqrt(d_k)</li>
        <li>Apply softmax along keys and multiply by V</li>
      </ol>
    </div>
  </div>
  <h3>2.1 实验结果</h3>
  <div class="table-block" id="table-1">
    <div class="table-caption">表 1：WMT 2014 翻译任务 BLEU 对比。</div>
    <div class="table-wrap">
      <table class="table-wide">
        <thead>
          <tr>
            <th>模型</th>
            <th class="num">EN-DE BLEU</th>
            <th class="num">EN-FR BLEU</th>
            <th class="center">训练成本</th>
          </tr>
        </thead>
        <tbody>
          <tr class="row-group"><td colspan="4">基线与本文模型</td></tr>
          <tr>
            <th>GNMT+RL</th>
            <td class="num second">24.6</td>
            <td class="num">39.92</td>
            <td class="center">2.3e19</td>
          </tr>
          <tr>
            <th>Transformer (big)</th>
            <td class="num best">28.4</td>
            <td class="num best">41.8</td>
            <td class="center">2.3e19</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th>汇总</th>
            <td class="num">+3.8</td>
            <td class="num">+1.88</td>
            <td class="center">—</td>
          </tr>
        </tfoot>
      </table>
    </div>
    <p class="table-note">粗体为最佳成绩，下划线为次佳成绩。</p>
  </div>
  <details>
    <summary>展开查看超参数代码配置</summary>
    <pre><code>model = {"d_model": 512, "heads": 8, "template_example": "{{x}}"}</code></pre>
  </details>
</section>
"""
    (sections_dir / "01-intro.html").write_text(sec1, encoding="utf-8")
    (sections_dir / "02-method.html").write_text(sec2, encoding="utf-8")
    return work_dir, figures_dir


def _create_prose_only_fixture(work_dir: Path, *, minimal: bool = False) -> Path:
    """Create a prose-only paper without math delimiters or math classes."""
    sections_dir = work_dir / "sections"
    sections_dir.mkdir(parents=True, exist_ok=True)
    if minimal:
        meta = {
            "title": "A Minimal History of Typography",
            "lang": "en",
        }
    else:
        meta = {
            "lang": "en",
            "title": "Prose Only Survey on Archival Systems",
            "math": "auto",
            "authors": "Jane Doe",
            "abstract_html": "<p>This survey analyzes non-mathematical archival policies.</p>",
        }
    (work_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (sections_dir / "01-overview.html").write_text(
        "<section>\n  <h2>Overview</h2>\n  <p>Historical archives cost $100 per shelf and use plain prose.</p>\n"
        "  <h3>Archival Scope</h3>\n  <p>No mathematical delimiters appear anywhere here.</p>\n</section>\n",
        encoding="utf-8",
    )
    return work_dir


class TestBuildAndValidatePositive(unittest.TestCase):
    def test_linked_build_with_math_bilingual_and_all_components(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir, figures_dir = _create_rich_paper_fixture(tmp_path / "work")
            out_html = tmp_path / "out" / "paper.html"

            info = bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
                standalone=False,
                assets_src=figures_dir,
            )
            self.assertEqual(info["mode"], "linked")
            self.assertTrue(info["math_enabled"])
            self.assertTrue(info["bilingual"])
            self.assertEqual(info["doc_id"], "attention-demo-2017")

            html_text = out_html.read_text(encoding="utf-8")
            self.assertIn('data-bilingual="true" data-bilingual-mode="both"', html_text)
            self.assertIn('id="bilingual-toggle"', html_text)
            self.assertIn('data-label-both="双语对照"', html_text)
            self.assertIn('href="assets/vendor/katex/katex.min.css"', html_text)
            self.assertIn('src="assets/vendor/katex/katex.min.js"', html_text)
            self.assertIn('src="assets/vendor/katex/contrib/auto-render.min.js"', html_text)
            self.assertIn('href="assets/paper.css"', html_text)
            self.assertIn('src="assets/ui.js"', html_text)
            # KaTeX CSS must precede paper.css
            self.assertLess(
                html_text.index("assets/vendor/katex/katex.min.css"),
                html_text.index("assets/paper.css"),
            )
            # Auto-TOC populated including auto-assigned h3 IDs inside .toc-subgroup
            self.assertIn('<a class="toc-main" href="#abstract">摘要</a>', html_text)
            self.assertIn('<a class="toc-main" href="#introduction">1. 引言</a>', html_text)
            self.assertIn('<div class="toc-subgroup">', html_text)
            self.assertIn('class="toc-sub"', html_text)
            self.assertIn('<a class="toc-main" href="#references">参考文献</a>', html_text)

            # Verify copied figures and all 20 vendored woff2 fonts
            out_assets = out_html.parent / "assets"
            self.assertTrue((out_assets / "fig1.png").is_file())
            self.assertTrue((out_assets / "sub" / "fig2.png").is_file())
            woff2_files = list((out_assets / "vendor" / "katex" / "fonts").glob("*.woff2"))
            self.assertEqual(len(woff2_files), 20)
            self.assertTrue((out_assets / "vendor" / "katex" / "LICENSE").is_file())
            self.assertTrue((out_assets / "vendor" / "katex" / "VERSION.json").is_file())

            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Unexpected validation errors: {report.errors}")
            self.assertEqual(report.mode, "linked")
            self.assertTrue(report.math_enabled)

    def test_linked_build_without_math_omits_katex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir = _create_prose_only_fixture(tmp_path / "work", minimal=False)
            out_html = tmp_path / "out" / "prose.html"

            info = bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
                standalone=False,
            )
            self.assertFalse(info["math_enabled"])
            html_text = out_html.read_text(encoding="utf-8")
            self.assertNotIn("katex", html_text.lower())
            self.assertFalse((out_html.parent / "assets" / "vendor" / "katex").exists())
            self.assertTrue((out_html.parent / "assets" / "paper.css").is_file())
            self.assertTrue((out_html.parent / "assets" / "ui.js").is_file())
            # English localization verified
            self.assertIn(">Contents</strong>", html_text)
            self.assertIn('data-label-hide="Hide Contents"', html_text)
            self.assertIn('data-label-show="Show Contents"', html_text)

            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Unexpected errors: {report.errors}")
            self.assertEqual(report.mode, "linked")
            self.assertFalse(report.math_enabled)

    def test_standalone_build_with_math_and_bilingual(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir, figures_dir = _create_rich_paper_fixture(tmp_path / "work")
            out_html = tmp_path / "out" / "standalone.html"

            info = bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
                standalone=True,
                assets_src=figures_dir,
            )
            self.assertEqual(info["mode"], "standalone")
            self.assertTrue(info["math_enabled"])

            html_text = out_html.read_text(encoding="utf-8")
            # No linked stylesheet or script tags
            self.assertNotIn('<link rel="stylesheet"', html_text)
            self.assertNotIn("<script defer src=", html_text)
            # Frozen asset markers present for all 5 assets
            for name in (
                "paper.css",
                "ui.js",
                "katex.min.css",
                "katex.min.js",
                "katex-auto-render.min.js",
            ):
                self.assertIn(f"<!-- @frozen-asset:{name} sha256:", html_text)
                self.assertIn(f"<!-- /@frozen-asset:{name} -->", html_text)
            # Embedded base64 woff2 fonts and zero .woff/.ttf fallbacks
            woff2_embeds = re.findall(
                r'url\(data:font/woff2;base64,[A-Za-z0-9+/=]+\)\s*format\("woff2"\)',
                html_text,
            )
            self.assertEqual(len(woff2_embeds), 20)
            self.assertNotIn("url(fonts/", html_text)
            self.assertNotIn('format("woff")', html_text)
            self.assertNotIn('format("truetype")', html_text)
            # Frozen assets were NOT copied onto disk in standalone mode
            self.assertFalse((out_html.parent / "assets" / "paper.css").exists())
            self.assertFalse((out_html.parent / "assets" / "ui.js").exists())
            self.assertFalse((out_html.parent / "assets" / "vendor" / "katex").exists())

            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Unexpected validation errors: {report.errors}")
            self.assertEqual(report.mode, "standalone")
            self.assertTrue(report.math_enabled)

    def test_minimal_paper_omits_all_optional_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir = _create_prose_only_fixture(tmp_path / "work", minimal=True)
            out_html = tmp_path / "out" / "minimal.html"

            info = bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
                standalone=False,
            )
            self.assertEqual(info["doc_id"], "a-minimal-history-of-typography")
            html_text = out_html.read_text(encoding="utf-8")
            for omitted_marker in (
                'class="eyebrow"',
                'class="paper-subtitle"',
                'class="meta"',
                'class="notice"',
                'class="source-link"',
                'id="bilingual-toggle"',
                'class="abstract"',
                'class="keywords"',
                'id="acknowledgments"',
                'class="footnotes"',
                'id="references"',
                'class="paper-footer"',
            ):
                self.assertNotIn(omitted_marker, html_text)

            # Headings without IDs received auto-assigned IDs and matching TOC links
            self.assertIn('<h2 id="overview">Overview</h2>', html_text)
            self.assertIn('<h3 id="archival-scope">Archival Scope</h3>', html_text)
            self.assertIn('<a class="toc-main" href="#overview">Overview</a>', html_text)
            self.assertIn('<a class="toc-sub" href="#archival-scope">Archival Scope</a>', html_text)

            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Unexpected errors: {report.errors}")

    def test_cli_invocation_from_external_cwd_and_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir, figures_dir = _create_rich_paper_fixture(tmp_path / "work")
            out_html = tmp_path / "dist" / "cli_paper.html"

            # Run build_paper.py --validate from /tmp (completely outside repo CWD)
            build_proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--input-dir",
                    str(work_dir),
                    "--assets-src",
                    str(figures_dir),
                    "--output",
                    str(out_html),
                    "--validate",
                ],
                cwd="/tmp",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                build_proc.returncode,
                0,
                f"CLI build failed:\nSTDOUT:\n{build_proc.stdout}\nSTDERR:\n{build_proc.stderr}",
            )
            self.assertIn("[PASS]", build_proc.stdout)

            # Run validate_paper.py --json from /tmp
            val_proc = subprocess.run(
                [sys.executable, str(VALIDATE_SCRIPT), str(out_html), "--json"],
                cwd="/tmp",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(val_proc.returncode, 0, val_proc.stderr)
            payload = json.loads(val_proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["mode"], "linked")
            self.assertTrue(payload["math_enabled"])
            self.assertEqual(payload["errors"], [])

    def test_explicit_meta_sections_order_escaping_l10n_and_protected_assets_src(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sec_dir = tmp_path / "custom_sections"
            sec_dir.mkdir()
            (sec_dir / "b_second.html").write_text(
                "<section><h2>第二節</h2><p>本文 with \\(x\\).</p></section>", encoding="utf-8"
            )
            (sec_dir / "a_first.html").write_text(
                "<section><h2>第一節</h2><p>導入。</p></section>", encoding="utf-8"
            )

            # Poisoned assets-src attempting to override frozen paper.css, ui.js, and katex.min.css
            poisoned_src = tmp_path / "assets_src"
            (poisoned_src / "vendor" / "katex").mkdir(parents=True)
            (poisoned_src / "paper.css").write_text("body { color: hotpink; }", encoding="utf-8")
            (poisoned_src / "ui.js").write_text("alert('pwned');", encoding="utf-8")
            (poisoned_src / "vendor" / "katex" / "katex.min.css").write_text("/* bad */", encoding="utf-8")
            (poisoned_src / "diagram.png").write_bytes(TINY_PNG)

            meta_path = tmp_path / "custom_meta.json"
            meta = {
                "lang": "ja",
                "title": 'Test <script>&"Title"',
                "subtitle": "Sub <tag> & Co.",
                "eyebrow": "Vol <1>",
                "authors": ["A <One>", "B & Two"],
                "meta_items": ["DOI: 10.1000/a&b"],
                "keywords": ["AI & ML", "<NLP>"],
                "source_url": "https://example.org/paper?a=1&b=2",
                "translation_notice": '<div class="notice"><strong>翻訳注記：</strong> 既にラップされた注記。</div>',
                "sections": ["b_second.html", "a_first.html"],
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            out_html = tmp_path / "out" / "ja_paper.html"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--meta",
                    str(meta_path),
                    "--sections",
                    str(sec_dir),
                    "--assets-src",
                    str(poisoned_src),
                    "--output",
                    str(out_html),
                    "--validate",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            html_text = out_html.read_text(encoding="utf-8")

            # Explicit section order respected (b_second before a_first)
            self.assertLess(html_text.index("第二節"), html_text.index("第一節"))
            # Japanese localization verified
            self.assertIn(">目次</strong>", html_text)
            self.assertIn("原文を見る", html_text)
            # Plain-text escaping verified
            self.assertIn("Test &lt;script&gt;&amp;&quot;Title&quot;", html_text)
            self.assertIn("Sub &lt;tag&gt; &amp; Co.", html_text)
            # translation_notice NOT double-wrapped
            self.assertEqual(html_text.count('class="notice"'), 1)
            # Non-frozen diagram copied while frozen assets untouched
            self.assertTrue((out_html.parent / "assets" / "diagram.png").is_file())
            self.assertEqual(
                vp.sha256_file(out_html.parent / "assets" / "paper.css"),
                vp.sha256_file(REPO_ROOT / "assets" / "paper.css"),
            )

    def test_auto_math_detection_variants_and_script_neutralizer(self) -> None:
        self.assertTrue(bp.detect_math_needed(["<p>Formula \\[a+b=c\\]</p>"]))
        self.assertTrue(bp.detect_math_needed(['<span class="math-inline">x</span>']))
        self.assertTrue(bp.detect_math_needed(['<div class="equation-body">x</div>']))
        self.assertFalse(bp.detect_math_needed(["<p>Costs $50 and $100.</p>"]))
        # Neutralizer handles mixed-case </script safely and idempotently
        raw = "const s = '</script></SCRIPT>';"
        safe = vp.neutralize_inline_script(raw)
        self.assertNotIn("</script", safe.lower())
        self.assertEqual(vp.neutralize_inline_script(safe), safe)


class TestValidatorNegativeCases(unittest.TestCase):
    """Negative tests covering every single validator enforcement rule."""

    def _build_baseline(self, tmp_path: Path, *, standalone: bool = False) -> Path:
        work_dir, figures_dir = _create_rich_paper_fixture(tmp_path / "work")
        out_html = tmp_path / "out" / ("standalone.html" if standalone else "paper.html")
        bp.build_paper(
            meta_path=work_dir / "meta.json",
            sections_dir=work_dir / "sections",
            output_path=out_html,
            standalone=standalone,
            assets_src=figures_dir,
        )
        baseline_report = vp.validate_paper(out_html)
        self.assertTrue(baseline_report.ok, f"Baseline failed: {baseline_report.errors}")
        return out_html

    def _assert_fails_with(self, html_path: Path, expected_code: str) -> None:
        report = vp.validate_paper(html_path)
        self.assertFalse(report.ok, f"Expected FAIL with {expected_code}, but validation passed")
        codes = {issue.code for issue in report.errors}
        self.assertIn(
            expected_code,
            codes,
            f"Expected error code {expected_code!r} not found in {codes}: {report.errors}",
        )

    def test_01_inline_style_attribute_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<h2>1. 引言</h2>", '<h2 style="color: red">1. 引言</h2>', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "inline-style")

    def test_02_tampered_linked_paper_css_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            css_path = html_path.parent / "assets" / "paper.css"
            css_path.write_text(
                css_path.read_text(encoding="utf-8") + "\nbody { background: #000; }\n",
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "frozen-asset-mismatch")

    def test_03_tampered_linked_ui_js_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            js_path = html_path.parent / "assets" / "ui.js"
            js_path.write_text(
                js_path.read_text(encoding="utf-8") + "\nconsole.log('tampered');\n",
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "frozen-asset-mismatch")

    def test_04_tampered_katex_asset_and_font_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            font_path = (
                html_path.parent
                / "assets"
                / "vendor"
                / "katex"
                / "fonts"
                / "KaTeX_Main-Regular.woff2"
            )
            font_path.write_bytes(font_path.read_bytes() + b"\x00")
            self._assert_fails_with(html_path, "frozen-asset-mismatch")

    def test_05_tampered_standalone_frozen_style_block_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp), standalone=True)
            text = html_path.read_text(encoding="utf-8")
            # Even if attacker recomputes sha256 header to match tampered CSS, validator must fail!
            tampered_css = vp.get_canonical_standalone_payload("paper.css") + "\n/* tampered */\n"
            forged_sha = vp.sha256_bytes(tampered_css.encode("utf-8"))
            forged_block = (
                f"<!-- @frozen-asset:paper.css sha256:{forged_sha} -->"
                f"<style>{tampered_css}</style>"
                "<!-- /@frozen-asset:paper.css -->"
            )
            orig_block = vp.make_frozen_style_block(
                "paper.css", vp.get_canonical_standalone_payload("paper.css")
            )
            self.assertIn(orig_block, text)
            html_path.write_text(text.replace(orig_block, forged_block, 1), encoding="utf-8")
            self._assert_fails_with(html_path, "frozen-asset-mismatch")

    def test_06_injected_extra_style_block_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("</head>", "<style>h1 { color: purple; }</style>\n</head>", 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "unauthorized-style")

    def test_07_injected_google_fonts_cdn_link_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            cdn_tag = (
                '<link rel="stylesheet" '
                'href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700&display=swap">'
            )
            html_path.write_text(text.replace("</head>", f"  {cdn_tag}\n</head>", 1), encoding="utf-8")
            report = vp.validate_paper(html_path)
            self.assertFalse(report.ok)
            codes = {e.code for e in report.errors}
            self.assertIn("external-resource-url", codes)
            self.assertIn("unauthorized-stylesheet", codes)

    def test_08_unknown_css_class_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<h2>1. 引言</h2>", '<h2 class="invented-fancy-heading">1. 引言</h2>', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "unknown-css-class")

    def test_09_forbidden_legacy_tag_and_presentational_attr_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<h2>1. 引言</h2>", '<center><h2 align="center">1. 引言</h2></center>', 1),
                encoding="utf-8",
            )
            report = vp.validate_paper(html_path)
            self.assertFalse(report.ok)
            codes = {e.code for e in report.errors}
            self.assertIn("forbidden-tag", codes)
            self.assertIn("forbidden-attr", codes)

    def test_10_leftover_template_placeholder_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<h2>1. 引言</h2>", "<h2>1. 引言 {{PAPER_TITLE}}</h2>", 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "leftover-placeholder")

    def test_11_broken_internal_anchor_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace('href="#ref-1"', 'href="#ref-999-missing"', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "broken-anchor")

    def test_12_duplicate_id_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace('<section id="method">', '<section id="introduction">', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "duplicate-id")

    def test_13_missing_local_image_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            (html_path.parent / "assets" / "fig1.png").unlink()
            self._assert_fails_with(html_path, "missing-local-asset")

    def test_14_double_nested_notice_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace(
                    '<div class="notice">',
                    '<div class="notice"><div class="notice">',
                    1,
                ).replace("逐段翻译。</div>", "逐段翻译。</div></div>", 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "nested-notice")

    def test_15_external_image_and_unauthorized_script_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            injected = (
                '<img src="https://cdn.example.com/remote.png" alt="remote">'
                "<script>window.__hack = true;</script>"
            )
            html_path.write_text(text.replace("</body>", f"{injected}\n</body>", 1), encoding="utf-8")
            report = vp.validate_paper(html_path)
            self.assertFalse(report.ok)
            codes = {e.code for e in report.errors}
            self.assertIn("external-resource-url", codes)
            self.assertIn("unauthorized-script", codes)

    def test_16_cli_validate_exits_nonzero_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<h2>1. 引言</h2>", '<h2 style="margin:0">1. 引言</h2>', 1),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(VALIDATE_SCRIPT), str(html_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("[FAIL]", proc.stdout)
            self.assertIn("[inline-style]", proc.stdout)

    def test_17_tampered_standalone_frozen_script_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp), standalone=True)
            text = html_path.read_text(encoding="utf-8")
            orig_block = vp.make_frozen_script_block(
                "ui.js", vp.get_canonical_standalone_payload("ui.js")
            )
            self.assertIn(orig_block, text)
            tampered_js = vp.get_canonical_standalone_payload("ui.js") + "\n/* tampered */\n"
            tampered_block = (
                f"<!-- @frozen-asset:ui.js sha256:{vp.sha256_bytes(tampered_js.encode('utf-8'))} -->"
                f"<script>{tampered_js}</script>"
                "<!-- /@frozen-asset:ui.js -->"
            )
            html_path.write_text(text.replace(orig_block, tampered_block, 1), encoding="utf-8")
            self._assert_fails_with(html_path, "frozen-asset-mismatch")

    def test_18_missing_required_landmark_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace('id="page-toc"', 'id="wrong-toc-id"', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "missing-landmark")

    def test_19_css_import_and_preconnect_external_url_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            injected = (
                '<link rel="preconnect" href="https://fonts.gstatic.com">\n'
                '<style>@import url("https://fonts.googleapis.com/css2?family=Lora");</style>\n'
            )
            html_path.write_text(text.replace("</head>", f"{injected}</head>", 1), encoding="utf-8")
            report = vp.validate_paper(html_path)
            self.assertFalse(report.ok)
            codes = {e.code for e in report.errors}
            self.assertIn("external-resource-url", codes)
            self.assertIn("unauthorized-style", codes)

    def test_20_build_with_validate_flag_fails_on_poisoned_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir = _create_prose_only_fixture(tmp_path / "work", minimal=True)
            sec_file = work_dir / "sections" / "01-overview.html"
            sec_file.write_text(
                '<section><h2>Bad</h2><p style="color:red">Oops</p></section>',
                encoding="utf-8",
            )
            out_html = tmp_path / "out" / "bad.html"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--input-dir",
                    str(work_dir),
                    "--output",
                    str(out_html),
                    "--standalone",
                    "--validate",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("[FAIL]", proc.stdout)
            self.assertIn("[inline-style]", proc.stdout)

    def test_21_standalone_build_without_math_omits_katex_and_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir = _create_prose_only_fixture(tmp_path / "work", minimal=False)
            out_html = tmp_path / "out" / "standalone_nomath.html"
            bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
                standalone=True,
            )
            text = out_html.read_text(encoding="utf-8")
            self.assertNotIn("katex.min.css", text)
            self.assertNotIn("katex.min.js", text)
            self.assertIn("<!-- @frozen-asset:paper.css sha256:", text)
            self.assertIn("<!-- @frozen-asset:ui.js sha256:", text)
            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Unexpected errors: {report.errors}")
            self.assertEqual(report.mode, "standalone")
            self.assertFalse(report.math_enabled)

    def test_22_latex_uppercase_double_braces_not_false_positive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            work_dir = _create_prose_only_fixture(tmp_path / "work", minimal=True)
            sec_file = work_dir / "sections" / "01-overview.html"
            sec_file.write_text(
                "<section id=\"math-edge\">\n"
                "  <h2>Math Edge Cases</h2>\n"
                r"  <p>\(\frac{{AB}}{{CD}}\) and \(X^{{T_1}}\) and \[ \mathbf{{W_1}} \]</p>"
                "\n"
                '  <div class="equation"><div class="equation-body">'
                r"$$\begin{aligned} X^{{T_1}} &amp;= \frac{{AB}}{{CD}} \end{aligned}$$"
                '</div><div class="equation-num">(1)</div></div>\n'
                "</section>\n",
                encoding="utf-8",
            )
            out_html = tmp_path / "out" / "latex_braces.html"
            bp.build_paper(
                meta_path=work_dir / "meta.json",
                sections_dir=work_dir / "sections",
                output_path=out_html,
            )
            report = vp.validate_paper(out_html)
            self.assertTrue(report.ok, f"Valid LaTeX triggered false positive: {report.errors}")
            self.assertTrue(report.math_enabled)

            # Exact template token inside math MUST still fail
            text = out_html.read_text(encoding="utf-8")
            out_html.write_text(
                text.replace(r"X^{{T_1}}", r"X^{{PAPER_TITLE}}", 1),
                encoding="utf-8",
            )
            self._assert_fails_with(out_html, "leftover-placeholder")

    def test_23_forbidden_base_tag_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<head>", '<head>\n  <base href="https://evil.example.com/">', 1),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "forbidden-tag")

    def test_24_forbidden_background_attr_and_external_url_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace("<body>", '<body background="https://evil.example.com/bg.png">', 1),
                encoding="utf-8",
            )
            report = vp.validate_paper(html_path)
            self.assertFalse(report.ok)
            codes = {e.code for e in report.errors}
            self.assertIn("forbidden-attr", codes)
            self.assertIn("external-resource-url", codes)

    def test_25_video_poster_external_url_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace(
                    "</body>",
                    '<video poster="https://evil.example.com/p.png"></video>\n</body>',
                    1,
                ),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "external-resource-url")

    def test_26_svg_image_href_and_xlink_href_external_urls_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = self._build_baseline(Path(tmp))
            text = html_path.read_text(encoding="utf-8")
            html_path.write_text(
                text.replace(
                    "</body>",
                    '<svg><image href="https://evil.example.com/x.png"/></svg>\n</body>',
                    1,
                ),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "external-resource-url")

            html_path.write_text(
                text.replace(
                    "</body>",
                    '<svg><image xlink:href="https://evil.example.com/y.png"/></svg>\n</body>',
                    1,
                ),
                encoding="utf-8",
            )
            self._assert_fails_with(html_path, "external-resource-url")

    def test_27_translation_notice_deduplicates_prefix_and_unwraps_p(self) -> None:
        self.assertEqual(
            bp.render_translation_notice("译文说明：本页面完整翻译。", "译文说明："),
            '<div class="notice"><strong>译文说明：</strong> 本页面完整翻译。</div>',
        )
        self.assertEqual(
            bp.render_translation_notice("<p>Full translation.</p>", "Translation Note:"),
            '<div class="notice"><strong>Translation Note:</strong> Full translation.</div>',
        )
        self.assertEqual(
            bp.render_translation_notice(
                '<div class="notice"><p>Translation Note: Full translation.</p></div>',
                "Translation Note:",
            ),
            '<div class="notice"><strong>Translation Note:</strong> Full translation.</div>',
        )


if __name__ == "__main__":
    unittest.main()
