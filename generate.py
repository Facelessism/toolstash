"""Generate COMMANDS.md from Toolstash JSON command definitions."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMANDS_DIR = ROOT / "commands"
OUTPUT_FILE = ROOT / "COMMANDS.md"

SUPPORTED_RUNTIMES = {"python", "node", "tsx"}

CATEGORY_NAMES = {
    "github": "GitHub",
    "web": "Web",
    "developer": "Developer",
    "misc": "Misc",
}


def load_definitions():
    """Load and validate all command definitions."""
    if not COMMANDS_DIR.is_dir():
        raise SystemExit("Error: commands/ directory does not exist.")

    definitions = []
    seen_names = set()

    for path in sorted(COMMANDS_DIR.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SystemExit(
                f"Error in {path.relative_to(ROOT)}: "
                f"Invalid JSON at line {exc.lineno}, column {exc.colno}."
            )
        except OSError as exc:
            raise SystemExit(f"Could not read {path}: {exc}")

        if not isinstance(data, dict):
            raise SystemExit(
                f"Error: {path.relative_to(ROOT)} must contain a JSON object."
            )

        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SystemExit(
                f"Error: Missing or invalid command name in "
                f"{path.relative_to(ROOT)}."
            )

        if name in seen_names:
            raise SystemExit(f"Error: Duplicate command name '{name}'.")

        seen_names.add(name)

        script = data.get("script")
        if not isinstance(script, str) or not script.strip():
            raise SystemExit(
                f"Error: Missing script path for command '{name}'."
            )

        runtime = data.get("runtime")
        if runtime not in SUPPORTED_RUNTIMES:
            raise SystemExit(
                f"Error: Unsupported or missing runtime for '{name}'. "
                f"Expected one of: {', '.join(sorted(SUPPORTED_RUNTIMES))}."
            )

        data["_category"] = data.get("category") or path.parent.name
        data["_definition"] = path.relative_to(ROOT).as_posix()

        definitions.append(data)

    return definitions


def format_list(items, field_name, command_name):
    """Validate and render a list of documentation entries."""
    if items is None:
        return []

    if not isinstance(items, list):
        raise SystemExit(
            f"Error: '{field_name}' for '{command_name}' must be a list."
        )

    result = []

    for item in items:
        if isinstance(item, str):
            result.append(f"- {item}")

        elif isinstance(item, dict):
            name = item.get("name") or item.get("flag") or item.get("syntax")
            description = item.get("description", "")

            if not isinstance(name, str) or not name.strip():
                raise SystemExit(
                    f"Error: Invalid entry in '{field_name}' "
                    f"for '{command_name}'."
                )

            line = f"- `{name}`"
            if description:
                line += f" — {description}"

            if item.get("required") is True:
                line += " (required)"
            elif item.get("required") is False:
                line += " (optional)"

            result.append(line)

        else:
            raise SystemExit(
                f"Error: Invalid entry in '{field_name}' "
                f"for '{command_name}'."
            )

    return result


def render_command(item):
    """Render one command as Markdown."""
    name = item["name"]
    description = item.get("description", "No description provided.")
    usage = item.get("usage")
    script = item["script"]
    runtime = item["runtime"]

    if not isinstance(description, str):
        raise SystemExit(f"Error: Invalid description for '{name}'.")

    if usage is not None and (
        not isinstance(usage, str) or not usage.strip()
    ):
        raise SystemExit(f"Error: Invalid usage for '{name}'.")

    lines = [
        f"### `{name}`",
        "",
        description,
        "",
        "**Usage**",
        "",
    ]

    if usage:
        lines.extend([
            "```bash",
            f"toolstash {usage}",
            "```",
            "",
        ])
    else:
        lines.extend([
            "Not specified. Run `toolstash {name} --help` "
            "to see the available arguments.".format(name=name),
            "",
        ])

    arguments = format_list(
        item.get("arguments"), "arguments", name
    )

    if arguments:
        lines.extend(["**Arguments**", ""])
        lines.extend(arguments)
        lines.append("")

    options = format_list(
        item.get("options"), "options", name
    )

    if options:
        lines.extend(["**Options**", ""])
        lines.extend(options)
        lines.append("")

    examples = item.get("examples", [])

    if not isinstance(examples, list) or not all(
        isinstance(example, str) and example.strip()
        for example in examples
    ):
        raise SystemExit(f"Error: Invalid examples for '{name}'.")

    if examples:
        lines.extend(["**Examples**", "", "```bash"])
        lines.extend(examples)
        lines.extend(["```", ""])

    behavior = item.get("behavior")

    if behavior:
        if not isinstance(behavior, str):
            raise SystemExit(f"Error: Invalid behavior for '{name}'.")

        lines.extend(["**Behaviour**", "", behavior, ""])

    lines.extend([
        f"**Runtime:** `{runtime}`",
        "",
        f"**Script:** `{script}`",
        "",
        f"<details>",
        f"<summary>Command definition</summary>",
        "",
        f"`{item['_definition']}`",
        "",
        "</details>",
        "",
        "---",
        "",
    ])

    return lines


def generate():
    definitions = load_definitions()

    groups = {}

    for item in definitions:
        category = item["_category"]
        groups.setdefault(category, []).append(item)

    lines = [
        "# Toolstash Command Reference",
        "",
        "This document is automatically generated from the JSON "
        "definitions in `commands/`.",
        "",
        "Do not edit this file manually.",
        "",
        "To regenerate:",
        "",
        "```bash",
        "python3 generate.py",
        "```",
        "",
        f"**Total commands:** {len(definitions)}",
        "",
        "## Categories",
        "",
    ]

    for category in sorted(groups):
        display_name = CATEGORY_NAMES.get(
            category.lower(),
            category.replace("-", " ").title()
        )

        lines.append(
            f"- [{display_name}](#{display_name.lower().replace(' ', '-')})"
        )

    lines.append("")

    for category in sorted(groups):
        display_name = CATEGORY_NAMES.get(
            category.lower(),
            category.replace("-", " ").title()
        )

        lines.extend([
            f"## {display_name}",
            "",
        ])

        items = sorted(
            groups[category],
            key=lambda item: item["name"].lower()
        )

        for item in items:
            lines.extend(render_command(item))

    content = "\n".join(lines).rstrip() + "\n"

    OUTPUT_FILE.write_text(content, encoding="utf-8")

    print(
        f"Generated COMMANDS.md successfully "
        f"({len(definitions)} commands)."
    )


def main():
    try:
        generate()
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
