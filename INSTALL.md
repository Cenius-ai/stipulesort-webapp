# Installing StipuleSort

StipuleSort is a single Python file that imports nothing outside the standard
library. There is no package to download, no service to start and no database to
create.

## Prerequisites

| Requirement | Version | Why |
|---|---|---|
| Python | 3.9 or newer | the interpreter the tool is written for |
| A terminal | any | output is plain text, 80 columns wide |

Nothing else. No `pip install`, no virtualenv, no compiler, no network access.

## Setup

1. **Get the files** — `stipulesort.py` is the tool; `demo.sh`, `install.sh`,
   `README.md`, `INSTALL.md`, `USAGE.md` and the tests are supporting files. Put
   them all in one directory.

2. **Run the setup check.** It verifies the interpreter version, byte-compiles
   the tool, imports it and validates the bundled tables. It installs nothing and
   exits — it never starts anything long-running.

   ```sh
   sh install.sh
   ```

   Expected output ends with `Setup complete (no third-party packages were
   needed).` Use `PYTHON=/path/to/python3 sh install.sh` if `python3` is not the
   interpreter you want.

3. **Verify the bundled data yourself.**

   ```sh
   python3 stipulesort.py --check-data
   ```

   You should see `key steps : 6`, `taxa : 12`, `terms : 33` and `0 errors`.

4. **Run it.**

   ```sh
   python3 stipulesort.py key          # interactive key
   sh demo.sh                          # a full non-interactive tour
   ```

   Optional convenience: `python3 install.sh` and `python3 stipulesort.py` work
   identically, and the project also ships a `pyproject.toml`, so
   `pip install -e .` (needs network for build tooling) puts a `stipulesort`
   command on your PATH. Nothing in the tool requires that step.

## Running the tests

```sh
python3 -m unittest test_stipulesort.py
# or, if pytest is available:
python3 -m pytest -q
```

69 tests cover the classifier (tie-breaks, zero-match, skipped steps, the 0 and
100 confidence bounds), the result card, the interactive loop, the scripted
answer parser, the trait filter, the glossary, the data-integrity gate and the
command-line surface. The tests are development-only and are not needed to run
the tool.

## Uninstalling

Delete the directory. The tool writes no files, no cache, no history and no
configuration anywhere on the system.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python3: command not found` | install Python 3.9+ and re-run `sh install.sh` with `PYTHON=…` |
| `data error: …` on every command | the bundled tables were edited and no longer validate; the message names the offending step, option or taxon — restore `stipulesort.py` |
| no colour in the card | colour is emitted only when stdout is a terminal; `--no-color` and `NO_COLOR=1` also turn it off |
| `Unknown value 'x' for field margin` | `--trait` accepts only the whitelisted values listed in the error message |
