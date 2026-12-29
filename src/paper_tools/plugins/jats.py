"""JATS XML -> plain text or Markdown extractor (built-in, no extra dependencies)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import DefusedXMLParser
from defusedxml.ElementTree import fromstring as safe_xml_fromstring

from paper_tools.core.errors import UpstreamError
from paper_tools.core.plugins import PluginContext, PluginMeta
from paper_tools.plugins.jats_markdown import to_markdown

_BLOCK_TAGS = {"title", "p"}


def _parse_with_instructions(data: bytes) -> Any:
    """Parse JATS keeping processing instructions (PMC CDN image paths)."""
    parser = DefusedXMLParser(target=ET.TreeBuilder(insert_pis=True))
    parser.feed(data)
    return parser.close()


def _local_tag(node: Any) -> str:
    tag = node.tag
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _node_text(node: Any) -> str:
    return " ".join("".join(node.itertext()).split())


def _blocks(element: Any) -> list[str]:
    """Collect title/paragraph text in document order."""
    out: list[str] = []
    for node in element.iter():
        if _local_tag(node) in _BLOCK_TAGS:
            text = _node_text(node)
            if text:
                out.append(text)
    return out


def _plain_text(root: Any) -> str:
    parts: list[str] = []
    title = root.find(".//article-meta/title-group/article-title")
    if title is not None and (title_text := _node_text(title)):
        parts.append(title_text)
    for abstract in root.findall(".//article-meta/abstract"):
        parts.extend(_blocks(abstract))
    body = root.find(".//body")
    if body is not None:
        parts.extend(_blocks(body))
    return "\n\n".join(part for part in parts if part)


class JatsExtractor:
    meta = PluginMeta(
        name="jats", version="0.3.0", description="JATS XML to plain text or Markdown"
    )
    source_formats = frozenset({"xml"})

    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx

    def extract(self, data: bytes, *, source_format: str, output_format: str = "text") -> str:
        try:
            if output_format == "markdown":
                root = _parse_with_instructions(data)
                text = to_markdown(root)
            else:
                text = _plain_text(safe_xml_fromstring(data))
        except (ET.ParseError, DefusedXmlException) as exc:
            raise UpstreamError("Cannot parse JATS XML") from exc
        if not text.strip():
            raise UpstreamError("No extractable text in JATS XML")
        return text
