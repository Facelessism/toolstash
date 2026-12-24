"""Generate COMMANDS.md from the validated Toolstash command definitions."""

from collections import defaultdict
from pathlib import Path

from command_registry import ROOT, load_commands

OUTPUT_FILE = ROOT / "COMMANDS.md"


def render_command(command: dict) -> list[str]:
    return [
        f"### `{command['name']}`",
        "",
        command["description"],
        "",
        "**Usage**",
        "",
        "```bash",
        command["usage"],
        "```",
        "",
    ]


def generate() -> None:
    commands = load_commands()
    by_script: dict[str, list[dict]] = defaultdict(list)
    client_commands: list[dict] = []

    for command in commands.values():
        if command["execution"] == "client":
            client_commands.append(command)
        else:
            by_script[command["script"]].append(command)

    lines = [
        "# Toolstash Command Reference",
        "",
        "This reference is generated from the JSON definitions in `commands/`.",
        "Do not edit it manually. Regenerate it with `python3 generate.py`.",
        "",
    ]

    if client_commands:
        lines.extend(["## Browser-side commands", ""])
        for command in sorted(client_commands, key=lambda item: item["name"].casefold()):
            lines.extend(render_command(command))

    for script in sorted(by_script):
        lines.extend([f"## `{script}`", ""])
        for command in sorted(by_script[script], key=lambda item: item["name"].casefold()):
            lines.extend(render_command(command))

    OUTPUT_FILE.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(
        f"Generated COMMANDS.md ({len(by_script)} server scripts, "
        f"{len(commands)} commands)."
    )


if __name__ == "__main__":
    try:
        generate()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}") from exc

