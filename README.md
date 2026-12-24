# Toolstash

Toolstash is a lightweight, language-agnostic collection of utility scripts accessible through a browser-based command bar.

Instead of installing individual tools or remembering different commands, users can enter a command and its arguments through a single web interface. Server-side utilities run on the backend, while browser-side utilities operate locally in the visitor's browser.

## Features

- **Browser-based command bar** — Execute utilities directly from the website.
- **Multi-language execution** — Run trusted Python, JavaScript, and TypeScript utilities on the backend.
- **Browser-side utilities** — Run client-side tools without sending their input to the server.
- **Command definitions** — Define commands and their metadata using JSON.
- **Organized utilities** — Browse tools grouped into categories.
- **Centralized documentation** — Automatically generated script inventory and command reference.
- **Single deployment** — Frontend, backend, and utility scripts are hosted together.

## Project Structure

```text
toolstash/
├── commands/               # JSON command definitions
│   ├── developer/
│   ├── github/
│   ├── misc/
│   └── web/
├── scripts/                # Utility implementations
│   ├── developer/
│   ├── github/
│   ├── misc/
│   └── web/
├── index.html              # Website interface
├── style.css               # Website styles
├── script.js               # Frontend functionality
├── server.py               # HTTP server and command execution
├── generate.py             # Documentation generator
├── COMMANDS.md             # Generated script inventory and command reference
├── package.json            # Node.js dependencies and scripts
├── package-lock.json       # Locked Node.js dependencies
├── requirements.txt        # Python dependencies
├── Dockerfile              # Container configuration
└── render.yaml             # Render deployment configuration
````

## **Prerequisites**

- Python 3.8 or newer
- Node.js 18 or newer
- npm

## **Local Setup**

Clone the repository:

```bash
git clone <repository-url>
cd toolstash
```

Install the Node.js dependencies:

```bash
npm install
```

Start the server:

```bash
npm start
```

Alternatively:

```bash
python3 server.py
```

Open the website in your browser:

```plaintext
http://localhost:8000
```

The default server port is `8000`. It can be overridden using the `PORT` environment variable.

## **Using Toolstash**

1. Open the Toolstash website.
2. Enter a command in the command bar.
3. Provide the required arguments.
4. Execute the command. You may enter the documented form (`toolstash issues owner/repository`) or omit the `toolstash` prefix (`issues owner/repository`).
5. View the returned output.

The available commands and their exact usage are documented in `COMMANDS.md`.

## **Available Utilities**

Toolstash currently organizes its utilities into four categories:

| Category  | Description                           |
| --------- | ------------------------------------- |
| Developer | Development and programming utilities |
| GitHub    | GitHub repository utilities           |
| Misc      | General-purpose utilities             |
| Web       | Web-related utilities                 |

See `COMMANDS.md` for the complete script inventory and command reference.

## **Adding a Utility**

Toolstash separates utility implementations from their command definitions.

### **1. Create the implementation**

Add the utility script to the appropriate category inside `scripts/`.

For example:

```plaintext
scripts/
└── developer/
    └── example.py
```

### **2. Create its command definition**

Add a corresponding JSON definition inside `commands/`.

For example:

```plaintext
commands/
└── developer/
    └── example.json
```

Server-side definitions must specify the command name, description, script path, runtime, and exact usage syntax beginning with `toolstash <command>`. Browser-side definitions use `"execution": "client"` and must not define a script or runtime.

### **3. Regenerate the documentation**

Run:

```bash
python3 generate.py
```

This validates every command definition and updates `COMMANDS.md` with each script, command, description, and exact usage line.

Run the integrity tests with `python3 -m unittest discover -s tests -v`. For detailed contribution guidelines, see `CONTRIBUTING.md`.

## **Documentation**

| Document                                                          | Description                             |
| ----------------------------------------------------------------- | --------------------------------------- |
| `COMMANDS.md`         | Available scripts and command reference |
| `CONTRIBUTING.md` | Contribution guidelines                 |
| CODE_OF_CONDUCT.md                                                | Community standards                     |
