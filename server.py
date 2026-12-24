"""Toolstash web server and registered-script execution engine."""

from __future__ import annotations

import hmac
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from command_registry import load_commands as load_validated_commands


ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = (ROOT / "scripts").resolve()


load_dotenv(ROOT / ".env", override=False)

HOST = os.environ.get("TOOLSTASH_HOST", "127.0.0.1")
API_TOKEN = os.environ.get("TOOLSTASH_API_TOKEN", "")

TIMEOUT_SECONDS = 30
MAX_BODY = 16_384
MAX_COMMAND_LENGTH = 4_096
MAX_OUTPUT = 100_000
MAX_CONCURRENT_EXECUTIONS = 4
SOCKET_TIMEOUT = 10

RUNTIMES = {"python", "node", "tsx"}

EXECUTION_SLOTS = threading.BoundedSemaphore(
    MAX_CONCURRENT_EXECUTIONS
)

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/script.js": (
        "script.js",
        "application/javascript; charset=utf-8",
    ),
}

def get_port() -> int:
    """Read and validate the listening port."""

    raw_port = os.environ.get(
        "PORT",
        os.environ.get("TOOLSTASH_PORT", "8000"),
    )

    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise SystemExit("PORT must be a valid integer.")

    if not 1 <= port <= 65535:
        raise SystemExit("PORT must be between 1 and 65535.")

    return port


def load_commands():
    """Load validated command definitions."""

    return load_validated_commands()


def resolve_script(relative_path: str) -> Path:
    """Resolve a script while preventing traversal outside scripts/."""

    if not isinstance(relative_path, str) or not relative_path:
        raise ValueError("Invalid script path.")

    candidate = (ROOT / relative_path).resolve()

    try:
        candidate.relative_to(SCRIPTS_DIR)
    except ValueError:
        raise ValueError("Configured script must be inside scripts/.")

    if not candidate.is_file():
        raise ValueError("Configured script does not exist.")

    return candidate


def runtime_command(runtime: str, script: Path) -> list[str]:
    """Build an argument list for an approved runtime."""

    if runtime not in RUNTIMES:
        raise ValueError("Unsupported runtime.")

    if runtime == "python":
        return [sys.executable, "-I", str(script)]

    if runtime == "node":
        return ["node", str(script)]

    if runtime == "tsx":
        tsx_cli = (
            ROOT
            / "node_modules"
            / "tsx"
            / "dist"
            / "cli.mjs"
        )

        if not tsx_cli.is_file():
            raise ValueError("Local TSX runtime is not installed.")

        return ["node", str(tsx_cli), str(script)]

    raise ValueError("Unsupported runtime.")

