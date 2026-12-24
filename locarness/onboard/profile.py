"""ONBOARD-1 unit 1, the profile (D-107, owner R-268): what the project says it is and how it is checked.

The planner's goals start from the project's essence, so the initial run records it from deterministic places: the
manifest's name and description (Cargo.toml, pyproject.toml, package.json), the README's title and lead paragraph, the
entry points the manifest declares, the documentation files, and the command that runs the project's tests, which is
what an item's acceptance check will call. Nothing here is interpreted; a missing piece stays None and is listed as such.
"""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .shape import Shape

LEAD_CHARS = 300


@dataclass(frozen=True)
class Profile:
    name: str | None
    description: str | None
    readme_title: str | None
    readme_lead: str | None
    entry_points: tuple[str, ...]
    test_command: str | None  # ONBOARD-1 unit 1: the acceptance command the planner's items start from
    docs: tuple[str, ...]  # README and the markdown under docs/


def _toml(root: Path, name: str) -> dict:
    try:
        return tomllib.loads((root / name).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}


def _cargo(root: Path) -> tuple[dict, tuple[str, ...], str | None]:
    data = _toml(root, "Cargo.toml")
    if not data:
        return {}, (), None
    bins = tuple(b.get("name", "") for b in data.get("bin", []) if b.get("name"))
    return data.get("package", {}), bins, "cargo test"


def _pyproject(root: Path, shape: Shape) -> tuple[dict, tuple[str, ...], str | None]:
    data = _toml(root, "pyproject.toml")
    if not data and "python" not in shape.languages:
        return {}, (), None
    project = data.get("project", {})
    scripts = tuple(project.get("scripts", {}).keys())
    uses_pytest = "pytest" in (root / "pyproject.toml").read_text(encoding="utf-8") if (root / "pyproject.toml").is_file() else False
    tests = shape.test_dirs[0] if shape.test_dirs else "tests"
    cmd = "python3 -m pytest -q" if uses_pytest else f"python3 -m unittest discover -s {tests} -t ."
    return project, scripts, cmd


def _package_json(root: Path) -> tuple[dict, tuple[str, ...], str | None]:
    try:
        data = json.loads((root / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return {}, (), None
    bins = data.get("bin", {})
    entries = tuple(bins.keys()) if isinstance(bins, dict) else ((data.get("name", ""),) if bins else ())
    return data, entries, ("npm test" if data.get("scripts", {}).get("test") else None)


def readme_title_and_lead(text: str) -> tuple[str | None, str | None]:
    """The first `# ` heading and the first prose paragraph after it (badges, images and tables are skipped)."""
    title, lead, para = None, None, []
    for line in text.splitlines() + [""]:
        if title is None:
            if line.startswith("# "):
                title = line[2:].strip()
            continue
        if line.strip() and not line.lstrip().startswith(("<", "!", "[", "|", "#", "```")):
            para.append(line.strip())
        elif para:
            lead = " ".join(para)[:LEAD_CHARS]
            break
        else:
            para = []
    return title, lead


def project_profile(root: Path, shape: Shape) -> Profile:
    manifest, entries, cmd = {}, (), None
    for reader in (_cargo, _package_json):
        manifest, entries, cmd = reader(root)
        if manifest:
            break
    if not manifest:
        manifest, entries, cmd = _pyproject(root, shape)
    readme = next((f for f in shape.files if f.lower() in ("readme.md", "readme.rst", "readme.txt", "readme")), None)
    title, lead = readme_title_and_lead((root / readme).read_text(errors="replace", encoding="utf-8")) if readme else (None, None)
    docs = tuple(f for f in shape.files if f.lower().endswith(".md") and (f.startswith("docs/") or f == readme))
    return Profile(manifest.get("name"), manifest.get("description"), title, lead, entries, cmd, docs)


def profile_lines(profile: Profile) -> list[str]:
    return [f"project: {profile.name or profile.readme_title or 'unnamed'}; description: {profile.description or profile.readme_lead or 'none found'}",
            f"entry points: {', '.join(profile.entry_points) or 'none declared'}; test command: {profile.test_command or 'none detected'}",
            f"docs: {len(profile.docs)} file(s)" + (f", e.g. {profile.docs[0]}" if profile.docs else "")]


__all__ = ["LEAD_CHARS", "Profile", "profile_lines", "project_profile", "readme_title_and_lead"]
