#!/usr/bin/env python3
"""Deterministic validator and canonical frozen-asset helpers for Academic Paper Translator.

Uses Python 3 standard library only (zero third-party dependencies).
Validates both linked-asset builds and single-file ``--standalone`` builds.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

SKILL_ROOT = Path(__file__).resolve().parent.parent

LINKED_PAPER_CSS = "assets/paper.css"
LINKED_UI_JS = "assets/ui.js"
LINKED_KATEX_CSS = "assets/vendor/katex/katex.min.css"
LINKED_KATEX_JS = "assets/vendor/katex/katex.min.js"
LINKED_KATEX_AUTO_RENDER_JS = "assets/vendor/katex/contrib/auto-render.min.js"

LINKED_STYLESHEET_ALLOWLIST = frozenset({LINKED_PAPER_CSS, LINKED_KATEX_CSS})
LINKED_SCRIPT_ALLOWLIST = frozenset(
    {LINKED_UI_JS, LINKED_KATEX_JS, LINKED_KATEX_AUTO_RENDER_JS}
)

FROZEN_STYLE_ASSETS = frozenset({"paper.css", "katex.min.css"})
FROZEN_SCRIPT_ASSETS = frozenset({"ui.js", "katex.min.js", "katex-auto-render.min.js"})

FORBIDDEN_TAGS = frozenset(
    {"base", "font", "center", "marquee", "blink", "iframe", "object", "embed", "form"}
)
FORBIDDEN_ATTRS = frozenset(
    {
        "background",
        "bgcolor",
        "align",
        "valign",
        "border",
        "cellpadding",
        "cellspacing",
        "color",
        "face",
    }
)
VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

_FROZEN_OPEN_RE = re.compile(
    r"<!-- @frozen-asset:(?P<name>[A-Za-z0-9._-]+) sha256:(?P<sha256>[0-9a-f]{64}) -->\Z"
)
_FROZEN_CLOSE_TEMPLATE = "<!-- /@frozen-asset:{name} -->"
_ANY_FROZEN_MARKER_RE = re.compile(r"<!--\s*/?@frozen-asset:[^>]*-->")

_KATEX_FONT_SRC_RE = re.compile(
    r'src:url\(fonts/([^)]+\.woff2)\)\s*format\("woff2"\)'
    r'(?:,url\(fonts/[^)]+\.woff\)\s*format\("woff"\))?'
    r'(?:,url\(fonts/[^)]+\.ttf\)\s*format\("truetype"\))?'
)
_CLOSE_SCRIPT_RE = re.compile(r"</(script)", re.IGNORECASE)
_CLOSE_STYLE_RE = re.compile(r"</(style)", re.IGNORECASE)
_EXTERNAL_URL_RE = re.compile(r"^(?:https?:)?//", re.IGNORECASE)
_CSS_IMPORT_RE = re.compile(r"@import\b", re.IGNORECASE)
_CSS_URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)\s'"]+))\s*\)""", re.IGNORECASE)
_KATEX_MATH_SPAN_RE = re.compile(r"\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)", re.S)
_GENERIC_PLACEHOLDER_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]{1,}\}\}")
_TEMPLATE_TOKEN_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Return lowercase hexadecimal SHA-256 digest of file at ``path``."""
    return sha256_bytes(path.read_bytes())


def load_katex_manifest(skill_root: Path = SKILL_ROOT) -> dict[str, Any]:
    """Load vendored KaTeX ``VERSION.json`` manifest."""
    manifest_path = skill_root / "assets" / "vendor" / "katex" / "VERSION.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def neutralize_inline_script(js_text: str) -> str:
    """Deterministically escape ``</script`` sequences for safe inline ``<script>`` embedding."""
    return _CLOSE_SCRIPT_RE.sub(r"<\\/\1", js_text)


def neutralize_inline_style(css_text: str) -> str:
    """Deterministically escape ``</style`` sequences for safe inline ``<style>`` embedding."""
    return _CLOSE_STYLE_RE.sub(r"<\\/\1", css_text)


def build_standalone_katex_css(skill_root: Path = SKILL_ROOT) -> str:
    """Build deterministic standalone ``katex.min.css`` with base64-embedded ``.woff2`` fonts.

    Replaces every ``@font-face`` ``src:`` rule with a single
    ``url(data:font/woff2;base64,...) format("woff2")`` entry and drops ``.woff``/``.ttf``
    fallbacks cleanly. Shared between ``build_paper.py`` and ``validate_paper.py``.
    """
    katex_dir = skill_root / "assets" / "vendor" / "katex"
    raw_css = (katex_dir / "katex.min.css").read_text(encoding="utf-8")
    replaced = 0

    def _replace_font_src(match: re.Match[str]) -> str:
        nonlocal replaced
        font_name = match.group(1)
        font_path = katex_dir / "fonts" / font_name
        if not font_path.is_file():
            raise FileNotFoundError(f"Missing vendored KaTeX font: {font_path}")
        encoded = base64.b64encode(font_path.read_bytes()).decode("ascii")
        replaced += 1
        return f'src:url(data:font/woff2;base64,{encoded}) format("woff2")'

    transformed = _KATEX_FONT_SRC_RE.sub(_replace_font_src, raw_css)
    manifest = load_katex_manifest(skill_root)
    expected_fonts = sum(
        1 for rel in manifest.get("files", {}) if rel.startswith("fonts/") and rel.endswith(".woff2")
    )
    if replaced != expected_fonts or "url(fonts/" in transformed:
        raise ValueError(
            f"Standalone KaTeX CSS font embedding mismatch: replaced={replaced}, expected={expected_fonts}"
        )
    return neutralize_inline_style(transformed)


def get_canonical_standalone_payload(asset_name: str, skill_root: Path = SKILL_ROOT) -> str:
    """Return the exact canonical inline payload string for a named frozen standalone asset."""
    assets_dir = skill_root / "assets"
    if asset_name == "paper.css":
        return neutralize_inline_style((assets_dir / "paper.css").read_text(encoding="utf-8"))
    if asset_name == "ui.js":
        return neutralize_inline_script((assets_dir / "ui.js").read_text(encoding="utf-8"))
    if asset_name == "katex.min.css":
        return build_standalone_katex_css(skill_root)
    if asset_name == "katex.min.js":
        return neutralize_inline_script(
            (assets_dir / "vendor" / "katex" / "katex.min.js").read_text(encoding="utf-8")
        )
    if asset_name == "katex-auto-render.min.js":
        return neutralize_inline_script(
            (assets_dir / "vendor" / "katex" / "contrib" / "auto-render.min.js").read_text(
                encoding="utf-8"
            )
        )
    raise KeyError(f"Unknown frozen asset name: {asset_name}")


def make_frozen_style_block(asset_name: str, css_text: str) -> str:
    """Wrap canonical CSS payload in a hash-stamped ``@frozen-asset`` ``<style>`` block."""
    if asset_name not in FROZEN_STYLE_ASSETS:
        raise ValueError(f"Unsupported frozen style asset: {asset_name}")
    payload = neutralize_inline_style(css_text)
    digest = sha256_bytes(payload.encode("utf-8"))
    return (
        f"<!-- @frozen-asset:{asset_name} sha256:{digest} -->"
        f"<style>{payload}</style>"
        f"<!-- /@frozen-asset:{asset_name} -->"
    )


def make_frozen_script_block(asset_name: str, js_text: str) -> str:
    """Wrap canonical JS payload in a hash-stamped ``@frozen-asset`` ``<script>`` block."""
    if asset_name not in FROZEN_SCRIPT_ASSETS:
        raise ValueError(f"Unsupported frozen script asset: {asset_name}")
    payload = neutralize_inline_script(js_text)
    digest = sha256_bytes(payload.encode("utf-8"))
    return (
        f"<!-- @frozen-asset:{asset_name} sha256:{digest} -->"
        f"<script>{payload}</script>"
        f"<!-- /@frozen-asset:{asset_name} -->"
    )


def extract_css_classes(css_text: str) -> set[str]:
    """Dynamically parse all class selector names defined in ``css_text``."""
    text = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', text)

    selectors: list[str] = []
    idx = 0
    length = len(text)
    nested_at_rules = frozenset(
        {"@media", "@supports", "@layer", "@container", "@document", "@scope"}
    )

    def _parse_rules(end_char: str | None = None) -> None:
        nonlocal idx
        buf: list[str] = []
        while idx < length:
            ch = text[idx]
            if end_char and ch == end_char:
                idx += 1
                return
            if ch == "{":
                prelude = "".join(buf).strip()
                buf = []
                idx += 1
                if prelude.startswith("@"):
                    at_name = prelude.split(None, 1)[0].lower()
                    if at_name in nested_at_rules:
                        _parse_rules(end_char="}")
                    else:
                        depth = 1
                        while idx < length and depth > 0:
                            if text[idx] == "{":
                                depth += 1
                            elif text[idx] == "}":
                                depth -= 1
                            idx += 1
                else:
                    if prelude:
                        selectors.append(prelude)
                    depth = 1
                    while idx < length and depth > 0:
                        if text[idx] == "{":
                            depth += 1
                        elif text[idx] == "}":
                            depth -= 1
                        idx += 1
            elif ch == ";":
                buf = []
                idx += 1
            else:
                buf.append(ch)
                idx += 1

    _parse_rules()
    classes: set[str] = set()
    for selector in selectors:
        cleaned = re.sub(r"\[[^\]]*\]", "", selector)
        for match in re.finditer(r"(?<![0-9])\.([A-Za-z_-][A-Za-z0-9_-]*)", cleaned):
            classes.add(match.group(1))
    return classes


def load_allowed_css_classes(skill_root: Path = SKILL_ROOT) -> set[str]:
    """Load the strict CSS class allowlist dynamically from ``assets/paper.css``."""
    css_path = skill_root / "assets" / "paper.css"
    return extract_css_classes(css_path.read_text(encoding="utf-8"))


def load_template_placeholders(skill_root: Path = SKILL_ROOT) -> set[str]:
    """Extract all ``{{PLACEHOLDER}}`` tokens from ``assets/paper-template.html``."""
    template_path = skill_root / "assets" / "paper-template.html"
    return {
        f"{{{{{match.group(1)}}}}}"
        for match in _TEMPLATE_TOKEN_RE.finditer(template_path.read_text(encoding="utf-8"))
    }


def _is_external_url(url: str) -> bool:
    return bool(_EXTERNAL_URL_RE.match(url.strip()))


def _parse_srcset_urls(srcset: str) -> list[str]:
    """Extract candidate URLs from an HTML ``srcset`` attribute."""
    urls: list[str] = []
    for candidate in srcset.split(","):
        part = candidate.strip()
        if not part:
            continue
        url = part.split(None, 1)[0]
        if url:
            urls.append(url)
    return urls


def _find_css_external_refs(css_text: str) -> list[str]:
    """Return any ``@import`` directives or external ``url(http(s)://...)`` references in CSS."""
    hits: list[str] = []
    if _CSS_IMPORT_RE.search(css_text):
        hits.append("@import")
    for match in _CSS_URL_RE.finditer(css_text):
        raw_url = (match.group(1) or match.group(2) or match.group(3) or "").strip()
        if _is_external_url(raw_url):
            hits.append(f"url({raw_url})")
    return hits


@dataclass
class ValidationIssue:
    code: str
    message: str
    line: int | None = None


@dataclass
class ValidationReport:
    ok: bool
    file: str
    mode: str
    math_enabled: bool
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    checks: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "file": self.file,
            "mode": self.mode,
            "math_enabled": self.math_enabled,
            "errors": [asdict(e) for e in self.errors],
            "warnings": [asdict(w) for w in self.warnings],
            "checks": self.checks,
        }


