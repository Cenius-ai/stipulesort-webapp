#!/bin/sh
# demo.sh - a complete, non-interactive tour of StipuleSort.
# Run it with:  sh demo.sh
# Nothing is installed, nothing is written, no network is used.
set -eu
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"

section() {
    printf '\n%s\n' "== $1 =="
    printf '%s\n' "------------------------------------------------------------"
}

section "version"
"$PY" stipulesort.py --version

section "bundled data self-check"
"$PY" stipulesort.py --check-data

section "browse the twelve bundled taxa"
"$PY" stipulesort.py key --list

section "filter: which bundled taxa are pinnate?"
"$PY" stipulesort.py key --trait venation=pinnate

section "an honest empty filter result"
"$PY" stipulesort.py key --trait margin=dentate

section "scripted key run: opposite, pinnate-compound, no stipules"
"$PY" stipulesort.py key --answers "s1=b,s2=b,s3=b,s4=b,s5=b"

section "scripted key run: alternate, simple, lobed, palmate"
"$PY" stipulesort.py key --answers "s1=a,s2=a,s3=c,s4=c,s5=b"

section "a run no bundled taxon matches"
"$PY" stipulesort.py key --answers "s3=d"

section "the same key, driven interactively (six answers piped in)"
printf 'b\nb\nb\nb\nb\na\n' | "$PY" stipulesort.py key

section "one glossary term in full"
"$PY" stipulesort.py glossary stipule

section "an unbundled term suggests near matches"
"$PY" stipulesort.py glossary zzz || true

section "usage error: bad answers are refused before any card"
"$PY" stipulesort.py key --answers "s1=z" || true

section "done - every command above exited 0 unless it was deliberate"
