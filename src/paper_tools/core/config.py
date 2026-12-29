"""Configuration: TOML file < environment variables < CLI options.

Every key is settable from the environment as ``PAPER_TOOLS_<SECTION>__<KEY>``
(case-insensitive), e.g. ``PAPER_TOOLS_GENERAL__TIMEOUT`` or
``PAPER_TOOLS_MCP__MAX_CHARS``. Plugin options use
``PAPER_TOOLS_PLUGINS__<NAME>__<OPTION>``. Values are parsed as TOML literals
and fall back to plain strings; unknown sections or keys raise ``ConfigError``.
"""

from __future__ import annotations

import contextlib
import os
import tomllib
from pathlib import Path
from typing import Any, get_args, get_origin

import platformdirs
import tomli_w
from pydantic import BaseModel, Field, ValidationError

from paper_tools.core.errors import ConfigError, UsageError
from paper_tools.core.models import ArtifactFormat

_ENV_PREFIX = "PAPER_TOOLS_"
_SECRET_HINTS = ("key", "token", "secret")
_DEFAULT_FORMAT_PRIORITY: list[ArtifactFormat] = ["pdf", "xml", "text"]


class GeneralConfig(BaseModel):
    default_source: str = "pubmed"
    timeout: float = 30.0
    mailto: str | None = None


class FetchConfig(BaseModel):
    format_priority: list[ArtifactFormat] = Field(
        default_factory=lambda: list(_DEFAULT_FORMAT_PRIORITY)
    )
    output: str | None = None
    locators: list[str] = Field(default_factory=list)  # empty = all registered locators


class MetadataConfig(BaseModel):
    enrich_priority: list[str] = Field(
        default_factory=lambda: [
            "pubmed",
            "europepmc",
            "crossref",
            "openalex",
            "semantic_scholar",
            "unpaywall",
        ]
    )


class OutputConfig(BaseModel):
    search_fields: list[str] = Field(
        default_factory=lambda: ["title", "identifiers.doi", "year", "cited_by_count", "abstract"]
    )
    get_fields: list[str] = Field(
        default_factory=lambda: [
            "title",
            "identifiers.doi",
            "year",
            "cited_by_count",
            "journal",
            "oa_status",
            "abstract",
        ]
    )
    table_header_color: str = ""
    table_header_background: str = ""
    table_row_color: str | list[str] = ""
    table_row_background: str | list[str] = ""


class McpConfig(BaseModel):
    """Defaults for MCP-only tool options that have no CLI counterpart."""

    include_text: bool = False
    max_chars: int = Field(default=20000, ge=1)


class AppConfig(BaseModel):
    general: GeneralConfig = Field(default_factory=GeneralConfig)
    fetch: FetchConfig = Field(default_factory=FetchConfig)
    metadata: MetadataConfig = Field(default_factory=MetadataConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    mcp: McpConfig = Field(default_factory=McpConfig)
    plugins: dict[str, dict[str, Any]] = Field(default_factory=dict)

    def plugin_config(self, name: str) -> dict[str, Any]:
        return self.plugins.get(name, {})


_SECTIONS: dict[str, type[BaseModel]] = {
    "general": GeneralConfig,
    "fetch": FetchConfig,
    "metadata": MetadataConfig,
    "output": OutputConfig,
    "mcp": McpConfig,
}
_PLUGIN_SECTION = "plugins"
_SECTION_NAMES = ", ".join([*_SECTIONS, _PLUGIN_SECTION])


def default_config_path() -> Path:
    return Path(platformdirs.user_config_dir("paper-tools", appauthor=False)) / "config.toml"


def _env_config_path() -> Path | None:
    """Read ``PAPER_TOOLS_CONFIG`` case-insensitively."""
    target = f"{_ENV_PREFIX}CONFIG"
    for env_key, value in os.environ.items():
        if env_key.upper() == target:
            return Path(value)
    return None


def load_config(path: Path | None = None) -> AppConfig:
    env_path = _env_config_path()
    config_path = path or (env_path if env_path else default_config_path())
    data: dict[str, Any] = {}
    if config_path.exists():
        try:
            data = tomllib.loads(config_path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"Invalid TOML in {config_path}: {exc}") from exc
    try:
        config = AppConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"Invalid configuration in {config_path}: {exc}") from exc
    _apply_env(config)
    return config


