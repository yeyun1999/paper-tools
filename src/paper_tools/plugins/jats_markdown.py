"""JATS XML -> Markdown, preserving headings, links, images, tables, math, and footnotes."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
_CDN_BASE = "https://cdn.ncbi.nlm.nih.gov/pmc/"
_CDN_URN_PREFIX = "urn:cdn:"
_WHITESPACE = re.compile(r"\s+")
_ESCAPE = re.compile(r"([\\`*\[\]]|<(?=[A-Za-z/!]))")
_BLOCK_START = re.compile(r"^(\s*)([#>+]|-|\d+[.)])")
_UNSAFE_ID = re.compile(r"[^\w.-]+")
_URL_NEEDS_ANGLE = re.compile(r"[ ()]")
_REPEATED_BREAKS = re.compile(r"(?:<br>\s*){2,}")
_LATEX_COMMAND_END = re.compile(r"\\[A-Za-z]+$")
_PLAIN_MATH_TEXT = re.compile(r"[\d\s.,;:()\[\]+*/=|-]*")

# MathML characters -> LaTeX; keys are escapes so the tables stay lint-clean.
_GREEK = {
    "\u03b1": r"\alpha", "\u03b2": r"\beta", "\u03b3": r"\gamma", "\u03b4": r"\delta",
    "\u03b5": r"\epsilon", "\u03b6": r"\zeta", "\u03b7": r"\eta", "\u03b8": r"\theta",
    "\u03b9": r"\iota", "\u03ba": r"\kappa", "\u03bb": r"\lambda", "\u03bc": r"\mu",
    "\u03bd": r"\nu", "\u03be": r"\xi", "\u03c0": r"\pi", "\u03c1": r"\rho",
    "\u03c3": r"\sigma", "\u03c4": r"\tau", "\u03c5": r"\upsilon", "\u03c6": r"\phi",
    "\u03c7": r"\chi", "\u03c8": r"\psi", "\u03c9": r"\omega", "\u0393": r"\Gamma",
    "\u0394": r"\Delta", "\u0398": r"\Theta", "\u039b": r"\Lambda", "\u039e": r"\Xi",
    "\u03a0": r"\Pi", "\u03a3": r"\Sigma", "\u03a5": r"\Upsilon", "\u03a6": r"\Phi",
    "\u03a8": r"\Psi", "\u03a9": r"\Omega",
}  # fmt: skip
_OPERATORS = {
    "\u2212": "-", "\u00d7": r"\times", "\u00f7": r"\div", "\u00b1": r"\pm",
    "\u2213": r"\mp", "\u2264": r"\leq", "\u2265": r"\geq", "\u2260": r"\neq",
    "\u2248": r"\approx", "\u2261": r"\equiv", "\u2192": r"\to", "\u2190": r"\leftarrow",
    "\u21d2": r"\Rightarrow", "\u21d4": r"\Leftrightarrow", "\u2211": r"\sum",
    "\u220f": r"\prod", "\u222b": r"\int", "\u221e": r"\infty", "\u2202": r"\partial",
    "\u2207": r"\nabla", "\u2208": r"\in", "\u2209": r"\notin", "\u2282": r"\subset",
    "\u2286": r"\subseteq", "\u222a": r"\cup", "\u2229": r"\cap", "\u00b7": r"\cdot",
    "\u2026": r"\dots", "\u00b0": r"^{\circ}", "\u2032": "'",
}  # fmt: skip
_FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "sinh", "cosh", "tanh", "arcsin",
    "arccos", "arctan", "log", "ln", "exp", "lim", "max", "min", "sup", "inf", "det",
}  # fmt: skip
_MATH_SKIP = {"annotation", "annotation-xml"}
_EMPHASIS = {"italic", "i", "em"}
_STRONG = {"bold", "b", "strong"}
_CODE = {"monospace", "code", "tt", "kbd", "samp"}
_LINK_TAGS = {"ext-link", "uri", "email"}
_IMAGE_TAGS = {"graphic", "inline-graphic"}
_CONTAINER_TAGS = {
    "ack", "app", "app-group", "notes", "glossary", "statement", "speech", "verse-group",
}  # fmt: skip
_IGNORED_BLOCKS = {"fn-group", "journal-meta", "article-meta"}
_CELL_TAGS = {"td", "th"}
_PERIOD_AFTER = {
    "article-title", "source", "chapter-title", "conf-name", "publisher-name", "year", "edition",
}  # fmt: skip
_COMMA_AFTER = {"surname"}


def _local(node: Any) -> str:
    tag = node.tag
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _is_instruction(node: Any) -> bool:
    return node.tag is ET.ProcessingInstruction


def _collect_cdn_paths(node: Any) -> None:
    """Rewrite ``xlink:href`` to the NCBI CDN URL when PMC annotated the element.

    PMC uses two annotation styles: ``<?cloudpmc-path ...?>`` paired with
    ``<?cloudpmc-bucket cdn?>``, and ``<?image-cloudpmc-urn urn:cdn:...?>``.
    Only the ``cdn`` bucket resolves publicly (``app`` bucket paths 404).
    Instructions are removed so their text never leaks into the Markdown.
    """
    path = ""
    bucket = ""
    urn = ""
    for child in node:
        if not _is_instruction(child):
            continue
        target, _, value = (child.text or "").partition(" ")
        value = value.strip()
        if target == "cloudpmc-path":
            path = value
        elif target == "cloudpmc-bucket":
            bucket = value
        elif target == "image-cloudpmc-urn":
            urn = value
    cdn_path = path if path and bucket == "cdn" else ""
    if not cdn_path and urn.startswith(_CDN_URN_PREFIX):
        cdn_path = urn[len(_CDN_URN_PREFIX) :]
    if cdn_path:
        node.set(_XLINK_HREF, _CDN_BASE + cdn_path.lstrip("/"))
    for child in list(node):
        if _is_instruction(child):
            _drop_child(node, child)
        else:
            _collect_cdn_paths(child)


def _drop_child(parent: Any, child: Any) -> None:
    index = list(parent).index(child)
    tail = child.tail or ""
    if tail:
        if index == 0:
            parent.text = (parent.text or "") + tail
        else:
            previous = parent[index - 1]
            previous.tail = (previous.tail or "") + tail
    parent.remove(child)


def _href(node: Any) -> str:
    return (node.get(_XLINK_HREF) or node.get("href") or "").strip()


def _collapse(text: str) -> str:
    return _WHITESPACE.sub(" ", text)


def _escape(text: str) -> str:
    return _ESCAPE.sub(r"\\\1", text)


def _html_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _escape_block_start(text: str) -> str:
    return _BLOCK_START.sub(r"\1\\\2", text)


def _safe_id(value: str) -> str:
    return _UNSAFE_ID.sub("-", value.strip()) or "id"


def _node_text(node: Any) -> str:
    return "".join(node.itertext())


def _span(node: Any, name: str) -> int:
    try:
        return max(1, int((node.get(name) or "1").strip()))
    except ValueError:
        return 1


def _link_target(href: str) -> str:
    return f"<{href}>" if _URL_NEEDS_ANGLE.search(href) else href


def _concat(parts: list[str]) -> str:
    """Join LaTeX fragments, spacing a trailing command from a following letter."""
    out = ""
    for part in parts:
        if out and part and part[0].isalpha() and _LATEX_COMMAND_END.search(out):
            out += " "
        out += part
    return out


class _Writer:
    """Stateful JATS -> Markdown renderer (footnote ids, cross-reference targets)."""

    def __init__(self, root: Any) -> None:
        self._root = root
        self._targets: set[str] = set()
        self._labels: dict[str, str] = {}
        self._fn_nodes: dict[str, Any] = {}
        self._footnotes: dict[str, Any] = {}
        self._used_ids: set[str] = set()
        for node in root.iter():
            tag = _local(node)
            if tag == "xref":
                self._targets.update((node.get("rid") or "").split())
            elif tag == "fn":
                ident = (node.get("id") or "").strip()
                if ident:
                    self._fn_nodes.setdefault(ident, node)
                    self._fn_nodes.setdefault(_safe_id(ident), node)
            ident = node.get("id")
            if ident and tag in {"ref", "fig", "table-wrap", "disp-formula", "chem-struct-wrap"}:
                label = self._child_text(node, "label")
                if label:
                    self._labels.setdefault(ident, label)

    # ------------------------------------------------------------------ public

    def convert(self) -> str:
        blocks: list[str] = []
        title = self._first(self._root, "article-title")
        if title is not None:
            heading = self._inline(title).strip()
            if heading:
                blocks.append(f"# {heading}")
        for abstract in self._all(self._root, "abstract"):
            blocks.extend(self._container(abstract, 2))
        for tag in ("body", "back"):
            node = self._section_node(tag)
            if node is not None:
                blocks.extend(self._container(node, 2))
        if not blocks:
            blocks.extend(self._container(self._root, 2))
        blocks.extend(self._footnote_definitions())
        return "\n\n".join(block for block in blocks if block.strip()).strip()

    # ----------------------------------------------------------------- lookups

    @staticmethod
    def _first(node: Any, tag: str) -> Any | None:
        for candidate in node.iter():
            if _local(candidate) == tag:
                return candidate
        return None

    @staticmethod
    def _all(node: Any, tag: str) -> list[Any]:
        return [candidate for candidate in node.iter() if _local(candidate) == tag]

    def _section_node(self, tag: str) -> Any | None:
        for child in self._root:
            if _local(child) == tag:
                return child
        return self._first(self._root, tag)

    @staticmethod
    def _child_text(node: Any, tag: str) -> str:
        for child in node:
            if _local(child) == tag:
                return " ".join(_node_text(child).split())
        return ""

    # ------------------------------------------------------------------ inline

    def _text(self, raw: str, *, html: bool) -> str:
        collapsed = _collapse(raw)
        return _html_escape(collapsed) if html else _escape(collapsed)

    def _inline(self, node: Any, *, html: bool = False) -> str:
        parts: list[str] = []
        if node.text:
            parts.append(self._text(node.text, html=html))
        for child in node:
            parts.append(self._inline_child(child, html=html))
            if child.tail:
                parts.append(self._text(child.tail, html=html))
        return "".join(parts)

    def _inline_child(self, node: Any, *, html: bool) -> str:
        tag = _local(node)
        if tag in _MATH_SKIP:
            return ""
        if tag in _EMPHASIS:
            return self._wrap(node, "em", "*", html=html)
        if tag in _STRONG:
            return self._wrap(node, "strong", "**", html=html)
        if tag in _CODE:
            return self._code(node, html=html)
        if tag in {"sup", "sub"}:
            inner = self._inline(node, html=html).strip()
            return f"<{tag}>{inner}</{tag}>" if inner else ""
        if tag in {"strike", "s"}:
            return self._wrap(node, "s", "~~", html=html)
        if tag in _LINK_TAGS:
            return self._link(node, html=html)
        if tag in _IMAGE_TAGS:
            return self._image(node, html=html)
        if tag in {"math", "tex-math", "inline-formula", "disp-formula"}:
            return self._math(node, display=False)
        if tag == "xref":
            return self._xref(node, html=html)
        if tag == "fn":
            return self._footnote_ref(node)
        if tag == "break":
            return "<br>" if html else "  \n"
        if tag == "alternatives":
            return self._alternatives(node, html=html)
        return self._inline(node, html=html)

    def _wrap(self, node: Any, html_tag: str, marker: str, *, html: bool) -> str:
        inner = self._inline(node, html=html).strip()
        if not inner:
            return ""
        return f"<{html_tag}>{inner}</{html_tag}>" if html else f"{marker}{inner}{marker}"

    def _code(self, node: Any, *, html: bool) -> str:
        text = _node_text(node).strip()
        if not text:
            return ""
        if html:
            return f"<code>{_html_escape(text)}</code>"
        fence = "``" if "`" in text else "`"
        return f"{fence}{text}{fence}"

    def _link(self, node: Any, *, html: bool) -> str:
        href = _href(node)
        text = self._inline(node, html=html).strip()
        if not href:
            return text
        if not text:
            text = href
        if html:
            return f'<a href="{_html_escape(href)}">{text}</a>'
        return f"[{text}]({_link_target(href)})"

    def _image(self, node: Any, *, html: bool, alt: str | None = None) -> str:
        href = _href(node)
        if not href:
            return ""
        alt = alt or (node.get("alt-text") or "").strip() or self._child_text(node, "alt-text")
        alt = alt or "image"
        if html:
            return f'<img src="{_html_escape(href)}" alt="{_html_escape(alt)}">'
        return f"![{alt}]({_link_target(href)})"

    def _preferred_graphic(self, node: Any) -> Any | None:
        """Pick the primary graphic of an alternatives block, skipping thumbnails."""
        graphics = [child for child in node.iter() if _local(child) in _IMAGE_TAGS]
        for graphic in graphics:
            if (graphic.get("content-type") or "").lower() != "thumb":
                return graphic
        return graphics[0] if graphics else None

    def _xref(self, node: Any, *, html: bool) -> str:
        rids = (node.get("rid") or "").split()
        text = self._inline(node, html=html).strip()
        if not rids:
            return text
        target = rids[0]
        if (node.get("ref-type") or "") == "fn" and target in self._fn_nodes:
            self._footnotes.setdefault(_safe_id(target), self._fn_nodes[target])
            return f"[^{_safe_id(target)}]"
        if not text:
            text = self._labels.get(target, target)
        if target not in self._targets:
            return text
        return f'<a href="#{_html_escape(target)}">{text}</a>' if html else f"[{text}](#{target})"

    def _alternatives(self, node: Any, *, html: bool) -> str:
        for preferred in ("tex-math", "math", "table"):
            for child in node:
                if _local(child) == preferred:
                    return self._inline_child(child, html=html)
        graphic = self._preferred_graphic(node)
        if graphic is not None:
            return self._image(graphic, html=html)
        return self._inline(node, html=html)

    # -------------------------------------------------------------------- math

    def _math(self, node: Any, *, display: bool) -> str:
        tex = self._tex_source(node)
        if tex is None:
            mathml = self._first(node, "math")
            tex = self._mathml(mathml) if mathml is not None else ""
        if not tex.strip():
            alt = self._first(node, "alt-text")
            tex = " ".join(_node_text(alt).split()) if alt is not None else ""
        tex = tex.strip().strip("$").strip()
        if not tex:
            return ""
        return f"$$\n{tex}\n$$" if display else f"${tex}$"

    def _tex_source(self, node: Any) -> str | None:
        for candidate in node.iter():
            tag = _local(candidate)
            if tag == "tex-math":
                return _node_text(candidate)
            if tag == "annotation" and "tex" in (candidate.get("encoding") or "").lower():
                return _node_text(candidate)
        return None

    def _mathml(self, node: Any) -> str:
        tag = _local(node)
        children = [child for child in node if _local(child) not in _MATH_SKIP]
        inner = _concat([self._mathml(child) for child in children])
        text = (node.text or "").strip()
        if tag in {"math", "mrow", "mstyle", "mpadded", "mphantom", "semantics"}:
            return inner
        if tag == "menclose":
            return rf"\boxed{{{inner}}}"
        if tag == "mi":
            if text in _FUNCTIONS:
                return f"\\{text}"
            if len(text) == 1 and text in _GREEK:
                return _GREEK[text]
            return text
        if tag == "mn":
            return text
        if tag == "mo":
            return _OPERATORS.get(text, text)
        if tag == "mtext":
            if not text:
                return ""
            if text in _FUNCTIONS:
                return f"\\{text}"
            return text if _PLAIN_MATH_TEXT.fullmatch(text) else rf"\text{{{text}}}"
        if tag == "mspace":
            return r"\,"
        if tag == "mfrac" and len(children) == 2:
            return rf"\frac{{{self._mathml(children[0])}}}{{{self._mathml(children[1])}}}"
        if tag == "msqrt":
            return rf"\sqrt{{{inner}}}"
        if tag == "mroot" and len(children) == 2:
            return rf"\sqrt[{self._mathml(children[1])}]{{{self._mathml(children[0])}}}"
        if tag == "msup" and len(children) == 2:
            return rf"{{{self._mathml(children[0])}}}^{{{self._mathml(children[1])}}}"
        if tag == "msub" and len(children) == 2:
            return rf"{{{self._mathml(children[0])}}}_{{{self._mathml(children[1])}}}"
        if tag == "msubsup" and len(children) == 3:
            base = self._mathml(children[0])
            return rf"{{{base}}}_{{{self._mathml(children[1])}}}^{{{self._mathml(children[2])}}}"
        if tag == "munder" and len(children) == 2:
            return rf"\underset{{{self._mathml(children[1])}}}{{{self._mathml(children[0])}}}"
        if tag == "mover" and len(children) == 2:
            return rf"\overset{{{self._mathml(children[1])}}}{{{self._mathml(children[0])}}}"
        if tag == "munderover" and len(children) == 3:
            base = self._mathml(children[0])
            over = rf"\overset{{{self._mathml(children[2])}}}{{{base}}}"
            return rf"\underset{{{self._mathml(children[1])}}}{{{over}}}"
        if tag == "mfenced":
            open_ = _fence(node.get("open", "("))
            close = _fence(node.get("close", ")"))
            separators = (node.get("separators") or ",").replace(" ", "")
            joined = (f" {separators} " if separators else " ").join(
                self._mathml(child) for child in children
            )
            return rf"\left{open_} {joined} \right{close}"
        if tag == "mtable":
            if len(children) == 1 and _local(children[0]) == "mtr":
                cells = [cell for cell in children[0] if _local(cell) == "mtd"]
                if len(cells) == 1:
                    return self._mathml(cells[0])
            rows = " \\\\ ".join(self._mathml(child) for child in children)
            return rf"\begin{{matrix}} {rows} \end{{matrix}}"
        if tag == "mtr":
            return " & ".join(self._mathml(child) for child in children)
        if tag == "mtd":
            return inner
        return inner or text

    # ------------------------------------------------------------------ blocks

    def _container(self, node: Any, level: int) -> list[str]:
        label = self._child_text(node, "label")
        blocks: list[str] = []
        titled = False
        for child in node:
            tag = _local(child)
            if tag == "label":
                continue
            if tag == "sec":
                blocks.extend(self._section(child, level))
            elif tag == "title":
                titled = True
                blocks.extend(self._heading(child, level, prefix=label))
            else:
                blocks.extend(self._block(child, level))
        if label and not titled:
            blocks.insert(0, label)
        return blocks

    def _section(self, node: Any, level: int) -> list[str]:
        label = self._child_text(node, "label")
        blocks: list[str] = []
        titled = False
        for child in node:
            tag = _local(child)
            if tag == "label":
                continue
            if tag == "title":
                titled = True
                blocks.extend(self._heading(child, level, prefix=label))
            elif tag == "sec":
                blocks.extend(self._section(child, min(level + 1, 6)))
            else:
                blocks.extend(self._block(child, level))
        if label and not titled:
            blocks.insert(0, label)
        return self._anchored(node, blocks)

    def _heading(self, node: Any, level: int, prefix: str = "") -> list[str]:
        text = self._inline(node).strip()
        if prefix:
            text = f"{prefix} {text}".strip()
        blocks = [f"{'#' * min(level, 6)} {text}"] if text else []
        return self._anchored(node, blocks)

    def _anchored(self, node: Any, blocks: list[str]) -> list[str]:
        ident = (node.get("id") or "").strip()
        if ident and ident in self._targets and blocks:
            return [f'<a id="{ident}"></a>', *blocks]
        return blocks

    def _block(self, node: Any, level: int) -> list[str]:
        tag = _local(node)
        if tag in _IGNORED_BLOCKS:
            return []
        if tag == "p":
            text = self._inline(node).strip()
            return [_escape_block_start(text)] if text else []
        if tag == "list":
            return ["\n".join(self._list(node, 0))] if len(node) else []
        if tag in {"fig", "chem-struct-wrap"}:
            return self._figure(node)
        if tag == "table-wrap":
            return self._table_wrap(node)
        if tag == "disp-formula":
            return self._display_formula(node)
        if tag == "preformat":
            body = _node_text(node).strip("\n")
            return [f"```\n{body}\n```"] if body.strip() else []
        if tag in {"boxed-text", "disp-quote"}:
            inner = "\n\n".join(self._container(node, level))
            return ["\n".join(f"> {line}" for line in inner.splitlines())] if inner else []
        if tag == "def-list":
            return self._def_list(node)
        if tag == "ref-list":
            return self._ref_list(node, level)
        if tag in _CONTAINER_TAGS:
            return self._container(node, level)
        if tag == "alternatives":
            for preferred in ("table", "tex-math", "math"):
                for child in node:
                    if _local(child) == preferred:
                        return self._block(child, level)
            graphic = self._preferred_graphic(node)
            return self._media(graphic) if graphic is not None else []
        if tag in {"graphic", "inline-graphic", "media", "supplementary-material"}:
            return self._media(node)
        if tag in {"caption", "label"}:
            text = self._inline(node).strip()
            return [text] if text else []
        if tag == "fn":
            self._footnote_ref(node)
            return []
        if len(node):
            return self._container(node, level)
        text = self._inline(node).strip()
        return [_escape_block_start(text)] if text else []

    def _list(self, node: Any, indent: int) -> list[str]:
        list_type = (node.get("list-type") or "bullet").lower()
        ordered = list_type not in {"bullet", "simple", ""}
        lines: list[str] = []
        counter = 0
        for item in node:
            if _local(item) != "list-item":
                continue
            counter += 1
            label = self._child_text(item, "label")
            body = " ".join(
                part
                for part in (
                    self._inline(child).strip()
                    for child in item
                    if _local(child) not in {"label", "list"}
                )
                if part
            )
            numbered = f"{label}. " if label.isdigit() else f"{counter}. "
            prefix = numbered if ordered else "- "
            lines.append(f"{' ' * indent}{prefix}{body}".rstrip())
            for child in item:
                if _local(child) == "list":
                    lines.extend(self._list(child, indent + len(prefix)))
        return lines

    def _def_list(self, node: Any) -> list[str]:
        blocks: list[str] = []
        for item in node:
            if _local(item) != "def-item":
                continue
            for child in item:
                tag = _local(child)
                if tag == "term":
                    text = self._inline(child).strip()
                    if text:
                        blocks.append(f"**{text}**")
                elif tag == "def":
                    blocks.extend(self._container(child, 3))
        return blocks

    def _figure(self, node: Any) -> list[str]:
        label = self._child_text(node, "label")
        caption = self._caption(node)
        title = self._caption_title(node)
        alt = ": ".join(part for part in (label, title) if part)
        images = [
            self._image(child, html=False, alt=alt or None)
            for child in self._figure_graphics(node)
        ]
        blocks = [image for image in images if image]
        if caption:
            blocks.append(caption)
        if not blocks:
            blocks.extend(self._container(node, 3))
        return self._anchored(node, blocks)

    def _figure_graphics(self, node: Any) -> list[Any]:
        graphics: list[Any] = []
        for child in node:
            tag = _local(child)
            if tag == "alternatives":
                graphic = self._preferred_graphic(child)
                if graphic is not None:
                    graphics.append(graphic)
            elif tag in _IMAGE_TAGS:
                graphics.append(child)
            elif tag not in {"caption", "label"}:
                graphics.extend(self._figure_graphics(child))
        return graphics

    def _media(self, node: Any) -> list[str]:
        href = _href(node)
        label = self._child_text(node, "label") or self._inline(node).strip()
        if not href:
            return [label] if label else []
        if _local(node) in _IMAGE_TAGS:
            image = self._image(node, html=False)
            return [image] if image else []
        return [f"[{label or href}]({_link_target(href)})"]

    def _caption_title(self, node: Any) -> str:
        for child in node:
            if _local(child) != "caption":
                continue
            for piece in child:
                if _local(piece) == "title":
                    return self._inline(piece).strip()
        return ""

    def _caption(self, node: Any) -> str:
        parts: list[str] = []
        label = self._child_text(node, "label")
        if label:
            parts.append(f"**{label}.**")
        for child in node:
            if _local(child) != "caption":
                continue
            for piece in child:
                text = self._inline(piece).strip()
                if not text:
                    continue
                if _local(piece) == "title" and not text.endswith((".", "!", "?", ":")):
                    text += "."
                parts.append(text)
        return " ".join(parts)

    def _display_formula(self, node: Any) -> list[str]:
        formula = self._math(node, display=True)
        if not formula:
            return []
        label = self._child_text(node, "label")
        return self._anchored(node, [f"{formula} {label}".strip() if label else formula])

    # ------------------------------------------------------------------ tables

    def _table_wrap(self, node: Any) -> list[str]:
        caption = self._caption(node)
        blocks = [caption] if caption else []
        for table in self._all(node, "table"):
            rendered = self._table(table)
            if rendered:
                blocks.append(rendered)
        for foot in node:
            if _local(foot) == "table-wrap-foot":
                blocks.extend(self._container(foot, 3))
        return self._anchored(node, blocks)

    def _table(self, table: Any) -> str:
        sections: list[tuple[str, list[Any]]] = []
        for child in table:
            tag = _local(child)
            if tag in {"thead", "tbody", "tfoot"}:
                sections.append((tag, [row for row in child if _local(row) == "tr"]))
            elif tag == "tr":
                sections.append(("tbody", [child]))
        if not sections:
            return ""
        spans = any(
            _span(cell, "colspan") > 1 or _span(cell, "rowspan") > 1
            for _, rows in sections
            for row in rows
            for cell in row
            if _local(cell) in _CELL_TAGS
        )
        return self._html_table(sections) if spans else self._pipe_table(sections)

    def _cell(self, cell: Any, *, html: bool) -> str:
        paragraphs = [
            self._inline(child, html=html).strip() for child in cell if _local(child) == "p"
        ]
        text = "<br>".join(part for part in paragraphs if part) if paragraphs else ""
        if not text:
            text = self._inline(cell, html=html)
        text = text.replace("  \n", "<br>")
        text = " ".join(text.split())
        text = _REPEATED_BREAKS.sub("<br>", text)
        return text if html else text.replace("|", r"\|")

    def _pipe_table(self, sections: list[tuple[str, list[Any]]]) -> str:
        head: list[str] = []
        body: list[list[str]] = []
        for tag, rows in sections:
            for row in rows:
                cells = [
                    self._cell(cell, html=False) for cell in row if _local(cell) in _CELL_TAGS
                ]
                if not cells:
                    continue
                header_row = tag == "thead" or all(
                    _local(cell) == "th" for cell in row if _local(cell) in _CELL_TAGS
                )
                if not head and not body and header_row:
                    head = cells
                else:
                    body.append(cells)
        if not head and not body:
            return ""
        width = max([len(head), *(len(row) for row in body)])
        head = head + [""] * (width - len(head))
        lines = [
            "| " + " | ".join(head) + " |",
            "| " + " | ".join(["---"] * width) + " |",
        ]
        lines.extend("| " + " | ".join(row + [""] * (width - len(row))) + " |" for row in body)
        return "\n".join(lines)

    def _html_table(self, sections: list[tuple[str, list[Any]]]) -> str:
        lines = ["<table>"]
        for tag, rows in sections:
            if not rows:
                continue
            lines.append(f"<{tag}>")
            for row in rows:
                lines.append("<tr>")
                for cell in row:
                    name = _local(cell)
                    if name not in _CELL_TAGS:
                        continue
                    attrs = "".join(
                        f' {attr}="{_span(cell, attr)}"'
                        for attr in ("colspan", "rowspan")
                        if _span(cell, attr) > 1
                    )
                    lines.append(f"<{name}{attrs}>{self._cell(cell, html=True)}</{name}>")
                lines.append("</tr>")
            lines.append(f"</{tag}>")
        lines.append("</table>")
        return "\n".join(lines)

    # --------------------------------------------------------------- footnotes

    def _footnote_ref(self, node: Any) -> str:
        ident = _safe_id(node.get("id") or "") if node.get("id") else self._unique_id("fn")
        self._footnotes.setdefault(ident, node)
        return f"[^{ident}]"

    def _unique_id(self, prefix: str) -> str:
        index = len(self._used_ids) + 1
        while f"{prefix}{index}" in self._used_ids:
            index += 1
        ident = f"{prefix}{index}"
        self._used_ids.add(ident)
        return ident

    def _footnote_definitions(self) -> list[str]:
        blocks: list[str] = []
        for ident, node in self._footnotes.items():
            paragraphs = [self._inline(child).strip() for child in node if _local(child) == "p"]
            body = " ".join(part for part in paragraphs if part)
            if not body:
                body = self._inline_children_text(node, skip={"label"})
            if body:
                blocks.append(f"[^{ident}]: {body}")
        return blocks

    def _inline_children_text(self, node: Any, *, skip: set[str]) -> str:
        parts = [
            self._inline(child).strip() for child in node if _local(child) not in skip
        ]
        return " ".join(part for part in parts if part)

    # -------------------------------------------------------------- references

    def _ref_list(self, node: Any, level: int) -> list[str]:
        blocks: list[str] = []
        for child in node:
            if _local(child) == "title":
                blocks.extend(self._heading(child, level))
        lines: list[str] = []
        for ref in node:
            if _local(ref) != "ref":
                continue
            label = self._child_text(ref, "label")
            ident = (ref.get("id") or "").strip()
            anchor = f'<a id="{ident}"></a>' if ident and ident in self._targets else ""
            content = self._citation(ref)
            prefix = f"{label}. " if label.isdigit() else "- "
            lines.append(f"{prefix}{anchor}{content}".rstrip())
        if lines:
            blocks.append("\n".join(lines))
        return blocks

    def _citation(self, node: Any) -> str:
        pieces: list[str] = []
        if node.text and node.text.strip():
            pieces.append(self._text(node.text, html=False).strip())
        for child in node:
            tag = _local(child)
            if tag in _MATH_SKIP or tag == "label":
                pass
            elif tag == "pub-id" and (child.get("pub-id-type") or "") == "doi":
                doi = " ".join(_node_text(child).split())
                if doi:
                    pieces.append(f"[{doi}](https://doi.org/{doi})")
            else:
                inner = (
                    self._citation(child) if len(child) else self._inline_child(child, html=False)
                )
                inner = inner.strip()
                if inner:
                    if tag in _PERIOD_AFTER and not inner.endswith((".", "!", "?", ":", ",")):
                        inner += "."
                    elif tag in _COMMA_AFTER:
                        inner += ","
                    pieces.append(inner)
            if child.tail and child.tail.strip():
                pieces.append(self._text(child.tail, html=False).strip())
        return " ".join(pieces)


def _fence(value: str) -> str:
    return r"\{" if value == "{" else r"\}" if value == "}" else value


def to_markdown(root: Any) -> str:
    """Convert a parsed JATS ``article`` element into Markdown."""
    _collect_cdn_paths(root)
    return _Writer(root).convert()
