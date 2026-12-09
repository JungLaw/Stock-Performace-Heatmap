"""Shared, display-only rich previews for explicitly authored indicator references.

No Streamlit, financial-data, rulebook or analytical-hover imports. Native
Markdown remains the renderer; markdown-it-py (already installed in the target
environment) recognizes eligible source links, not generated document HTML.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from types import MappingProxyType
from typing import Mapping


CATALOG_PATH = Path(__file__).resolve().parents[2] / "docs" / "indicators" / "_rich_previews.json"
_SLUG = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")
# Deliberately limited to simple, literal labels and one-line destinations.
# Formatting can surround the entire reference (e.g. **[ADX](indicator:ADX)**).
_REFERENCE = re.compile(r"\[([\w%][\w .%+&/−–-]{0,63})\]\(indicator:([^\s()<>\"'\\|\[\]]{1,128})\)")

# Same geometry and interaction as the locally accepted feasibility fixture;
# selectors are renamed, and no native table/expander overflow is overridden.
PREVIEW_CSS = """<style>
.cl-rich { position:relative; display:inline-block; cursor:help;
  color:#1769aa; text-decoration:underline dotted; text-underline-offset:3px; }
.cl-rich:focus-visible { outline:2px solid currentColor; outline-offset:3px; }
.cl-rich .cl-rich-panel { display:none; position:absolute; top:100%; left:0;
  z-index:1000; width:min(340px, calc(100vw - 48px)); box-sizing:border-box;
  padding:12px; border:1px solid #9099a7; border-radius:8px;
  background:#f8fafc; color:#172033; box-shadow:0 5px 18px #0003;
  font-size:14px; line-height:1.45; font-weight:normal; text-align:left;
  text-decoration:none; white-space:normal; overflow-wrap:anywhere; cursor:default; }
.cl-rich:hover .cl-rich-panel, .cl-rich:focus-within .cl-rich-panel { display:block; }
.cl-rich .cl-rich-title { display:block; font-size:15px; font-weight:700;
  padding-bottom:7px; margin-bottom:7px; border-bottom:1px solid #cbd5e1; }
.cl-rich .cl-rich-field { display:block; margin-top:7px; }
.cl-rich .cl-rich-field strong { display:block; }
</style>"""


@dataclass(frozen=True)
class Definition:
    title: str
    measures: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Relationship:
    why: str
    look_for: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class PreviewCatalog:
    definitions: Mapping[str, Definition]
    relationships: Mapping[tuple[str, str], Relationship]
    error: str | None = None


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _object(value: object, fields: set[str], name: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"Invalid fields for {name}")
    return value


def _plain_text(value: object, name: str, limit: int) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or any(not char.isprintable() for char in value)):
        raise ValueError(f"Invalid single-line text for {name}")
    return value.strip()


def _sources(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not 1 <= len(value) <= 8:
        raise ValueError(f"Missing or invalid provenance for {name}")
    return tuple(_plain_text(item, name, 500) for item in value)


def _valid_slug(value: object) -> bool:
    return isinstance(value, str) and _SLUG.fullmatch(value) is not None


def _parse_catalog(raw: object) -> PreviewCatalog:
    root = _object(raw, {"schema_version", "definitions", "relationships"}, "catalog")
    if type(root["schema_version"]) is not int or root["schema_version"] != 1:
        raise ValueError("Unsupported preview catalog schema")
    if not isinstance(root["definitions"], dict) or not isinstance(root["relationships"], dict):
        raise ValueError("Invalid definition or relationship mapping")
    definitions = {}
    relationships = {}
    for slug, entry in root["definitions"].items():
        if not _valid_slug(slug):
            raise ValueError("Invalid definition identity")
        d = _object(entry, {"title", "measures", "sources"}, slug)
        definitions[slug] = Definition(
            _plain_text(d["title"], slug, 100),
            _plain_text(d["measures"], slug, 400),
            _sources(d["sources"], slug),
        )
    for origin, entries in root["relationships"].items():
        if not _valid_slug(origin) or not isinstance(entries, dict):
            raise ValueError("Invalid originating guide identity")
        for target, entry in entries.items():
            if not _valid_slug(target) or target not in definitions or origin == target:
                raise ValueError(f"Invalid relationship target for {origin}")
            name = f"{origin} -> {target}"
            r = _object(entry, {"why", "look_for", "sources"}, name)
            relationships[(origin, target)] = Relationship(
                _plain_text(r["why"], name, 400),
                _plain_text(r["look_for"], name, 400),
                _sources(r["sources"], name),
            )
    return PreviewCatalog(MappingProxyType(definitions), MappingProxyType(relationships))


def load_preview_catalog(path: Path = CATALOG_PATH) -> PreviewCatalog:
    """Read one explicitly supplied catalog; never derive a path from a link.

    On an invalid/unreadable catalog, return no entries and a diagnostic reason.
    The caller may report the reason once; valid marked references fall back
    to readable, non-clickable labels. No persistence or cache is introduced.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
        return _parse_catalog(raw)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        return PreviewCatalog(MappingProxyType({}), MappingProxyType({}), str(exc))


def _literal_html(value: str) -> str:
    # HTML escaping plus entity encoding for punctuation meaningful to the
    # enclosing Markdown parser (notably pipe in a GFM table, math and links).
    return escape(value, quote=True).translate(str.maketrans({
        char: f"&#{ord(char)};" for char in "|`*_[]$\\~"
    }))


def _build_preview(label: str, origin: str, definition: Definition,
                   relationship: Relationship, panel_id: str) -> str:
    fields = (
        ("What it measures", definition.measures),
        (f"Why use it with {origin}?", relationship.why),
        ("What to look for", relationship.look_for),
    )
    body = "".join(
        f'<span class="cl-rich-field"><strong>{_literal_html(name)}</strong>'
        f'{_literal_html(value)}</span>' for name, value in fields
    )
    return (
        f'<span class="cl-rich" tabindex="0" aria-describedby="{panel_id}">'
        f'{_literal_html(label)}<span class="cl-rich-panel" role="tooltip" id="{panel_id}">'
        f'<span class="cl-rich-title">{_literal_html(definition.title)}</span>{body}</span></span>'
    )


def _math_lines(markdown: str, tokens: list) -> set[int]:
    """Conservatively avoid display math, including multiline regions."""
    opaque = set()
    for token in tokens:
        if token.type in {"fence", "code_block", "html_block"} and token.map:
            opaque.update(range(*token.map))
    blocked = set()
    active = None
    for index, line in enumerate(markdown.splitlines()):
        if index in opaque:
            continue
        stripped = line.strip()
        # Backslash display delimiters must be standalone: an escaped
        # Markdown bracket is not an opening LaTeX block.
        if active == "$$":
            blocked.add(index)
            if re.search(r"(?<!\\)\$\$", stripped):
                active = None
        elif active == r"\[":
            blocked.add(index)
            if stripped == r"\]":
                active = None
        elif stripped.startswith("$$"):
            blocked.add(index)
            if len(re.findall(r"(?<!\\)\$\$", stripped)) % 2:
                active = "$$"
        elif stripped == r"\[":
            blocked.add(index)
            active = r"\["
    return blocked


def _eligible_indices(markdown: str, matches: list[re.Match]) -> set[int]:
    """Identify actual Markdown links without reserializing the document.

    Tag candidate destinations uniquely in a scratch string. The parser sees
    code/HTML/link boundaries, including tables. Only recognized link tokens
    in ordinary paragraph/list/table inline content are eligible. Do not
    rewrite headings, math, raw inline HTML or image-alt content. The tags
    never reach the rendered document.
    """
    from markdown_it import MarkdownIt

    prefix = "indicator:cl-candidate-"
    while prefix in markdown:
        prefix += "x"
    parts = []
    last = 0
    hrefs = {}
    for index, match in enumerate(matches):
        href = f"{prefix}{index}"
        hrefs[href] = index
        parts.extend((markdown[last:match.start()], f"[{match.group(1)}]({href})"))
        last = match.end()
    parts.append(markdown[last:])
    scratch = "".join(parts)
    tokens = MarkdownIt("commonmark", {"html": True}).enable("table").parse(scratch)
    blocked = _math_lines(scratch, tokens)
    eligible = set()
    for i, token in enumerate(tokens):
        if token.type != "inline" or i == 0 or not token.map:
            continue
        if tokens[i - 1].type not in {"paragraph_open", "td_open", "th_open"}:
            continue
        if blocked.intersection(range(*token.map)):
            continue
        # Streamlit's math and inline HTML extensions are not CommonMark.
        # Leave ambiguous inline blocks untouched instead of guessing.
        if "$" in token.content or r"\(" in token.content or r"\[" in token.content:
            continue
        children = token.children or []
        if any(child.type == "html_inline" for child in children):
            continue
        for child in children:
            if child.type == "link_open":
                index = hrefs.get(child.attrGet("href"))
                if index is not None:
                    # An inner link in malformed nested Markdown could become
                    # a live outer link after substitution. Do not transform it.
                    marker = f"[{matches[index].group(1)}]({child.attrGet('href')})"
                    pos = token.content.find(marker)
                    if pos < 0:
                        continue
                    before = token.content[:pos]
                    # Conservative: count only unescaped square brackets.
                    brackets = re.findall(r"(?<!\\)[\[\]]", before)
                    depth = 0
                    for bracket in brackets:
                        depth = depth + 1 if bracket == "[" else max(0, depth - 1)
                    if depth == 0:
                        eligible.add(index)
    return eligible


@dataclass(frozen=True)
class PreviewReference:
    start: int
    end: int
    label: str
    target: str


@dataclass(frozen=True)
class PreviewPlan:
    markdown: str
    references: tuple[PreviewReference, ...]


def prepare_indicator_previews(markdown: str) -> PreviewPlan:
    """Recognize links once per unique source; no file access or cache."""
    if "](indicator:" not in markdown:
        return PreviewPlan(markdown, ())
    matches = list(_REFERENCE.finditer(markdown))
    if not matches:
        return PreviewPlan(markdown, ())
    eligible = _eligible_indices(markdown, matches)
    references = tuple(
        PreviewReference(match.start(), match.end(), *match.groups())
        for index, match in enumerate(matches) if index in eligible
    )
    return PreviewPlan(markdown, references)


@lru_cache(maxsize=32)
def _cached_marked_preview_plan(markdown: str) -> PreviewPlan:
    """Bounded process-local cache keyed by the exact originating Markdown."""
    return prepare_indicator_previews(markdown)


def get_prepared_indicator_previews(markdown: str) -> PreviewPlan:
    """Reuse marked-guide preparation; never retain ordinary unmarked guides."""
    if "](indicator:" not in markdown:
        return PreviewPlan(markdown, ())
    return _cached_marked_preview_plan(markdown)


def render_prepared_previews(plan: PreviewPlan, *, origin_slug: str,
                             catalog: PreviewCatalog, instance_key: str) -> str:
    """Assemble eligible markers without re-parsing or changing other bytes.

    `origin_slug` is the existing canonical document slug; `instance_key`
    must be unique among guide renders on the page (including variants).
    Unsupported placements/syntax are deliberately unchanged; author only
    simple references in ordinary prose, lists or tables. Missing pairs,
    invalid targets and unavailable metadata fall back to a literal label.
    """
    markdown = plan.markdown
    if not plan.references:
        return markdown
    namespace = sha256(instance_key.encode("utf-8")).hexdigest()[:24]
    parts = []
    last = 0
    for index, ref in enumerate(plan.references):
        label, target = ref.label, ref.target
        definition = catalog.definitions.get(target) if _valid_slug(target) else None
        relationship = (catalog.relationships.get((origin_slug, target))
                        if _valid_slug(origin_slug) and _valid_slug(target) else None)
        if catalog.error is None and definition is not None and relationship is not None:
            replacement = _build_preview(label, origin_slug, definition, relationship,
                                         f"cl-rich-{namespace}-{index}")
        else:
            replacement = _literal_html(label)
        parts.extend((markdown[last:ref.start], replacement))
        last = ref.end
    parts.append(markdown[last:])
    return "".join(parts)


def render_indicator_previews(markdown: str, *, origin_slug: str,
                              catalog: PreviewCatalog, instance_key: str) -> str:
    """Convenience entry point for a single guide instance."""
    return render_prepared_previews(prepare_indicator_previews(markdown),
                                    origin_slug=origin_slug, catalog=catalog,
                                    instance_key=instance_key)
