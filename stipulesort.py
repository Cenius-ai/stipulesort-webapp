#!/usr/bin/env python3
"""StipuleSort - a leaf-arrangement classifier for field botany.

Single file, standard library only, read-only and fully offline.

Commands
    stipulesort key                     walk the bundled six-step key
    stipulesort key --answers "s1=b"    scripted run, same classifier
    stipulesort key --list              browse every bundled taxon
    stipulesort key --trait FIELD=VALUE filter the bundled taxa by one trait
    stipulesort glossary [TERM]         morphology cheat glossary
    stipulesort --check-data            validate the bundled tables

Exit codes: 0 success, 1 data-integrity error, 2 usage/validation error.
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from dataclasses import dataclass

VERSION = "0.1.0"
PROG = "stipulesort"

WRAP_WIDTH = 80
CARD_WIDTH = 72

# --------------------------------------------------------------------------
# Design source of truth (the whole theme of this tool lives here)
#
#   archetype        : command-line tool, calm-precise
#   surface          : terminal dark, the only honest CLI surface
#   type             : system monospace, no proportional faces anywhere
#   density          : compact - one blank line between blocks, never two
#   shape            : monospace, no chrome, "=" and "-" rules as separators
#   accent (ONE)     : oklch(0.58 0.12 204) == #008e9b, used only for the
#                      headline and the confidence line, always paired with the
#                      band word ("high"/"medium"/"low") so colour is never the
#                      only signal
#   neutral ramp     : terminal default foreground on terminal default
#                      background - the tool never paints its own background,
#                      so it stays legible on light and dark terminals
# --------------------------------------------------------------------------

# #008e9b as a 24-bit ANSI foreground colour.
ACCENT = "\x1b[38;2;0;142;155m"
BOLD = "\x1b[1m"
RESET = "\x1b[0m"

# --------------------------------------------------------------------------
# Vocabulary whitelists
# --------------------------------------------------------------------------

FIELDS: tuple[str, ...] = (
    "arrangement",
    "leaf_type",
    "margin",
    "venation",
    "stipules",
)

FIELD_VALUES: dict[str, tuple[str, ...]] = {
    "arrangement": ("alternate", "opposite", "whorled"),
    "leaf_type": ("simple", "compound"),
    "margin": ("entire", "serrate", "dentate", "lobed"),
    "venation": ("pinnate", "palmate", "parallel"),
    "stipules": ("present", "absent"),
}


# --------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class GlossaryTerm:
    """One morphology term with a one-line hint and a full definition."""

    term: str
    short: str
    definition: str


@dataclass(frozen=True)
class KeyOption:
    """One lettered answer of a key step, carrying 1-3 trait=value pairs."""

    id: str
    step_id: str
    label: str
    trait_values: dict[str, str]


@dataclass(frozen=True)
class KeyStep:
    """One weighted question of the bundled key."""

    id: str
    order: int
    prompt: str
    weight: int
    glossary_ref: str
    options: tuple[KeyOption, ...]


@dataclass(frozen=True)
class Taxon:
    """One bundled taxon row, scored against the answered options."""

    id: str
    name: str
    family: str
    arrangement: str
    leaf_type: str
    margin: str
    venation: str
    stipules: str
    notes: str


@dataclass(frozen=True)
class RankedTaxon:
    """A taxon name with its integer score."""

    name: str
    score: int


@dataclass(frozen=True)
class Result:
    """The single output of classify(); no I/O happens in here."""

    arrangement: str
    confidence: int
    ranked_taxa: tuple[RankedTaxon, ...]
    term_hints: tuple[str, ...]
    warnings: tuple[str, ...]
    answered_step_ids: tuple[str, ...]


class UsageError(Exception):
    """Raised for a malformed command-line request (exit code 2)."""


# --------------------------------------------------------------------------
# Bundled glossary
# --------------------------------------------------------------------------

GLOSSARY: tuple[GlossaryTerm, ...] = (
    GlossaryTerm(
        term="alternate",
        short="one leaf per node, set singly along the stem",
        definition=(
            "Arrangement in which a single leaf arises at each node, so successive "
            "leaves step around the stem in a spiral. Mercurial examples are oak, "
            "beech and lime; the leaf gaps between successive leaves let each blade "
            "catch light without shading the one above it."
        ),
    ),
    GlossaryTerm(
        term="axillary",
        short="borne in the angle between a leaf and the stem",
        definition=(
            "Situated in the axil, the upper angle where a petiole meets the stem. "
            "Axillary buds produce the branches and flowers of the next season, and "
            "their position (single, paired or whorled) is the most reliable clue to "
            "a plant's true leaf arrangement."
        ),
    ),
    GlossaryTerm(
        term="blade",
        short="the flat expanded part of a leaf",
        definition=(
            "The lamina: the flattened, photosynthetic portion of a leaf, usually "
            "held away from the stem by a petiole. The blade carries the margin, the "
            "venation and most of the characters used in a vegetative key."
        ),
    ),
    GlossaryTerm(
        term="compound",
        short="blade divided into two or more separate leaflets",
        definition=(
            "A leaf whose blade is fully divided into leaflets, each with its own "
            "small stalk (petiolule) and no bud in its axil. Ash and horse chestnut "
            "are compound; the whole assembly of leaflets is one leaf, not several."
        ),
    ),
    GlossaryTerm(
        term="decussate",
        short="opposite leaves with each pair at right angles to the last",
        definition=(
            "A special case of opposite arrangement in which successive pairs are "
            "rotated 90 degrees, giving four vertical ranks up the stem. Seen in "
            "mint, ash and maple; viewed from above the four leaves make a cross."
        ),
    ),
    GlossaryTerm(
        term="dentate",
        short="toothed edge whose teeth point outwards, coarser than serrate",
        definition=(
            "A margin cut into short outward-pointing teeth whose sides are roughly "
            "equal in length, so the teeth look like little triangles. Dentate sits "
            "between entire and lobed in depth; none of the bundled taxa is dentate, "
            "which is why the filter reports an honest empty result."
        ),
    ),
    GlossaryTerm(
        term="entire",
        short="smooth margin with no teeth and no lobes",
        definition=(
            "A margin with an unbroken edge: no teeth, no lobes, no spines. Beech, "
            "clover and couch grass are entire. An entire margin is a strong "
            "elimination character, but leaves damaged by insects can imitate one, "
            "so check several leaves before trusting it."
        ),
    ),
    GlossaryTerm(
        term="internode",
        short="the stretch of stem between two successive nodes",
        definition=(
            "The portion of stem between one node and the next. Long internodes "
            "spread the leaves out and make alternate arrangement obvious; very short "
            "internodes compress many leaves together and can mimic a whorl, so "
            "measure the gap before you answer the arrangement question."
        ),
    ),
    GlossaryTerm(
        term="leaflet",
        short="one leaf-like unit of a compound leaf",
        definition=(
            "A division of a compound blade. A leaflet has no axillary bud of its "
            "own, which is the definitive test: if a bud sits in the angle where the "
            "unit joins the stem, the unit is a whole leaf and the blade is simple."
        ),
    ),
    GlossaryTerm(
        term="lobed",
        short="margin cut into deep, rounded divisions",
        definition=(
            "A margin divided by sinuses into rounded or angular projections that do "
            "not reach the midrib. Oak, maple and ivy are lobed. Lobes deeper than "
            "half the blade width approach a compound leaf and should be checked for "
            "axillary buds at the base of each division."
        ),
    ),
    GlossaryTerm(
        term="margin",
        short="the outer edge of the leaf blade",
        definition=(
            "The boundary of the blade, described as entire, serrate, dentate or "
            "lobed in this key. Margin is a quick field character but is easily "
            "confused by herbivore damage, so it carries a moderate weight in the "
            "scoring rather than deciding on its own."
        ),
    ),
    GlossaryTerm(
        term="midrib",
        short="the main central vein running up the blade",
        definition=(
            "The principal vein of a leaf, continuing the petiole into the blade and "
            "giving off the secondary veins. In pinnate venation the midrib organises "
            "the whole pattern; in palmate venation it dissolves into several equal "
            "veins at the blade base."
        ),
    ),
    GlossaryTerm(
        term="node",
        short="the point on a stem where a leaf is attached",
        definition=(
            "The joint on a stem that bears one leaf (alternate), two leaves "
            "(opposite) or three or more leaves (whorled). Node count is not the "
            "same as leaf count: count the leaves meeting at one node before "
            "answering the first question of the key."
        ),
    ),
    GlossaryTerm(
        term="ochrea",
        short="a sheath of fused stipules around the stem",
        definition=(
            "A tubular sheath formed by two fused stipules that wraps the stem above "
            "the node, typical of the knotweed family and of docks. An ochrea reads "
            "as stipules=present even though it looks like part of the stem."
        ),
    ),
    GlossaryTerm(
        term="opposite",
        short="two leaves arising at the same node",
        definition=(
            "Arrangement in which a pair of leaves is borne at each node on "
            "diametrically opposite sides of the stem. Ash, maple and horse chestnut "
            "are opposite. Check that the pair truly meets at one node and is not two "
            "alternate leaves crowded by a short internode."
        ),
    ),
    GlossaryTerm(
        term="palmate",
        short="veins or leaflets radiating from one point at the blade base",
        definition=(
            "A hand-like pattern in which three or more veins (or leaflets) radiate "
            "from a single point at the base of the blade. Maple and ivy show palmate "
            "venation; clover and horse chestnut are palmate-compound."
        ),
    ),
    GlossaryTerm(
        term="parallel",
        short="veins running side by side without branching into a net",
        definition=(
            "Venation in which the main veins run lengthwise along the blade, "
            "neither branching and rejoining nor forming a net. Characteristic of "
            "grasses and monocots generally, and a very strong discriminator in this "
            "key because so few broadleaved trees are parallel-veined."
        ),
    ),
    GlossaryTerm(
        term="petiole",
        short="the stalk that joins the blade to the stem",
        definition=(
            "The leaf stalk. Its length, its groove, and whether it is absent "
            "(sessile) or winged are useful secondary characters, and it is the part "
            "to hold when you turn a leaf over to check the venation."
        ),
    ),
    GlossaryTerm(
        term="petiolule",
        short="the little stalk of a single leaflet",
        definition=(
            "The stalk of one leaflet within a compound blade. Petiolules are always "
            "small, and crucially they never carry a bud; that distinguishes a "
            "leaflet from a whole leaf sharing a node with another leaf."
        ),
    ),
    GlossaryTerm(
        term="phyllotaxy",
        short="the orderly arrangement of leaves along a stem",
        definition=(
            "The whole-plant pattern of leaf placement: alternate, opposite or "
            "whorled, plus the finer rhythms (distichous, decussate, spiral) within "
            "those three. Phyllotaxy is measured at the node, not at a single leaf, "
            "so always read two or three consecutive nodes before deciding."
        ),
    ),
    GlossaryTerm(
        term="pinnate",
        short="veins or leaflets in pairs along a single axis",
        definition=(
            "A feather-like pattern: secondary veins branch in pairs from a midrib, "
            "or leaflets attach in pairs along a rachis. Beech and lime show pinnate "
            "venation; ash and fennel are pinnate-compound. From the Latin pinna, a "
            "feather."
        ),
    ),
    GlossaryTerm(
        term="rachis",
        short="the axis of a pinnately compound leaf",
        definition=(
            "The elongated axis of a pinnate or twice-pinnate leaf, carrying the "
            "leaflets in pairs and continuing the petiole. A rachis is the compound "
            "leaf's analogue of a midrib, and it is always green rather than woody."
        ),
    ),
    GlossaryTerm(
        term="rosette",
        short="leaves crowded in a ring at ground level",
        definition=(
            "A circle of leaves arising from a very short, compressed stem, usual in "
            "plantains, dandelions and many biennials. A rosette is not a whorl: the "
            "leaves are alternate but the internodes are so short they nearly touch."
        ),
    ),
    GlossaryTerm(
        term="serrate",
        short="margin with forward-pointing saw teeth",
        definition=(
            "A margin cut into sharp teeth that lean towards the leaf apex, like a "
            "saw blade. Ash, lime and horse chestnut are serrate. If the teeth point "
            "outwards rather than forwards, the margin is dentate instead."
        ),
    ),
    GlossaryTerm(
        term="simple",
        short="blade of one piece, never divided into leaflets",
        definition=(
            "A leaf whose blade is undivided: one continuous lamina, however deeply "
            "lobed it may be. Oak and maple are simple despite their deep lobes, "
            "because no division is separated by a petiolule or an axillary bud."
        ),
    ),
    GlossaryTerm(
        term="sessile",
        short="borne without a stalk",
        definition=(
            "Attached directly, with no petiole or pedicel. Sessile leaves are common "
            "in grasses and in whorled arrangements such as cleavers, where the "
            "blades sit flat against the stem."
        ),
    ),
    GlossaryTerm(
        term="sinus",
        short="the indentation between two lobes",
        definition=(
            "The gap or notch that separates two lobes of a blade. Sinus depth "
            "decides whether a blade counts as lobed (shallow-to-deep but not "
            "divided) or compound (divided to the midrib or rachis)."
        ),
    ),
    GlossaryTerm(
        term="stipulate",
        short="bearing stipules",
        definition=(
            "Said of a leaf or a plant that bears stipules at the petiole base. "
            "Lime, oak, clover and cleavers are stipulate; maple, ash, ivy and "
            "oleander are not, which is why stipules=present eliminates so many "
            "opposite-leaved candidates in the bundled key."
        ),
    ),
    GlossaryTerm(
        term="exstipulate",
        short="bearing no stipules at all",
        definition=(
            "Said of a leaf or plant with no stipules, not even caducous ones. "
            "Maple, ash, ivy, oleander, fennel and the grasses are exstipulate, so "
            "their nodes show a bare scar rather than a pair of appendages."
        ),
    ),
    GlossaryTerm(
        term="stipule",
        short="a small appendage, often paired, at the base of a petiole",
        definition=(
            "One of a pair of leaf-like, scale-like or spine-like appendages flanking "
            "the petiole base at the node. Stipules may fall early (caducous) or fuse "
            "into an ochrea, and they leave scars that identify a twig in winter. Lime "
            "and clover show them plainly; maple and ash have none."
        ),
    ),
    GlossaryTerm(
        term="stipel",
        short="a tiny stipule on a leaflet of a compound leaf",
        definition=(
            "A stipule belonging to a leaflet rather than to a whole leaf, found in "
            "many legumes including clover. Stipels are minute but regular, and their "
            "presence confirms that a divided blade is truly compound."
        ),
    ),
    GlossaryTerm(
        term="venation",
        short="the pattern of veins within the blade",
        definition=(
            "The arrangement of the vascular network: pinnate (veins in pairs off a "
            "midrib), palmate (veins radiating from the base) or parallel (veins "
            "running side by side). Venation survives long after a margin has been "
            "chewed, so it is weighted as heavily as arrangement in this key."
        ),
    ),
    GlossaryTerm(
        term="whorled",
        short="three or more leaves arising at a single node",
        definition=(
            "Arrangement in which three or more leaves are borne in a ring at one "
            "node. Cleavers and oleander are whorled. Some apparent whorls are really "
            "opposite leaves plus enlarged stipules, so count the leaves at the node "
            "itself rather than the blade tips."
        ),
    ),
)


# --------------------------------------------------------------------------
# Bundled taxa
# --------------------------------------------------------------------------

TAXA: tuple[Taxon, ...] = (
    Taxon(
        id="acer-campestre",
        name="Acer campestre",
        family="Sapindaceae",
        arrangement="opposite",
        leaf_type="simple",
        margin="lobed",
        venation="palmate",
        stipules="absent",
        notes="Field maple; three- to five-lobed blade, milky sap in the petiole.",
    ),
    Taxon(
        id="aesculus-glabra",
        name="Aesculus glabra",
        family="Sapindaceae",
        arrangement="opposite",
        leaf_type="compound",
        margin="serrate",
        venation="palmate",
        stipules="absent",
        notes="Ohio buckeye; five leaflets fanned from one point, ill-scented when bruised.",
    ),
    Taxon(
        id="elymus-repens",
        name="Elymus repens",
        family="Poaceae",
        arrangement="alternate",
        leaf_type="simple",
        margin="entire",
        venation="parallel",
        stipules="absent",
        notes="Couch grass; narrow sessile blades, veins running straight to the tip.",
    ),
    Taxon(
        id="fagus-sylvatica",
        name="Fagus sylvatica",
        family="Fagaceae",
        arrangement="alternate",
        leaf_type="simple",
        margin="entire",
        venation="pinnate",
        stipules="present",
        notes="Beech; silky buds, stipules caducous, dead leaves held through winter.",
    ),
    Taxon(
        id="foeniculum-vulgare",
        name="Foeniculum vulgare",
        family="Apiaceae",
        arrangement="alternate",
        leaf_type="compound",
        margin="entire",
        venation="pinnate",
        stipules="absent",
        notes="Fennel; thrice-pinnate thread-like segments, sheath petioles, anise scent.",
    ),
    Taxon(
        id="fraxinus-excelsior",
        name="Fraxinus excelsior",
        family="Oleaceae",
        arrangement="opposite",
        leaf_type="compound",
        margin="serrate",
        venation="pinnate",
        stipules="absent",
        notes="Ash; seven to thirteen leaflets in pairs, black buds in decussate pairs.",
    ),
    Taxon(
        id="galium-aparine",
        name="Galium aparine",
        family="Rubiaceae",
        arrangement="whorled",
        leaf_type="simple",
        margin="entire",
        venation="pinnate",
        stipules="present",
        notes="Cleavers; apparent whorls of six are three leaves plus three stipules.",
    ),
    Taxon(
        id="hedera-helix",
        name="Hedera helix",
        family="Araliaceae",
        arrangement="alternate",
        leaf_type="simple",
        margin="lobed",
        venation="palmate",
        stipules="absent",
        notes="Ivy; juvenile lobes on climbing shoots, entire adult leaves on flowering ones.",
    ),
    Taxon(
        id="nerium-oleander",
        name="Nerium oleander",
        family="Apocynaceae",
        arrangement="whorled",
        leaf_type="simple",
        margin="entire",
        venation="pinnate",
        stipules="absent",
        notes="Oleander; three leathery narrow blades per node, acrid milky sap.",
    ),
    Taxon(
        id="quercus-robur",
        name="Quercus robur",
        family="Fagaceae",
        arrangement="alternate",
        leaf_type="simple",
        margin="lobed",
        venation="pinnate",
        stipules="present",
        notes="English oak; rounded lobes, virtually no petiole, clustered terminal buds.",
    ),
    Taxon(
        id="tilia-cordata",
        name="Tilia cordata",
        family="Malvaceae",
        arrangement="alternate",
        leaf_type="simple",
        margin="serrate",
        venation="pinnate",
        stipules="present",
        notes="Small-leaved lime; heart-shaped blade, unequal base, red buds in winter.",
    ),
    Taxon(
        id="trifolium-repens",
        name="Trifolium repens",
        family="Fabaceae",
        arrangement="alternate",
        leaf_type="compound",
        margin="entire",
        venation="palmate",
        stipules="present",
        notes="White clover; three leaflets with pale V marks, membranous stipules.",
    ),
)


# --------------------------------------------------------------------------
# Bundled key
# --------------------------------------------------------------------------


def _option(step_id: str, letter: str, label: str, **traits: str) -> KeyOption:
    """Build one lettered option; keywords are the trait=value pairs."""
    return KeyOption(id=letter, step_id=step_id, label=label, trait_values=dict(traits))


KEY_STEPS: tuple[KeyStep, ...] = (
    KeyStep(
        id="s1",
        order=1,
        prompt="How many leaves arise at a single node?",
        weight=3,
        glossary_ref="phyllotaxy",
        options=(
            _option(
                "s1", "a", "One leaf at each node, set singly along the stem",
                arrangement="alternate",
            ),
            _option(
                "s1", "b", "Two leaves at each node, opposite one another",
                arrangement="opposite",
            ),
            _option(
                "s1", "c", "Three or more leaves in a ring at each node",
                arrangement="whorled",
            ),
        ),
    ),
    KeyStep(
        id="s2",
        order=2,
        prompt="Is the blade one piece, or divided into leaflets?",
        weight=3,
        glossary_ref="compound",
        options=(
            _option(
                "s2", "a", "One undivided blade, even if deeply lobed",
                leaf_type="simple",
            ),
            _option(
                "s2", "b", "Leaflets in pairs along a rachis",
                leaf_type="compound", venation="pinnate",
            ),
            _option(
                "s2", "c", "Leaflets radiating from one point",
                leaf_type="compound", venation="palmate",
            ),
        ),
    ),
    KeyStep(
        id="s3",
        order=3,
        prompt="What does the margin of the blade look like?",
        weight=3,
        glossary_ref="margin",
        options=(
            _option(
                "s3", "a", "Smooth, with no teeth and no lobes",
                margin="entire",
            ),
            _option(
                "s3", "b", "Cut into sharp forward-pointing teeth",
                margin="serrate",
            ),
            _option(
                "s3", "c", "Cut into deep rounded divisions",
                margin="lobed",
            ),
            _option(
                "s3", "d", "Cut into short outward-pointing teeth",
                margin="dentate",
            ),
        ),
    ),
    KeyStep(
        id="s4",
        order=4,
        prompt="How do the veins run through the blade?",
        weight=3,
        glossary_ref="venation",
        options=(
            _option(
                "s4", "a", "Side by side, never branching into a net",
                venation="parallel",
            ),
            _option(
                "s4", "b", "In pairs off one central midrib",
                venation="pinnate",
            ),
            _option(
                "s4", "c", "Radiating from a single point at the base",
                venation="palmate",
            ),
        ),
    ),
    KeyStep(
        id="s5",
        order=5,
        prompt="Are there stipules flanking the base of the petiole?",
        weight=3,
        glossary_ref="stipule",
        options=(
            _option(
                "s5", "a", "Yes: small leaf-like or scale-like appendages",
                stipules="present",
            ),
            _option(
                "s5", "b", "No appendages, or only a bare scar",
                stipules="absent",
            ),
            _option(
                "s5", "c", "Present, and fused into a sheath round the stem",
                stipules="present",
            ),
        ),
    ),
    KeyStep(
        id="s6",
        order=6,
        prompt="If the leaves are paired, how do successive pairs line up?",
        weight=2,
        glossary_ref="decussate",
        options=(
            _option(
                "s6", "a", "Each pair crosses the last at a right angle",
                arrangement="opposite",
            ),
            _option(
                "s6", "b", "Pairs stay in one plane, in two flat ranks",
                arrangement="alternate",
            ),
            _option(
                "s6", "c", "Not paired: three or more leaves meet at the node",
                arrangement="whorled",
            ),
        ),
    ),
)



# --------------------------------------------------------------------------
# Data integrity
# --------------------------------------------------------------------------


def validate_data(
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    taxa: tuple[Taxon, ...] = TAXA,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
    field_values: dict[str, tuple[str, ...]] = FIELD_VALUES,
) -> list[str]:
    """Return a list of human-readable problems; empty means the data is sound."""
    problems: list[str] = []

    terms: dict[str, GlossaryTerm] = {}
    for entry in glossary:
        key = entry.term.strip().lower()
        if not key:
            problems.append("glossary entry with an empty term name")
            continue
        if key in terms:
            problems.append(f"duplicate glossary term '{entry.term}'")
        terms[key] = entry
        if not entry.short.strip():
            problems.append(f"glossary term '{entry.term}' has no short definition")
        if not entry.definition.strip():
            problems.append(f"glossary term '{entry.term}' has no full definition")
    if len(glossary) < 15:
        problems.append(
            f"glossary has only {len(glossary)} terms; at least 15 are required"
        )

    seen_orders: set[int] = set()
    seen_step_ids: set[str] = set()
    for step in key_steps:
        if step.id in seen_step_ids:
            problems.append(f"duplicate key step id '{step.id}'")
        seen_step_ids.add(step.id)

        if step.order in seen_orders:
            problems.append(f"key step '{step.id}' reuses order {step.order}")
        seen_orders.add(step.order)

        if not isinstance(step.weight, int) or isinstance(step.weight, bool):
            problems.append(f"key step '{step.id}' has a non-integer weight")
        elif step.weight <= 0:
            problems.append(f"key step '{step.id}' has weight {step.weight}; must be positive")

        ref = step.glossary_ref.strip().lower()
        if ref not in terms:
            problems.append(
                f"key step '{step.id}' references unknown glossary term "
                f"'{step.glossary_ref}'"
            )

        if len(step.options) < 3:
            problems.append(
                f"key step '{step.id}' has {len(step.options)} options; at least 3 are required"
            )
        option_ids: set[str] = set()
        for option in step.options:
            if option.id in option_ids:
                problems.append(f"key step '{step.id}' has duplicate option '{option.id}'")
            option_ids.add(option.id)
            if option.step_id != step.id:
                problems.append(
                    f"option '{option.id}' claims step '{option.step_id}' but lives in '{step.id}'"
                )
            if not 1 <= len(option.trait_values) <= 3:
                problems.append(
                    f"key step '{step.id}' option '{option.id}' has "
                    f"{len(option.trait_values)} trait pairs; expected 1 to 3"
                )
            for field_name, value in option.trait_values.items():
                if field_name not in field_values:
                    problems.append(
                        f"key step '{step.id}' option '{option.id}' uses unknown field "
                        f"'{field_name}'"
                    )
                    continue
                if value not in field_values[field_name]:
                    allowed = ", ".join(field_values[field_name])
                    problems.append(
                        f"key step '{step.id}' option '{option.id}' sets "
                        f"{field_name}='{value}', outside its whitelist ({allowed})"
                    )

    expected_orders = list(range(1, len(key_steps) + 1))
    if sorted(seen_orders) != expected_orders:
        problems.append("key step orders are not a contiguous run starting at 1")

    seen_taxon_ids: set[str] = set()
    seen_names: set[str] = set()
    for taxon in taxa:
        if taxon.id in seen_taxon_ids:
            problems.append(f"duplicate taxon id '{taxon.id}'")
        seen_taxon_ids.add(taxon.id)
        if taxon.name.lower() in seen_names:
            problems.append(f"duplicate taxon name '{taxon.name}'")
        seen_names.add(taxon.name.lower())
        for field_name in FIELDS:
            value = getattr(taxon, field_name)
            if value not in field_values[field_name]:
                allowed = ", ".join(field_values[field_name])
                problems.append(
                    f"taxon '{taxon.id}' has {field_name}='{value}', outside its "
                    f"whitelist ({allowed})"
                )
    if len(taxa) < 5:
        problems.append(f"only {len(taxa)} taxa are bundled; at least 5 are required")

    return problems


# --------------------------------------------------------------------------
# The one pure classifier
# --------------------------------------------------------------------------


def classify(
    answers: dict[str, str],
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    taxa: tuple[Taxon, ...] = TAXA,
) -> Result:
    """Score every taxon from an answer set; identical input, identical output.

    For each answered step s (weight w_s, chosen option o) every taxon t gains
    w_s * matched(o, t), where matched is the number of trait=value pairs in
    o.trait_values that the taxon actually satisfies.
    """
    steps = sorted(key_steps, key=lambda step: step.order)
    scores: dict[str, int] = {taxon.id: 0 for taxon in taxa}
    total_possible = 0
    answered_step_ids: list[str] = []
    hints: list[str] = []

    for step in steps:
        option_id = answers.get(step.id)
        if option_id is None:
            continue
        option = next((opt for opt in step.options if opt.id == option_id), None)
        if option is None:
            continue
        answered_step_ids.append(step.id)
        total_possible += step.weight * len(option.trait_values)
        for taxon in taxa:
            matched = sum(
                1
                for field_name, value in option.trait_values.items()
                if getattr(taxon, field_name) == value
            )
            scores[taxon.id] += step.weight * matched
        if step.glossary_ref not in hints:
            hints.append(step.glossary_ref)

    ranked = sorted(
        taxa, key=lambda taxon: (-scores[taxon.id], taxon.name.lower(), taxon.id)
    )
    ranked_taxa = tuple(
        RankedTaxon(name=taxon.name, score=scores[taxon.id]) for taxon in ranked
    )
    top_score = ranked_taxa[0].score if ranked_taxa else 0
    if total_possible > 0:
        confidence = min(100, (100 * top_score) // total_possible)
    else:
        confidence = 0

    warnings: list[str] = []
    if top_score == 0:
        warnings.append("zero_match")
    if confidence < 40:
        warnings.append("low_confidence")

    return Result(
        arrangement=ranked[0].arrangement if ranked else "",
        confidence=confidence,
        ranked_taxa=ranked_taxa,
        term_hints=tuple(hints),
        warnings=tuple(warnings),
        answered_step_ids=tuple(answered_step_ids),
    )


def confidence_band(confidence: int) -> str:
    """High at 70 and above, medium from 40 to 69, low below 40."""
    if confidence >= 70:
        return "high"
    if confidence >= 40:
        return "medium"
    return "low"


# --------------------------------------------------------------------------
# Rendering helpers
# --------------------------------------------------------------------------


def _style(text: str, *, color: bool, accent: bool = False, bold: bool = False) -> str:
    if not color:
        return text
    prefix = ""
    if accent:
        prefix += ACCENT
    if bold:
        prefix += BOLD
    return f"{prefix}{text}{RESET}"


def _wrap(text: str, width: int = WRAP_WIDTH, indent: str = "") -> list[str]:
    return textwrap.wrap(
        text, width=width, initial_indent=indent, subsequent_indent=indent,
        break_long_words=False, break_on_hyphens=False,
    ) or [indent.rstrip()]


def _rule(char: str = "-", width: int = CARD_WIDTH) -> str:
    return char * width


def glossary_index(glossary: tuple[GlossaryTerm, ...] = GLOSSARY) -> dict[str, GlossaryTerm]:
    return {entry.term.lower(): entry for entry in glossary}


def render_taxa_table(taxa: tuple[Taxon, ...], *, color: bool = False) -> str:
    """Fixed-width table: name, family, arrangement, leaf_type, margin, venation, stipules."""
    widths = (
        ("name", 18),
        ("family", 12),
        ("arrangement", 11),
        ("leaf_type", 9),
        ("margin", 7),
        ("venation", 8),
        ("stipules", 8),
    )
    header = " ".join(title.ljust(width) for title, width in widths).rstrip()
    lines = [header, _rule("=", len(header))]
    for taxon in taxa:
        row = " ".join(
            [
                taxon.name.ljust(18),
                taxon.family.ljust(12),
                taxon.arrangement.ljust(11),
                taxon.leaf_type.ljust(9),
                taxon.margin.ljust(7),
                taxon.venation.ljust(8),
                taxon.stipules.ljust(8),
            ]
        ).rstrip()
        lines.append(row)
    return "\n".join(lines)


def render_result_card(
    result: Result,
    answers: dict[str, str],
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
    taxa: tuple[Taxon, ...] = TAXA,
    *,
    color: bool = False,
) -> str:
    """The card printed at the end of every classification run."""
    steps = sorted(key_steps, key=lambda step: step.order)
    lines: list[str] = [_rule("="), "StipuleSort result", _rule("=")]

    if not result.answered_step_ids:
        skipped = [step.id for step in steps if step.id not in answers]
        lines.append("No result: no steps were answered.")
        lines.append(f"Skipped steps: {', '.join(skipped)}")
        lines.append(
            'Next: answer at least one step, or run --answers "s1=a,s3=a".'
        )
        return "\n".join(lines)

    answered_count = len(result.answered_step_ids)
    total_steps = len(steps)
    headline = f"Arrangement: {result.arrangement}"
    lines.append(
        _style(headline, color=color, accent=True, bold=True)
    )
    band = confidence_band(result.confidence)
    confidence_line = f"Confidence: {result.confidence}/100 ({band})"
    lines.append(_style(confidence_line, color=color, accent=True))

    if "zero_match" in result.warnings:
        lines.extend(
            _wrap(
                "Note: no answered trait pair matches any bundled taxon, so the "
                "headline falls back to the alphabetically first taxon. Re-check the "
                "margin and venation questions first."
            )
        )
    elif "low_confidence" in result.warnings:
        lines.extend(
            _wrap(
                "Note: confidence is low; check the leaf at several nodes and "
                "re-answer, or compare the ranked taxa below by hand."
            )
        )

    lines.append("")
    lines.append(f"Ranked taxa (answered {answered_count} of {total_steps} steps):")
    for position, ranked in enumerate(result.ranked_taxa[:3], start=1):
        score_text = f"score {ranked.score}"
        lines.append(f"  {position}. {ranked.name:<20} {score_text:>10}")

    top_taxon = next(
        (taxon for taxon in taxa if taxon.name == result.ranked_taxa[0].name), None
    )
    if top_taxon is not None and top_taxon.notes:
        lines.append("")
        lines.extend(_wrap(f"Field note: {top_taxon.notes}", width=WRAP_WIDTH))

    lines.append("")
    lines.append("Term hints:")
    terms = glossary_index(glossary)
    if result.term_hints:
        for hint in result.term_hints:
            entry = terms.get(hint.lower())
            short = entry.short if entry else hint
            label = f"{hint}: {short}"
            for wrapped in _wrap(label, width=WRAP_WIDTH, indent="  - "):
                lines.append(wrapped)
    else:
        lines.append("  - none (no step carried a glossary reference)")

    lines.append(_rule("="))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Interactive and scripted key runs
# --------------------------------------------------------------------------


def _step_header(step: KeyStep, total: int) -> str:
    return (
        f"Step {step.order} of {total} - letter to answer, s to skip, q to quit"
    )


def resolve_option(step: KeyStep, token: str) -> KeyOption | None:
    """Accept an option letter or its full id (step id + letter)."""
    lowered = token.strip().lower()
    for option in step.options:
        if lowered == option.id:
            return option
    for option in step.options:
        if lowered == f"{step.id}{option.id}":
            return option
    return None


def _stream_is_tty(stream) -> bool:
    """True when the stream is an interactive terminal; never raises."""
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def run_interactive(
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    taxa: tuple[Taxon, ...] = TAXA,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
    *,
    color: bool = False,
    stdin=None,
    stdout=None,
) -> int:
    """Ask the key one question at a time; hand the answers to classify()."""
    stream_in = stdin if stdin is not None else sys.stdin
    stream_out = stdout if stdout is not None else sys.stdout
    steps = sorted(key_steps, key=lambda step: step.order)
    total = len(steps)
    answers: dict[str, str] = {}

    for step in steps:
        stream_out.write(_step_header(step, total) + "\n")
        stream_out.write(f"  {step.prompt}\n")
        for option in step.options:
            stream_out.write(f"    {option.id}) {option.label}\n")
        while True:
            stream_out.write(f"  {step.id}> ")
            stream_out.flush()
            line = stream_in.readline()
            if line == "":
                stream_out.write("\n")
                stream_out.write(
                    "Input closed before the key finished. No result card printed.\n"
                )
                return 0
            if not _stream_is_tty(stream_in):
                # Piped or recorded input is not echoed by the terminal, so print
                # it ourselves to keep the transcript readable.
                stream_out.write(line.rstrip("\n") + "\n")
            token = line.strip()
            if not token:
                letters = ", ".join(option.id for option in step.options)
                stream_out.write(
                    f"  Nothing entered. Valid letters: {letters} "
                    "(s to skip, q to quit).\n"
                )
                continue
            lowered = token.lower()
            if lowered in ("q", "quit"):
                stream_out.write(
                    "Quit before finishing the key. No result card printed.\n"
                )
                return 0
            if lowered in ("s", "skip"):
                stream_out.write(
                    f"  {step.id} skipped; it adds no score and no term hint.\n"
                )
                break
            option = resolve_option(step, lowered)
            if option is None:
                letters = ", ".join(opt.id for opt in step.options)
                stream_out.write(
                    f"  Unrecognised input '{token}'. Valid letters: {letters} "
                    "(s to skip, q to quit).\n"
                )
                continue
            answers[step.id] = option.id
            stream_out.write(f"  {step.id} = {option.id}: {option.label}\n")
            stream_out.write(f"  answered {len(answers)} of {total}\n")
            break
        stream_out.write("\n")

    result = classify(answers, key_steps, taxa)
    stream_out.write(
        render_result_card(
            result, answers, key_steps, glossary, taxa, color=color
        ) + "\n"
    )
    return 0


def parse_answers(
    spec: str,
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
) -> dict[str, str]:
    """Parse "s1=b,s3=a" into {step_id: option_id}; raise UsageError when invalid."""
    steps = {step.id: step for step in sorted(key_steps, key=lambda s: s.order)}
    valid_steps = ", ".join(steps)
    if not spec.strip():
        raise UsageError(
            "Empty --answers value. Expected s<step>=<option>, for example "
            '--answers "s1=a,s3=a".'
        )

    answers: dict[str, str] = {}
    for raw_token in spec.split(","):
        token = raw_token.strip()
        if not token:
            raise UsageError(
                "Empty answers token. Expected s<step>=<option>, for example "
                '--answers "s1=a,s3=a".'
            )
        if "=" not in token:
            raise UsageError(
                f"Malformed answers token '{token}'. Expected s<step>=<option>, "
                "for example s1=b."
            )
        step_text, option_text = token.split("=", 1)
        step_id = step_text.strip().lower()
        option_token = option_text.strip().lower()
        if step_id not in steps:
            raise UsageError(
                f"unknown step '{step_text.strip()}'. Valid step ids: {valid_steps}."
            )
        step = steps[step_id]
        if step_id in answers:
            raise UsageError(f"duplicate answers token for step '{step_id}'.")
        if not option_token:
            letters = ", ".join(option.id for option in step.options)
            raise UsageError(
                f"missing option for step {step_id} (valid: {letters})"
            )
        option = resolve_option(step, option_token)
        if option is None:
            letters = ", ".join(opt.id for opt in step.options)
            raise UsageError(
                f"unknown option '{option_text.strip()}' for step {step_id} "
                f"(valid: {letters})"
            )
        answers[step_id] = option.id
    return answers


def run_scripted(
    spec: str,
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    taxa: tuple[Taxon, ...] = TAXA,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
    *,
    color: bool = False,
    stdout=None,
) -> int:
    """Classify a supplied answer set; identical card to the interactive path."""
    stream_out = stdout if stdout is not None else sys.stdout
    try:
        answers = parse_answers(spec, key_steps)
    except UsageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    result = classify(answers, key_steps, taxa)
    stream_out.write(
        render_result_card(
            result, answers, key_steps, glossary, taxa, color=color
        ) + "\n"
    )
    return 0


def run_trait_filter(
    spec: str,
    taxa: tuple[Taxon, ...] = TAXA,
    field_values: dict[str, tuple[str, ...]] = FIELD_VALUES,
    *,
    color: bool = False,
    stdout=None,
) -> int:
    """Validate one field=value pair, then print the matching taxa."""
    stream_out = stdout if stdout is not None else sys.stdout
    if "=" not in spec:
        print(
            "Use --trait <field>=<value>, e.g. --trait venation=pinnate.",
            file=sys.stderr,
        )
        return 2
    field_text, value_text = spec.split("=", 1)
    field_name = field_text.strip()
    value = value_text.strip()
    if field_name not in field_values:
        print(
            f"Unknown trait field '{field_name}'. Valid fields: {', '.join(FIELDS)}.",
            file=sys.stderr,
        )
        return 2
    if value not in field_values[field_name]:
        allowed = ", ".join(field_values[field_name])
        print(
            f"Unknown value '{value}' for field {field_name}. Valid values: {allowed}.",
            file=sys.stderr,
        )
        return 2

    matches = tuple(taxon for taxon in taxa if getattr(taxon, field_name) == value)
    if not matches:
        allowed = ", ".join(field_values[field_name])
        stream_out.write(f"No bundled taxon has '{value}' for {field_name}.\n")
        stream_out.write(f"Valid {field_name} values: {allowed}.\n")
        stream_out.write("Try --list to see every bundled taxon.\n")
        return 0

    stream_out.write(render_taxa_table(matches, color=color) + "\n")
    noun = "taxon matches" if len(matches) == 1 else "taxa match"
    stream_out.write(f"{len(matches)} {noun} {field_name}={value}.\n")
    return 0


# --------------------------------------------------------------------------
# Glossary screens
# --------------------------------------------------------------------------


def render_glossary_list(
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
) -> str:
    """Alphabetical list, one line per term."""
    lines: list[str] = []
    for entry in sorted(glossary, key=lambda item: item.term.lower()):
        lines.extend(_wrap(f"{entry.term} - {entry.short}", width=WRAP_WIDTH))
    return "\n".join(lines)


def suggest_terms(
    term: str,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
    limit: int = 3,
) -> list[str]:
    """Up to `limit` glossary terms that start with the query, else near misses."""
    needle = term.strip().lower()
    if not needle:
        return []
    prefixes = [
        entry.term
        for entry in sorted(glossary, key=lambda item: item.term.lower())
        if entry.term.lower().startswith(needle)
    ]
    if prefixes:
        return prefixes[:limit]
    return []


def render_glossary_term(
    term: str,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
) -> tuple[str, int]:
    """Return (text, exit_code) for a single-term lookup."""
    needle = term.strip().lower()
    terms = glossary_index(glossary)
    entry = terms.get(needle)
    if entry is None:
        lines = [f"No term '{term.strip()}'."]
        close = suggest_terms(term, glossary)
        if close:
            lines.append(f"Close matches: {', '.join(close)}.")
        else:
            lines.append("No close matches.")
        lines.append("Run `stipulesort glossary` to list every bundled term.")
        return "\n".join(lines), 2
    body = _wrap(entry.definition)
    lines = [entry.term, _rule("=", min(CARD_WIDTH, max(len(entry.term), 3)))]
    lines.extend(body)
    lines.append("")
    lines.append(f"Short: {entry.short}")
    return "\n".join(lines), 0


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def _color_enabled(args, stream) -> bool:
    if getattr(args, "no_color", False):
        return False
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM", "") == "dumb":
        return False
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def build_parser() -> argparse.ArgumentParser:
    """The whole command surface: key, glossary, --version, --check-data."""
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "StipuleSort identifies a leaf's arrangement (alternate, opposite or\n"
            "whorled) by walking a bundled six-step botanical key, browsing the\n"
            "bundled taxa, or reading the morphology glossary. Offline, read-only,\n"
            "standard library only."
        ),
        epilog=(
            "examples:\n"
            "  stipulesort key\n"
            "  stipulesort key --answers \"s1=b,s2=b,s3=b,s4=b\"\n"
            "  stipulesort key --list\n"
            "  stipulesort key --trait venation=pinnate\n"
            "  stipulesort glossary\n"
            "  stipulesort glossary stipule\n"
            "  stipulesort --check-data\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"StipuleSort {VERSION}",
        help="print the version and exit",
    )
    parser.add_argument(
        "--check-data",
        action="store_true",
        help=(
            "validate the bundled key, taxa and glossary tables, print their "
            "counts and exit"
        ),
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="never emit ANSI colour, even on a terminal",
    )

    subparsers = parser.add_subparsers(
        dest="command", metavar="{key,glossary}"
    )

    key_parser = subparsers.add_parser(
        "key",
        help="walk the leaf-arrangement key, list the taxa, or filter them",
        description=(
            "Walk the bundled key interactively, replay a scripted answer set, "
            "list every bundled taxon, or filter the taxa by exactly one trait."
        ),
    )
    key_group = key_parser.add_mutually_exclusive_group()
    key_group.add_argument(
        "--answers",
        metavar="PAIRS",
        help=(
            'non-interactive answers as "s<step>=<option>" pairs separated by '
            'commas, e.g. "s1=b,s3=a"; omit a step to skip it'
        ),
    )
    key_group.add_argument(
        "--list",
        dest="list_taxa",
        action="store_true",
        help="print every bundled taxon as a fixed-width table",
    )
    key_group.add_argument(
        "--trait",
        metavar="FIELD=VALUE",
        help=(
            "print the taxa matching one trait pair; FIELD is one of "
            "arrangement, leaf_type, margin, venation, stipules, e.g. "
            "--trait stipules=present"
        ),
    )
    key_parser.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="never emit ANSI colour, even on a terminal",
    )

    glossary_parser = subparsers.add_parser(
        "glossary",
        help="list morphology terms or show one full definition",
        description=(
            "List every bundled morphology term with its one-line definition, or "
            "show the full definition of the single term named on the command line."
        ),
    )
    glossary_parser.add_argument(
        "term",
        nargs="?",
        help="term to look up (case-insensitive), e.g. stipule",
    )
    glossary_parser.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="never emit ANSI colour, even on a terminal",
    )
    return parser


def _report_check_data(
    key_steps: tuple[KeyStep, ...] = KEY_STEPS,
    taxa: tuple[Taxon, ...] = TAXA,
    glossary: tuple[GlossaryTerm, ...] = GLOSSARY,
) -> None:
    """Print the bundled-table counts used by --check-data."""
    order = sorted(key_steps, key=lambda step: step.order)
    option_count = sum(len(step.options) for step in order)
    print(f"key steps : {len(order)}")
    for step in order:
        ref = step.glossary_ref
        print(
            f"  {step.id} (order {step.order}, weight {step.weight}, "
            f"{len(step.options)} options, hint {ref})"
        )
    print(f"options   : {option_count}")
    print(f"taxa      : {len(taxa)}")
    print(f"terms     : {len(glossary)}")
    print("0 errors")


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    # The bundled tables are read here, at call time, so a single --check-data
    # or a broken literal always reports the data actually shipped.
    problems = validate_data(KEY_STEPS, TAXA, GLOSSARY, FIELD_VALUES)
    if problems:
        for problem in problems:
            print(f"data error: {problem}", file=sys.stderr)
        return 1

    if args.check_data:
        _report_check_data(KEY_STEPS, TAXA, GLOSSARY)
        return 0

    if args.command == "key":
        color = _color_enabled(args, sys.stdout)
        if args.list_taxa:
            print(render_taxa_table(TAXA, color=color))
            print(f"{len(TAXA)} bundled taxa.")
            return 0
        if args.trait is not None:
            return run_trait_filter(args.trait, TAXA, FIELD_VALUES, color=color)
        if args.answers is not None:
            return run_scripted(
                args.answers, KEY_STEPS, TAXA, GLOSSARY, color=color
            )
        return run_interactive(KEY_STEPS, TAXA, GLOSSARY, color=color)

    if args.command == "glossary":
        term = args.term
        if term is None or not term.strip():
            print(render_glossary_list(GLOSSARY))
            return 0
        text, code = render_glossary_term(term, GLOSSARY)
        stream = sys.stdout if code == 0 else sys.stderr
        print(text, file=stream)
        return code

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
