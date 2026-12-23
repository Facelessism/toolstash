# Toolstash

A lightweight, language-agnostic collection of utility scripts accessible through a single command-line interface.

## Project Structure

```text
toolstash/
├── cli/          # CLI entry point and execution logic
├── commands/     # JSON command definitions
├── scripts/      # Independent utility scripts
├── output/       # Generated files
├── COMMANDS.md   # Command reference
└── README.md
```

## Prerequisites

- Python 3.8 or newer
- Node.js 18 or newer, with npm
- Internet access for GitHub and web commands

## Installation

From the project root:

```bash
npm install --no-save --prefix . tsx@4 qrcode@1
```

This installs the required Node.js packages locally without adding a package manifest. Install both packages together to avoid one installation removing the other.

The Python utilities currently require no additional packages.

Run Toolstash from the project root:

```bash
python3 cli/main.py --help
```

### Optional: Add a `toolstash` command

**macOS and Linux**

Ensure `~/.local/bin` is on your `PATH`.

```bash
chmod +x cli/main.py
mkdir -p ~/.local/bin
ln -s "$PWD/cli/main.py" ~/.local/bin/toolstash
```

**Windows PowerShell**

Add the following function to your PowerShell profile, replacing the path with your project location:

```powershell
function toolstash {
    python "C:\path\to\toolstash\cli\main.py" @args
}
```

## Usage

```bash
toolstash --help
toolstash repo-stats python/cpython
toolstash json data.json --minify
toolstash qr "https://example.com"
```

If you haven't configured the optional command, replace `toolstash` with `python3 cli/main.py`.

Generated files are saved in an `output/` directory under your current working directory.

## External Services

- **GitHub:** Commands use the public GitHub API without authentication. Unauthenticated requests are subject to GitHub's rate limits, typically 60 requests per hour per IP address. Large repositories may require multiple requests.
- **Openverse:** The `images` command uses the [Openverse API](https://openverse.org). Anonymous usage is subject to rate limits, so image searches may occasionally be unavailable.

## Documentation

- [COMMANDS.md](COMMANDS.md) — Command reference
- [CONTRIBUTING.md](CONTRIBUTING.md) — How to add utilities
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — Community standards
