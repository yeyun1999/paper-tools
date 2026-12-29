"""MCP server tests: tool contracts via fake plugins + real stdio roundtrip."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from paper_tools import mcp_server
from paper_tools.cli import context, render
from tests.conftest import make_services


def _payload(result: Any) -> dict[str, Any]:
    if result.structured_content is not None:
        return dict(result.structured_content)
    return dict(json.loads(result.content[0].text))


def _call(server: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    async def run() -> Any:
        return await server.call_tool(name, arguments)

    result = asyncio.run(run())
    assert not result.is_error
    return _payload(result)


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    services = make_services(tmp_path)
    monkeypatch.setattr(context, "build_services", lambda opts: services)
    return mcp_server.build_server()


def test_tools_registered(server: Any) -> None:
    async def run() -> list[str]:
        return [t.name for t in await server.list_tools()]

    assert asyncio.run(run()) == [
        "search_papers",
        "get_paper_metadata",
        "locate_fulltext_link",
        "fetch_fulltext",
        "list_sources",
    ]


def test_tool_input_schemas(server: Any) -> None:
    """Freeze the MCP tool input contract (same semantics as the CLI flags)."""

    async def run() -> dict[str, Any]:
        return {t.name: t for t in await server.list_tools()}

    tools = asyncio.run(run())
    search_props = tools["search_papers"].input_schema["properties"]
    assert {
        "query",
        "source",
        "limit",
        "cursor",
        "author",
        "journal",
        "year_from",
        "year_to",
        "oa_only",
        "raw",
        "enrich",
        "fields",
    } <= set(search_props)
    assert "fields" in tools["get_paper_metadata"].input_schema["properties"]
    assert tools["get_paper_metadata"].input_schema["required"] == ["identifier"]
    locate_schema = tools["locate_fulltext_link"].input_schema
    assert locate_schema["required"] == ["identifier"]
    assert {"format", "locator"} <= set(locate_schema["properties"])
    assert not {"output", "downloader", "extractor"} & set(locate_schema["properties"])
    fetch_schema = tools["fetch_fulltext"].input_schema
    assert fetch_schema["required"] == ["identifier"]
    assert {
        "format",
        "output",
        "locator",
        "downloader",
        "extractor",
        "include_text",
        "max_chars",
        "start",
    } <= set(fetch_schema["properties"])
    assert "out_dir" not in fetch_schema["properties"]
    assert not tools["list_sources"].input_schema.get("properties")


def test_param_descriptions_mirror_cli_help(server: Any) -> None:
    """Plugin params must list available names and resolved config defaults, like --help."""

    async def run() -> dict[str, Any]:
        return {t.name: t for t in await server.list_tools()}

    tools = asyncio.run(run())

    def desc(tool: str, prop: str) -> str:
        return tools[tool].input_schema["properties"][prop]["description"]

    assert "default: fake" in desc("search_papers", "source")
    assert "Available: fake" in desc("search_papers", "source")
    assert "Available: fake, fake2" in desc("get_paper_metadata", "source")
    assert "default: all" in desc("locate_fulltext_link", "locator")
    assert "Available: fake" in desc("locate_fulltext_link", "locator")
    assert "landing pages" in desc("locate_fulltext_link", "format")
    assert "default: all" in desc("fetch_fulltext", "locator")
    assert "Available: fake" in desc("fetch_fulltext", "locator")
    assert "Available: fake_dl" in desc("fetch_fulltext", "downloader")
    assert "Available: fake_ext" in desc("fetch_fulltext", "extractor")
    assert "default: safe article title in the current directory" in desc(
        "fetch_fulltext", "output"
    )
    assert "duplicate default title gets an ID suffix" in desc("fetch_fulltext", "output")
    assert "infer" in desc("fetch_fulltext", "format")
    assert "default: title,identifiers.doi,year,cited_by_count,abstract" in desc(
        "search_papers", "fields"
    )
    assert "default: title,identifiers.doi,year,cited_by_count,journal,oa_status,abstract" in desc(
        "get_paper_metadata", "fields"
    )
    assert "authors[].name" in desc("search_papers", "fields")
    assert "Default: False" in desc("fetch_fulltext", "include_text")
    assert "mcp.include_text" in desc("fetch_fulltext", "include_text")
    assert "Default: 20000" in desc("fetch_fulltext", "max_chars")
    assert "mcp.max_chars" in desc("fetch_fulltext", "max_chars")


def test_search_papers_success(server: Any) -> None:
    payload = _call(server, "search_papers", {"query": "CRISPR", "limit": 2})
    assert payload["schema_version"] == render.SCHEMA_VERSION
    assert payload["command"] == "search"
    assert len(payload["data"]["items"]) == 2
    assert payload["data"]["items"][0]["identifiers"]["doi"] == "10.1000/fake1"
    assert set(payload["data"]["items"][0]) == {
        "title",
        "identifiers",
        "year",
        "cited_by_count",
        "abstract",
    }


def test_search_papers_fields_all_and_override(server: Any) -> None:
    payload = _call(server, "search_papers", {"query": "CRISPR", "fields": "all"})
    assert payload["data"]["items"][0]["identifiers"]["pmid"] == "111"
    projected = _call(server, "search_papers", {"query": "CRISPR", "fields": "title"})
    assert set(projected["data"]["items"][0]) == {"title"}


def test_search_papers_invalid_query_returns_error_envelope(server: Any) -> None:
    payload = _call(server, "search_papers", {"query": "x", "raw": "native"})
    assert payload["error"]["code"] == "USAGE"


def test_search_papers_multi_source(server: Any) -> None:
    payload = _call(server, "search_papers", {"query": "CRISPR", "source": "fake,fake"})
    assert len(payload["data"]["items"]) == 2  # same source twice -> deduped
    assert payload["data"]["source"] == "fake,fake"
    all_payload = _call(server, "search_papers", {"query": "CRISPR", "source": "all"})
    assert len(all_payload["data"]["items"]) == 2
    assert all_payload["data"]["source"] == "fake"


def test_get_paper_metadata_enriches(server: Any) -> None:
    payload = _call(
        server, "get_paper_metadata", {"identifier": "doi:10.1000/fake1", "fields": "all"}
    )
    data = payload["data"]
    assert data["abstract"] == "An abstract about base editing."
    assert data["identifiers"]["pmcid"] == "PMC999"
    assert "fake" in data["sources"]


def test_output_config_fields_apply_to_mcp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    services = make_services(tmp_path)
    services.config.output.search_fields = ["title"]
    services.config.output.get_fields = ["year"]
    monkeypatch.setattr(context, "build_services", lambda opts: services)
    server = mcp_server.build_server()
    searched = _call(server, "search_papers", {"query": "CRISPR"})
    assert set(searched["data"]["items"][0]) == {"title"}
    fetched = _call(server, "get_paper_metadata", {"identifier": "doi:10.1000/fake1"})
    assert set(fetched["data"]) == {"year"}


def test_get_paper_metadata_invalid_container_path_returns_error(server: Any) -> None:
    payload = _call(
        server, "get_paper_metadata", {"identifier": "doi:10.1000/fake1", "fields": "authors.name"}
    )
    assert payload["error"]["code"] == "USAGE"


def test_get_paper_metadata_nested_projection(server: Any) -> None:
    payload = _call(
        server,
        "get_paper_metadata",
        {"identifier": "doi:10.1000/fake1", "fields": "authors[].name"},
    )
    assert payload["data"] == {"authors": [{"name": "Zhang San"}]}


def test_get_paper_metadata_default_and_explicit_fields(server: Any) -> None:
    payload = _call(server, "get_paper_metadata", {"identifier": "doi:10.1000/fake1"})
    assert set(payload["data"]) == {
        "title",
        "identifiers",
        "year",
        "cited_by_count",
        "journal",
        "oa_status",
        "abstract",
    }
    projected = _call(
        server, "get_paper_metadata", {"identifier": "doi:10.1000/fake1", "fields": "title,year"}
    )
    assert set(projected["data"]) == {"title", "year"}


def test_locate_fulltext_link_returns_ranked_candidates(server: Any) -> None:
    payload = _call(server, "locate_fulltext_link", {"identifier": "doi:10.1000/fake1"})
    assert payload["command"] == "locate"
    assert payload["data"]["paper"]["title"] == "CRISPR base editing review"
    candidates = payload["data"]["candidates"]
    assert [item["format"] for item in candidates] == ["pdf", "xml", "landing"]
    assert candidates[0]["downloaders"] == ["fake_dl"]
    assert candidates[0]["locator"] == ["fake"]


def test_locate_fulltext_link_format_filter(server: Any) -> None:
    payload = _call(
        server, "locate_fulltext_link", {"identifier": "doi:10.1000/fake1", "format": "text"}
    )
    assert [item["format"] for item in payload["data"]["candidates"]] == ["xml", "pdf"]


def test_locate_fulltext_link_locator_list(server: Any) -> None:
    payload = _call(
        server,
        "locate_fulltext_link",
        {"identifier": "doi:10.1000/fake1", "format": "pdf", "locator": "fake"},
    )
    assert payload["data"]["candidates"][0]["url"] == "https://example.org/paper.pdf"


def test_locate_fulltext_link_invalid_format(server: Any) -> None:
    payload = _call(
        server, "locate_fulltext_link", {"identifier": "doi:10.1000/fake1", "format": "docx"}
    )
    assert payload["error"]["code"] == "USAGE"


def test_fetch_fulltext_pdf(server: Any, tmp_path: Path) -> None:
    output = tmp_path / "custom.pdf"
    payload = _call(
        server,
        "fetch_fulltext",
        {"identifier": "doi:10.1000/fake1", "output": str(output)},
    )
    path = Path(payload["data"]["path"])
    assert path == output
    assert path.read_bytes().startswith(b"%PDF")
    assert payload["data"]["format"] == "pdf"


def test_fetch_fulltext_default_title(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    payload = _call(server, "fetch_fulltext", {"identifier": "doi:10.1000/fake1"})
    assert Path(payload["data"]["path"]) == Path("CRISPR_base_editing_review.md")
    assert (tmp_path / "CRISPR_base_editing_review.md").exists()
    assert payload["data"]["format"] == "markdown"
    assert payload["data"]["extractor"] == "fake_ext"


def test_fetch_fulltext_default_format_is_markdown_with_include_text(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    data = _call(
        server, "fetch_fulltext", {"identifier": "doi:10.1000/fake1", "include_text": True}
    )["data"]
    assert data["format"] == "markdown"
    assert data["text"].startswith("EXTRACTED[")


def test_fetch_fulltext_configured_output_extension_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = make_services(tmp_path)
    services.config.fetch.output = str(tmp_path / "configured.pdf")
    monkeypatch.setattr(context, "build_services", lambda opts: services)
    server = mcp_server.build_server()
    data = _call(server, "fetch_fulltext", {"identifier": "doi:10.1000/fake1"})["data"]
    assert data["format"] == "pdf"
    assert Path(data["path"]) == tmp_path / "configured.pdf"


def test_fetch_fulltext_text_provenance(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "output": str(tmp_path / "paper.txt"),
        },
    )
    data = payload["data"]
    assert data["extractor"] == "fake_ext"
    assert data["extracted_from"] in {"pdf", "xml"}
    assert Path(data["path"]).read_text(encoding="utf-8").startswith("EXTRACTED[")


def test_fetch_fulltext_omits_text_by_default(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {"identifier": "doi:10.1000/fake1", "output": str(tmp_path / "paper.txt")},
    )
    assert not {"text", "text_length", "text_returned_length", "text_range"} & set(payload["data"])


def test_fetch_fulltext_include_text_returns_body(server: Any, tmp_path: Path) -> None:
    output = tmp_path / "paper.txt"
    payload = _call(
        server,
        "fetch_fulltext",
        {"identifier": "doi:10.1000/fake1", "output": str(output), "include_text": True},
    )
    data = payload["data"]
    body = output.read_text(encoding="utf-8")
    assert data["text"] == body
    assert data["text_length"] == len(body)
    assert data["text_returned_length"] == len(body)
    assert data["text_range"] == {"start": 0, "end": len(body)}


def test_fetch_fulltext_include_text_window(server: Any, tmp_path: Path) -> None:
    output = tmp_path / "paper.txt"
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "output": str(output),
            "include_text": True,
            "start": 10,
            "max_chars": 5,
        },
    )
    data = payload["data"]
    body = output.read_text(encoding="utf-8")
    assert data["text"] == body[10:15]
    assert data["text_length"] == len(body)
    assert data["text_returned_length"] == 5
    assert data["text_range"] == {"start": 10, "end": 15}


def test_fetch_fulltext_include_text_start_past_end(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "output": str(tmp_path / "paper.txt"),
            "include_text": True,
            "start": 10_000,
        },
    )
    data = payload["data"]
    assert data["text"] == ""
    assert data["text_returned_length"] == 0
    assert data["text_range"] == {"start": 10_000, "end": 10_000}
    assert data["text_length"] > 0


def test_fetch_fulltext_include_text_rejects_pdf(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "format": "pdf",
            "output": str(tmp_path / "paper.pdf"),
            "include_text": True,
        },
    )
    assert payload["error"]["code"] == "USAGE"


def test_fetch_fulltext_include_text_rejects_inferred_pdf(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "output": str(tmp_path / "paper.pdf"),
            "include_text": True,
        },
    )
    assert payload["error"]["code"] == "USAGE"


def test_fetch_fulltext_text_defaults_from_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = make_services(tmp_path)
    services.config.mcp.include_text = True
    services.config.mcp.max_chars = 5
    monkeypatch.setattr(context, "build_services", lambda opts: services)
    server = mcp_server.build_server()
    output = tmp_path / "paper.txt"
    data = _call(
        server, "fetch_fulltext", {"identifier": "doi:10.1000/fake1", "output": str(output)}
    )["data"]
    body = output.read_text(encoding="utf-8")
    assert data["text"] == body[:5]
    assert data["text_length"] == len(body)
    assert data["text_returned_length"] == 5
    assert data["text_range"] == {"start": 0, "end": 5}

    explicit = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "output": str(tmp_path / "other.txt"),
            "include_text": False,
        },
    )["data"]
    assert "text" not in explicit


def test_fetch_fulltext_locator_list(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "format": "pdf",
            "output": str(tmp_path / "paper.pdf"),
            "locator": "fake",
        },
    )
    assert payload["data"]["source_url"] == "https://example.org/paper.pdf"


def test_fetch_fulltext_locator_all(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "format": "pdf",
            "output": str(tmp_path / "paper.pdf"),
            "locator": "all",
        },
    )
    assert payload["data"]["source_url"] == "https://example.org/paper.pdf"


def test_fetch_fulltext_closed_returns_error_envelope(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/closed",
            "format": "pdf",
            "output": str(tmp_path / "paper.pdf"),
        },
    )
    assert payload["error"]["code"] == "FULLTEXT_UNAVAILABLE"


def test_fetch_fulltext_invalid_format(server: Any) -> None:
    payload = _call(server, "fetch_fulltext", {"identifier": "doi:10.1000/fake1", "format": "docx"})
    assert payload["error"]["code"] == "USAGE"


def test_fetch_fulltext_format_output_mismatch(server: Any, tmp_path: Path) -> None:
    payload = _call(
        server,
        "fetch_fulltext",
        {
            "identifier": "doi:10.1000/fake1",
            "format": "text",
            "output": str(tmp_path / "paper.pdf"),
        },
    )
    assert payload["error"]["code"] == "USAGE"


def test_list_sources_roles(server: Any) -> None:
    payload = _call(server, "list_sources", {})
    data = payload["data"]
    assert set(data) == {"searcher", "metadata", "locator", "downloader", "extractor"}
    assert any(entry["name"] == "fake" for entry in data["searcher"])


def test_stdio_roundtrip() -> None:
    """Real `paper-tools mcp` subprocess: initialize, list tools, call one."""

    async def roundtrip() -> tuple[set[str], dict[str, Any]]:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-c", "from paper_tools.cli.app import main; main()", "mcp"],
        )
        async with (
            stdio_client(params) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            result = await session.call_tool("list_sources", {})
            assert not result.is_error
            return {t.name for t in tools.tools}, _payload(result)

    names, payload = asyncio.run(asyncio.wait_for(roundtrip(), timeout=90))
    assert names == {
        "search_papers",
        "get_paper_metadata",
        "locate_fulltext_link",
        "fetch_fulltext",
        "list_sources",
    }
    assert payload["schema_version"] == render.SCHEMA_VERSION
    assert "pubmed" in {entry["name"] for entry in payload["data"]["searcher"]}