@dataclass
class _RawBlock:
    tag: str
    attrs: list[tuple[str, str | None]]
    start_line: int
    start_idx: int
    open_end_idx: int
    close_start_idx: int | None = None
    close_end_idx: int | None = None
    payload: str = ""


class _PaperAuditParser(HTMLParser):
    """Single-pass HTML parser gathering DOM structure, attributes, links, and raw blocks."""

    def __init__(
        self,
        raw_html: str,
        allowed_classes: set[str],
        template_tokens: set[str],
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.raw_html = raw_html
        self.line_starts = [0] + [m.end() for m in re.finditer(r"\n", raw_html)]
        self.allowed_classes = allowed_classes
        self.template_tokens = template_tokens

        self.errors: list[ValidationIssue] = []
        self.links: list[tuple[int, int, dict[str, str]]] = []
        self.style_blocks: list[_RawBlock] = []
        self.script_blocks: list[_RawBlock] = []
        self._active_raw: _RawBlock | None = None

        self.ids: dict[str, list[int]] = {}
        self.internal_anchors: list[tuple[int, str]] = []
        self.local_media: list[tuple[int, str, str]] = []

        self.html_lang: str | None = None
        self.html_doc_id: str | None = None
        self.has_header_topbar = False
        self.has_nav_page_toc = False
        self.has_main_paper_main = False
        self.has_article_paper_article = False
        self.has_div_paper_body = False
        self.has_toc_toggle = False

        self._open_stack: list[tuple[str, bool]] = []  # (tag, is_notice)
        self._notice_depth = 0
        self._code_depth = 0

    def _offset(self) -> tuple[int, int]:
        line, col = self.getpos()
        idx = self.line_starts[line - 1] + col
        return line, idx

    def _check_placeholders(
        self,
        text: str,
        line: int,
        *,
        in_code: bool,
        strip_math: bool = False,
    ) -> None:
        if not text or "{{" not in text:
            return
        found: set[str] = set()
        for token in self.template_tokens:
            if token in text:
                found.add(token)
        if not in_code:
            scan_text = _KATEX_MATH_SPAN_RE.sub("", text) if strip_math else text
            for match in _GENERIC_PLACEHOLDER_RE.finditer(scan_text):
                found.add(match.group(0))
        for token in sorted(found):
            self.errors.append(
                ValidationIssue(
                    code="leftover-placeholder",
                    message=f"Unreplaced template placeholder {token} found",
                    line=line,
                )
            )

    def _inspect_element(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
        *,
        self_closing: bool,
    ) -> None:
        tag_l = tag.lower()
        line, idx = self._offset()
        start_text = self.get_starttag_text() or ""
        open_end_idx = idx + len(start_text)

        attr_map: dict[str, str] = {}
        for k, v in attrs:
            kl = k.lower()
            val = "" if v is None else v
            if kl not in attr_map:
                attr_map[kl] = val

            if kl == "style":
                self.errors.append(
                    ValidationIssue(
                        code="inline-style",
                        message=f"Forbidden inline style attribute on <{tag_l}>",
                        line=line,
                    )
                )
            elif kl in FORBIDDEN_ATTRS:
                self.errors.append(
                    ValidationIssue(
                        code="forbidden-attr",
                        message=f"Forbidden presentational attribute '{kl}' on <{tag_l}>",
                        line=line,
                    )
                )
                if kl == "background" and val.strip() and _is_external_url(val):
                    self.errors.append(
                        ValidationIssue(
                            code="external-resource-url",
                            message=f"Forbidden external URL in <{tag_l} background={val.strip()!r}>",
                            line=line,
                        )
                    )
            self._check_placeholders(val, line, in_code=False, strip_math=False)

        if tag_l in FORBIDDEN_TAGS:
            self.errors.append(
                ValidationIssue(
                    code="forbidden-tag",
                    message=f"Forbidden legacy/unsafe HTML tag <{tag_l}>",
                    line=line,
                )
            )

        class_tokens: list[str] = []
        if "class" in attr_map:
            class_tokens = [c for c in attr_map["class"].split() if c]
            unknown = [c for c in class_tokens if c not in self.allowed_classes]
            if unknown:
                self.errors.append(
                    ValidationIssue(
                        code="unknown-css-class",
                        message=(
                            f"Unknown CSS class(es) {', '.join(repr(c) for c in unknown)} on <{tag_l}> "
                            "(not defined in assets/paper.css)"
                        ),
                        line=line,
                    )
                )

        if "id" in attr_map:
            el_id = attr_map["id"].strip()
            if not el_id:
                self.errors.append(
                    ValidationIssue(
                        code="empty-id",
                        message=f"Empty id attribute on <{tag_l}>",
                        line=line,
                    )
                )
            else:
                self.ids.setdefault(el_id, []).append(line)
                if el_id == "toc-toggle":
                    self.has_toc_toggle = True

        # Required landmarks & root attributes
        class_set = set(class_tokens)
        if tag_l == "html":
            if attr_map.get("lang", "").strip():
                self.html_lang = attr_map["lang"].strip()
            if attr_map.get("data-doc-id", "").strip():
                self.html_doc_id = attr_map["data-doc-id"].strip()
        elif tag_l == "header" and "topbar" in class_set:
            self.has_header_topbar = True
        elif tag_l == "nav" and attr_map.get("id", "").strip() == "page-toc":
            self.has_nav_page_toc = True
        elif tag_l == "main" and "paper-main" in class_set:
            self.has_main_paper_main = True
        elif tag_l == "article" and "paper-article" in class_set:
            self.has_article_paper_article = True
        elif tag_l == "div" and "paper-body" in class_set:
            self.has_div_paper_body = True

        # Nested .notice check
        is_notice = "notice" in class_set
        if is_notice and self._notice_depth > 0:
            self.errors.append(
                ValidationIssue(
                    code="nested-notice",
                    message=f"Nested .notice element inside another .notice on <{tag_l}>",
                    line=line,
                )
            )

        # Link / media / anchor collection
        if tag_l == "link":
            self.links.append((line, idx, attr_map))
            href = attr_map.get("href", "").strip()
            if href and _is_external_url(href):
                self.errors.append(
                    ValidationIssue(
                        code="external-resource-url",
                        message=f"Forbidden external URL in <link href={href!r}>",
                        line=line,
                    )
                )
        elif tag_l in ("img", "source"):
            src = attr_map.get("src", "").strip()
            if "src" in attr_map:
                if not src:
                    self.errors.append(
                        ValidationIssue(
                            code="missing-local-asset",
                            message=f"Empty src attribute on <{tag_l}>",
                            line=line,
                        )
                    )
                elif _is_external_url(src):
                    self.errors.append(
                        ValidationIssue(
                            code="external-resource-url",
                            message=f"Forbidden external URL in <{tag_l} src={src!r}>",
                            line=line,
                        )
                    )
                elif not src.lower().startswith("data:"):
                    self.local_media.append((line, tag_l, src))
            srcset = attr_map.get("srcset", "").strip()
            if srcset:
                for candidate_url in _parse_srcset_urls(srcset):
                    if _is_external_url(candidate_url):
                        self.errors.append(
                            ValidationIssue(
                                code="external-resource-url",
                                message=f"Forbidden external URL in <{tag_l} srcset={candidate_url!r}>",
                                line=line,
                            )
                        )
                    elif not candidate_url.lower().startswith("data:"):
                        self.local_media.append((line, tag_l, candidate_url))
        elif tag_l in ("video", "audio"):
            for media_attr in ("src", "poster") if tag_l == "video" else ("src",):
                media_val = attr_map.get(media_attr, "").strip()
                if media_val:
                    if _is_external_url(media_val):
                        self.errors.append(
                            ValidationIssue(
                                code="external-resource-url",
                                message=f"Forbidden external URL in <{tag_l} {media_attr}={media_val!r}>",
                                line=line,
                            )
                        )
                    elif not media_val.lower().startswith("data:"):
                        self.local_media.append((line, tag_l, media_val))
        elif tag_l == "image":
            for img_attr in ("href", "xlink:href"):
                img_val = attr_map.get(img_attr, "").strip()
                if img_val:
                    if _is_external_url(img_val):
                        self.errors.append(
                            ValidationIssue(
                                code="external-resource-url",
                                message=f"Forbidden external URL in <image {img_attr}={img_val!r}>",
                                line=line,
                            )
                        )
                    elif not img_val.lower().startswith("data:") and not img_val.startswith("#"):
                        self.local_media.append((line, tag_l, img_val))
        elif tag_l in ("a", "area"):
            href = attr_map.get("href", "").strip()
            if href.startswith("#") and len(href) > 1:
                self.internal_anchors.append((line, href[1:]))

        # Track raw <style> and <script> blocks
        if tag_l in ("style", "script"):
            block = _RawBlock(
                tag=tag_l,
                attrs=attrs,
                start_line=line,
                start_idx=idx,
                open_end_idx=open_end_idx,
            )
            if self_closing:
                block.close_start_idx = open_end_idx
                block.close_end_idx = open_end_idx
                if tag_l == "style":
                    self.style_blocks.append(block)
                else:
                    self.script_blocks.append(block)
            else:
                self._active_raw = block

        # Stack tracking for non-void elements
        if not self_closing and tag_l not in VOID_ELEMENTS:
            self._open_stack.append((tag_l, is_notice))
            if is_notice:
                self._notice_depth += 1
            if tag_l in ("code", "pre"):
                self._code_depth += 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_element(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_element(tag, attrs, self_closing=True)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        line, idx = self._offset()

        if self._active_raw is not None and self._active_raw.tag == tag_l:
            close_end = self.raw_html.find(">", idx)
            close_end_idx = close_end + 1 if close_end != -1 else idx
            self._active_raw.close_start_idx = idx
            self._active_raw.close_end_idx = close_end_idx
            self._active_raw.payload = self.raw_html[self._active_raw.open_end_idx : idx]
            if tag_l == "style":
                self.style_blocks.append(self._active_raw)
            else:
                self.script_blocks.append(self._active_raw)
            self._active_raw = None

        # Pop matching open element from stack cleanly (tolerant of omitted optional end tags)
        for pos in range(len(self._open_stack) - 1, -1, -1):
            if self._open_stack[pos][0] == tag_l:
                for popped_tag, popped_notice in self._open_stack[pos:]:
                    if popped_notice:
                        self._notice_depth = max(0, self._notice_depth - 1)
                    if popped_tag in ("code", "pre"):
                        self._code_depth = max(0, self._code_depth - 1)
                del self._open_stack[pos:]
                break

    def handle_data(self, data: str) -> None:
        if self._active_raw is not None:
            return
        line, _ = self._offset()
        self._check_placeholders(data, line, in_code=self._code_depth > 0, strip_math=True)

    def finalize(self) -> None:
        if self._active_raw is not None:
            self.errors.append(
                ValidationIssue(
                    code="unclosed-tag",
                    message=f"Unclosed <{self._active_raw.tag}> tag",
                    line=self._active_raw.start_line,
                )
            )
            if self._active_raw.tag == "style":
                self.style_blocks.append(self._active_raw)
            else:
                self.script_blocks.append(self._active_raw)
            self._active_raw = None


def _verify_frozen_block(
    raw_html: str,
    block: _RawBlock,
    allowed_names: frozenset[str],
    skill_root: Path,
    errors: list[ValidationIssue],
    verified_spans: list[tuple[int, int]],
) -> tuple[str | None, int]:
    """Verify that a ``<style>`` or ``<script>`` block is wrapped in a canonical ``@frozen-asset``."""
    prefix = raw_html[: block.start_idx]
    open_match = _FROZEN_OPEN_RE.search(prefix)
    kind_code = "unauthorized-style" if block.tag == "style" else "unauthorized-script"

    if open_match is None:
        errors.append(
            ValidationIssue(
                code=kind_code,
                message=(
                    f"Unauthorized inline <{block.tag}> block "
                    "(not wrapped in a verified @frozen-asset marker)"
                ),
                line=block.start_line,
            )
        )
        return None, block.start_idx

    asset_name = open_match.group("name")
    declared_sha = open_match.group("sha256")
    close_marker = _FROZEN_CLOSE_TEMPLATE.format(name=asset_name)
    close_ok = (
        block.close_end_idx is not None
        and raw_html.startswith(close_marker, block.close_end_idx)
    )

    if not close_ok:
        errors.append(
            ValidationIssue(
                code="frozen-asset-marker-invalid",
                message=(
                    f"Frozen <{block.tag}> block '{asset_name}' is missing matching closing marker "
                    f"{close_marker}"
                ),
                line=block.start_line,
            )
        )
        return None, block.start_idx

    verified_spans.append((open_match.start(), block.close_end_idx + len(close_marker)))

    if asset_name not in allowed_names:
        errors.append(
            ValidationIssue(
                code=kind_code,
                message=f"Frozen <{block.tag}> asset '{asset_name}' is not an allowed canonical asset",
                line=block.start_line,
            )
        )
        return None, block.start_idx

    if block.attrs:
        errors.append(
            ValidationIssue(
                code=kind_code,
                message=f"Frozen <{block.tag}> for '{asset_name}' must not carry extra attributes",
                line=block.start_line,
            )
        )

    expected_payload = get_canonical_standalone_payload(asset_name, skill_root)
    expected_sha = sha256_bytes(expected_payload.encode("utf-8"))
    actual_sha = sha256_bytes(block.payload.encode("utf-8"))

    if declared_sha != expected_sha or actual_sha != expected_sha or block.payload != expected_payload:
        errors.append(
            ValidationIssue(
                code="frozen-asset-mismatch",
                message=(
                    f"Tampered standalone frozen asset '{asset_name}': "
                    f"expected sha256={expected_sha}, declared={declared_sha}, actual={actual_sha}"
                ),
                line=block.start_line,
            )
        )
        return asset_name, block.start_idx

    return asset_name, block.start_idx


def validate_paper(html_path: Path, skill_root: Path = SKILL_ROOT) -> ValidationReport:
    """Validate a built paper HTML file (linked or standalone) against all contract rules."""
    resolved_html = Path(html_path).resolve()
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    if not resolved_html.is_file():
        return ValidationReport(
            ok=False,
            file=str(resolved_html),
            mode="unknown",
            math_enabled=False,
            errors=[
                ValidationIssue(
                    code="file-not-found",
                    message=f"HTML file does not exist: {resolved_html}",
                )
            ],
        )

    raw_html = resolved_html.read_text(encoding="utf-8")
    allowed_classes = load_allowed_css_classes(skill_root)
    template_tokens = load_template_placeholders(skill_root)

    parser = _PaperAuditParser(raw_html, allowed_classes, template_tokens)
    parser.feed(raw_html)
    parser.close()
    parser.finalize()
    errors.extend(parser.errors)

    # 1. Inspect stylesheets, inline <style>, and <script> blocks
    linked_styles: dict[str, int] = {}
    linked_scripts: dict[str, int] = {}
    standalone_styles: dict[str, int] = {}
    standalone_scripts: dict[str, int] = {}
    verified_frozen_spans: list[tuple[int, int]] = []

    for line, idx, attr_map in parser.links:
        rels = {r.lower() for r in attr_map.get("rel", "").split() if r}
        href = attr_map.get("href", "").strip()
        if "stylesheet" in rels:
            if href in LINKED_STYLESHEET_ALLOWLIST:
                if href in linked_styles:
                    errors.append(
                        ValidationIssue(
                            code="duplicate-asset",
                            message=f"Duplicate stylesheet link: {href}",
                            line=line,
                        )
                    )
                else:
                    linked_styles[href] = idx
            else:
                errors.append(
                    ValidationIssue(
                        code="unauthorized-stylesheet",
                        message=f"Unauthorized <link rel=\"stylesheet\" href={href!r}>",
                        line=line,
                    )
                )

    for block in parser.style_blocks:
        # Check CSS external URLs / @import inside every <style> block
        css_ext_hits = _find_css_external_refs(block.payload)
        for hit in css_ext_hits:
            errors.append(
                ValidationIssue(
                    code="external-resource-url",
                    message=f"Forbidden external CSS reference ({hit}) inside <style>",
                    line=block.start_line,
                )
            )
        name, pos = _verify_frozen_block(
            raw_html,
            block,
            FROZEN_STYLE_ASSETS,
            skill_root,
            errors,
            verified_frozen_spans,
        )
        if name is not None:
            if name in standalone_styles:
                errors.append(
                    ValidationIssue(
                        code="duplicate-asset",
                        message=f"Duplicate standalone frozen style asset '{name}'",
                        line=block.start_line,
                    )
                )
            else:
                standalone_styles[name] = pos

    for block in parser.script_blocks:
        attr_map = {k.lower(): ("" if v is None else v) for k, v in block.attrs}
        src = attr_map.get("src", "").strip()
        if "src" in attr_map:
            if _is_external_url(src):
                errors.append(
                    ValidationIssue(
                        code="external-resource-url",
                        message=f"Forbidden external URL in <script src={src!r}>",
                        line=block.start_line,
                    )
                )
            if src not in LINKED_SCRIPT_ALLOWLIST:
                errors.append(
                    ValidationIssue(
                        code="unauthorized-script",
                        message=f"Unauthorized <script src={src!r}>",
                        line=block.start_line,
                    )
                )
            else:
                if block.payload.strip():
                    errors.append(
                        ValidationIssue(
                            code="unauthorized-script",
                            message=f"Linked <script src={src!r}> must not contain inline code",
                            line=block.start_line,
                        )
                    )
                if src in linked_scripts:
                    errors.append(
                        ValidationIssue(
                            code="duplicate-asset",
                            message=f"Duplicate linked script: {src}",
                            line=block.start_line,
                        )
                    )
                else:
                    linked_scripts[src] = block.start_idx
        else:
            name, pos = _verify_frozen_block(
                raw_html,
                block,
                FROZEN_SCRIPT_ASSETS,
                skill_root,
                errors,
                verified_frozen_spans,
            )
            if name is not None:
                if name in standalone_scripts:
                    errors.append(
                        ValidationIssue(
                            code="duplicate-asset",
                            message=f"Duplicate standalone frozen script asset '{name}'",
                            line=block.start_line,
                        )
                    )
                else:
                    standalone_scripts[name] = pos

    # Reject stray/orphan @frozen-asset comments outside verified blocks
    for marker_match in _ANY_FROZEN_MARKER_RE.finditer(raw_html):
        m_start, m_end = marker_match.span()
        inside_verified = any(
            v_start <= m_start and m_end <= v_end for v_start, v_end in verified_frozen_spans
        )
        if not inside_verified:
            line_no = raw_html.count("\n", 0, m_start) + 1
            errors.append(
                ValidationIssue(
                    code="frozen-asset-marker-invalid",
                    message=f"Orphan or malformed frozen-asset comment marker: {marker_match.group(0)}",
                    line=line_no,
                )
            )

    # 2. Mode detection & frozen asset completeness / on-disk SHA-256 verification
    has_linked = bool(linked_styles or linked_scripts)
    has_standalone = bool(standalone_styles or standalone_scripts)
    if has_linked and has_standalone:
        mode = "mixed"
        errors.append(
            ValidationIssue(
                code="mixed-asset-mode",
                message="Document mixes linked assets and standalone inline frozen assets",
            )
        )
    elif has_standalone:
        mode = "standalone"
    elif has_linked:
        mode = "linked"
    else:
        mode = "none"

    math_enabled = False
    out_dir = resolved_html.parent

    if mode == "linked":
        if LINKED_PAPER_CSS not in linked_styles:
            errors.append(
                ValidationIssue(
                    code="missing-frozen-asset",
                    message=f"Missing required stylesheet <link rel=\"stylesheet\" href=\"{LINKED_PAPER_CSS}\">",
                )
            )
        if LINKED_UI_JS not in linked_scripts:
            errors.append(
                ValidationIssue(
                    code="missing-frozen-asset",
                    message=f"Missing required script <script defer src=\"{LINKED_UI_JS}\"></script>",
                )
            )

        # Verify on-disk paper.css and ui.js SHA-256
        for rel_asset in (LINKED_PAPER_CSS, LINKED_UI_JS):
            expected_path = skill_root / rel_asset
            actual_path = out_dir / rel_asset
            if not actual_path.is_file():
                errors.append(
                    ValidationIssue(
                        code="missing-frozen-asset",
                        message=f"Missing linked asset on disk: {actual_path}",
                    )
                )
            else:
                expected_sha = sha256_file(expected_path)
                actual_sha = sha256_file(actual_path)
                if actual_sha != expected_sha:
                    errors.append(
                        ValidationIssue(
                            code="frozen-asset-mismatch",
                            message=(
                                f"Linked asset {rel_asset} SHA-256 mismatch: "
                                f"expected {expected_sha}, got {actual_sha}"
                            ),
                        )
                    )
                if rel_asset == LINKED_PAPER_CSS:
                    css_ext = _find_css_external_refs(actual_path.read_text(encoding="utf-8"))
                    for hit in css_ext:
                        errors.append(
                            ValidationIssue(
                                code="external-resource-url",
                                message=f"External CSS reference ({hit}) in {rel_asset}",
                            )
                        )

        # Verify ui.js syntax via node --check if available
        ui_js_disk = out_dir / LINKED_UI_JS
        node_bin = shutil.which("node")
        if node_bin and ui_js_disk.is_file():
            proc = subprocess.run(
                [node_bin, "--check", str(ui_js_disk)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                errors.append(
                    ValidationIssue(
                        code="ui-js-syntax-error",
                        message=f"node --check failed for {LINKED_UI_JS}: {proc.stderr.strip()}",
                    )
                )

        # Check KaTeX presence & integrity
        katex_tags_present = [
            tag
            for tag in (LINKED_KATEX_CSS, LINKED_KATEX_JS, LINKED_KATEX_AUTO_RENDER_JS)
            if tag in linked_styles or tag in linked_scripts
        ]
        if katex_tags_present:
            math_enabled = True
            missing_katex_tags = [
                tag
                for tag in (LINKED_KATEX_CSS, LINKED_KATEX_JS, LINKED_KATEX_AUTO_RENDER_JS)
                if tag not in linked_styles and tag not in linked_scripts
            ]
            for missing_tag in missing_katex_tags:
                errors.append(
                    ValidationIssue(
                        code="missing-frozen-asset",
                        message=f"Incomplete KaTeX asset wiring; missing {missing_tag}",
                    )
                )

            if (
                LINKED_KATEX_CSS in linked_styles
                and LINKED_PAPER_CSS in linked_styles
                and linked_styles[LINKED_KATEX_CSS] > linked_styles[LINKED_PAPER_CSS]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="katex.min.css must be loaded before paper.css",
                    )
                )

            if (
                LINKED_KATEX_JS in linked_scripts
                and LINKED_KATEX_AUTO_RENDER_JS in linked_scripts
                and linked_scripts[LINKED_KATEX_JS] > linked_scripts[LINKED_KATEX_AUTO_RENDER_JS]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="katex.min.js must be loaded before contrib/auto-render.min.js",
                    )
                )

            if (
                LINKED_KATEX_AUTO_RENDER_JS in linked_scripts
                and LINKED_UI_JS in linked_scripts
                and linked_scripts[LINKED_KATEX_AUTO_RENDER_JS] > linked_scripts[LINKED_UI_JS]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="contrib/auto-render.min.js must be loaded before ui.js",
                    )
                )

            manifest = load_katex_manifest(skill_root)
            katex_out_root = out_dir / "assets" / "vendor" / "katex"
            for rel_file, expected_sha in sorted(manifest.get("files", {}).items()):
                target_file = katex_out_root / rel_file
                if not target_file.is_file():
                    errors.append(
                        ValidationIssue(
                            code="missing-frozen-asset",
                            message=f"Missing vendored KaTeX asset on disk: assets/vendor/katex/{rel_file}",
                        )
                    )
                else:
                    actual_sha = sha256_file(target_file)
                    if actual_sha != expected_sha:
                        errors.append(
                            ValidationIssue(
                                code="frozen-asset-mismatch",
                                message=(
                                    f"Vendored KaTeX asset assets/vendor/katex/{rel_file} SHA-256 mismatch: "
                                    f"expected {expected_sha}, got {actual_sha}"
                                ),
                            )
                        )
                    if rel_file == "katex.min.css":
                        css_ext = _find_css_external_refs(
                            target_file.read_text(encoding="utf-8", errors="replace")
                        )
                        for hit in css_ext:
                            errors.append(
                                ValidationIssue(
                                    code="external-resource-url",
                                    message=f"External CSS reference ({hit}) in assets/vendor/katex/{rel_file}",
                                )
                            )
    elif mode == "standalone":
        if "paper.css" not in standalone_styles:
            errors.append(
                ValidationIssue(
                    code="missing-frozen-asset",
                    message="Missing required standalone frozen asset 'paper.css'",
                )
            )
        if "ui.js" not in standalone_scripts:
            errors.append(
                ValidationIssue(
                    code="missing-frozen-asset",
                    message="Missing required standalone frozen asset 'ui.js'",
                )
            )
        katex_standalone_present = [
            name
            for name in ("katex.min.css", "katex.min.js", "katex-auto-render.min.js")
            if name in standalone_styles or name in standalone_scripts
        ]
        if katex_standalone_present:
            math_enabled = True
            for required_name in ("katex.min.css", "katex.min.js", "katex-auto-render.min.js"):
                if (
                    required_name not in standalone_styles
                    and required_name not in standalone_scripts
                ):
                    errors.append(
                        ValidationIssue(
                            code="missing-frozen-asset",
                            message=f"Incomplete standalone KaTeX embedding; missing '{required_name}'",
                        )
                    )
            if (
                "katex.min.css" in standalone_styles
                and "paper.css" in standalone_styles
                and standalone_styles["katex.min.css"] > standalone_styles["paper.css"]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="Standalone katex.min.css must appear before paper.css",
                    )
                )
            if (
                "katex.min.js" in standalone_scripts
                and "katex-auto-render.min.js" in standalone_scripts
                and standalone_scripts["katex.min.js"]
                > standalone_scripts["katex-auto-render.min.js"]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="Standalone katex.min.js must appear before katex-auto-render.min.js",
                    )
                )
            if (
                "katex-auto-render.min.js" in standalone_scripts
                and "ui.js" in standalone_scripts
                and standalone_scripts["katex-auto-render.min.js"] > standalone_scripts["ui.js"]
            ):
                errors.append(
                    ValidationIssue(
                        code="asset-order-error",
                        message="Standalone katex-auto-render.min.js must appear before ui.js",
                    )
                )
    elif mode == "none":
        errors.append(
            ValidationIssue(
                code="missing-frozen-asset",
                message="Document contains neither linked nor standalone frozen paper.css/ui.js assets",
            )
        )

    # 3. Required landmarks and root attributes
    landmarks = [
        (parser.html_lang is not None, "html[lang]"),
        (parser.html_doc_id is not None, "html[data-doc-id]"),
        (parser.has_header_topbar, "header.topbar"),
        (parser.has_nav_page_toc, "nav#page-toc"),
        (parser.has_main_paper_main, "main.paper-main"),
        (parser.has_article_paper_article, "article.paper-article"),
        (parser.has_div_paper_body, "div.paper-body"),
        (parser.has_toc_toggle, "#toc-toggle"),
    ]
    for present, selector in landmarks:
        if not present:
            errors.append(
                ValidationIssue(
                    code="missing-landmark",
                    message=f"Missing required document landmark/attribute: {selector}",
                )
            )

    # 4. Duplicate IDs
    for el_id, lines in sorted(parser.ids.items()):
        if len(lines) > 1:
            errors.append(
                ValidationIssue(
                    code="duplicate-id",
                    message=f"Duplicate id={el_id!r} defined on lines {', '.join(map(str, lines))}",
                    line=lines[1],
                )
            )

    # 5. Internal #anchor resolution
    valid_ids = set(parser.ids.keys())
    for line, target in parser.internal_anchors:
        decoded_target = unquote(target)
        if target not in valid_ids and decoded_target not in valid_ids:
            errors.append(
                ValidationIssue(
                    code="broken-anchor",
                    message=f"Internal anchor href='#{target}' does not match any element id",
                    line=line,
                )
            )

    # 6. Local media existence on disk
    for line, tag_name, raw_src in parser.local_media:
        parsed_url = urlsplit(raw_src)
        rel_path = unquote(parsed_url.path)
        if not rel_path:
            errors.append(
                ValidationIssue(
                    code="missing-local-asset",
                    message=f"Invalid empty local media path in <{tag_name} src={raw_src!r}>",
                    line=line,
                )
            )
            continue
        candidate = (out_dir / rel_path).resolve()
        if not candidate.is_file():
            errors.append(
                ValidationIssue(
                    code="missing-local-asset",
                    message=f"Local media file not found for <{tag_name} src={raw_src!r}>: {out_dir / rel_path}",
                    line=line,
                )
            )

    checks = {
        "allowed_css_class_count": len(allowed_classes),
        "unique_ids": len(valid_ids),
        "internal_anchors": len(parser.internal_anchors),
        "local_media_files": len(parser.local_media),
        "error_count": len(errors),
    }

    return ValidationReport(
        ok=len(errors) == 0,
        file=str(resolved_html),
        mode=mode,
        math_enabled=math_enabled,
        errors=errors,
        warnings=warnings,
        checks=checks,
    )


