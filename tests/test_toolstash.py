
"""Offline integrity tests for Toolstash's command registry and documentation."""

import unittest
from pathlib import Path, PurePosixPath

from command_registry import ROOT, SCRIPTS_DIR, load_commands
from server import documentation, runtime_command


PROJECT_ROOT = Path(ROOT).resolve()
COMMANDS_FILE = PROJECT_ROOT / "COMMANDS.md"

EXPECTED_RUNTIMES = {
    ".py": "python",
    ".js": "node",
    ".ts": "tsx",
}


class ToolstashIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands = load_commands()

    def test_command_registry_is_not_empty(self):
        self.assertTrue(
            self.commands,
            "Command registry must contain at least one command.",
        )

    def test_command_names_are_unique(self):
        names = list(self.commands)

        self.assertEqual(
            len(names),
            len(set(names)),
            "Command names must be unique.",
        )

    def test_commands_have_explicit_usage_and_descriptions(self):
        for name, command in self.commands.items():
            with self.subTest(command=name):
                self.assertTrue(
                    command["usage"].startswith(f"toolstash {name}"),
                    f"Invalid usage syntax for command: {name}",
                )
                self.assertTrue(
                    command["description"].strip(),
                    f"Missing description for command: {name}",
                )

    def test_scripts_exist_inside_scripts_directory(self):
        scripts_root = SCRIPTS_DIR.resolve()

        for name, command in self.commands.items():
            with self.subTest(command=name):
                script = (PROJECT_ROOT / command["script"]).resolve()

                self.assertTrue(
                    script.is_file(),
                    f"Script does not exist: {command['script']}",
                )

                self.assertTrue(
                    script.is_relative_to(scripts_root),
                    f"Script escapes scripts/: {command['script']}",
                )

    def test_runtime_matches_script_extension(self):
        for name, command in self.commands.items():
            with self.subTest(command=name):
                extension = PurePosixPath(command["script"]).suffix
                expected_runtime = EXPECTED_RUNTIMES.get(extension)

                self.assertIsNotNone(
                    expected_runtime,
                    f"Unsupported script extension: {extension}",
                )
                self.assertEqual(
                    command["runtime"],
                    expected_runtime,
                    f"Incorrect runtime for {command['script']}",
                )

    def test_runtime_commands_use_argument_arrays(self):
        script = Path("/tmp/example.py")

        python_command = runtime_command("python", script)
        node_command = runtime_command("node", script)
        tsx_command = runtime_command("tsx", script)

        self.assertEqual(python_command[-1], str(script))
        self.assertEqual(node_command[0], "node")
        self.assertEqual(tsx_command[:3], ["npx", "--no-install", "tsx"])

        for command in (python_command, node_command, tsx_command):
            self.assertIsInstance(command, list)
            self.assertTrue(all(isinstance(arg, str) for arg in command))

    def test_api_documentation_contains_every_command_and_script(self):
        docs = documentation()

        documented_commands = {
            item["name"]
            for items in docs["commands"].values()
            for item in items
        }
        documented_scripts = {
            item["script"]
            for items in docs["scripts"].values()
            for item in items
        }

        self.assertEqual(
            documented_commands,
            set(self.commands),
            "API documentation is missing commands or contains unknown commands.",
        )
        self.assertEqual(
            documented_scripts,
            {command["script"] for command in self.commands.values()},
            "API documentation is missing scripts or contains unknown scripts.",
        )

    def test_generated_reference_contains_real_usage(self):
        self.assertTrue(
            COMMANDS_FILE.is_file(),
            f"Generated reference not found: {COMMANDS_FILE}",
        )

        reference = COMMANDS_FILE.read_text(encoding="utf-8")

        for name, command in self.commands.items():
            with self.subTest(command=name):
                self.assertIn(
                    command["usage"],
                    reference,
                    f"Missing usage documentation for: {name}",
                )
                self.assertNotIn(
                    f"toolstash {name} [arguments] [options]",
                    reference,
                    f"Generic placeholder usage found for: {name}",
                )


if __name__ == "__main__":
    unittest.main()
