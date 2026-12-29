"""Dual output rendering: Rich for humans, stable JSON envelopes for machines."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import typer
from rich.console import Console
from rich.errors import StyleSyntaxError
from rich.style import Style
from rich.table import Table

from paper_tools.cli.context import GlobalOpts
from paper_tools.core.config import OutputConfig
from paper_tools.core.errors import ConfigError, PaperToolsError
from paper_tools.core.fields import all_field_names, parse_field_paths, project_field_paths
from paper_tools.core.models import (
    SCHEMA_VERSION,
    DownloadedFullText,
    ExtractedFullText,
    FullText,
    FullTextLinks,
    Paper,
    SearchPage,
)

console = Console()
err_console = Console(stderr=True)


def _tokens(value: str | list[str]) -> list[str]:
    items = [value] if isinstance(value, str) else list(value)
    return [item.strip() for item in items]


def _pick(tokens: list[str], index: int) -> str:
    """One token stripes every other row; several tokens cycle row by row."""
    if not tokens:
        return ""
    if len(tokens) == 1:
        return tokens[0] if index % 2 else ""
    return tokens[index % len(tokens)]


def _compose(color: str, background: str) -> str:
    return " ".join(part for part in (color, f"on {background}" if background else "") if part)


def _validate(tokens: list[str], keys: str, background: bool) -> None:
    for token in tokens:
        if not token:
            continue
        try:
            Style.parse(f"on {token}" if background else token)
        except StyleSyntaxError as exc:
            raise ConfigError(f"Invalid {keys} ({token!r}): {exc}") from exc


def header_style(output: OutputConfig) -> str | None:
    """Header style from config; None keeps rich's default bold header."""
    color = output.table_header_color.strip()
    background = output.table_header_background.strip()
    _validate([color], "output.table_header_color", background=False)
    _validate([background], "output.table_header_background", background=True)
    style = _compose(color, background)
    return f"bold {style}" if style else None


def row_style(output: OutputConfig, index: int) -> str | None:
    """Row style for a zero-based row index; None leaves the row untouched."""
    colors = _tokens(output.table_row_color)
    backgrounds = _tokens(output.table_row_background)
    _validate(colors, "output.table_row_color", background=False)
    _validate(backgrounds, "output.table_row_background", background=True)
    return _compose(_pick(colors, index), _pick(backgrounds, index)) or None


def success_envelope(command: str, data: Any, warnings: list[str]) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "command": command,
        "data": data,
        "warnings": warnings,
    }


def error_envelope(exc: PaperToolsError) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "error": {"code": exc.code, "message": exc.message, "details": exc.details},
    }


def emit_json(payload: dict[str, Any]) -> None:
    typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


def emit_ndjson(payloads: list[dict[str, Any]]) -> None:
    for payload in payloads:
        typer.echo(json.dumps(payload, ensure_ascii=False, default=str))


def emit_error_json(exc: PaperToolsError) -> None:
    typer.echo(json.dumps(error_envelope(exc), ensure_ascii=False, default=str), err=True)


@contextmanager
def error_guard(opts: GlobalOpts, command: str) -> Iterator[None]:
    """Map PaperToolsError to structured output + exit code; keep stdout JSON-pure."""
    try:
        yield
    except PaperToolsError as exc:
        if opts.json_output:
            emit_error_json(exc)
        else:
            err_console.print(f"[bold red]{exc.code}[/bold red]: {exc.message}")
            for key, value in exc.details.items():
                err_console.print(f"  {key}: {value}")
        raise typer.Exit(exc.exit_code) from exc


def output_fields_help(default_fields: Sequence[str]) -> str:
    default = ",".join(default_fields) or "all"
    return (
        "Comma-separated Paper field paths; use 'identifiers.doi' for objects and "
        "'authors[].name' for arrays; 'all' returns every field and requires full enrichment "
        f"(default: {default})."
    )


def resolve_output_fields(explicit: str | None, configured: Sequence[str]) -> list[str] | None:
    fields = (
        [field.strip() for field in explicit.split(",") if field.strip()]
        if explicit is not None
        else [field.strip() for field in configured if field.strip()]
    )
    if not fields or any(field.lower() == "all" for field in fields):
        return None
    parse_field_paths(fields)
    return fields


