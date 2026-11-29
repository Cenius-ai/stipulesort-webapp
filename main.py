#!/usr/bin/env python3
"""Launcher so `python3 main.py <command>` behaves exactly like the tool.

The shipped product is stipulesort.py; this file exists only so that runners and
scripts that look for a conventional `main.py` entry point find one. It adds no
behaviour of its own.
"""

from __future__ import annotations

import sys

from stipulesort import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
