#!/usr/bin/env python3
"""Deterministic HTML builder for Academic Paper Translator.

Uses Python 3 standard library only (zero third-party dependencies).
Assembles semantic content (`meta.json` + `sections/*.html`) into the locked
`assets/paper-template.html` shell in either linked mode (default) or
single-file `--standalone` mode.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

try:
    from . import validate_paper as vp
except ImportError:
    _SCRIPT_DIR = str(Path(__file__).resolve().parent)
    if _SCRIPT_DIR not in sys.path:
        sys.path.insert(0, _SCRIPT_DIR)
    import validate_paper as vp  # type: ignore[no-redef]

SKILL_ROOT = Path(__file__).resolve().parent.parent

LOCALIZATION: dict[str, dict[str, str]] = {
    "zh": {
        "toc_heading": "目录",
        "toc_label_hide": "隐藏目录",
        "toc_label_show": "显示目录",
        "bilingual_both": "双语对照",
        "bilingual_target": "仅译文",
        "bilingual_source": "仅原文",
        "source_label": "查看原文",
        "translation_notice_prefix": "译文说明：",
        "abstract_heading": "摘要",
        "keywords_label": "关键词：",
        "acknowledgments_heading": "致谢",
        "footnotes_heading": "脚注",
        "references_heading": "参考文献",
    },
    "ja": {
        "toc_heading": "目次",
        "toc_label_hide": "目次を隠す",
        "toc_label_show": "目次を表示",
        "bilingual_both": "対訳表示",
        "bilingual_target": "訳文のみ",
        "bilingual_source": "原文のみ",
        "source_label": "原文を見る",
        "translation_notice_prefix": "翻訳注記：",
        "abstract_heading": "要旨",
        "keywords_label": "キーワード：",
        "acknowledgments_heading": "謝辞",
        "footnotes_heading": "脚注",
        "references_heading": "参考文献",
    },
    "en": {
        "toc_heading": "Contents",
        "toc_label_hide": "Hide Contents",
        "toc_label_show": "Show Contents",
        "bilingual_both": "Bilingual",
        "bilingual_target": "Translation Only",
        "bilingual_source": "Original Only",
        "source_label": "View Source",
        "translation_notice_prefix": "Translation Note:",
        "abstract_heading": "Abstract",
        "keywords_label": "Keywords:",
        "acknowledgments_heading": "Acknowledgments",
        "footnotes_heading": "Footnotes",
        "references_heading": "References",
    },
}

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_MATH_DELIM_RE = re.compile(r"\$\$|\\\[|\\\(")
_MATH_CLASS_RE = re.compile(
    r"""\bclass\s*=\s*(?:"[^"]*\b(?:math-inline|equation-body)\b[^"]*"|'[^']*\b(?:math-inline|equation-body)\b[^']*')""",
    re.IGNORECASE,
)
_BLOCK_TAG_RE = re.compile(
    r"^\s*<(?:p|div|section|article|ol|ul|dl|blockquote|table|figure|pre|h[1-6]|details|footer)\b",
    re.IGNORECASE,
)
_HAS_H2_RE = re.compile(r"<h2(?:\s|>)", re.IGNORECASE)
_STARTS_WITH_STRONG_RE = re.compile(r"^\s*<strong(?:\s|>)", re.IGNORECASE)
_TEMPLATE_PASS_RE = re.compile(
    r"(?m)^([ \t]*)\{\{([A-Z0-9_]+)\}\}[ \t]*\r?\n|\{\{([A-Z0-9_]+)\}\}"
)


def get_localization(lang: str) -> dict[str, str]:
    """Return UI localization strings for a BCP-47 language tag."""
    normalized = (lang or "zh-CN").strip().lower()
    if normalized.startswith("zh"):
        return LOCALIZATION["zh"]
    if normalized.startswith("ja"):
        return LOCALIZATION["ja"]
    return LOCALIZATION["en"]


def slugify_doc_id(title: str) -> str:
    """Deterministically generate a clean ASCII kebab-case ``doc_id`` from ``title``."""
    words = re.findall(r"[a-z0-9]+", title.lower())
    has_non_ascii = any(ord(ch) > 127 for ch in title)
    digest = hashlib.sha256(title.encode("utf-8")).hexdigest()
    if words:
        base = "-".join(words)
        if has_non_ascii:
            trimmed = base[:48].strip("-") or "paper"
            return f"{trimmed}-{digest[:8]}"
        return base[:64].strip("-") or f"paper-{digest[:12]}"
    return f"paper-{digest[:12]}"


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _is_single_outer_tag(fragment: str, tag_name: str, required_class: str | None = None) -> tuple[bool, int, int]:
    """Check if ``fragment`` is wrapped by a single outermost ``<tag_name>...</tag_name>``.

    Returns ``(is_wrapped, inner_start, inner_end)`` using offsets into ``fragment``.
    """
    stripped = fragment.strip()
    if not stripped:
        return False, 0, 0
    leading_ws = len(fragment) - len(fragment.lstrip())
    trailing_ws = len(fragment) - len(fragment.rstrip())
    end_limit = len(fragment) - trailing_ws

    line_starts = [0] + [m.end() for m in re.finditer(r"\n", fragment)]
    tag_l = tag_name.lower()

    class _OuterProbe(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=False)
            self.depth = 0
            self.outer_open_end: int | None = None
            self.outer_close_start: int | None = None
            self.outer_close_end: int | None = None
            self.valid = True
            self.seen_root = False

        def _abs_idx(self) -> int:
            line, col = self.getpos()
            return line_starts[line - 1] + col

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            idx = self._abs_idx()
            start_text = self.get_starttag_text() or ""
            tl = tag.lower()
            if not self.seen_root:
                self.seen_root = True
                if idx != leading_ws or tl != tag_l:
                    self.valid = False
                    return
                if required_class is not None:
                    cls_val = ""
                    for k, v in attrs:
                        if k.lower() == "class" and v:
                            cls_val = v
                            break
                    if required_class not in cls_val.split():
                        self.valid = False
                        return
                self.depth = 1
                self.outer_open_end = idx + len(start_text)
            else:
                if self.outer_close_end is not None:
                    self.valid = False
                    return
                if tl == tag_l:
                    self.depth += 1

        def handle_endtag(self, tag: str) -> None:
            if not self.valid or not self.seen_root:
                return
            tl = tag.lower()
            if tl == tag_l:
                self.depth -= 1
                if self.depth == 0:
                    idx = self._abs_idx()
                    close_end = fragment.find(">", idx)
                    self.outer_close_start = idx
                    self.outer_close_end = close_end + 1 if close_end != -1 else idx

        def handle_data(self, data: str) -> None:
            if not self.valid:
                return
            if self.outer_close_end is not None and data.strip():
                self.valid = False

    probe = _OuterProbe()
    probe.feed(fragment)
    probe.close()

    if (
        probe.valid
        and probe.seen_root
        and probe.depth == 0
        and probe.outer_open_end is not None
        and probe.outer_close_start is not None
        and probe.outer_close_end == end_limit
    ):
        return True, probe.outer_open_end, probe.outer_close_start
    return False, 0, 0


def render_translation_notice(raw_notice: str | None, notice_prefix: str) -> str:
    """Wrap ``translation_notice`` once in ``<div class="notice">`` and never double-wrap."""
    if not raw_notice or not raw_notice.strip():
        return ""
    content = raw_notice.strip()
    # Unwrap any accidental outer <div class="notice">...</div> (even if already double-wrapped)
    while True:
        wrapped, inner_start, inner_end = _is_single_outer_tag(content, "div", required_class="notice")
        if not wrapped:
            break
        content = content[inner_start:inner_end].strip()
    # Unwrap a redundant single outer <p>...</p> so <strong> stays cleanly inline
    wrapped_p, p_start, p_end = _is_single_outer_tag(content, "p")
    if wrapped_p:
        content = content[p_start:p_end].strip()
    if not content:
        return ""
    if _STARTS_WITH_STRONG_RE.match(content):
        return f'<div class="notice">{content}</div>'
    # Avoid duplicating plain-text localized prefix (e.g. "译文说明：" / "Translation Note:")
    prefix_variants = (notice_prefix, notice_prefix.replace("：", ":"))
    for variant in prefix_variants:
        if variant and content.startswith(variant):
            content = content[len(variant) :].lstrip()
            break
    if not content:
        return ""
    return f'<div class="notice"><strong>{_esc(notice_prefix)}</strong> {content}</div>'


def render_meta_block(authors: Any, meta_items: Any) -> str:
    """Render ``.meta`` header block from ``authors`` and ``meta_items``."""
    lines: list[str] = []
    if isinstance(authors, list):
        cleaned_authors = [str(a).strip() for a in authors if str(a).strip()]
        if cleaned_authors:
            lines.append(f'  <p class="meta-line">{_esc(", ".join(cleaned_authors))}</p>')
    elif isinstance(authors, str) and authors.strip():
        lines.append(f'  <p class="meta-line">{_esc(authors.strip())}</p>')

    if isinstance(meta_items, list):
        for item in meta_items:
            text = str(item).strip()
            if text:
                lines.append(f'  <p class="meta-line">{_esc(text)}</p>')
    elif isinstance(meta_items, str) and meta_items.strip():
        lines.append(f'  <p class="meta-line">{_esc(meta_items.strip())}</p>')

    if not lines:
        return ""
    return '<div class="meta">\n' + "\n".join(lines) + "\n</div>"


def render_keywords_block(keywords: Any, keywords_label: str) -> str:
    """Render ``.keywords`` pill list if ``keywords`` is non-empty."""
    if not isinstance(keywords, list):
        return ""
    cleaned = [str(k).strip() for k in keywords if str(k).strip()]
    if not cleaned:
        return ""
    tags = "\n    ".join(f'<span class="keyword-tag">{_esc(kw)}</span>' for kw in cleaned)
    return (
        '<div class="keywords">\n'
        f"    <strong>{_esc(keywords_label)}</strong>\n"
        f"    {tags}\n"
        "  </div>"
    )


def _ensure_paragraph_if_plain(content: str) -> str:
    stripped = content.strip()
    if not stripped:
        return ""
    if _BLOCK_TAG_RE.match(stripped):
        return stripped
    return f"<p>{stripped}</p>"


def render_abstract_section(
    abstract_html: str | None,
    abstract_heading: str,
    keywords: Any,
    keywords_label: str,
) -> str:
    """Render optional ``<section class="abstract" id="abstract">`` block."""
    raw_abstract = (abstract_html or "").strip()
    keywords_html = render_keywords_block(keywords, keywords_label)
    if not raw_abstract and not keywords_html:
        return ""

    if raw_abstract:
        wrapped, inner_start, inner_end = _is_single_outer_tag(raw_abstract, "section")
        if wrapped:
            if keywords_html:
                inner = raw_abstract[inner_start:inner_end].rstrip()
                return (
                    raw_abstract[:inner_start]
                    + inner
                    + "\n  "
                    + keywords_html
                    + "\n"
                    + raw_abstract[inner_end:]
                )
            return raw_abstract

        parts: list[str] = ['<section class="abstract" id="abstract">']
        if not _HAS_H2_RE.search(raw_abstract):
            parts.append(f"  <h2>{_esc(abstract_heading)}</h2>")
        parts.append("  " + _ensure_paragraph_if_plain(raw_abstract))
        if keywords_html:
            parts.append("  " + keywords_html)
        parts.append("</section>")
        return "\n".join(parts)

    return f'<section class="abstract" id="abstract">\n  {keywords_html}\n</section>'


def render_optional_section(
    raw_html: str | None,
    default_id: str,
    heading: str,
    *,
    section_class: str | None = None,
) -> str:
    """Render optional acknowledgments, footnotes, or references section without double-wrapping."""
    content = (raw_html or "").strip()
    if not content:
        return ""
    wrapped, _, _ = _is_single_outer_tag(content, "section")
    if wrapped:
        return content

    cls_attr = f' class="{section_class}"' if section_class else ""
    parts = [f'<section{cls_attr} id="{_esc(default_id)}">']
    if not _HAS_H2_RE.search(content):
        parts.append(f"  <h2>{_esc(heading)}</h2>")
    parts.append("  " + _ensure_paragraph_if_plain(content))
    parts.append("</section>")
    return "\n".join(parts)


def render_footer_block(footer_note: str | None) -> str:
    """Render optional ``<footer class="paper-footer">`` block."""
    content = (footer_note or "").strip()
    if not content:
        return ""
    wrapped, _, _ = _is_single_outer_tag(content, "footer", required_class="paper-footer")
    if wrapped:
        return content
    return f'<footer class="paper-footer">\n  {_ensure_paragraph_if_plain(content)}\n</footer>'


def detect_math_needed(html_fragments: list[str]) -> bool:
    """Return True if any rendered HTML fragment contains KaTeX delimiters or math classes."""
    combined = "\n".join(f for f in html_fragments if f)
    without_comments = _HTML_COMMENT_RE.sub("", combined)
    if _MATH_DELIM_RE.search(without_comments):
        return True
    if _MATH_CLASS_RE.search(without_comments):
        return True
    return False


class _IdCollector(HTMLParser):
    """Collect all existing ``id`` attribute values in an HTML fragment."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()

    def _collect(self, attrs: list[tuple[str, str | None]]) -> None:
        for k, v in attrs:
            if k.lower() == "id" and v and v.strip():
                self.ids.add(v.strip())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._collect(attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._collect(attrs)


def _generate_unique_heading_id(label: str, used_ids: set[str], counter_box: list[int]) -> str:
    """Deterministically generate a unique ASCII kebab-case ID for a heading."""
    tokens = re.findall(r"[a-z0-9]+", label.lower())
    if tokens:
        base = "-".join(tokens)[:48].strip("-")
        if base and base[0].isdigit():
            base = f"sec-{base}"
    else:
        base = ""

    if not base:
        while True:
            counter_box[0] += 1
            candidate = f"sec-{counter_box[0]}"
            if candidate not in used_ids:
                used_ids.add(candidate)
                return candidate

    candidate = base
    suffix = 2
    while candidate in used_ids:
        candidate = f"{base}-{suffix}"
        suffix += 1
    used_ids.add(candidate)
    return candidate


def _process_region_headings(
    region_html: str,
    used_ids: set[str],
    counter_box: list[int],
    toc_entries: list[tuple[int, str, str]],
) -> str:
    """Ensure every ``h2``/``h3`` in ``region_html`` has a resolvable unique ID and collect TOC entries.

    Uses surgical offset insertion so all existing HTML bytes, math formulas, entities,
    and whitespace are preserved verbatim.
    """
    if not region_html:
        return region_html

    line_starts = [0] + [m.end() for m in re.finditer(r"\n", region_html)]
    edits: list[tuple[int, str]] = []

    class _HeadingScanner(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.section_stack: list[dict[str, Any]] = []
            self.template_depth = 0
            self.active_heading: dict[str, Any] | None = None

        def _abs_idx(self) -> int:
            line, col = self.getpos()
            return line_starts[line - 1] + col

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            tag_l = tag.lower()
            if tag_l == "template":
                self.template_depth += 1
                return
            if self.template_depth > 0:
                return

            attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
            if tag_l == "section":
                sec_id = attr_map.get("id", "").strip() or None
                self.section_stack.append({"id": sec_id, "claimed": False})
                return

            if tag_l in ("h2", "h3") and self.active_heading is None:
                start_idx = self._abs_idx()
                start_text = self.get_starttag_text() or ""
                if region_html[start_idx : start_idx + len(start_text)] != start_text:
                    raise RuntimeError(f"HTMLParser offset mismatch near {start_text!r}")
                self.active_heading = {
                    "level": 2 if tag_l == "h2" else 3,
                    "tag": tag_l,
                    "own_id": attr_map.get("id", "").strip() or None,
                    "insert_pos": start_idx + 1 + len(tag_l),
                    "text_parts": [],
                }

        def handle_data(self, data: str) -> None:
            if self.active_heading is not None and self.template_depth == 0:
                self.active_heading["text_parts"].append(data)

        def handle_endtag(self, tag: str) -> None:
            tag_l = tag.lower()
            if tag_l == "template":
                self.template_depth = max(0, self.template_depth - 1)
                return
            if self.template_depth > 0:
                return

            if tag_l == "section":
                if self.section_stack:
                    self.section_stack.pop()
                return

            if self.active_heading is not None and tag_l == self.active_heading["tag"]:
                info = self.active_heading
                self.active_heading = None
                level: int = info["level"]
                label = " ".join("".join(info["text_parts"]).split())
                own_id: str | None = info["own_id"]

                if own_id:
                    target_id = own_id
                    if level == 2 and self.section_stack:
                        self.section_stack[-1]["claimed"] = True
                elif (
                    self.section_stack
                    and self.section_stack[-1]["id"]
                    and not self.section_stack[-1]["claimed"]
                ):
                    target_id = self.section_stack[-1]["id"]
                    self.section_stack[-1]["claimed"] = True
                else:
                    target_id = _generate_unique_heading_id(label, used_ids, counter_box)
                    edits.append((info["insert_pos"], f' id="{_esc(target_id)}"'))
                    if level == 2 and self.section_stack:
                        self.section_stack[-1]["claimed"] = True

                if label:
                    toc_entries.append((level, target_id, label))

    scanner = _HeadingScanner()
    scanner.feed(region_html)
    scanner.close()

    if not edits:
        return region_html

    updated = region_html
    for pos, insertion in sorted(edits, key=lambda item: item[0], reverse=True):
        updated = updated[:pos] + insertion + updated[pos:]
    return updated


def build_toc_and_assign_ids(
    regions: list[str],
    reserved_ids: set[str],
) -> tuple[list[str], str]:
    """Assign missing heading IDs across regions and render ``{{TOC_ITEMS_HTML}}``."""
    used_ids = set(reserved_ids)
    collector = _IdCollector()
    for region in regions:
        if region:
            collector.feed(region)
    collector.close()
    used_ids.update(collector.ids)

    counter_box = [0]
    toc_entries: list[tuple[int, str, str]] = []
    updated_regions: list[str] = []
    for region in regions:
        updated_regions.append(
            _process_region_headings(region, used_ids, counter_box, toc_entries)
        )

    lines: list[str] = []
    in_subgroup = False
    has_main = False

    for level, target_id, label in toc_entries:
        href = f"#{_esc(target_id)}"
        escaped_label = _esc(label)
        if level == 2:
            if in_subgroup:
                lines.append("</div>")
                in_subgroup = False
            lines.append(f'<a class="toc-main" href="{href}">{escaped_label}</a>')
            has_main = True
        else:
            if has_main and not in_subgroup:
                lines.append('<div class="toc-subgroup">')
                in_subgroup = True
            indent = "  " if in_subgroup else ""
            lines.append(f'{indent}<a class="toc-sub" href="{href}">{escaped_label}</a>')

    if in_subgroup:
        lines.append("</div>")

    return updated_regions, "\n".join(lines)


def render_template(template_text: str, values: dict[str, str]) -> str:
    """Single-pass template substitution that cleanly drops blank optional placeholder lines."""

    def _replace(match: re.Match[str]) -> str:
        line_key = match.group(2)
        if line_key is not None:
            indent = match.group(1)
            if line_key not in values:
                return match.group(0)
            val = values[line_key]
            if not val:
                return ""
            return f"{indent}{val}\n"
        inline_key = match.group(3)
        if inline_key not in values:
            return match.group(0)
        return values[inline_key]

    return _TEMPLATE_PASS_RE.sub(_replace, template_text)


def _is_protected_asset_relpath(rel_path: Path) -> bool:
    posix = rel_path.as_posix()
    if posix in {"paper.css", "ui.js"}:
        return True
    parts = rel_path.parts
    if len(parts) >= 2 and parts[0] == "vendor" and parts[1] == "katex":
        return True
    return False


def _copy_file_safe(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return
        except OSError:
            pass
    shutil.copy2(src, dst)


def copy_user_assets(assets_src: Path, output_assets_dir: Path) -> list[str]:
    """Copy paper figures/media from ``assets_src`` without touching frozen skill assets."""
    if not assets_src.is_dir():
        raise FileNotFoundError(f"Assets source directory not found: {assets_src}")
    copied: list[str] = []
    for item in sorted(assets_src.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(assets_src)
        if _is_protected_asset_relpath(rel):
            continue
        _copy_file_safe(item, output_assets_dir / rel)
        copied.append(rel.as_posix())
    return copied


def copy_linked_frozen_assets(
    output_assets_dir: Path,
    *,
    math_enabled: bool,
    skill_root: Path = SKILL_ROOT,
) -> None:
    """Copy canonical frozen ``paper.css``, ``ui.js``, and (if math) KaTeX verbatim."""
    skill_assets = skill_root / "assets"
    _copy_file_safe(skill_assets / "paper.css", output_assets_dir / "paper.css")
    _copy_file_safe(skill_assets / "ui.js", output_assets_dir / "ui.js")

    if math_enabled:
        katex_src = skill_assets / "vendor" / "katex"
        katex_dst = output_assets_dir / "vendor" / "katex"
        manifest = vp.load_katex_manifest(skill_root)
        for rel_file in sorted(manifest.get("files", {}).keys()):
            _copy_file_safe(katex_src / rel_file, katex_dst / rel_file)
        _copy_file_safe(katex_src / "VERSION.json", katex_dst / "VERSION.json")


def load_sections(sections_dir: Path, ordered_names: list[str] | None) -> str:
    """Load section HTML fragments in explicit or sorted filename order."""
    if not sections_dir.is_dir():
        raise FileNotFoundError(f"Sections directory not found: {sections_dir}")

    if ordered_names is not None:
        if not isinstance(ordered_names, list) or not all(
            isinstance(name, str) and name.strip() for name in ordered_names
        ):
            raise ValueError("meta.json 'sections' must be a list of non-empty filename strings")
        files = [sections_dir / name for name in ordered_names]
        for fpath in files:
            if not fpath.is_file():
                raise FileNotFoundError(f"Section file listed in meta.json not found: {fpath}")
    else:
        files = sorted(p for p in sections_dir.glob("*.html") if p.is_file())

    chunks = [fpath.read_text(encoding="utf-8").strip() for fpath in files]
    return "\n\n".join(chunk for chunk in chunks if chunk)


def build_paper(
    meta_path: Path,
    sections_dir: Path,
    output_path: Path,
    *,
    standalone: bool = False,
    assets_src: Path | None = None,
    skill_root: Path = SKILL_ROOT,
) -> dict[str, Any]:
    """Build a paper HTML file deterministically from ``meta.json`` and section fragments."""
    if not meta_path.is_file():
        raise FileNotFoundError(f"Metadata file not found: {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError("meta.json root value must be a JSON object")

    title = str(meta.get("title") or "").strip()
    if not title:
        raise ValueError("meta.json requires a non-empty 'title' field")

    lang = str(meta.get("lang") or "zh-CN").strip() or "zh-CN"
    l10n = get_localization(lang)

    raw_doc_id = str(meta.get("doc_id") or "").strip()
    doc_id = raw_doc_id if raw_doc_id else slugify_doc_id(title)

    bilingual_val = meta.get("bilingual", False)
    if not isinstance(bilingual_val, bool):
        raise ValueError("meta.json 'bilingual' must be a boolean")
    bilingual = bilingual_val

    math_setting = meta.get("math", "auto")
    if math_setting not in ("auto", True, False):
        raise ValueError("meta.json 'math' must be 'auto', true, or false")

    page_title = str(meta.get("page_title") or "").strip() or title
    topbar_brand = str(meta.get("topbar_brand") or "").strip() or title
    eyebrow = str(meta.get("eyebrow") or "").strip()
    subtitle = str(meta.get("subtitle") or "").strip()

    source_url = str(meta.get("source_url") or "").strip()
    if source_url and source_url.lower().startswith("javascript:"):
        raise ValueError("meta.json 'source_url' must not use javascript: URLs")
    source_label = str(meta.get("source_label") or "").strip() or l10n["source_label"]

    eyebrow_html = f'<div class="eyebrow">{_esc(eyebrow)}</div>' if eyebrow else ""
    subtitle_html = f'<p class="paper-subtitle">{_esc(subtitle)}</p>' if subtitle else ""
    meta_html = render_meta_block(meta.get("authors"), meta.get("meta_items"))
    translation_notice_html = render_translation_notice(
        meta.get("translation_notice"),
        l10n["translation_notice_prefix"],
    )

    source_link_html = (
        f'<a class="source-link" href="{_esc(source_url)}" target="_blank" '
        f'rel="noopener noreferrer">{_esc(source_label)}</a>'
        if source_url
        else ""
    )

    if bilingual:
        bilingual_attr = ' data-bilingual="true" data-bilingual-mode="both"'
        bilingual_toggle_html = (
            '<button class="mode-toggle" id="bilingual-toggle" type="button" '
            f'aria-label="{_esc(l10n["bilingual_both"])}" '
            f'title="{_esc(l10n["bilingual_both"])}" '
            'data-current-mode="both" '
            f'data-label-both="{_esc(l10n["bilingual_both"])}" '
            f'data-label-target="{_esc(l10n["bilingual_target"])}" '
            f'data-label-source="{_esc(l10n["bilingual_source"])}">'
            f'{_esc(l10n["bilingual_both"])}</button>'
        )
    else:
        bilingual_attr = ""
        bilingual_toggle_html = ""

    abstract_heading = str(meta.get("abstract_heading") or "").strip() or l10n["abstract_heading"]
    acknowledgments_heading = (
        str(meta.get("acknowledgments_heading") or "").strip() or l10n["acknowledgments_heading"]
    )
    footnotes_heading = (
        str(meta.get("footnotes_heading") or "").strip() or l10n["footnotes_heading"]
    )
    references_heading = (
        str(meta.get("references_heading") or "").strip() or l10n["references_heading"]
    )

    abstract_html = render_abstract_section(
        meta.get("abstract_html"),
        abstract_heading,
        meta.get("keywords"),
        l10n["keywords_label"],
    )
    body_sections_html = load_sections(sections_dir, meta.get("sections"))
    acknowledgments_html = render_optional_section(
        meta.get("acknowledgments_html"),
        "acknowledgments",
        acknowledgments_heading,
    )
    footnotes_html = render_optional_section(
        meta.get("footnotes_html"),
        "footnotes",
        footnotes_heading,
        section_class="footnotes",
    )
    references_html = render_optional_section(
        meta.get("references_html"),
        "references",
        references_heading,
    )
    footer_html = render_footer_block(meta.get("footer_note"))

    # Auto-TOC generation & deterministic missing-ID injection
    reserved_ids = {"toc-toggle", "toc-heading", "page-toc"}
    if bilingual:
        reserved_ids.add("bilingual-toggle")

    (
        abstract_html,
        body_sections_html,
        acknowledgments_html,
        footnotes_html,
        references_html,
    ), toc_items_html = build_toc_and_assign_ids(
        [
            abstract_html,
            body_sections_html,
            acknowledgments_html,
            footnotes_html,
            references_html,
        ],
        reserved_ids,
    )

    # Determine KaTeX requirement
    if math_setting == "auto":
        math_enabled = detect_math_needed(
            [
                abstract_html,
                body_sections_html,
                acknowledgments_html,
                footnotes_html,
                references_html,
                translation_notice_html,
                footer_html,
            ]
        )
    else:
        math_enabled = bool(math_setting)

    # Assemble asset tags (linked vs standalone)
    if standalone:
        stylesheet_tag = vp.make_frozen_style_block(
            "paper.css",
            vp.get_canonical_standalone_payload("paper.css", skill_root),
        )
        ui_script_tag = vp.make_frozen_script_block(
            "ui.js",
            vp.get_canonical_standalone_payload("ui.js", skill_root),
        )
        if math_enabled:
            math_head_assets = vp.make_frozen_style_block(
                "katex.min.css",
                vp.get_canonical_standalone_payload("katex.min.css", skill_root),
            )
            math_body_scripts = (
                vp.make_frozen_script_block(
                    "katex.min.js",
                    vp.get_canonical_standalone_payload("katex.min.js", skill_root),
                )
                + "\n  "
                + vp.make_frozen_script_block(
                    "katex-auto-render.min.js",
                    vp.get_canonical_standalone_payload("katex-auto-render.min.js", skill_root),
                )
            )
        else:
            math_head_assets = ""
            math_body_scripts = ""
    else:
        stylesheet_tag = f'<link rel="stylesheet" href="{vp.LINKED_PAPER_CSS}">'
        ui_script_tag = f'<script defer src="{vp.LINKED_UI_JS}"></script>'
        if math_enabled:
            math_head_assets = f'<link rel="stylesheet" href="{vp.LINKED_KATEX_CSS}">'
            math_body_scripts = (
                f'<script defer src="{vp.LINKED_KATEX_JS}"></script>\n  '
                f'<script defer src="{vp.LINKED_KATEX_AUTO_RENDER_JS}"></script>'
            )
        else:
            math_head_assets = ""
            math_body_scripts = ""

    template_path = skill_root / "assets" / "paper-template.html"
    template_text = template_path.read_text(encoding="utf-8")

    values = {
        "HTML_LANG": _esc(lang),
        "DOC_ID": _esc(doc_id),
        "BILINGUAL_ATTR": bilingual_attr,
        "PAGE_TITLE": _esc(page_title),
        "MATH_HEAD_ASSETS": math_head_assets,
        "STYLESHEET_TAG": stylesheet_tag,
        "TOC_LABEL_HIDE": _esc(l10n["toc_label_hide"]),
        "TOC_LABEL_SHOW": _esc(l10n["toc_label_show"]),
        "TOC_TOGGLE_TEXT": _esc(l10n["toc_label_hide"]),
        "TOPBAR_BRAND": _esc(topbar_brand),
        "BILINGUAL_TOGGLE_HTML": bilingual_toggle_html,
        "SOURCE_LINK_HTML": source_link_html,
        "TOC_HEADING": _esc(l10n["toc_heading"]),
        "TOC_ITEMS_HTML": toc_items_html,
        "EYEBROW_HTML": eyebrow_html,
        "PAPER_TITLE": _esc(title),
        "SUBTITLE_HTML": subtitle_html,
        "META_HTML": meta_html,
        "TRANSLATION_NOTICE_HTML": translation_notice_html,
        "ABSTRACT_HTML": abstract_html,
        "BODY_SECTIONS_HTML": body_sections_html,
        "ACKNOWLEDGMENTS_HTML": acknowledgments_html,
        "FOOTNOTES_HTML": footnotes_html,
        "REFERENCES_HTML": references_html,
        "FOOTER_HTML": footer_html,
        "MATH_BODY_SCRIPTS": math_body_scripts,
        "UI_SCRIPT_TAG": ui_script_tag,
    }

    rendered_html = render_template(template_text, values)

    resolved_output = Path(output_path).resolve()
    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    output_assets_dir = resolved_output.parent / "assets"

    copied_user_assets: list[str] = []
    if assets_src is not None:
        copied_user_assets = copy_user_assets(Path(assets_src).resolve(), output_assets_dir)

    if not standalone:
        copy_linked_frozen_assets(
            output_assets_dir,
            math_enabled=math_enabled,
            skill_root=skill_root,
        )

    resolved_output.write_text(rendered_html, encoding="utf-8")

    return {
        "output": str(resolved_output),
        "mode": "standalone" if standalone else "linked",
        "math_enabled": math_enabled,
        "bilingual": bilingual,
        "doc_id": doc_id,
        "lang": lang,
        "copied_user_assets": copied_user_assets,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically build a styled academic paper HTML page from meta.json and sections."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="Working directory containing meta.json and sections/",
    )
    parser.add_argument(
        "--meta",
        type=Path,
        default=None,
        help="Explicit path to meta.json (overrides --input-dir)",
    )
    parser.add_argument(
        "--sections",
        type=Path,
        default=None,
        help="Explicit path to sections directory (overrides --input-dir)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination path for the generated HTML file",
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Inline frozen CSS/JS and base64 KaTeX fonts into a single self-contained HTML file",
    )
    parser.add_argument(
        "--assets-src",
        type=Path,
        default=None,
        help="Optional directory of paper figures/media to copy into <output_dir>/assets/",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run validate_paper.py on the generated output and exit non-zero on failure",
    )
    args = parser.parse_args(argv)

    meta_path = args.meta or (args.input_dir / "meta.json" if args.input_dir else None)
    sections_dir = args.sections or (args.input_dir / "sections" if args.input_dir else None)

    if meta_path is None:
        parser.error("Provide --input-dir or --meta")
    if sections_dir is None:
        parser.error("Provide --input-dir or --sections")

    try:
        info = build_paper(
            meta_path=meta_path,
            sections_dir=sections_dir,
            output_path=args.output,
            standalone=args.standalone,
            assets_src=args.assets_src,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Build failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"[BUILT] {info['output']} "
        f"(mode={info['mode']}, math={'on' if info['math_enabled'] else 'off'}, "
        f"bilingual={'on' if info['bilingual'] else 'off'}, doc_id={info['doc_id']})"
    )

    if args.validate:
        report = vp.validate_paper(Path(info["output"]))
        print(vp.format_report_human(report))
        return 0 if report.ok else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
