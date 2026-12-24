"""Unpaywall plugin tests with respx replay (offline, deterministic)."""

from __future__ import annotations

import httpx
import pytest
import respx

from paper_tools.core.errors import ConfigError
from paper_tools.core.models import Paper
from paper_tools.core.plugins import PluginContext
from paper_tools.core.services import Services
from paper_tools.plugins.pmc_oa import IDCONV, S3_BASE
from paper_tools.plugins.unpaywall import API_BASE, UnpaywallLocator, UnpaywallMetadata

DOI_URL = API_BASE + "10.1234/abc"

OA_PAYLOAD = {
    "is_oa": True,
    "oa_status": "gold",
    "doi_url": "https://doi.org/10.1234/abc",
    "title": "A test paper",
    "year": 2024,
    "journal_name": "Test Journal",
    "genre": "journal-article",
    "z_authors": [{"raw_author_name": "First Author"}, {"raw_author_name": "Second Author"}],
    "best_oa_location": {
        "url_for_pdf": "https://pub.org/paper.pdf",
        "url_for_landing_page": "https://pub.org/paper",
        "url": "https://pub.org/paper.pdf",
        "license": "cc-by",
    },
    "oa_locations": [
        {
            "url_for_pdf": "https://pub.org/paper.pdf",
            "url_for_landing_page": "https://pub.org/paper",
            "url": "https://pub.org/paper.pdf",
            "license": "cc-by",
        },
        {"url": "https://repo.org/handle/123", "license": None},
    ],
}


@pytest.fixture
def unpaywall_ctx(plugin_ctx: PluginContext) -> PluginContext:
    plugin_ctx.config.plugins["unpaywall"] = {"email": "test@example.org"}
    return plugin_ctx


@respx.mock
def test_locator_candidates(unpaywall_ctx: PluginContext) -> None:
    respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=OA_PAYLOAD))
    candidates = UnpaywallLocator(unpaywall_ctx).resolve(Paper(identifiers={"doi": "10.1234/abc"}))
    assert candidates[0].url == "https://pub.org/paper.pdf"
    assert candidates[0].format == "pdf"
    assert candidates[0].locator == ["unpaywall"]
    assert candidates[0].license == "cc-by"
    urls = {(c.url, c.format) for c in candidates}
    assert ("https://pub.org/paper", "landing") in urls
    assert ("https://repo.org/handle/123", "landing") in urls
    # best location is not duplicated
    assert sum(c.url == "https://pub.org/paper.pdf" for c in candidates) == 1


@respx.mock
def test_enrich_oa_status(unpaywall_ctx: PluginContext) -> None:
    respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=OA_PAYLOAD))
    paper = UnpaywallMetadata(unpaywall_ctx).enrich(Paper(identifiers={"doi": "10.1234/abc"}))
    assert paper.oa_status == "gold"
    assert paper.license == "cc-by"
    assert paper.publisher_url == "https://doi.org/10.1234/abc"
    assert paper.title == "A test paper"
    assert paper.year == 2024
    assert paper.journal == "Test Journal"
    assert paper.publication_type == "journal-article"
    assert [author.name for author in paper.authors] == ["First Author", "Second Author"]


@respx.mock
def test_only_source_enrich_accepts_partial_metadata(
    services: Services, unpaywall_ctx: PluginContext
) -> None:
    respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=OA_PAYLOAD))
    services.registry.register("metadata", UnpaywallMetadata(unpaywall_ctx))
    paper, warnings = services.metadata.enrich(
        Paper(identifiers={"doi": "10.1234/abc"}), only_source="unpaywall"
    )
    assert paper.title == "A test paper"
    assert paper.oa_status == "gold"
    assert paper.sources == ["unpaywall"]
    assert warnings == []


