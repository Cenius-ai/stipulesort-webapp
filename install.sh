#!/bin/sh
# install.sh - prepare StipuleSort.
#
# StipuleSort is one Python file that uses only the standard library, so there is
# nothing to download and nothing to compile. This script checks the interpreter,
# imports the tool and validates the bundled tables, then EXITS. It never starts
# a server, never touches the network and writes no files of its own.
#
# Runs as an unprivileged user: no sudo, no system package manager.
set -eu
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"

# StipuleSort is documented as read-only, so never leave bytecode behind.
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

if ! command -v "$PY" >/dev/null 2>&1; then
    echo "error: '$PY' was not found on PATH; install Python 3.9 or newer" >&2
    exit 1
fi

if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "error: StipuleSort needs Python 3.9 or newer; '$PY' is $("$PY" -V 2>&1)" >&2
    exit 1
fi

echo "python : $("$PY" -V 2>&1)"

echo "import : stipulesort"
"$PY" -c 'import stipulesort'

echo "data   : validating the bundled key, taxa and glossary"
"$PY" stipulesort.py --check-data >/dev/null

echo
echo "Setup complete (no third-party packages were needed, no files written)."
echo "Run the tour : sh demo.sh"
echo "Start keying : $PY stipulesort.py key"
echo "Help         : $PY stipulesort.py --help"
