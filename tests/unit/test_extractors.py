"""Extractor tests: JATS XML -> text and pdf-inspector PDF -> Markdown text."""

from __future__ import annotations

import pytest

from paper_tools.core.errors import UpstreamError
from paper_tools.core.plugins import PluginContext
from paper_tools.plugins.jats import JatsExtractor
from paper_tools.plugins.pdf_inspector_extractor import PdfInspectorExtractor

JATS_XML = b"""<?xml version="1.0"?>
<article>
  <front>
    <article-meta>
      <title-group>
        <article-title>Base editing <italic>in vivo</italic></article-title>
      </title-group>
      <abstract>
        <p>Background text.</p>
        <p>Results text.</p>
      </abstract>
    </article-meta>
  </front>
  <body>
    <sec><title>Introduction</title><p>Intro paragraph.</p></sec>
    <p>Conclusion.</p>
  </body>
</article>
"""

RICH_JATS_XML = b"""<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink">
  <front>
    <article-meta>
      <title-group>
        <article-title>Base editing <italic>in vivo</italic></article-title>
      </title-group>
      <abstract>
        <title>Abstract</title>
        <p>Background with <bold>bold</bold> and <sup>10</sup>.</p>
      </abstract>
    </article-meta>
  </front>
  <body>
    <sec id="sec1">
      <title>Introduction</title>
      <p>Inline <italic>italic</italic>, <monospace>code</monospace>, H<sub>2</sub>O, link
        <ext-link xlink:href="https://example.org/a b">site</ext-link>, image
        <inline-graphic xlink:href="fig/inline.png" alt-text="inline alt"/>, math
        <inline-formula><tex-math>E = mc^2</tex-math></inline-formula>.</p>
      <p>See <xref ref-type="fig" rid="fig1">Figure 1</xref>,
        <xref ref-type="table" rid="tab1">Table 1</xref>,
        <xref ref-type="bibr" rid="ref1">1</xref>, <xref ref-type="sec" rid="sec2">Results</xref>.
        Note<fn id="fn1"><p>An inline footnote.</p></fn>
        and <xref ref-type="fn" rid="fn2">2</xref>.</p>
      <list list-type="bullet">
        <list-item><label>&#x2022;</label><p>First item</p></list-item>
        <list-item><p>Second item</p>
          <list list-type="order"><list-item><label>1</label><p>Nested one</p></list-item></list>
        </list-item>
      </list>
    </sec>
    <sec id="sec2">
      <title>Results</title>
      <sec><title>Sub section</title><p>Deep text.</p></sec>
      <fig id="fig1">
        <label>Figure 1</label>
        <caption><title>Editing efficiency</title><p>Bars show mean.</p></caption>
        <alternatives>
          <graphic xlink:href="fig1.jpg" content-type="image"/>
          <graphic xlink:href="fig1.gif" content-type="thumb"/>
        </alternatives>
      </fig>
      <table-wrap id="tab1">
        <label>Table 1</label>
        <caption><title>Summary</title></caption>
        <table>
          <thead><tr><th>Gene</th><th>Score</th></tr></thead>
          <tbody><tr><td><italic>AAV</italic></td><td>0.8</td></tr></tbody>
        </table>
      </table-wrap>
      <table-wrap id="tab2">
        <label>Table 2</label>
        <table>
          <tbody>
            <tr><td colspan="2">Merged header</td></tr>
            <tr><td>a</td><td>b</td></tr>
          </tbody>
        </table>
      </table-wrap>
      <disp-formula id="eq1"><label>(1)</label><tex-math>\\frac{a}{b} = c</tex-math></disp-formula>
      <disp-formula id="eq2">
        <mml:math xmlns:mml="http://www.w3.org/1998/Math/MathML">
          <mrow><mfrac><mi>x</mi><mn>2</mn></mfrac><mo>+</mo><msqrt><mi>y</mi></msqrt><mo>=</mo>
            <munder><mo>&#x2211;</mo><mi>i</mi></munder><msub><mi>z</mi><mi>i</mi></msub></mrow>
        </mml:math>
      </disp-formula>
      <preformat>line one
line two</preformat>
      <boxed-text><p>Boxed note.</p></boxed-text>
      <def-list><def-item><term>Term</term><def><p>Definition text.</p></def></def-item></def-list>
    </sec>
  </body>
  <back>
    <fn-group><fn id="fn2"><label>2</label><p>Back footnote.</p></fn></fn-group>
    <ref-list>
      <title>References</title>
      <ref id="ref1"><label>1</label><element-citation>
        <person-group><name><surname>Smith</surname><given-names>J</given-names></name></person-group>
        <article-title>A study</article-title><source>Nature</source><year>2020</year>
        <pub-id pub-id-type="doi">10.1000/xyz</pub-id>
      </element-citation></ref>
    </ref-list>
  </back>
</article>
"""