def _parse_env_value(raw: str) -> Any:
    """Parse an env value as a TOML literal, falling back to the raw string."""
    with contextlib.suppress(tomllib.TOMLDecodeError):
        return tomllib.loads(f"value = {raw}")["value"]
    return raw


def _accepts_list(annotation: Any) -> bool:
    """True for ``list[...]`` and unions such as ``str | list[str]``."""
    if get_origin(annotation) is list:
        return True
    return any(get_origin(arg) is list for arg in get_args(annotation))


def _apply_env(config: AppConfig) -> None:
    """Overlay ``PAPER_TOOLS_<SECTION>__<KEY>`` variables onto the loaded config.

    Args:
        config: Configuration to mutate in place.

    Raises:
        ConfigError: If a variable is malformed, names an unknown section or key,
            or carries a value the section model rejects.
    """
    for env_key, raw in os.environ.items():
        if not env_key.upper().startswith(_ENV_PREFIX):
            continue
        rest = env_key[len(_ENV_PREFIX) :].lower()
        if rest == "config":
            continue
        section, separator, key = rest.partition("__")
        if not separator or not section or not key:
            raise ConfigError(
                f"Invalid environment variable {env_key}; expected "
                f"{_ENV_PREFIX}<SECTION>__<KEY> (sections: {_SECTION_NAMES})."
            )
        value = _parse_env_value(raw)
        if section == _PLUGIN_SECTION:
            plugin, plugin_separator, option = key.partition("__")
            if not plugin_separator or not plugin or not option:
                raise ConfigError(
                    f"Invalid environment variable {env_key}; expected "
                    f"{_ENV_PREFIX}PLUGINS__<NAME>__<OPTION>."
                )
            config.plugins.setdefault(plugin, {})[option] = value
            continue
        model = _SECTIONS.get(section)
        if model is None:
            raise ConfigError(
                f"Unknown config section {section!r} in {env_key}; "
                f"expected one of {_SECTION_NAMES}."
            )
        if key not in model.model_fields:
            raise ConfigError(
                f"Unknown config key {section}.{key} in {env_key}; "
                f"expected one of {', '.join(model.model_fields)}."
            )
        field = model.model_fields[key]
        if isinstance(value, str) and _accepts_list(field.annotation):
            value = [item.strip() for item in value.split(",") if item.strip()]
        try:
            updated = model.model_validate({**getattr(config, section).model_dump(), key: value})
        except ValidationError as exc:
            raise ConfigError(f"Invalid value for {env_key}: {exc}") from exc
        setattr(config, section, updated)


def config_path_for_write(path: Path | None = None) -> Path:
    env_path = _env_config_path()
    return path or (env_path if env_path else default_config_path())


def set_config_value(key: str, raw_value: str, path: Path | None = None) -> Path:
    """Set a dotted key in the TOML file (env overrides are not written)."""
    parts = key.split(".")
    roots = {"general", "fetch", "metadata", "output", "mcp", "plugins"}
    if parts[0] not in roots or len(parts) < 2:
        raise UsageError(
            f"Invalid config key {key!r}; expected general.*, fetch.*, metadata.*, "
            "output.*, mcp.*, plugins.*.*"
        )
    config_path = config_path_for_write(path)
    data: dict[str, Any] = {}
    if config_path.exists():
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    value: Any = raw_value
    with contextlib.suppress(tomllib.TOMLDecodeError):
        value = tomllib.loads(f"value = {raw_value}")["value"]
    node = data
    for part in parts[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            raise UsageError(f"Config key {key!r} conflicts with a non-table value.")
        node = child
    node[parts[-1]] = value
    try:
        AppConfig.model_validate(data)
    except ValidationError as exc:
        raise UsageError(f"Invalid value for {key!r}: {exc}") from exc
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(tomli_w.dumps(data), encoding="utf-8")
    return config_path


def mask_secrets(data: dict[str, Any]) -> dict[str, Any]:
    masked: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            masked[key] = mask_secrets(value)
        elif any(hint in key.lower() for hint in _SECRET_HINTS):
            masked[key] = "***"
        else:
            masked[key] = value
    return masked
