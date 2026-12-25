"""Unit tests: config loading, precedence, env overrides, writing."""

from __future__ import annotations

from pathlib import Path

import pytest

from paper_tools.core.config import (
    load_config,
    mask_secrets,
    set_config_value,
)
from paper_tools.core.errors import ConfigError, UsageError


def test_defaults() -> None:
    config = load_config(Path("/nonexistent/config.toml"))
    assert config.general.default_source == "pubmed"
    assert config.general.timeout == 30.0
    assert config.fetch.output is None
    assert config.output.search_fields == [
        "title",
        "identifiers.doi",
        "year",
        "cited_by_count",
        "abstract",
    ]
    assert config.output.get_fields == [
        "title",
        "identifiers.doi",
        "year",
        "cited_by_count",
        "journal",
        "oa_status",
        "abstract",
    ]
    assert config.mcp.include_text is False
    assert config.mcp.max_chars == 20000


def test_file_loading(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[general]\ndefault_source = "europepmc"\n[plugins.unpaywall]\nemail = "a@b.org"\n',
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.general.default_source == "europepmc"
    assert config.plugin_config("unpaywall")["email"] == "a@b.org"


def test_env_overrides_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[general]\ntimeout = 10\n", encoding="utf-8")
    monkeypatch.setenv("PAPER_TOOLS_GENERAL__TIMEOUT", "99")
    monkeypatch.setenv("PAPER_TOOLS_PLUGINS__SEMANTIC_SCHOLAR__API_KEY", "secret123")
    config = load_config(path)
    assert config.general.timeout == 99.0
    assert config.plugin_config("semantic_scholar")["api_key"] == "secret123"


def test_env_covers_every_section(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_GENERAL__DEFAULT_SOURCE", "europepmc")
    monkeypatch.setenv("PAPER_TOOLS_GENERAL__MAILTO", "me@lab.org")
    monkeypatch.setenv("PAPER_TOOLS_FETCH__OUTPUT", "./papers/latest.pdf")
    monkeypatch.setenv("PAPER_TOOLS_FETCH__LOCATORS", "europepmc, pmc_oa")
    monkeypatch.setenv("PAPER_TOOLS_FETCH__FORMAT_PRIORITY", '["xml", "pdf"]')
    monkeypatch.setenv("PAPER_TOOLS_METADATA__ENRICH_PRIORITY", "pubmed,unpaywall")
    config = load_config(tmp_path / "config.toml")
    assert config.general.default_source == "europepmc"
    assert config.general.mailto == "me@lab.org"
    assert config.fetch.output == "./papers/latest.pdf"
    assert config.fetch.locators == ["europepmc", "pmc_oa"]
    assert config.fetch.format_priority == ["xml", "pdf"]
    assert config.metadata.enrich_priority == ["pubmed", "unpaywall"]


def test_env_names_are_case_insensitive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("Paper_Tools_General__Timeout", "12")
    monkeypatch.setenv("paper_tools_mcp__max_chars", "700")
    config = load_config(tmp_path / "config.toml")
    assert config.general.timeout == 12.0
    assert config.mcp.max_chars == 700


def test_env_config_path_is_case_insensitive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[general]\ndefault_source = "crossref"\n', encoding="utf-8")
    monkeypatch.setenv("paper_tools_config", str(path))
    assert load_config().general.default_source == "crossref"


def test_plugin_env_values_use_toml_literals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PAPER_TOOLS_PLUGINS__BIORXIV__SERVER", "medrxiv")
    monkeypatch.setenv("PAPER_TOOLS_PLUGINS__DEMO__ENABLED", "true")
    monkeypatch.setenv("PAPER_TOOLS_PLUGINS__DEMO__RETRIES", "3")
    config = load_config(tmp_path / "config.toml")
    assert config.plugin_config("biorxiv")["server"] == "medrxiv"
    assert config.plugin_config("demo")["enabled"] is True
    assert config.plugin_config("demo")["retries"] == 3


def test_output_env_overrides_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[output]\nsearch_fields = ["title"]\n', encoding="utf-8")
    monkeypatch.setenv("PAPER_TOOLS_OUTPUT__SEARCH_FIELDS", '["identifiers.doi", "year"]')
    monkeypatch.setenv("PAPER_TOOLS_OUTPUT__GET_FIELDS", "title,abstract")
    config = load_config(path)
    assert config.output.search_fields == ["identifiers.doi", "year"]
    assert config.output.get_fields == ["title", "abstract"]


def test_invalid_output_env_value(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_OUTPUT__SEARCH_FIELDS", "42")
    with pytest.raises(ConfigError, match="Invalid value for PAPER_TOOLS_OUTPUT__SEARCH_FIELDS"):
        load_config(tmp_path / "config.toml")


def test_mcp_file_loading(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[mcp]\ninclude_text = true\nmax_chars = 500\n", encoding="utf-8")
    config = load_config(path)
    assert config.mcp.include_text is True
    assert config.mcp.max_chars == 500


def test_mcp_env_overrides_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[mcp]\ninclude_text = true\nmax_chars = 500\n", encoding="utf-8")
    monkeypatch.setenv("PAPER_TOOLS_MCP__INCLUDE_TEXT", "false")
    monkeypatch.setenv("PAPER_TOOLS_MCP__MAX_CHARS", "1200")
    config = load_config(path)
    assert config.mcp.include_text is False
    assert config.mcp.max_chars == 1200


def test_invalid_mcp_env_value(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_MCP__MAX_CHARS", "abc")
    with pytest.raises(ConfigError, match="Invalid value for PAPER_TOOLS_MCP__MAX_CHARS"):
        load_config(tmp_path / "config.toml")


def test_unknown_key_in_known_section(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_MCP__MAX_CHAR", "500")
    with pytest.raises(ConfigError, match=r"Unknown config key mcp\.max_char"):
        load_config(tmp_path / "config.toml")


def test_unknown_section_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_UNPAYWALL__EMAIL", "me@lab.org")
    with pytest.raises(ConfigError, match="Unknown config section 'unpaywall'"):
        load_config(tmp_path / "config.toml")


def test_legacy_flat_general_env_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PAPER_TOOLS_TIMEOUT", "45")
    with pytest.raises(ConfigError, match="Invalid environment variable PAPER_TOOLS_TIMEOUT"):
        load_config(tmp_path / "config.toml")


def test_plugin_env_requires_option(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_TOOLS_PLUGINS__UNPAYWALL", "x")
    with pytest.raises(ConfigError, match="PAPER_TOOLS_PLUGINS__<NAME>__<OPTION>"):
        load_config(tmp_path / "config.toml")


def test_set_and_reload(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    set_config_value("plugins.unpaywall.email", "me@lab.org", path)
    set_config_value("general.timeout", "45", path)
    set_config_value("output.search_fields", '["title", "identifiers.doi"]', path)
    set_config_value("mcp.include_text", "true", path)
    set_config_value("mcp.max_chars", "800", path)
    config = load_config(path)
    assert config.plugin_config("unpaywall")["email"] == "me@lab.org"
    assert config.general.timeout == 45.0
    assert config.output.search_fields == ["title", "identifiers.doi"]
    assert config.mcp.include_text is True
    assert config.mcp.max_chars == 800


def test_set_invalid_key(tmp_path: Path) -> None:
    with pytest.raises(UsageError):
        set_config_value("bogus.key", "x", tmp_path / "c.toml")


def test_set_invalid_value(tmp_path: Path) -> None:
    with pytest.raises(UsageError):
        set_config_value("general.timeout", "not-a-number", tmp_path / "c.toml")


def test_set_invalid_mcp_value(tmp_path: Path) -> None:
    with pytest.raises(UsageError):
        set_config_value("mcp.max_chars", "0", tmp_path / "c.toml")


def test_mask_secrets() -> None:
    data = {"plugins": {"pubmed": {"api_key": "abc", "tool": "x"}}}
    masked = mask_secrets(data)
    assert masked["plugins"]["pubmed"]["api_key"] == "***"
    assert masked["plugins"]["pubmed"]["tool"] == "x"
