"""Bundled agent skill: install / update / uninstall into agent skill directories."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from paper_tools import __version__
from paper_tools.core.errors import UsageError

DEFAULT_SKILL_NAME = "paper-tools"
MANIFEST_NAME = ".paper-tools-skill.json"
_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def agent_skill_dirs() -> dict[str, Path]:
    """Known user-level skill roots, keyed by agent name (extend here)."""
    home = Path.home()
    return {"agents": home / ".agents" / "skills"}


def bundled_skill_dir() -> Path:
    """Locate the skill shipped in the wheel, falling back to the repo checkout."""
    packaged = Path(str(files("paper_tools") / "_skill" / DEFAULT_SKILL_NAME))
    if (packaged / "SKILL.md").is_file():
        return packaged
    repo = Path(__file__).resolve().parents[3] / "skills" / DEFAULT_SKILL_NAME
    if (repo / "SKILL.md").is_file():
        return repo
    raise UsageError("Bundled skill files not found; reinstall paper-tools-cli.")


def validate_name(name: str) -> str:
    if not _NAME_RE.fullmatch(name):
        raise UsageError(
            f"Invalid skill name {name!r}; use letters, digits, dot, underscore, or hyphen."
        )
    return name


@dataclass(frozen=True)
class Target:
    agent: str | None
    root: Path

    @property
    def label(self) -> str:
        return self.agent or str(self.root)


def is_detected(root: Path) -> bool:
    """A root counts as present when it or its parent directory exists."""
    return root.is_dir() or root.parent.is_dir()


def skill_files(source: Path, name: str) -> dict[str, bytes]:
    """Read the bundled skill, rewriting the SKILL.md frontmatter name when renamed."""
    contents: dict[str, bytes] = {}
    for path in sorted(source.rglob("*")):
        if not path.is_file() or path.name == MANIFEST_NAME:
            continue
        relative = path.relative_to(source).as_posix()
        data = path.read_bytes()
        if relative == "SKILL.md" and name != DEFAULT_SKILL_NAME:
            data = _rewrite_frontmatter_name(data.decode("utf-8"), name).encode("utf-8")
        contents[relative] = data
    return contents


def _rewrite_frontmatter_name(text: str, name: str) -> str:
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end == -1:
        return text
    head, tail = text[:end], text[end:]
    return re.sub(r"(?m)^name:.*$", f"name: {name}", head, count=1) + tail


def _hashes(contents: dict[str, bytes]) -> dict[str, str]:
    return {rel: hashlib.sha256(data).hexdigest() for rel, data in contents.items()}


def _manifest(name: str, hashes: dict[str, str]) -> dict[str, Any]:
    return {"name": name, "tool_version": __version__, "files": hashes}


def _read_manifest(dest: Path) -> dict[str, Any] | None:
    manifest_path = dest / MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    files_map = manifest.get("files") if isinstance(manifest, dict) else None
    return manifest if isinstance(files_map, dict) else None


def _disk_hashes(dest: Path) -> dict[str, str]:
    return {
        path.relative_to(dest).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(dest.rglob("*"))
        if path.is_file() and path.name != MANIFEST_NAME
    }


def status(dest: Path, expected: dict[str, str]) -> str:
    """Report ``missing`` / ``installed`` / ``outdated`` / ``modified`` / ``foreign``."""
    if not dest.exists():
        return "missing"
    manifest = _read_manifest(dest)
    if manifest is None:
        return "foreign"
    if _disk_hashes(dest) != manifest["files"]:
        return "modified"
    return "installed" if manifest["files"] == expected else "outdated"


def _write(dest: Path, contents: dict[str, bytes], name: str) -> int:
    if dest.exists():
        shutil.rmtree(dest)
    for relative, data in contents.items():
        path = dest / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = _manifest(name, _hashes(contents))
    (dest / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(contents)


def install(targets: list[Target], *, name: str, force: bool = False) -> list[dict[str, Any]]:
    contents = skill_files(bundled_skill_dir(), name)
    expected = _hashes(contents)
    actions: list[dict[str, Any]] = []
    for target in targets:
        dest = target.root / name
        state = status(dest, expected)
        if state != "missing" and not force:
            hint = {
                "foreign": "use --name to install under another name",
                "modified": "pass --force to replace the modified copy",
            }.get(state, "run `paper-tools-cli skill update`")
            raise UsageError(f"{dest} already exists ({state}); {hint}, or pass --force.")
        target.root.mkdir(parents=True, exist_ok=True)
        count = _write(dest, contents, name)
        actions.append(
            {
                "agent": target.agent,
                "root": str(target.root),
                "path": str(dest),
                "action": "installed",
                "files": count,
            }
        )
    return actions


def update(targets: list[Target], *, name: str, force: bool = False) -> list[dict[str, Any]]:
    contents = skill_files(bundled_skill_dir(), name)
    expected = _hashes(contents)
    actions: list[dict[str, Any]] = []
    for target in targets:
        dest = target.root / name
        state = status(dest, expected)
        if state == "missing":
            raise UsageError(f"{dest} is not installed; run `paper-tools-cli skill install`.")
        if state in {"foreign", "modified"} and not force:
            raise UsageError(
                f"{dest} was not installed by paper-tools or was modified since; "
                "pass --force to replace it."
            )
        if state == "installed":
            actions.append(
                {
                    "agent": target.agent,
                    "root": str(target.root),
                    "path": str(dest),
                    "action": "unchanged",
                    "files": len(expected),
                }
            )
            continue
        count = _write(dest, contents, name)
        actions.append(
            {
                "agent": target.agent,
                "root": str(target.root),
                "path": str(dest),
                "action": "updated",
                "files": count,
            }
        )
    return actions


def _changed_files(dest: Path, manifest_files: dict[str, str]) -> list[str]:
    disk = _disk_hashes(dest)
    names = sorted(set(disk) | set(manifest_files))
    return [name for name in names if disk.get(name) != manifest_files.get(name)]


def uninstall(targets: list[Target], *, name: str, force: bool = False) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    for target in targets:
        dest = target.root / name
        manifest = _read_manifest(dest)
        if manifest is None:
            if not dest.exists():
                actions.append(
                    {
                        "agent": target.agent,
                        "root": str(target.root),
                        "path": str(dest),
                        "action": "missing",
                        "files": 0,
                    }
                )
                continue
            if not force:
                raise UsageError(f"{dest} was not installed by paper-tools; refusing to delete it.")
            shutil.rmtree(dest)
            actions.append(
                {
                    "agent": target.agent,
                    "root": str(target.root),
                    "path": str(dest),
                    "action": "removed",
                    "files": 0,
                }
            )
            continue
        changed = _changed_files(dest, manifest["files"])
        if changed and not force:
            raise UsageError(
                f"{dest} contains files that were added or modified after install "
                f"({', '.join(changed)}); pass --force to delete them."
            )
        shutil.rmtree(dest)
        actions.append(
            {
                "agent": target.agent,
                "root": str(target.root),
                "path": str(dest),
                "action": "removed",
                "files": len(manifest["files"]),
            }
        )
    return actions


def describe(targets: list[Target], *, name: str) -> list[dict[str, Any]]:
    expected = _hashes(skill_files(bundled_skill_dir(), name))
    rows: list[dict[str, Any]] = []
    for target in targets:
        dest = target.root / name
        rows.append(
            {
                "agent": target.agent,
                "root": str(target.root),
                "path": str(dest),
                "detected": is_detected(target.root),
                "status": status(dest, expected),
            }
        )
    return rows
