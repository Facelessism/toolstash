"""Toolstash web server and registered-script execution engine."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import threading

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from command_registry import load_commands as load_validated_commands


ROOT = Path(__file__).resolve().parent
COMMANDS_DIR = ROOT / "commands"
SCRIPTS_DIR = ROOT / "scripts"

HOST = os.environ.get("TOOLSTASH_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", os.environ.get("TOOLSTASH_PORT", "8000")))

TIMEOUT_SECONDS = 30
MAX_BODY = 16_384
MAX_COMMAND_LENGTH = 4_096
MAX_OUTPUT = 100_000
MAX_CONCURRENT_EXECUTIONS = 4

EXECUTION_SLOTS = threading.BoundedSemaphore(
    MAX_CONCURRENT_EXECUTIONS
)

RUNTIMES = {"python", "node", "tsx"}


def load_commands():
    """Load and strictly validate the registered command definitions."""
    return load_validated_commands()


def resolve_script(relative_path):
    """Resolve a configured script, restricting it to the scripts directory."""

    candidate = (ROOT / relative_path).resolve()

    try:
        candidate.relative_to(SCRIPTS_DIR.resolve())
    except ValueError:
        raise ValueError("Configured script must be inside scripts/.")

    if not candidate.is_file():
        raise ValueError("Configured script does not exist.")

    return candidate


def runtime_command(runtime, script):
    """Build an argument list for the selected runtime."""

    if runtime == "python":
        return [sys.executable, str(script)]

    if runtime == "node":
        return ["node", str(script)]

    if runtime == "tsx":
        return ["npx", "--no-install", "tsx", str(script)]

    raise ValueError("Unsupported runtime.")


def execute_command(argv):
    """Execute a registered script with bounded concurrency and output."""

    if not EXECUTION_SLOTS.acquire(blocking=False):
        raise RuntimeError("Server is busy. Please try again shortly.")

    try:
        with tempfile.TemporaryFile() as output_file:
            try:
                result = subprocess.run(
                    argv,
                    cwd=ROOT,
                    stdin=subprocess.DEVNULL,
                    stdout=output_file,
                    stderr=subprocess.STDOUT,
                    timeout=TIMEOUT_SECONDS,
                    check=False,
                    shell=False,
                )

            except subprocess.TimeoutExpired:
                return {
                    "error": "Command exceeded the 30-second execution limit.",
                    "exit_code": 124,
                }, 408

            output_file.seek(0, os.SEEK_END)
            output_size = output_file.tell()

            output_file.seek(max(0, output_size - MAX_OUTPUT))
            output = output_file.read(MAX_OUTPUT).decode(
                "utf-8", errors="replace"
            )

            if output_size > MAX_OUTPUT:
                output = "[Output truncated]\n" + output

            return {
                "output": output,
                "exit_code": result.returncode,
            }, 200

    finally:
        EXECUTION_SLOTS.release()

def documentation():
    """Build the frontend documentation response from command definitions."""
    scripts = {}
    commands = {}

    for name, data in load_commands().items():
        category = data["category"]
        command_item = {
            "name": name,
            "title": data.get("title") or name,
            "description": data["description"],
            "usage": data["usage"],
            "execution": data["execution"],
        }
        commands.setdefault(category, []).append(command_item)

        if data["execution"] == "server":
            script_path = data["script"]
            scripts.setdefault(category, {})[script_path] = {
                "name": Path(script_path).name,
                "title": data.get("script_title") or Path(script_path).stem.replace("_", " "),
                "description": data.get("script_description") or data["description"],
                "script": script_path,
            }

    for grouped in commands.values():
        grouped.sort(key=lambda item: item["name"].casefold())
    for grouped in scripts.values():
        grouped_list = list(grouped.values())
        grouped_list.sort(key=lambda item: item["name"].casefold())

    return {
        "scripts": {key: sorted(value.values(), key=lambda item: item["name"].casefold())
                    for key, value in sorted(scripts.items())},
        "commands": {key: value for key, value in sorted(commands.items())},
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "Toolstash/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()

        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def read_json_body(self):
        """Read and validate a bounded JSON request body."""

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Invalid Content-Length.")

        if length < 1:
            raise ValueError("Request body is missing.")

        if length > MAX_BODY:
            raise OverflowError("Request body is too large.")

        raw = self.rfile.read(length)

        if len(raw) != length:
            raise ValueError("Incomplete request body.")

        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Invalid JSON request body.")

        if not isinstance(payload, dict):
            raise ValueError("JSON request must be an object.")

        return payload

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/docs":
            return self.send_json(200, documentation())

        if path == "/":
            path = "/index.html"

        allowed = {
            "/index.html": "text/html; charset=utf-8",
            "/style.css": "text/css; charset=utf-8",
            "/script.js": "application/javascript; charset=utf-8",
        }

        if path not in allowed:
            return self.send_error(404)

        target = ROOT / path.lstrip("/")

        if not target.is_file():
            return self.send_error(404)

        body = target.read_bytes()

        self.send_response(200)
        self.send_header("Content-Type", allowed[path])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if urlparse(self.path).path != "/api/run":
            return self.send_error(404)

        try:
            payload = self.read_json_body()

            command_line = payload.get("command")

            if (
                not isinstance(command_line, str)
                or len(command_line) > MAX_COMMAND_LENGTH
            ):
                return self.send_json(
                    400,
                    {"error": "Invalid command input."},
                )

            try:
                parts = shlex.split(command_line)
            except ValueError:
                return self.send_json(
                    400,
                    {"error": "Invalid command syntax."},
                )

            if not parts:
                return self.send_json(
                    400,
                    {"error": "Enter a command."},
                )

            # Accept both the compact form (`issues owner/repo`) and the
            # documented form (`toolstash issues owner/repo`).
            if parts[0] == "toolstash":
                parts = parts[1:]
                if not parts:
                    parts = ["help"]

            if parts[0] in {"help", "--help"}:
                available = sorted(load_commands())

                return self.send_json(
                    200,
                    {
                        "output": (
                            "Available commands:\n"
                            + "\n".join(available)
                        ),
                        "exit_code": 0,
                    },
                )

            name, *args = parts

            definition = load_commands().get(name)

            if definition is None:
                return self.send_json(
                    404,
                    {
                        "error": f"Unknown command: {name}",
                        "exit_code": 127,
                    },
                )

            if definition["execution"] == "client":
                return self.send_json(
                    400,
                    {
                        "error": (
                            f"'{name}' runs in your browser. Run it from the "
                            "Toolstash website instead of the server API."
                        ),
                        "exit_code": 2,
                    },
                )

            script = resolve_script(definition["script"])

            argv = (
                runtime_command(definition["runtime"], script)
                + args
            )

            response, status = execute_command(argv)

            return self.send_json(status, response)

        except OverflowError as exc:
            return self.send_json(
                413,
                {"error": str(exc)},
            )

        except RuntimeError as exc:
            return self.send_json(
                503,
                {"error": str(exc)},
            )

        except ValueError as exc:
            return self.send_json(
                400,
                {"error": str(exc)},
            )

        except OSError:
            return self.send_json(
                500,
                {"error": "A server-side execution error occurred."},
            )

    def log_message(self, fmt, *args):
        print(
            "%s - %s" % (
                self.address_string(),
                fmt % args,
            ),
            flush=True,
        )


if __name__ == "__main__":
    try:
        registered = load_commands()
    except ValueError as exc:
        raise SystemExit(f"Invalid Toolstash command configuration: {exc}") from exc

    print(f"Loaded {len(registered)} commands.", flush=True)
    print(
        f"Toolstash running at http://{HOST}:{PORT}",
        flush=True,
    )

    print(
        "Registered scripts execute on this server. "
        "Only expose trusted, validated utilities.",
        flush=True,
    )

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Toolstash.", flush=True)
    finally:
        server.server_close()
