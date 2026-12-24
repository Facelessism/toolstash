"""Offline integrity tests for Toolstash's command registry and docs."""

import unittest
from pathlib import Path, PurePosixPath

from command_registry import ROOT, SCRIPTS_DIR, load_commands
from server import documentation, runtime_command


EXPECTED_RUNTIMES = {".py": "python", ".js": "node", ".ts": "tsx"}


class ToolstashIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands = load_commands()

    def test_command_registry_is_not_empty(self):
        self.assertTrue(self.commands)

    def test_names_are_unique_and_usage_is_explicit(self):
        self.assertEqual(len(self.commands), len(set(self.commands)))
        for name, command in self.commands.items():
            with self.subTest(command=name):
                self.assertTrue(command["usage"].startswith(f"toolstash {name}"))
                self.assertTrue(command["description"].strip())

    def test_server_scripts_exist_inside_scripts_directory(self):
        scripts_root = SCRIPTS_DIR.resolve()
        for name, command in self.commands.items():
            if command["execution"] != "server":
                continue
            with self.subTest(command=name):
                script = (ROOT / command["script"]).resolve()
                self.assertTrue(script.is_file(), command["script"])
                self.assertTrue(
                    script.is_relative_to(scripts_root),
                    f"Script escapes scripts/: {command['script']}",
                )

    def test_server_runtime_matches_script_extension(self):
        for name, command in self.commands.items():
            if command["execution"] != "server":
                continue
            with self.subTest(command=name):
                suffix = PurePosixPath(command["script"]).suffix
                self.assertEqual(command["runtime"], EXPECTED_RUNTIMES[suffix])

    def test_client_commands_have_no_server_script_or_runtime(self):
        for name, command in self.commands.items():
            if command["execution"] == "client":
                with self.subTest(command=name):
                    self.assertNotIn("script", command)
                    self.assertNotIn("runtime", command)

    def test_runtime_command_uses_argument_arrays(self):
        script = Path("/tmp/example.py")
        self.assertEqual(runtime_command("python", script)[-1], str(script))
        self.assertEqual(runtime_command("node", script)[0], "node")
        self.assertEqual(
            runtime_command("tsx", script)[:3],
            ["npx", "--no-install", "tsx"],
        )

    def test_api_documentation_contains_commands_and_server_scripts(self):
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
        expected_scripts = {
            command["script"]
            for command in self.commands.values()
            if command["execution"] == "server"
        }
        self.assertEqual(documented_commands, set(self.commands))
        self.assertEqual(documented_scripts, expected_scripts)

    def test_generated_reference_contains_real_usage(self):
        reference = (ROOT / "COMMANDS.md").read_text(encoding="utf-8")
        for name, command in self.commands.items():
            with self.subTest(command=name):
                self.assertIn(command["usage"], reference)
                self.assertNotIn(
                    f"toolstash {name} [arguments] [options]",
                    reference,
                )


if __name__ == "__main__":
    unittest.main()

