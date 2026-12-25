"""Unit tests: bundled agent skill install / update / uninstall / list."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from paper_tools.cli import render
from paper_tools.cli.app import app
from paper_tools.core import skill
from paper_tools.core.errors import UsageError


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path / "skills"


def _target(root: Path) -> list[skill.Target]:
    return [skill.Target(agent=None, root=root)]


def test_bundled_skill_contains_entry_point_and_references() -> None:
    source = skill.bundled_skill_dir()
    assert (source / "SKILL.md").is_file()
    assert (source / "references").is_dir()
    assert "paper-tools" in (source / "SKILL.md").read_text(encoding="utf-8")


def test_install_update_uninstall_roundtrip(root: Path) -> None:
    actions = skill.install(_target(root), name=skill.DEFAULT_SKILL_NAME)
    dest = root / skill.DEFAULT_SKILL_NAME
    assert actions[0]["action"] == "installed"
    assert (dest / "SKILL.md").is_file()
    assert (dest / skill.MANIFEST_NAME).is_file()

    expected = skill._hashes(skill.skill_files(skill.bundled_skill_dir(), skill.DEFAULT_SKILL_NAME))
    assert skill.status(dest, expected) == "installed"
    assert skill.status(dest, {}) == "outdated"
    assert skill.update(_target(root), name=skill.DEFAULT_SKILL_NAME)[0]["action"] == "unchanged"

    (dest / "SKILL.md").write_text("tampered\n", encoding="utf-8")
    assert skill.status(dest, expected) == "modified"
    with pytest.raises(UsageError, match="--force"):
        skill.update(_target(root), name=skill.DEFAULT_SKILL_NAME)
    assert (
        skill.update(_target(root), name=skill.DEFAULT_SKILL_NAME, force=True)[0]["action"]
        == "updated"
    )
    assert "paper-tools" in (dest / "SKILL.md").read_text(encoding="utf-8")

    assert skill.uninstall(_target(root), name=skill.DEFAULT_SKILL_NAME)[0]["action"] == "removed"
    assert not dest.exists()


def test_install_refuses_foreign_directory_and_supports_rename(root: Path) -> None:
    foreign = root / skill.DEFAULT_SKILL_NAME
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("someone else's skill\n", encoding="utf-8")

    with pytest.raises(UsageError, match="--name"):
        skill.install(_target(root), name=skill.DEFAULT_SKILL_NAME)

    skill.install(_target(root), name="paper-tools-lit")
    renamed = root / "paper-tools-lit"
    assert "name: paper-tools-lit" in (renamed / "SKILL.md").read_text(encoding="utf-8")
    assert (foreign / "SKILL.md").read_text(encoding="utf-8") == "someone else's skill\n"


def test_install_refuses_existing_copy_unless_forced(root: Path) -> None:
    skill.install(_target(root), name=skill.DEFAULT_SKILL_NAME)
    with pytest.raises(UsageError, match="skill update"):
        skill.install(_target(root), name=skill.DEFAULT_SKILL_NAME)
    assert skill.install(_target(root), name=skill.DEFAULT_SKILL_NAME, force=True)


def test_update_requires_installed_copy(root: Path) -> None:
    with pytest.raises(UsageError, match="skill install"):
        skill.update(_target(root), name=skill.DEFAULT_SKILL_NAME)


def test_uninstall_refuses_foreign_and_extra_files(root: Path) -> None:
    foreign = root / skill.DEFAULT_SKILL_NAME
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("foreign\n", encoding="utf-8")
    with pytest.raises(UsageError, match="refusing to delete"):
        skill.uninstall(_target(root), name=skill.DEFAULT_SKILL_NAME)
    assert foreign.exists()

    skill.install(_target(root), name="mine", force=True)
    (root / "mine" / "notes.md").write_text("user file\n", encoding="utf-8")
    with pytest.raises(UsageError, match=r"notes\.md"):
        skill.uninstall(_target(root), name="mine")
    assert skill.uninstall(_target(root), name="mine", force=True)[0]["action"] == "removed"


def test_invalid_name_rejected() -> None:
    with pytest.raises(UsageError, match="Invalid skill name"):
        skill.validate_name("../escape")


def test_describe_reports_status_and_detection(tmp_path: Path) -> None:
    absent = tmp_path / "nowhere" / "skills"
    assert skill.describe(_target(absent), name=skill.DEFAULT_SKILL_NAME)[0]["detected"] is False

    rows = skill.describe(_target(tmp_path / "skills"), name=skill.DEFAULT_SKILL_NAME)
    assert rows[0]["status"] == "missing"
    assert rows[0]["detected"] is True
    skill.install(_target(tmp_path / "skills"), name=skill.DEFAULT_SKILL_NAME)
    rows = skill.describe(_target(tmp_path / "skills"), name=skill.DEFAULT_SKILL_NAME)
    assert rows[0]["status"] == "installed"


def test_cli_install_list_uninstall(tmp_path: Path) -> None:
    cli = CliRunner()
    target = str(tmp_path / "skills")

    installed = cli.invoke(app, ["skill", "install", "--dir", target, "--json"])
    assert installed.exit_code == 0
    payload = json.loads(installed.stdout)
    assert payload["command"] == "skill install"
    assert payload["schema_version"] == render.SCHEMA_VERSION
    assert payload["data"]["actions"][0]["action"] == "installed"

    listed = cli.invoke(app, ["skill", "list", "--dir", target, "--json"])
    assert json.loads(listed.stdout)["data"]["targets"][0]["status"] == "installed"

    removed = cli.invoke(app, ["skill", "uninstall", "--dir", target, "--json"])
    assert json.loads(removed.stdout)["data"]["actions"][0]["action"] == "removed"


def test_cli_unknown_agent_is_usage_error(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["skill", "install", "--agent", "nope", "--json"])
    assert result.exit_code == 2
