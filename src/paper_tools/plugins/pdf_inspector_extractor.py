"""PDF -> text or Markdown extractor via pdf-inspector."""

from __future__ import annotations

import pdf_inspector

from paper_tools.core.errors import UpstreamError
from paper_tools.core.plugins import PluginContext, PluginMeta


class PdfInspectorExtractor:
    meta = PluginMeta(
        name="pdf-inspector",
        version="0.2.0",
        description="PDF text extraction via pdf-inspector (text or Markdown)",
    )
    source_formats = frozenset({"pdf"})

    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx

    def extract(self, data: bytes, *, source_format: str, output_format: str = "text") -> str:
        try:
            if output_format == "markdown":
                result = pdf_inspector.process_pdf_bytes(data)
                text = result.markdown or ""
                detail = (
                    f"pdf_type={result.pdf_type}, pages needing OCR: {result.pages_needing_ocr}"
                )
            else:
                text = pdf_inspector.extract_text_bytes(data)
                detail = "scanned/image-only PDF?"
        except ValueError as exc:
            raise UpstreamError("Cannot read PDF for text extraction") from exc
        if not text.strip():
            raise UpstreamError(f"pdf-inspector extracted no text ({detail})")
        return text.strip()
