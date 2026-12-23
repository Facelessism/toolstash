"""Shared loading and validation for Toolstash command definitions."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMANDS_DIR = ROOT / "commands"
SCRIPTS_DIR = ROOT / "scripts"
RUNTIMES_BY_SUFFIX = {".py": "python", ".js": "node", ".ts": "tsx"}


def load_commands() -> dict[str, dict]:
    """Load every command definition, failing clearly on invalid entries."""
    if not COMMANDS_DIR.is_dir():
        raise ValueError("commands/ directory does not exist.")
    if not SCRIPTS_DIR.is_dir():
        raise ValueError("scripts/ directory does not exist.")

    commands: dict[str, dict] = {}
    for definition_path in sorted(COMMANDS_DIR.rglob("*.json")):
        relative = definition_path.relative_to(ROOT).as_posix()
        try:
            data = json.loads(definition_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"{relative}: invalid JSON at line {exc.lineno}, column {exc.colno}."
            ) from exc
        except OSError as exc:
            raise ValueError(f"Cannot read {relative}: {exc}") from exc

        if not isinstance(data, dict):
            raise ValueError(f"{relative} must contain a JSON object.")

        name = data.get("name")
        description = data.get("description")
        script = data.get("script")
        runtime = data.get("runtime")
        usage = data.get("usage")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{relative}: missing or invalid command name.")
        name = name.strip()
        if name in commands:
            raise ValueError(f"Duplicate command name: {name!r}.")
        if any(char.isspace() for char in name):
            raise ValueError(f"Command name {name!r} cannot contain whitespace.")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"{relative}: missing description for {name!r}.")
        if not isinstance(script, str) or not script.strip():
            raise ValueError(f"{relative}: missing script path for {name!r}.")
        script_path = Path(script)
        if (
            script_path.is_absolute()
            or ".." in script_path.parts
            or not script_path.parts
            or script_path.parts[0] != "scripts"
        ):
            raise ValueError(f"Invalid script path for {name!r}: {script!r}.")

        resolved = (ROOT / script_path).resolve()
        try:
            resolved.relative_to(SCRIPTS_DIR.resolve())
        except ValueError as exc:
            raise ValueError(f"Script path escapes scripts/: {script!r}.") from exc
        if not resolved.is_file():
            raise ValueError(f"Script for {name!r} does not exist: {script!r}.")

        expected_runtime = RUNTIMES_BY_SUFFIX.get(resolved.suffix.lower())
        if expected_runtime is None:
            raise ValueError(f"Unsupported script extension for {name!r}: {script!r}.")
        if runtime != expected_runtime:
            raise ValueError(
                f"Incorrect runtime for {name!r}: expected {expected_runtime!r}, "
                f"got {runtime!r}."
            )

        if not isinstance(usage, str) or not usage.strip():
            raise ValueError(f"Missing or invalid usage for {name!r}.")
        usage = usage.strip()
        if "\n" in usage or "\r" in usage:
            raise ValueError(f"Usage for {name!r} must be a single line.")
        if not usage.startswith(f"toolstash {name}"):
            raise ValueError(
                f"Usage for {name!r} must start with 'toolstash {name}'."
            )

        category = data.get("category") or definition_path.parent.name
        if not isinstance(category, str) or not category.strip():
            raise ValueError(f"Invalid category for {name!r}.")

        normalized = dict(data)
        normalized.update({
            "name": name,
            "description": description.strip(),
            "script": script_path.as_posix(),
            "runtime": runtime,
            "usage": usage,
            "category": category.strip(),
        })
        commands[name] = normalized

    if not commands:
        raise ValueError("No command definitions found in commands/.")
    return commands