def terminate_process(process: subprocess.Popen) -> None:
    """Terminate a process and its descendants where supported."""

    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass

    elif os.name == "nt":
        try:
            subprocess.run(
                [
                    "taskkill",
                    "/PID",
                    str(process.pid),
                    "/T",
                    "/F",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
                creationflags=getattr(
                    subprocess,
                    "CREATE_NO_WINDOW",
                    0,
                ),
            )
        except (OSError, subprocess.TimeoutExpired):
            try:
                process.kill()
            except OSError:
                pass

    else:
        try:
            process.kill()
        except OSError:
            pass

    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
            process.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            pass


def execute_command(argv: list[str]) -> tuple[dict, int]:
    """Execute a registered command with bounded concurrency and output."""

    if not EXECUTION_SLOTS.acquire(blocking=False):
        return {
            "error": "Server is busy. Please try again shortly.",
            "exit_code": 75,
        }, 503

    output = bytearray()
    output_lock = threading.Lock()
    output_truncated = threading.Event()

    process = None
    reader = None
    start_time = time.monotonic()

    def drain_output(stream) -> None:
        """Drain output continuously without retaining unlimited data."""

        try:
            while True:
                chunk = os.read(stream.fileno(), 8192)

                if not chunk:
                    break

                with output_lock:
                    remaining = MAX_OUTPUT - len(output)

                    if remaining > 0:
                        output.extend(chunk[:remaining])

                    if len(chunk) > remaining:
                        output_truncated.set()

        except (OSError, ValueError):
            pass

        finally:
            try:
                stream.close()
            except OSError:
                pass

    try:
        child_env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(ROOT),
            "LANG": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
        }

        if os.name == "nt":
            for key in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT"):
                value = os.environ.get(key)
                if value:
                    child_env[key] = value

        process_options = {
            "cwd": str(ROOT),
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "shell": False,
            "close_fds": True,
            "bufsize": 0,
            "env": child_env,
        }

        if os.name == "posix":
            process_options["start_new_session"] = True
        elif os.name == "nt":
            process_options["creationflags"] = getattr(
                subprocess,
                "CREATE_NEW_PROCESS_GROUP",
                0,
            )

        process = subprocess.Popen(argv, **process_options)

        reader = threading.Thread(
            target=drain_output,
            args=(process.stdout,),
            daemon=True,
        )
        reader.start()

        try:
            exit_code = process.wait(timeout=TIMEOUT_SECONDS)

        except subprocess.TimeoutExpired:
            terminate_process(process)

            if reader is not None:
                reader.join(timeout=2)

            return {
                "error": "Command exceeded the execution time limit.",
                "exit_code": 124,
                "duration_ms": round(
                    (time.monotonic() - start_time) * 1000
                ),
            }, 408

        if os.name == "posix":
            terminate_process(process)

        if reader is not None:
            reader.join(timeout=2)

        with output_lock:
            result_output = output.decode(
                "utf-8",
                errors="replace",
            )

        if output_truncated.is_set():
            result_output = "[Output truncated]\n" + result_output

        return {
            "output": result_output,
            "exit_code": exit_code,
            "duration_ms": round(
                (time.monotonic() - start_time) * 1000
            ),
        }, 200

    except OSError:
        if process is not None:
            terminate_process(process)

        return {
            "error": "Unable to execute the registered command.",
            "exit_code": 126,
        }, 500

    finally:
        if process is not None and process.poll() is None:
            terminate_process(process)

        if reader is not None and reader.is_alive():
            reader.join(timeout=1)

        EXECUTION_SLOTS.release()