def minimal_pdf(text: str) -> bytes:
    """Hand-built single-page PDF with real text (valid xref offsets)."""
    stream = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF"
    ).encode()
    return bytes(out)


def test_jats_extract(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(JATS_XML, source_format="xml")
    assert "Base editing in vivo" in text
    assert "Background text." in text
    assert "Results text." in text
    assert "Introduction" in text
    assert "Intro paragraph." in text
    assert "Conclusion." in text
    assert text.index("Introduction") < text.index("Intro paragraph.")


def test_jats_markdown(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        JATS_XML, source_format="xml", output_format="markdown"
    )
    assert "# Base editing *in vivo*" in text
    assert "## Introduction" in text
    assert "Background text." in text
    assert "Intro paragraph." in text
    assert text.index("## Introduction") < text.index("Intro paragraph.")


def test_jats_markdown_inline_formatting(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        RICH_JATS_XML, source_format="xml", output_format="markdown"
    )
    assert "**bold**" in text
    assert "<sup>10</sup>" in text
    assert "*italic*" in text
    assert "`code`" in text
    assert "H<sub>2</sub>O" in text
    assert "[site](<https://example.org/a b>)" in text
    assert "![inline alt](fig/inline.png)" in text
    assert "$E = mc^2$" in text


LABELED_JATS_XML = b"""<?xml version="1.0"?>
<article><body>
  <sec id="S3"><label>3.</label><title>Results</title>
    <sec id="S3.SS1"><label>3.1.</label><title>Isolation</title><p>Text.</p></sec>
  </sec>
  <sec><label>4.</label><p>Unlabeled heading section.</p></sec>
</body></article>
"""


def test_jats_markdown_section_labels(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        LABELED_JATS_XML, source_format="xml", output_format="markdown"
    )
    assert "## 3. Results" in text
    assert "### 3.1. Isolation" in text
    assert "\n\n3.\n\n" not in text
    assert "\n\n3.1.\n\n" not in text
    assert text.startswith("## 3. Results")
    assert "4." in text


CDN_JATS_XML = b"""<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink"><body>
  <fig id="F1">
    <label>FIGURE 1</label>
    <caption><p>Morphology.</p></caption>
    <alternatives>
      <graphic content-type="image" xlink:href="fmicb-16-1715949-g001.jpg">
        <?cloudpmc-path blobs/2a02/12845321/ffdd5c7b5f35/fmicb-16-1715949-g001.jpg?>
        <?cloudpmc-bucket cdn?>
        <alt-text>Long description.</alt-text>
      </graphic>
      <graphic content-type="thumb" xlink:href="fmicb-16-1715949-g001.gif">
        <?cloudpmc-path blobs/2a02/12845321/bf3833d6b781/fmicb-16-1715949-g001.gif?>
        <?cloudpmc-bucket cdn?>
      </graphic>
    </alternatives>
  </fig>
  <fig id="F2">
    <label>FIGURE 2</label>
    <graphic content-type="image" xlink:href="app-only.pdf">
      <?cloudpmc-path 2a02/12845321/f9eb2eb10b1e/app-only.pdf?>
      <?cloudpmc-bucket app?>
    </graphic>
  </fig>
  <fig id="F3">
    <label>FIGURE 3</label>
    <graphic content-type="image" xlink:href="fig3.webp">
      <?image-name fig3.webp?>
      <?image-cloudpmc-urn urn:cdn:blobs/49b4/13894555/b90e60a8bd71/fig3.webp?>
    </graphic>
  </fig>
  <fig id="F4">
    <label>FIGURE 4</label>
    <graphic content-type="image" xlink:href="app-only.webp">
      <?image-cloudpmc-urn urn:app:blobs/49b4/13894555/app-only.webp?>
    </graphic>
  </fig>
</body></article>
"""


def test_jats_markdown_pmc_cdn_images(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        CDN_JATS_XML, source_format="xml", output_format="markdown"
    )
    cdn = "https://cdn.ncbi.nlm.nih.gov/pmc/blobs/2a02/12845321/ffdd5c7b5f35/"
    assert f"![FIGURE 1]({cdn}fmicb-16-1715949-g001.jpg)" in text
    assert "](fmicb-16-1715949-g001.jpg)" not in text
    assert ".gif" not in text
    assert "![FIGURE 2](app-only.pdf)" in text
    assert "cdn.ncbi.nlm.nih.gov/pmc/2a02" not in text
    urn = "https://cdn.ncbi.nlm.nih.gov/pmc/blobs/49b4/13894555/b90e60a8bd71/"
    assert f"![FIGURE 3]({urn}fig3.webp)" in text
    assert "![FIGURE 4](app-only.webp)" in text
    assert "cloudpmc" not in text
    assert "image-name" not in text


def test_jats_markdown_structure(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        RICH_JATS_XML, source_format="xml", output_format="markdown"
    )
    assert "# Base editing *in vivo*" in text
    assert "## Abstract" in text
    assert "## Introduction" in text
    assert "### Sub section" in text
    assert "- First item" in text
    assert "  1. Nested one" in text
    assert "![Figure 1: Editing efficiency](fig1.jpg)" in text
    assert "fig1.gif" not in text
    assert "**Figure 1.** Editing efficiency. Bars show mean." in text
    assert "| Gene | Score |" in text
    assert "| *AAV* | 0.8 |" in text
    assert '<td colspan="2">Merged header</td>' in text
    assert "> Boxed note." in text
    assert "**Term**" in text


def test_jats_markdown_math(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        RICH_JATS_XML, source_format="xml", output_format="markdown"
    )
    assert "$$\n\\frac{a}{b} = c\n$$ (1)" in text
    assert r"\frac{x}{2}+\sqrt{y}=\underset{i}{\sum}{z}_{i}" in text


def test_jats_markdown_mathml_latex_details(plugin_ctx: PluginContext) -> None:
    xml = b"""<?xml version="1.0"?>
<article xmlns:mml="http://www.w3.org/1998/Math/MathML"><body><p><inline-formula>
  <mml:math><mrow><mi>k</mi><mo>&#x2208;</mo><mi>S</mi><mo>,</mo><mtext>1</mtext>
  <mtext>log</mtext></mrow></mml:math>
</inline-formula></p></body></article>
"""
    text = JatsExtractor(plugin_ctx).extract(xml, source_format="xml", output_format="markdown")
    assert "$k\\in S,1\\log$" in text


def test_jats_markdown_links_and_footnotes(plugin_ctx: PluginContext) -> None:
    text = JatsExtractor(plugin_ctx).extract(
        RICH_JATS_XML, source_format="xml", output_format="markdown"
    )
    assert '[Figure 1](#fig1)' in text
    assert '[Table 1](#tab1)' in text
    assert "[1](#ref1)" in text
    assert "[Results](#sec2)" in text
    assert '<a id="fig1"></a>' in text
    assert '<a id="sec2"></a>' in text
    assert "Note[^fn1]" in text
    assert "[^fn1]: An inline footnote." in text
    assert "[^fn2]: Back footnote." in text
    assert "## References" in text
    assert '1. <a id="ref1"></a>Smith, J A study. Nature. 2020.' in text
    assert "[10.1000/xyz](https://doi.org/10.1000/xyz)" in text


def test_jats_empty_raises(plugin_ctx: PluginContext) -> None:
    with pytest.raises(UpstreamError):
        JatsExtractor(plugin_ctx).extract(b"<article/>", source_format="xml")


def test_jats_invalid_xml_raises(plugin_ctx: PluginContext) -> None:
    with pytest.raises(UpstreamError):
        JatsExtractor(plugin_ctx).extract(b"not xml at all", source_format="xml")


def test_pdf_inspector_extract(plugin_ctx: PluginContext) -> None:
    extractor = PdfInspectorExtractor(plugin_ctx)
    text = extractor.extract(minimal_pdf("Hello CRISPR"), source_format="pdf")
    assert "Hello CRISPR" in text


def test_pdf_inspector_markdown(plugin_ctx: PluginContext) -> None:
    extractor = PdfInspectorExtractor(plugin_ctx)
    text = extractor.extract(
        minimal_pdf("Hello CRISPR"), source_format="pdf", output_format="markdown"
    )
    assert "Hello CRISPR" in text


def test_pdf_inspector_invalid_raises(plugin_ctx: PluginContext) -> None:
    with pytest.raises(UpstreamError):
        PdfInspectorExtractor(plugin_ctx).extract(b"not a pdf", source_format="pdf")