def enrichment_fields(fields: Sequence[str] | None) -> list[str]:
    return all_field_names() if fields is None else list(fields)


def filter_fields(data: dict[str, Any], fields: Sequence[str]) -> dict[str, Any]:
    return project_field_paths(data, list(fields))


def _truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def render_search_page(page: SearchPage, output: OutputConfig) -> None:
    table = Table(
        title=f"Results from {page.source} (total: {page.total})",
        header_style=header_style(output),
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Year", justify="right")
    table.add_column("Title", overflow="fold")
    table.add_column("Journal", max_width=25)
    table.add_column("DOI", overflow="fold")
    table.add_column("OA")
    for i, paper in enumerate(page.items, 1):
        table.add_row(
            str(i),
            str(paper.year or ""),
            paper.title,
            _truncate(paper.journal or "", 25),
            paper.identifiers.get("doi", ""),
            paper.oa_status,
            style=row_style(output, i - 1),
        )
    console.print(table)
    if page.next_cursor:
        console.print(f"next cursor: {page.next_cursor}")


def render_paper(paper: Paper) -> None:
    console.print(f"[bold]{paper.title}[/bold]")
    if paper.authors:
        console.print(", ".join(a.name for a in paper.authors))
    meta = [str(paper.year or ""), paper.journal or "", paper.publication_type or ""]
    console.print(" | ".join(part for part in meta if part))
    for kind, value in paper.identifiers.items():
        console.print(f"{kind}: {value}")
    console.print(
        f"OA: {paper.oa_status}" + (f" | license: {paper.license}" if paper.license else "")
    )
    if paper.publisher_url:
        console.print(f"publisher: {paper.publisher_url}")
    if paper.abstract:
        console.print(f"\n{paper.abstract}")
    if paper.sources:
        console.print(f"\n[dim]sources: {', '.join(paper.sources)}[/dim]")


def render_fulltext(result: FullText) -> None:
    console.print(f"[green]OK[/green] {result.format} -> {result.path}")
    console.print(f"  source: {result.source_url} (via {result.downloader})")
    if result.extractor:
        console.print(f"  extracted from {result.extracted_from} by {result.extractor}")


def render_fulltext_links(result: FullTextLinks, output: OutputConfig) -> None:
    console.print(f"[bold]{result.paper.title or 'Full-text candidates'}[/bold]")
    if not result.candidates:
        console.print("No full-text candidates found.")
        return
    table = Table(header_style=header_style(output))
    table.add_column("Format")
    table.add_column("URL")
    table.add_column("Locators")
    table.add_column("Downloaders")
    table.add_column("License")
    for index, candidate in enumerate(result.candidates):
        table.add_row(
            candidate.format,
            candidate.url,
            ", ".join(candidate.locator),
            ", ".join(candidate.downloaders),
            candidate.license or "",
            style=row_style(output, index),
        )
    console.print(table)


def render_downloaded_fulltext(result: DownloadedFullText) -> None:
    console.print(f"[green]OK[/green] {result.format} -> {result.path}")
    console.print(f"  source: {result.source_url} (via {result.downloader})")


def render_extracted_fulltext(result: ExtractedFullText) -> None:
    console.print(f"[green]OK[/green] {result.format} -> {result.path}")
    console.print(f"  source: {result.source_path} ({result.source_format})")
    console.print(f"  extractor: {result.extractor}")


def render_inventory(groups: dict[str, list[dict[str, Any]]], output: OutputConfig) -> None:
    for role, entries in groups.items():
        table = Table(title=role, header_style=header_style(output))
        table.add_column("Name", style="bold")
        table.add_column("Version")
        table.add_column("Description")
        table.add_column("Attributes")
        for index, entry in enumerate(entries):
            attrs = ", ".join(
                f"{key}={','.join(entry[key])}"
                for key in ("id_kinds", "formats", "source_formats")
                if key in entry
            )
            table.add_row(
                entry["name"],
                entry["version"],
                entry["description"],
                attrs,
                style=row_style(output, index),
            )
        console.print(table)


def show_warnings(warnings: list[str], opts: GlobalOpts) -> None:
    if opts.quiet or opts.json_output:
        return
    for warning in warnings:
        err_console.print(f"[yellow]warning[/yellow]: {warning}")
