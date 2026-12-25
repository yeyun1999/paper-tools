"""skill subcommands: install / update / uninstall / list."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from paper_tools import __version__
from paper_tools.cli import render
from paper_tools.core import skill
from paper_tools.core.errors import UsageError

skill_app = typer.Typer(no_args_is_help=True, help="Manage the bundled paper-tools agent skill.")

_AGENTS = ", ".join(sorted(skill.agent_skill_dirs())) or "(none)"
_AGENT_HELP = f"Agent skill root to target (repeatable). Available: {_AGENTS}."
_DIR_HELP = "Explicit skill root directory (repeatable); bypasses the built-in agent list."
_NAME_HELP = (
    f"Skill and directory name (default: {skill.DEFAULT_SKILL_NAME}); "
    "use it when that name is already taken by another skill."
)
_FORCE_HELP = "Overwrite or delete content that paper-tools did not install."


def _targets(
    agents: list[str] | None,
    directories: list[Path] | None,
    *,
    require_detected: bool = True,
) -> list[skill.Target]:
    known = skill.agent_skill_dirs()
    if agents or directories:
        targets: list[skill.Target] = []
        for agent in agents or []:
            if agent not in known:
                raise UsageError(f"Unknown agent {agent!r}; available: {_AGENTS}.")
            targets.append(skill.Target(agent=agent, root=known[agent]))
        for directory in directories or []:
            targets.append(skill.Target(agent=None, root=directory))
        return targets
    targets = [skill.Target(agent=name, root=root) for name, root in known.items()]
    if require_detected:
        targets = [target for target in targets if skill.is_detected(target.root)]
        if not targets:
            raise UsageError("No agent skill directory detected; pass --agent or --dir.")
    return targets


def _emit(opts: Any, command: str, data: dict[str, Any], lines: list[str]) -> None:
    if opts.json_output:
        render.emit_json(render.success_envelope(command, data, []))
    elif not opts.quiet:
        for line in lines:
            typer.echo(line)


@skill_app.command("install")
def install(
    ctx: typer.Context,
    agent: Annotated[list[str] | None, typer.Option("--agent", help=_AGENT_HELP)] = None,
    directory: Annotated[list[Path] | None, typer.Option("--dir", help=_DIR_HELP)] = None,
    name: Annotated[str, typer.Option("--name", help=_NAME_HELP)] = skill.DEFAULT_SKILL_NAME,
    force: Annotated[bool, typer.Option("--force", help=_FORCE_HELP)] = False,
) -> None:
    """Install the bundled skill into agent skill directories."""
    opts = ctx.obj
    with render.error_guard(opts, "skill install"):
        actions = skill.install(
            _targets(agent, directory), name=skill.validate_name(name), force=force
        )
        _emit(
            opts,
            "skill install",
            {"name": name, "actions": actions},
            [f"installed {name} -> {item['path']} ({item['files']} files)" for item in actions],
        )


@skill_app.command("update")
def update(
    ctx: typer.Context,
    agent: Annotated[list[str] | None, typer.Option("--agent", help=_AGENT_HELP)] = None,
    directory: Annotated[list[Path] | None, typer.Option("--dir", help=_DIR_HELP)] = None,
    name: Annotated[str, typer.Option("--name", help=_NAME_HELP)] = skill.DEFAULT_SKILL_NAME,
    force: Annotated[bool, typer.Option("--force", help=_FORCE_HELP)] = False,
) -> None:
    """Refresh installed copies of the bundled skill."""
    opts = ctx.obj
    with render.error_guard(opts, "skill update"):
        actions = skill.update(
            _targets(agent, directory), name=skill.validate_name(name), force=force
        )
        _emit(
            opts,
            "skill update",
            {"name": name, "actions": actions},
            [f"{item['action']} {name} -> {item['path']}" for item in actions],
        )


@skill_app.command("uninstall")
def uninstall(
    ctx: typer.Context,
    agent: Annotated[list[str] | None, typer.Option("--agent", help=_AGENT_HELP)] = None,
    directory: Annotated[list[Path] | None, typer.Option("--dir", help=_DIR_HELP)] = None,
    name: Annotated[str, typer.Option("--name", help=_NAME_HELP)] = skill.DEFAULT_SKILL_NAME,
    force: Annotated[bool, typer.Option("--force", help=_FORCE_HELP)] = False,
) -> None:
    """Remove copies of the bundled skill that paper-tools installed."""
    opts = ctx.obj
    with render.error_guard(opts, "skill uninstall"):
        actions = skill.uninstall(
            _targets(agent, directory), name=skill.validate_name(name), force=force
        )
        _emit(
            opts,
            "skill uninstall",
            {"name": name, "actions": actions},
            [f"{item['action']} {name} -> {item['path']}" for item in actions],
        )


@skill_app.command("list")
def list_targets(
    ctx: typer.Context,
    agent: Annotated[list[str] | None, typer.Option("--agent", help=_AGENT_HELP)] = None,
    directory: Annotated[list[Path] | None, typer.Option("--dir", help=_DIR_HELP)] = None,
    name: Annotated[str, typer.Option("--name", help=_NAME_HELP)] = skill.DEFAULT_SKILL_NAME,
) -> None:
    """Show bundled skill version and install status for each target."""
    opts = ctx.obj
    with render.error_guard(opts, "skill list"):
        rows = skill.describe(
            _targets(agent, directory, require_detected=False), name=skill.validate_name(name)
        )
        data = {"name": name, "tool_version": __version__, "targets": rows}
        lines = [f"bundled {name} from paper-tools {__version__}"]
        lines += [
            f"{row['status']:<10} {row['path']}"
            + ("" if row["detected"] else "  (root not detected)")
            for row in rows
        ]
        _emit(opts, "skill list", data, lines)


def register(app: typer.Typer) -> None:
    app.add_typer(skill_app, name="skill")