def documentation() -> dict:
    """Build the frontend documentation response."""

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
                "title": (
                    data.get("script_title")
                    or Path(script_path).stem.replace("_", " ")
                ),
                "description": (
                    data.get("script_description")
                    or data["description"]
                ),
                "script": script_path,
            }

    sorted_commands = {
        category: sorted(
            items,
            key=lambda item: item["name"].casefold(),
        )
        for category, items in sorted(commands.items())
    }

    sorted_scripts = {
        category: sorted(
            items.values(),
            key=lambda item: item["name"].casefold(),
        )
        for category, items in sorted(scripts.items())
    }

    return {
        "scripts": sorted_scripts,
        "commands": sorted_commands,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "Toolstash"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(SOCKET_TIMEOUT)

    def send_security_headers(self):
        """Send common response security headers."""

        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'",
        )

    def send_json(self, status: int, payload: dict):
        """Send a consistent JSON response."""

        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_security_headers()
        self.end_headers()

        try:
            self.wfile.write(body)
        except OSError:
            pass

    def authenticate(self) -> bool:
        """Authenticate command execution requests."""

        if not API_TOKEN:
            self.send_json(
                503,
                {"error": "Server authentication is not configured."},
            )
            return False

        supplied = self.headers.get("Authorization", "")

        scheme, separator, token = supplied.partition(" ")

        if (
            not separator
            or scheme.lower() != "bearer"
            or not token
            or token.strip() != token
        ):
            self.send_json(
                401,
                {"error": "Authentication required."},
            )
            return False

        if not hmac.compare_digest(token, API_TOKEN):
            self.send_json(
                401,
                {"error": "Invalid authentication token."},
            )
            return False

        return True

    def read_json_body(self) -> dict:
        """Read a strictly bounded JSON request."""

        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Transfer-Encoding is not supported.")

        content_type = self.headers.get("Content-Type", "")

        if (
            content_type.split(";", 1)[0].strip().lower()
            != "application/json"
        ):
            raise ValueError("Content-Type must be application/json.")

        lengths = self.headers.get_all("Content-Length") or []

        if len(lengths) != 1:
            raise ValueError("Exactly one Content-Length is required.")

        raw_length = lengths[0].strip()

        if not raw_length.isdigit():
            raise ValueError("Invalid Content-Length.")

        length = int(raw_length)

        if length < 1:
            raise ValueError("Request body is missing.")

        if length > MAX_BODY:
            raise OverflowError("Request body is too large.")

        try:
            raw = self.rfile.read(length)
        except OSError as exc:
            raise ValueError("Unable to read request body.") from exc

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
        path = urlsplit(self.path).path

        if path == "/api/docs":
            try:
                return self.send_json(200, documentation())
            except (ValueError, OSError, KeyError, TypeError):
                return self.send_json(
                    500,
                    {"error": "Unable to load command documentation."},
                )

        if path not in STATIC_FILES:
            return self.send_json(404, {"error": "Not found."})

        filename, content_type = STATIC_FILES[path]
        target = ROOT / filename

        try:
            body = target.read_bytes()
        except OSError:
            return self.send_json(404, {"error": "Not found."})

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_security_headers()
        self.end_headers()

        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_POST(self):
        if urlsplit(self.path).path != "/api/run":
            return self.send_json(404, {"error": "Not found."})

        if not self.authenticate():
            return

        try:
            payload = self.read_json_body()
            command_line = payload.get("command")

            if (
                not isinstance(command_line, str)
                or not command_line.strip()
                or len(command_line) > MAX_COMMAND_LENGTH
                or any(
                    ord(char) < 32 and char not in "\t"
                    for char in command_line
                )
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

            if parts[0] == "toolstash":
                parts = parts[1:] or ["help"]

            if parts[0] in {"help", "--help"}:
                if len(parts) > 1:
                    return self.send_json(
                        400,
                        {"error": "Help does not accept extra arguments."},
                    )

                return self.send_json(
                    200,
                    {
                        "output": (
                            "Available commands:\n"
                            + "\n".join(sorted(load_commands()))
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

            if definition["execution"] != "server":
                return self.send_json(
                    400,
                    {
                        "error": (
                            f"'{name}' runs in your browser. "
                            "Use the Toolstash website."
                        ),
                        "exit_code": 2,
                    },
                )

            script = resolve_script(definition["script"])
            argv = runtime_command(
                definition["runtime"],
                script,
            ) + args

            response, status = execute_command(argv)
            return self.send_json(status, response)

        except OverflowError as exc:
            return self.send_json(413, {"error": str(exc)})

        except RuntimeError as exc:
            return self.send_json(503, {"error": str(exc)})

        except ValueError as exc:
            return self.send_json(400, {"error": str(exc)})

        except OSError:
            return self.send_json(
                500,
                {"error": "A server-side error occurred."},
            )

    def log_message(self, fmt, *args):
        print(
            f"{self.address_string()} - {fmt % args}",
            flush=True,
        )


class ToolstashHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = False
    request_queue_size = 32

def main():
    """Validate configuration and start the HTTP server."""

    port = get_port()

    if MAX_CONCURRENT_EXECUTIONS < 1:
        raise SystemExit("Execution concurrency must be positive.")

    if not API_TOKEN:
        raise SystemExit(
            "TOOLSTASH_API_TOKEN is not configured. "
            "Set it in your environment or .env file."
        )

    try:
        registered = load_commands()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise SystemExit(
            f"Invalid Toolstash command configuration: {exc}"
        ) from exc

    try:
        server = ToolstashHTTPServer((HOST, port), Handler)
    except OSError as exc:
        raise SystemExit(
            f"Unable to start Toolstash on {HOST}:{port}: {exc}"
        ) from exc

    print(f"Loaded {len(registered)} commands.", flush=True)
    print(
        f"Toolstash listening at http://{HOST}:{port}",
        flush=True,
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Toolstash.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