@respx.mock
def test_locator_resolves_pmc_repository_copy(unpaywall_ctx: PluginContext) -> None:
    payload = {
        **OA_PAYLOAD,
        "oa_locations": [
            OA_PAYLOAD["best_oa_location"],
            {
                "host_type": "repository",
                "pmh_id": "oai:pubmedcentral.nih.gov:123",
                "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC123/",
                "url_for_landing_page": "https://pmc.ncbi.nlm.nih.gov/articles/PMC123/",
                "url_for_pdf": None,
                "license": "cc-by-nc-nd",
            },
        ],
    }
    respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=payload))
    respx.get(IDCONV).mock(
        return_value=httpx.Response(
            200,
            json={
                "records": [
                    {
                        "pmcid": "PMC123",
                        "versions": [{"pmcid": "PMC123.1", "current": True}],
                    }
                ]
            },
        )
    )
    respx.get(f"{S3_BASE}/PMC123.1/PMC123.1.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "license_code": "cc-by-nc-nd",
                "pdf_url": "s3://pmc-oa-opendata/PMC123.1/PMC123.1.pdf?md5=pdf-md5",
                "xml_url": "s3://pmc-oa-opendata/PMC123.1/PMC123.1.xml?md5=xml-md5",
            },
        )
    )
    candidates = UnpaywallLocator(unpaywall_ctx).resolve(Paper(identifiers={"doi": "10.1234/abc"}))
    urls = {(candidate.url, candidate.format, tuple(candidate.locator)) for candidate in candidates}
    assert ("https://pub.org/paper.pdf", "pdf", ("unpaywall",)) in urls
    assert (
        f"{S3_BASE}/PMC123.1/PMC123.1.pdf?md5=pdf-md5",
        "pdf",
        ("pmc_oa", "unpaywall"),
    ) in urls
    assert (
        f"{S3_BASE}/PMC123.1/PMC123.1.xml?md5=xml-md5",
        "xml",
        ("pmc_oa", "unpaywall"),
    ) in urls


@respx.mock
def test_pmc_lookup_failure_keeps_unpaywall_candidates(unpaywall_ctx: PluginContext) -> None:
    payload = {
        **OA_PAYLOAD,
        "oa_locations": [
            OA_PAYLOAD["best_oa_location"],
            {"pmh_id": "oai:pubmedcentral.nih.gov:123", "url": "https://repo.org/123"},
        ],
    }
    respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=payload))
    respx.get(IDCONV).mock(return_value=httpx.Response(500))
    candidates = UnpaywallLocator(unpaywall_ctx).resolve(Paper(identifiers={"doi": "10.1234/abc"}))
    assert any(candidate.url == "https://pub.org/paper.pdf" for candidate in candidates)


@respx.mock
def test_closed_no_candidates(unpaywall_ctx: PluginContext) -> None:
    respx.get(DOI_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "is_oa": False,
                "oa_status": "closed",
                "best_oa_location": None,
                "oa_locations": [],
            },
        )
    )
    stub = Paper(identifiers={"doi": "10.1234/abc"})
    assert UnpaywallLocator(unpaywall_ctx).resolve(stub) == []
    assert UnpaywallMetadata(unpaywall_ctx).enrich(stub).oa_status == "closed"


def test_missing_email_raises_config_error(plugin_ctx: PluginContext) -> None:
    stub = Paper(identifiers={"doi": "10.1234/abc"})
    with pytest.raises(ConfigError) as exc_info:
        UnpaywallLocator(plugin_ctx).resolve(stub)
    assert exc_info.value.exit_code == 5
    with pytest.raises(ConfigError):
        UnpaywallMetadata(plugin_ctx).enrich(stub)


@respx.mock
def test_email_falls_back_to_mailto(plugin_ctx: PluginContext) -> None:
    plugin_ctx.config.general.mailto = "fallback@example.org"
    route = respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=OA_PAYLOAD))
    UnpaywallLocator(plugin_ctx).resolve(Paper(identifiers={"doi": "10.1234/abc"}))
    assert route.calls.last.request.url.params["email"] == "fallback@example.org"


@respx.mock
def test_plugin_email_wins_over_mailto(unpaywall_ctx: PluginContext) -> None:
    unpaywall_ctx.config.general.mailto = "fallback@example.org"
    route = respx.get(DOI_URL).mock(return_value=httpx.Response(200, json=OA_PAYLOAD))
    UnpaywallMetadata(unpaywall_ctx).enrich(Paper(identifiers={"doi": "10.1234/abc"}))
    assert route.calls.last.request.url.params["email"] == "test@example.org"


def test_no_doi_returns_empty(plugin_ctx: PluginContext) -> None:
    assert UnpaywallLocator(plugin_ctx).resolve(Paper(identifiers={"pmid": "1"})) == []
