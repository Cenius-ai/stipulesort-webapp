# StipuleSort — complete Full-stack app command-line tool example app

Most open-source command-line tool projects ship a skeleton. **StipuleSort** ships the whole thing: production-ready Full-stack app source, seeded demo data, and a StipuleSort install script that runs in minutes. StipuleSort is a single-file, standard-library-only Python command-line tool that classifies leaf arrangement (alternate, opposite, whorled, basal) by walking the user through a bundled dichotomous botanical key, scor…. Apache-2.0-licensed — [remix StipuleSort on cenius.ai](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp) for your own branded build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![StipuleSort demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[See it in action](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp)** — full demo on the project page · [MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="StipuleSort command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="StipuleSort command-line tool screenshot 2"/>

## Architecture

Open the repo and you'll find a complete Full-stack app application (13 files). `install.sh` provisions dependencies and seeds demo data so the app starts with something real to explore. See [`INSTALL.md`](INSTALL.md) for complete setup instructions.

## Features

- Leaf arrangement classifier
- Bundled botanical key table
- Morphology cheat glossary

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Four screens, all in a terminal: the interactive key, the result card, the taxon
table and the morphology glossary. Every command below is copy-pasteable and
needs no configuration.

```
python3 stipulesort.py <command> [options]
```

### 1. The interactive key

```sh
python3 stipulesort.py key
```

```
Step 1 of 6 - letter to answer, s to skip, q to quit
  How many leaves arise at a single node?
    a) One leaf at each node, set singly along the stem
    b) Two leaves at each node, opposite one another
    c) Three or more leaves in a ring at each node
  s1> b
  s1 = b: Two leaves at each node, opposite one another
  answered 1 of 6
```

* Type an option letter (`a`, `b`, `c`, …) **or** the full option id (`s1b`).
* `s` skips the step: it adds no score and no term hint.
* `q` quits: the tool says it quit before finishing, prints no card, exits `0`.
* Anything unrecognised re-asks inline, naming the valid letters, and does **not**
  advance the step counter.
* The `answered N of 6` counter runs after every answer.
* When input ends (piped file, closed stdin) the tool stops cleanly with no card.

After step 6 the result card prints.

### 2. The result card

```
========================================================================
StipuleSort result
========================================================================
Arrangement: opposite
Confidence: 100/100 (high)

Ranked taxa (answered 5 of 6 steps):
  1. Fraxinus excelsior     score 18
  2. Aesculus glabra        score 12
  3. Foeniculum vulgare     score 12

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I run StipuleSort on my own server?

Everything you need ships in this repo: clone it, run `./install.sh` to install dependencies and seed demo data, then follow [`INSTALL.md`](INSTALL.md) to start it. No external services required.

### Does the StipuleSort license allow commercial use?

Yes — it ships under the Apache-2.0 license, which permits commercial use, modification and redistribution. The full text is in [LICENSE](LICENSE).

### Can I change StipuleSort without writing code?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

### Which technology stack does StipuleSort use?

Full-stack app. The full source in this repository is exactly what the app runs. Highlights include morphology cheat glossary.

### Can I remove the StipuleSort name and use my own?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp): the platform handles the changes and grants full rebrand rights on the result.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix StipuleSort on the marketplace](https://cenius.ai/marketplace/p/stipulesort?ref=gh&utm_campaign=stipulesort-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
