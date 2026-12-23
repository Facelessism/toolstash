# Contributing

Contributions of small, focused utilities, improvements and bug fixes are welcome.

## How to Contribute

1. Fork the repository and create a branch.
2. Make one focused change.
3. Test your changes directly and through the Toolstash CLI.
4. Open a pull request describing what changed and how you tested it.

## Adding a Utility

### 1. Create the script

Place your script inside `scripts/<category>/`, preferably using an existing category.

Keep it independent:

- It must run using its designated runtime without depending on the CLI.
- It must handle its own arguments and provide a `--help` option.
- It must return meaningful exit codes.
- It must not import from `cli/` or contain Toolstash-specific registration, decorators or entry points.

The CLI is responsible for discovering and executing utilities, not defining their internal behaviour.

### 2. Define the command

Create a JSON definition inside `commands/<category>/` using the command name as its filename.

For example, `commands/misc/my-command.json`:

```json
{
  "name": "my-command",
  "description": "One sentence describing what it does.",
  "script": "scripts/misc/my_command.py",
  "runtime": "python",
  "usage": "my-command <input>"
}
```

The definition connects a public command to its underlying script.

Ensure that the script path and runtime are correct.

### 3. Choose the runtime

Use the runtime corresponding to your script:

| Extension | Runtime |
|---|---|
| `.py` | `python` |
| `.js` | `node` |
| `.ts` | `tsx` |

Supporting another language requires adding its execution configuration to `RUNTIMES` and `runtime_argv` in `cli/runner.py`.

### 4. Update the documentation

Update `README.md` with the new command and its category.

Update `COMMANDS.md` with:

- Command name and description
- Usage syntax
- Example invocation
- Available arguments
- Relevant behaviour or limitations

If `COMMANDS.md` is generated automatically, update the source definitions and run the documentation generator instead of editing the generated file manually.

## Code Quality

- Keep utilities small and focused.
- Prefer the standard library over additional dependencies.
- Validate inputs and handle invalid arguments gracefully.
- Set timeouts for network requests.
- Write errors and diagnostic messages to `stderr`.
- Return meaningful exit codes.
- Never construct shell command strings using user-controlled input.
- Document any new dependency and its installation requirements in `README.md`.

## Before Submitting

Check that:

- [ ] The script works independently.
- [ ] The command works through the CLI.
- [ ] Invalid input and failure cases are handled.
- [ ] The JSON definition is valid.
- [ ] Documentation reflects the new behaviour.
- [ ] No unnecessary dependencies or unrelated changes were introduced.
