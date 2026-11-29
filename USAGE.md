# StipuleSort usage

Four screens, all in a terminal: the interactive key, the result card, the taxon
table and the morphology glossary. Every command below is copy-pasteable and
needs no configuration.

```
python3 stipulesort.py <command> [options]
```

## 1. The interactive key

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

## 2. The result card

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

Field note: Ash; seven to thirteen leaflets in pairs, black buds in decussate
pairs.

Term hints:
  - phyllotaxy: the orderly arrangement of leaves along a stem
  - compound: blade divided into two or more separate leaflets
  - margin: the outer edge of the leaf blade
  - venation: the pattern of veins within the blade
  - stipule: a small appendage, often paired, at the base of a petiole
========================================================================
```

* **Arrangement** — from the rank-1 taxon.
* **Confidence** — `min(100, (100 * top_score) // total_possible)`, integer only,
  with the band `high` (≥70), `medium` (40-69) or `low` (<40).
* **Ranked taxa** — the top three by score, ties broken by name then id, so the
  order is stable.
* **Field note** — one identifying line about the rank-1 taxon.
* **Term hints** — one line per answered step's glossary reference,
  de-duplicated in step order, using the same `short` text as the glossary.

Two special cards:

* *No step answered* — `No result: no steps were answered.` plus the list of
  skipped step ids, instead of a headline.
* *No trait pair matched* — a `zero_match` note, confidence 0, and the headline
  falling back to the alphabetically first taxon.

### Scripted answers

```sh
python3 stipulesort.py key --answers "s1=b,s3=a"
python3 stipulesort.py key --answers "s1=a,s2=a,s3=c,s4=c,s5=b"
```

`--answers` produces exactly the card the interactive run produces for the same
answers. A step you leave out is a skipped step. Bad input is refused **before**
any card, with exit code `2`:

| Input | Message |
|---|---|
| `--answers ""` | `Empty --answers value. Expected s<step>=<option>, …` |
| `--answers "s1b"` | `Malformed answers token 's1b'. Expected s<step>=<option>, …` |
| `--answers "s9=a"` | `unknown step 's9'. Valid step ids: s1, s2, …, s6.` |
| `--answers "s1=z"` | `unknown option 'z' for step s1 (valid: a, b, c)` |
| `--answers "s1=a,s1=b"` | `duplicate answers token for step 's1'.` |

## 3. The taxon table

```sh
python3 stipulesort.py key --list
```

```
name               family       arrangement leaf_type margin  venation stipules
===============================================================================
Acer campestre     Sapindaceae  opposite    simple    lobed   palmate  absent
Aesculus glabra    Sapindaceae  opposite    compound  serrate palmate  absent
...
12 bundled taxa.
```

### Filtering by one trait

```sh
python3 stipulesort.py key --trait venation=pinnate
```

```
...7 rows...
7 taxa match venation=pinnate.
```

One `field=value` pair at a time; the field must be `arrangement`, `leaf_type`,
`margin`, `venation` or `stipules`, and the value must be in that field's own
whitelist, so `--trait stipules=present` is unambiguous. The errors are distinct
and each one names what is allowed:

| Input | Message (stderr, exit 2 unless noted) |
|---|---|
| `--trait venation` | `Use --trait <field>=<value>, e.g. --trait venation=pinnate.` |
| `--trait bogus=pinnate` | `Unknown trait field 'bogus'. Valid fields: arrangement, leaf_type, margin, venation, stipules.` |
| `--trait venation=nonsense` | `Unknown value 'nonsense' for field venation. Valid values: pinnate, palmate, parallel.` |
| `--trait margin=dentate` | `No bundled taxon has 'dentate' for margin.` + valid values + `Try --list…` (exit **0**) |

## 4. The morphology glossary

```sh
python3 stipulesort.py glossary           # all 33 terms, alphabetical, one line each
python3 stipulesort.py glossary stipule   # one full definition
```

```
alternate - one leaf per node, set singly along the stem
axillary - borne in the angle between a leaf and the stem
blade - the flat expanded part of a leaf
...
```

```
stipule
=======
One of a pair of leaf-like, scale-like or spine-like appendages flanking the
petiole base at the node. Stipules may fall early (caducous) or fuse into an
ochrea, and they leave scars that identify a twig in winter. Lime and clover
show them plainly; maple and ash have none.

Short: a small appendage, often paired, at the base of a petiole
```

Matching is a case-insensitive exact match, so `Stipule` and `stipule` are the
same term. An unbundled term exits `2` and offers up to three prefix matches:

```
$ python3 stipulesort.py glossary stip
No term 'stip'.
Close matches: stipel, stipulate, stipule.
Run `stipulesort glossary` to list every bundled term.
```

```
$ python3 stipulesort.py glossary zzz
No term 'zzz'.
No close matches.
Run `stipulesort glossary` to list every bundled term.
```

## 5. Data self-check, version, colour

```sh
python3 stipulesort.py --check-data   # counts + "0 errors", exit 0
python3 stipulesort.py --version      # StipuleSort 0.1.0, exit 0
python3 stipulesort.py --help         # both subcommands and examples
python3 stipulesort.py key --no-color # or NO_COLOR=1, or just pipe the output
```

If the bundled tables are ever broken (a dangling `glossary_ref`, a trait value
outside its whitelist, a duplicate id), **every** command prints a
`data error: …` line naming the offending step, option or taxon and exits `1`
without printing a result:

```
$ python3 stipulesort.py --check-data
data error: key step 's1' references unknown glossary term 'missing-term'
```

## A field-course workflow

1. Pick three consecutive nodes on the shoot before answering anything.
2. `python3 stipulesort.py key` and answer `s1`, `s3` and `s4` — arrangement,
   margin and venation are the strongest characters.
3. Read the top three taxa with their scores; if neighbouring species are close,
   answer the remaining steps to separate them.
4. Use the term hints to check the words you are unsure of:
   `python3 stipulesort.py glossary decussate`.
5. If no bundled taxon matches, the card says so plainly rather than guessing —
   `python3 stipulesort.py key --trait leaf_type=compound` will at least narrow
   the field to compound-leaved candidates.