def format_report_human(report: ValidationReport) -> str:
    """Format a ``ValidationReport`` for human-readable CLI output."""
    status = "PASS" if report.ok else "FAIL"
    lines = [
        f"[{status}] {report.file}",
        (
            f"  mode={report.mode} math={'on' if report.math_enabled else 'off'} "
            f"ids={report.checks.get('unique_ids', 0)} "
            f"anchors={report.checks.get('internal_anchors', 0)} "
            f"media={report.checks.get('local_media_files', 0)} "
            f"errors={len(report.errors)}"
        ),
    ]
    for idx, issue in enumerate(report.errors, start=1):
        loc = f" (line {issue.line})" if issue.line is not None else ""
        lines.append(f"  {idx}. [{issue.code}]{loc}: {issue.message}")
    for warn in report.warnings:
        loc = f" (line {warn.line})" if warn.line is not None else ""
        lines.append(f"  WARN [{warn.code}]{loc}: {warn.message}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    arg_parser = argparse.ArgumentParser(
        description="Validate a built academic paper HTML file against frozen presentation rules."
    )
    arg_parser.add_argument("html_file", type=Path, help="Path to the generated paper HTML file")
    arg_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit validation report as JSON",
    )
    args = arg_parser.parse_args(argv)

    report = validate_paper(args.html_file)
    if args.as_json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_report_human(report))
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
