"""List environment variables, redacting values that look sensitive."""

import os
import re
import sys

USAGE = """Usage: python env.py

List environment variables, sorted by name. Sensitive-looking values are redacted."""

# Deliberately broad: hiding too much is safer than printing a secret.
SENSITIVE_NAME = re.compile(
    r"PASSWORD|PASSWD|PASSPHRASE|TOKEN|SECRET|KEY|CRED|AUTH|COOKIE|SESSION_ID|DSN|"
    r"WEBHOOK|DATABASE_URL|CONNECTION_?STR|(^|_)(PASS|PWD|PAT|SAS)($|_)|PGPASS|_PWD$",
    re.IGNORECASE,
)
# Credentials inside a value, such as scheme://user:password@host
SENSITIVE_VALUE = re.compile(
    r"://[^/\s]*:[^/\s]*@|(password|pwd|token|secret|apikey|api_key|sig)=|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY",
    re.IGNORECASE,
)
# The shell's working-directory variables are not passwords.
SAFE_NAMES = {"PWD", "OLDPWD"}


def is_sensitive(name, value):
    if SENSITIVE_VALUE.search(value):
        return True
    return name not in SAFE_NAMES and bool(SENSITIVE_NAME.search(name))


def run(argv):
    if argv in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if argv:
        print(USAGE, file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    for name, value in sorted(os.environ.items()):
        if is_sensitive(name, value):
            shown = "[REDACTED]"
        else:
            shown = "".join(c if c.isprintable() else repr(c)[1:-1] for c in value)
        print(f"{name}={shown}")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
