# Contributing

Contributions of small, focused utilities, improvements and bug fixes are welcome.

## How to Contribute

1. Fork the repository and create a branch.
2. Make one focused change.
3. Test the script directly and through the Toolstash command bar.
4. Run the integrity tests and regenerate the command reference.
5. Open a pull request describing what changed and how you tested it.

## Adding a Utility

### 1. Create the script

Place your script inside `scripts/<category>/`, preferably using an existing category.

Keep it independent:

- It must run using its designated runtime without depending on the web server.
- It must handle its own arguments and provide a `--help` option.
- It must return meaningful exit codes.
- It must not build shell command strings from user-controlled input.

### 2. Define the command

Create a JSON definition inside `commands/<category>/`. The definition must include the exact public usage syntax, beginning with `toolstash <command>`.

For example, `commands/misc/my-command.json`:

```json
{
  "name": "my-command",
  "description": "One sentence describing what it does.",
  "script": "scripts/misc/my_command.py",
  "runtime": "python",
  "usage": "toolstash my-command <input>"
}
```

The definition connects the public command to its implementation and is used by both the backend and documentation generator. Do not add a second command registry elsewhere.

For a browser-side utility, use `"execution": "client"` and omit `script` and `runtime`. Implement the interaction in `script.js` so user-provided content remains in the browser and is not sent to the backend.

### 3. Choose the runtime

| Script extension | Runtime |
|---|---|
| `.py` | `python` |
| `.js` | `node` |
| `.ts` | `tsx` |

The runtime must match the script extension. Browser-side commands do not use a runtime or server-side script. The required Node.js dependencies are declared in `package.json`.

### 4. Generate documentation and test

Run:

```bash
python3 generate.py
python3 -m unittest discover -s tests -v
```

Do not edit `COMMANDS.md` manually. The generator creates it from the JSON definitions.

## Code Quality

- Keep utilities small and focused.
- Prefer the standard library over additional dependencies.
- Validate inputs and handle invalid arguments gracefully.
- Set timeouts for network requests.
- Write errors and diagnostic messages to `stderr`.
- Return meaningful exit codes.
- Document new dependencies in `package.json` or `requirements.txt`.

## Before Submitting

- [ ] The script works independently.
- [ ] The command works through the Toolstash web command bar.
- [ ] The command definition has exact usage syntax.
- [ ] Invalid input and failure cases are handled.
- [ ] `python3 generate.py` succeeds.
- [ ] `python3 -m unittest discover -s tests -v` passes.
- [ ] No unnecessary dependencies or unrelated changes were introduced.

