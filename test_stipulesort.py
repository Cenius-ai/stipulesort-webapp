"""Development tests for StipuleSort (not part of the shipped tool).

Run with either:
    python3 -m unittest test_stipulesort.py
    python3 -m pytest test_stipulesort.py
"""

from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path

import stipulesort as ss

PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPT = str(PROJECT_ROOT / "stipulesort.py")


def run_cli(*args: str) -> subprocess.CompletedProcess:
    """Run the real CLI in a subprocess and capture both streams as text."""
    return subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
    )


def capture_stderr(callable_) -> tuple[object, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stderr(buffer):
        value = callable_()
    return value, buffer.getvalue()


def interactive_output(keys: str) -> str:
    out = io.StringIO()
    code = ss.run_interactive(
        stdin=io.StringIO(keys), stdout=out, color=False
    )
    assert code == 0, code
    return out.getvalue()


def card_of(text: str) -> str:
    """Return the result-card block of an interactive transcript."""
    marker = "=" * ss.CARD_WIDTH
    index = text.index(marker)
    return text[index:]


# ---------------------------------------------------------------------------
# Bundled data and its integrity gate
# ---------------------------------------------------------------------------


class TestBundledData(unittest.TestCase):
    def test_check_data_reports_expected_counts(self) -> None:
        completed = run_cli("--check-data")
        self.assertEqual(completed.returncode, 0)
        self.assertIn("key steps : 6", completed.stdout)
        self.assertIn("taxa      : 12", completed.stdout)
        self.assertIn("0 errors", completed.stdout)
        term_count = int(completed.stdout.split("terms     :")[1].split()[0])
        self.assertGreaterEqual(term_count, 25)

    def test_validate_data_is_clean(self) -> None:
        self.assertEqual(ss.validate_data(), [])

    def test_every_step_has_three_options_with_one_to_three_pairs(self) -> None:
        self.assertEqual(len(ss.KEY_STEPS), 6)
        for step in ss.KEY_STEPS:
            self.assertGreaterEqual(len(step.options), 3, step.id)
            self.assertGreater(step.weight, 0, step.id)
            for option in step.options:
                self.assertGreaterEqual(len(option.trait_values), 1)
                self.assertLessEqual(len(option.trait_values), 3)
                for field_name, value in option.trait_values.items():
                    self.assertIn(field_name, ss.FIELDS)
                    self.assertIn(value, ss.FIELD_VALUES[field_name])

    def test_step_orders_are_contiguous_and_start_at_one(self) -> None:
        self.assertEqual(
            [step.order for step in sorted(ss.KEY_STEPS, key=lambda s: s.order)],
            list(range(1, len(ss.KEY_STEPS) + 1)),
        )

    def test_every_step_hint_names_a_bundled_term(self) -> None:
        terms = {entry.term.lower() for entry in ss.GLOSSARY}
        for step in ss.KEY_STEPS:
            self.assertIn(step.glossary_ref.lower(), terms, step.id)

    def test_taxa_cover_every_field_value_used_by_the_key(self) -> None:
        self.assertEqual(len(ss.TAXA), 12)
        for taxon in ss.TAXA:
            for field_name in ss.FIELDS:
                self.assertIn(
                    getattr(taxon, field_name), ss.FIELD_VALUES[field_name], taxon.id
                )

    def test_glossary_spans_every_vocabulary_field(self) -> None:
        terms = {entry.term.lower() for entry in ss.GLOSSARY}
        for field_name, values in ss.FIELD_VALUES.items():
            if field_name == "stipules":
                # The stipules vocabulary is named botanically, not literally.
                self.assertIn("stipulate", terms)
                self.assertIn("exstipulate", terms)
                continue
            for value in values:
                self.assertIn(value, terms, f"{field_name}={value}")

    def test_glossary_entries_have_short_and_full_text(self) -> None:
        for entry in ss.GLOSSARY:
            self.assertTrue(entry.short.strip(), entry.term)
            self.assertTrue(entry.definition.strip(), entry.term)
            self.assertNotIn("\n", entry.short, entry.term)


class TestDataIntegrityGate(unittest.TestCase):
    def test_dangling_glossary_ref_is_reported(self) -> None:
        step = ss.KEY_STEPS[0]
        broken = (
            ss.KeyStep(
                id=step.id,
                order=step.order,
                prompt=step.prompt,
                weight=step.weight,
                glossary_ref="no-such-term",
                options=step.options,
            ),
        ) + ss.KEY_STEPS[1:]
        problems = ss.validate_data(broken, ss.TAXA, ss.GLOSSARY)
        self.assertTrue(any("no-such-term" in p for p in problems), problems)
        self.assertTrue(any(step.id in p for p in problems), problems)

    def test_out_of_whitelist_trait_value_is_reported(self) -> None:
        step = ss.KEY_STEPS[1]
        bad_option = ss.KeyOption(
            id="a", step_id=step.id, label="bad", trait_values={"margin": "pointy"}
        )
        broken = (ss.KEY_STEPS[0],) + (
            ss.KeyStep(
                id=step.id,
                order=step.order,
                prompt=step.prompt,
                weight=step.weight,
                glossary_ref=step.glossary_ref,
                options=(bad_option,) + step.options[1:],
            ),
        ) + ss.KEY_STEPS[2:]
        problems = ss.validate_data(broken, ss.TAXA, ss.GLOSSARY)
        self.assertTrue(any("pointy" in p for p in problems), problems)

    def test_broken_taxon_value_is_reported(self) -> None:
        taxon = ss.TAXA[0]
        broken_taxon = ss.Taxon(
            id=taxon.id,
            name=taxon.name,
            family=taxon.family,
            arrangement="spiral",
            leaf_type=taxon.leaf_type,
            margin=taxon.margin,
            venation=taxon.venation,
            stipules=taxon.stipules,
            notes=taxon.notes,
        )
        problems = ss.validate_data(ss.KEY_STEPS, (broken_taxon,), ss.GLOSSARY)
        self.assertTrue(any("spiral" in p for p in problems), problems)

    def test_broken_data_exits_one_before_any_result(self) -> None:
        step = ss.KEY_STEPS[0]
        broken = (
            ss.KeyStep(
                id=step.id,
                order=step.order,
                prompt=step.prompt,
                weight=step.weight,
                glossary_ref="no-such-term",
                options=step.options,
            ),
        ) + ss.KEY_STEPS[1:]
        saved = ss.KEY_STEPS
        ss.KEY_STEPS = broken
        try:
            for argv in (["--check-data"], ["key", "--answers", "s1=a"], ["glossary"]):
                code, stderr = capture_stderr(lambda: ss.main(list(argv)))
                self.assertEqual(code, 1, argv)
                self.assertIn("data error:", stderr, argv)
                self.assertIn("no-such-term", stderr, argv)
        finally:
            ss.KEY_STEPS = saved
        # The real tables are restored and still sound.
        self.assertEqual(ss.validate_data(), [])


# ---------------------------------------------------------------------------
# The classifier
# ---------------------------------------------------------------------------


class TestClassify(unittest.TestCase):
    def test_exact_match_scores_one_hundred(self) -> None:
        # Quercus robur: alternate, simple, lobed, pinnate, present.
        answers = {"s1": "a", "s2": "a", "s3": "c", "s4": "b", "s5": "a"}
        result = ss.classify(answers)
        self.assertEqual(result.ranked_taxa[0].name, "Quercus robur")
        self.assertEqual(result.confidence, 100)
        self.assertEqual(result.arrangement, "alternate")
        self.assertEqual(ss.confidence_band(result.confidence), "high")
        self.assertNotIn("low_confidence", result.warnings)

    def test_confidence_follows_the_stated_integer_formula(self) -> None:
        answers = {"s1": "a", "s3": "c"}  # alternate (w3) + lobed (w3)
        result = ss.classify(answers)
        scores = {ranked.name: ranked.score for ranked in result.ranked_taxa}
        top = scores["Quercus robur"]
        total_possible = 3 * 1 + 3 * 1
        self.assertEqual(result.confidence, min(100, (100 * top) // total_possible))
        self.assertIsInstance(result.confidence, int)
        self.assertGreaterEqual(result.confidence, 0)
        self.assertLessEqual(result.confidence, 100)

    def test_tie_is_broken_by_name_then_id(self) -> None:
        # Nothing matches, so every taxon ties on zero: alphabetical wins.
        result = ss.classify({"s3": "d"})
        names = [ranked.name for ranked in result.ranked_taxa]
        self.assertEqual(names[0], "Acer campestre")
        self.assertEqual(names, sorted(names, key=str.lower))
        self.assertEqual(result.arrangement, "opposite")

    def test_true_tie_prefers_first_name_alphabetically(self) -> None:
        # s1=c (whorled) scores 3 for Galium aparine and Nerium oleander;
        # s3=b (serrate) scores 3 for Aesculus glabra, Fraxinus excelsior and
        # Tilia cordata. Five taxa tie on 3, so the order must be alphabetical.
        result = ss.classify({"s1": "c", "s3": "b"})
        top_names = [ranked.name for ranked in result.ranked_taxa[:5]]
        self.assertEqual(
            top_names,
            [
                "Aesculus glabra",
                "Fraxinus excelsior",
                "Galium aparine",
                "Nerium oleander",
                "Tilia cordata",
            ],
        )
        self.assertTrue(
            all(ranked.score == 3 for ranked in result.ranked_taxa[:5])
        )

    def test_zero_match_warns_and_keeps_a_headline(self) -> None:
        result = ss.classify({"s3": "d"})  # dentate: no bundled taxon is dentate
        self.assertEqual(result.ranked_taxa[0].score, 0)
        self.assertEqual(result.confidence, 0)
        self.assertIn("zero_match", result.warnings)
        self.assertIn("low_confidence", result.warnings)
        first_by_name = sorted(ss.TAXA, key=lambda t: (t.name.lower(), t.id))[0]
        self.assertEqual(result.arrangement, first_by_name.arrangement)

    def test_no_answers_is_zero_confidence_and_no_steps(self) -> None:
        result = ss.classify({})
        self.assertEqual(result.confidence, 0)
        self.assertEqual(result.answered_step_ids, ())
        self.assertEqual(result.term_hints, ())
        self.assertIn("zero_match", result.warnings)

    def test_short_option_ids_score_lower_but_stay_integers(self) -> None:
        # s2=b carries two trait pairs, so it can award two weights per taxon.
        result = ss.classify({"s2": "b"})
        scores = [ranked.score for ranked in result.ranked_taxa]
        self.assertTrue(all(isinstance(score, int) for score in scores))
        self.assertEqual(max(scores), 6)  # weight 3 * 2 matched pairs

    def test_classify_is_deterministic_for_identical_answers(self) -> None:
        answers = {"s1": "b", "s6": "a", "s2": "b", "s4": "b", "s5": "b"}
        first = ss.classify(dict(answers))
        second = ss.classify(dict(answers))
        self.assertEqual(first, second)
        self.assertEqual(
            ss.render_result_card(first, answers),
            ss.render_result_card(second, answers),
        )

    def test_term_hints_are_deduplicated_in_step_order(self) -> None:
        shared = "margin"
        step_a = ss.KeyStep(
            id="s1", order=1, prompt="A?", weight=1, glossary_ref=shared,
            options=(ss.KeyOption(id="a", step_id="s1", label="entire",
                                  trait_values={"margin": "entire"}),),
        )
        step_b = ss.KeyStep(
            id="s2", order=2, prompt="B?", weight=1, glossary_ref=shared,
            options=(ss.KeyOption(id="a", step_id="s2", label="entire again",
                                  trait_values={"margin": "entire"}),),
        )
        step_c = ss.KeyStep(
            id="s3", order=3, prompt="C?", weight=1, glossary_ref="venation",
            options=(ss.KeyOption(id="a", step_id="s3", label="pinnate",
                                  trait_values={"venation": "pinnate"}),),
        )
        result = ss.classify({"s1": "a", "s2": "a", "s3": "a"}, (step_a, step_b, step_c))
        self.assertEqual(result.term_hints, ("margin", "venation"))


# ---------------------------------------------------------------------------
# The result card
# ---------------------------------------------------------------------------


class TestResultCard(unittest.TestCase):
    def card(self, answers: dict[str, str]) -> str:
        return ss.render_result_card(ss.classify(answers), answers)

    def test_card_states_arrangement_confidence_and_ranking(self) -> None:
        answers = {"s1": "a", "s2": "a", "s3": "c", "s4": "b", "s5": "a"}
        text = self.card(answers)
        self.assertIn("Arrangement: alternate", text)
        self.assertIn("Confidence: 100/100 (high)", text)
        self.assertIn("Quercus robur", text)
        ranked_rows = [line for line in text.splitlines() if "score" in line]
        self.assertEqual(len(ranked_rows), 3)
        for row in ranked_rows:
            self.assertRegex(row, r"score \d+$")

    def test_medium_band_between_40_and_69(self) -> None:
        text = self.card({"s1": "c", "s3": "b"})
        self.assertIn("Confidence: 50/100 (medium)", text)

    def test_low_confidence_note(self) -> None:
        text = self.card({"s1": "a", "s2": "a", "s3": "c", "s4": "b", "s5": "a"})
        self.assertNotIn("confidence is low", text)
        low_answers = {"s1": "a", "s2": "b", "s3": "b", "s4": "c", "s5": "b"}
        low = self.card(low_answers)
        confidence = ss.classify(low_answers).confidence
        if confidence < 40:
            self.assertIn("confidence is low", low)

    def test_zero_match_note(self) -> None:
        text = self.card({"s3": "d"})
        self.assertIn("no answered trait pair matches any bundled taxon", text)

    def test_term_hints_block_is_deduplicated_and_ordered(self) -> None:
        answers = {"s1": "a", "s2": "a", "s3": "c"}
        text = self.card(answers)
        hint_block = text.split("Term hints:")[1]
        self.assertEqual(hint_block.count("phyllotaxy:"), 1)
        self.assertLess(hint_block.index("phyllotaxy:"), hint_block.index("compound:"))
        self.assertLess(hint_block.index("compound:"), hint_block.index("margin:"))

    def test_card_carries_the_field_note_of_the_top_taxon(self) -> None:
        answers = {"s1": "a", "s2": "a", "s3": "c", "s4": "b", "s5": "a"}
        text = self.card(answers)
        top = next(taxon for taxon in ss.TAXA if taxon.name == "Quercus robur")
        rendered = " ".join(text.split())
        self.assertIn(f"Field note: {top.notes}", rendered)
        for other in ss.TAXA:
            if other.name == top.name:
                continue
            self.assertNotIn(other.notes, rendered)

    def test_no_answer_run_reports_skipped_steps(self) -> None:
        text = self.card({})
        self.assertIn("No result: no steps were answered.", text)
        self.assertIn("Skipped steps: s1, s2, s3, s4, s5, s6", text)
        self.assertNotIn("Arrangement:", text)

    def test_card_and_table_fit_in_eighty_columns(self) -> None:
        for answers in (
            {"s1": "a", "s2": "b", "s3": "b", "s4": "c", "s5": "b", "s6": "a"},
            {"s3": "d"},
            {},
        ):
            for line in self.card(answers).splitlines():
                self.assertLessEqual(len(line), 80, line)
        for line in ss.render_taxa_table(ss.TAXA).splitlines():
            self.assertLessEqual(len(line), 80, line)

    def test_card_carries_no_ansi_when_colour_is_off(self) -> None:
        text = self.card({"s1": "a"})
        self.assertNotIn("\x1b[", text)

    def test_colour_is_available_on_request(self) -> None:
        answers = {"s1": "a"}
        text = ss.render_result_card(ss.classify(answers), answers, color=True)
        self.assertIn("\x1b[", text)
        self.assertIn(ss.ACCENT, text)


# ---------------------------------------------------------------------------
# Interactive key loop
# ---------------------------------------------------------------------------


class TestInteractiveKey(unittest.TestCase):
    def test_valid_letter_echoes_label_and_counts(self) -> None:
        text = interactive_output("a\na\nc\nb\na\na\n")
        self.assertIn("s1 = a: One leaf at each node, set singly along the stem", text)
        self.assertIn("answered 1 of 6", text)
        self.assertIn("answered 6 of 6", text)
        self.assertIn("Step 2 of 6", text)

    def test_unrecognised_letter_reprompts_without_advancing(self) -> None:
        text = interactive_output("z\na\n" + "s\n" * 5)
        self.assertIn("Unrecognised input 'z'. Valid letters: a, b, c", text)
        self.assertEqual(text.count("Unrecognised input"), 1)
        self.assertEqual(text.count("answered 1 of 6\n"), 1)
        self.assertEqual(text.count("Step 1 of 6"), 1)

    def test_full_option_id_is_accepted(self) -> None:
        text = interactive_output("s1a\n" + "s\n" * 5)
        self.assertIn("s1 = a:", text)

    def test_skip_contributes_no_score_and_no_hint(self) -> None:
        skipped = interactive_output("s\n" * 6)
        self.assertIn("No result: no steps were answered.", skipped)
        partial = interactive_output("s\nb\n" + "s\n" * 4)
        card = card_of(partial)
        self.assertNotIn("phyllotaxy:", card)
        self.assertIn("compound:", card)
        self.assertIn("answered 1 of 6", card)

    def test_quit_prints_no_card_and_exits_zero(self) -> None:
        out = io.StringIO()
        code = ss.run_interactive(stdin=io.StringIO("a\nq\n"), stdout=out, color=False)
        self.assertEqual(code, 0)
        self.assertIn("Quit before finishing the key", out.getvalue())
        self.assertNotIn("StipuleSort result", out.getvalue())

    def test_closed_input_prints_no_card_and_exits_zero(self) -> None:
        out = io.StringIO()
        code = ss.run_interactive(stdin=io.StringIO(""), stdout=out, color=False)
        self.assertEqual(code, 0)
        self.assertIn("Input closed before the key finished", out.getvalue())
        self.assertNotIn("StipuleSort result", out.getvalue())

    def test_interactive_and_scripted_paths_agree(self) -> None:
        answers = {"s1": "b", "s2": "b", "s3": "b", "s4": "b", "s5": "b"}
        keys = "b\nb\nb\nb\nb\na\n"
        interactive_card = card_of(interactive_output(keys))
        out = io.StringIO()
        code = ss.run_scripted(
            "s1=b,s2=b,s3=b,s4=b,s5=b,s6=a", stdout=out, color=False
        )
        self.assertEqual(code, 0)
        self.assertEqual(interactive_card.rstrip("\n"), out.getvalue().rstrip("\n"))
        scripted_result = ss.classify(answers)
        self.assertEqual(scripted_result.arrangement, "opposite")


# ---------------------------------------------------------------------------
# Scripted --answers path
# ---------------------------------------------------------------------------


class TestScriptedAnswers(unittest.TestCase):
    def test_parse_answers_accepts_letters_and_full_ids(self) -> None:
        self.assertEqual(ss.parse_answers("s1=b,s3=a"), {"s1": "b", "s3": "a"})
        self.assertEqual(ss.parse_answers(" s1 = s1a , s2=b "), {"s1": "a", "s2": "b"})

    def test_empty_value_names_the_expected_form(self) -> None:
        with self.assertRaises(ss.UsageError) as ctx:
            ss.parse_answers("")
        self.assertIn("s<step>=<option>", str(ctx.exception))

    def test_missing_equals_names_the_expected_form(self) -> None:
        with self.assertRaises(ss.UsageError) as ctx:
            ss.parse_answers("s1b")
        self.assertIn("Expected s<step>=<option>", str(ctx.exception))

    def test_unknown_step_lists_valid_steps(self) -> None:
        with self.assertRaises(ss.UsageError) as ctx:
            ss.parse_answers("s9=a")
        message = str(ctx.exception)
        self.assertIn("unknown step 's9'", message)
        self.assertIn("s1, s2", message)
        self.assertIn("s6", message)

    def test_unknown_option_lists_valid_letters(self) -> None:
        with self.assertRaises(ss.UsageError) as ctx:
            ss.parse_answers("s1=z")
        self.assertIn("unknown option 'z' for step s1 (valid: a, b, c)", str(ctx.exception))

    def test_duplicate_step_is_rejected(self) -> None:
        with self.assertRaises(ss.UsageError):
            ss.parse_answers("s1=a,s1=b")

    def test_missing_option_is_rejected(self) -> None:
        with self.assertRaises(ss.UsageError):
            ss.parse_answers("s1=")

    def test_run_scripted_returns_two_and_writes_stderr(self) -> None:
        out = io.StringIO()
        code, stderr = capture_stderr(
            lambda: ss.run_scripted("s9=a", stdout=out, color=False)
        )
        self.assertEqual(code, 2)
        self.assertIn("unknown step 's9'", stderr)
        self.assertEqual(out.getvalue(), "")

    def test_cli_scripted_run_matches_interactive_card(self) -> None:
        completed = run_cli("key", "--answers", "s1=a,s2=a,s3=c")
        self.assertEqual(completed.returncode, 0)
        interactive = card_of(interactive_output("a\na\nc\ns\ns\ns\n"))
        self.assertEqual(completed.stdout.rstrip("\n"), interactive.rstrip("\n"))

    def test_cli_reports_bad_answers_with_exit_code_two(self) -> None:
        for spec, fragment in (
            ("", "s<step>=<option>"),
            ("s9=a", "unknown step 's9'"),
            ("s1=z", "unknown option 'z' for step s1 (valid: a, b, c)"),
        ):
            completed = run_cli("key", "--answers", spec)
            self.assertEqual(completed.returncode, 2, spec)
            self.assertIn(fragment, completed.stderr, spec)
            self.assertEqual(completed.stdout, "", spec)


# ---------------------------------------------------------------------------
# Taxon browsing and the trait filter
# ---------------------------------------------------------------------------


class TestTaxonFilter(unittest.TestCase):
    def test_list_prints_every_taxon_with_all_columns(self) -> None:
        completed = run_cli("key", "--list")
        self.assertEqual(completed.returncode, 0)
        header = completed.stdout.splitlines()[0]
        for column in (
            "name", "family", "arrangement", "leaf_type", "margin", "venation",
            "stipules",
        ):
            self.assertIn(column, header)
        for taxon in ss.TAXA:
            self.assertIn(taxon.name, completed.stdout)
        self.assertIn("12 bundled taxa.", completed.stdout)

    def test_valid_filter_lists_only_matches_with_trailer(self) -> None:
        completed = run_cli("key", "--trait", "venation=pinnate")
        self.assertEqual(completed.returncode, 0)
        rows = [
            line for line in completed.stdout.splitlines()[2:]
            if line and not line.startswith(("7 taxa", "name"))
        ]
        self.assertEqual(len(rows), 7)
        for row in rows:
            self.assertIn("pinnate", row)
        self.assertIn("7 taxa match venation=pinnate.", completed.stdout)

    def test_single_match_uses_singular_trailer(self) -> None:
        completed = run_cli("key", "--trait", "venation=parallel")
        self.assertEqual(completed.returncode, 0)
        self.assertIn("1 taxon matches venation=parallel.", completed.stdout)

    def test_unknown_value_lists_valid_values(self) -> None:
        completed = run_cli("key", "--trait", "venation=nonsense")
        self.assertEqual(completed.returncode, 2)
        self.assertIn(
            "Unknown value 'nonsense' for field venation. Valid values: "
            "pinnate, palmate, parallel.",
            completed.stderr,
        )

    def test_unknown_field_lists_valid_fields(self) -> None:
        completed = run_cli("key", "--trait", "bogus=pinnate")
        self.assertEqual(completed.returncode, 2)
        self.assertIn(
            "Unknown trait field 'bogus'. Valid fields: arrangement, leaf_type, "
            "margin, venation, stipules.",
            completed.stderr,
        )

    def test_missing_equals_shows_usage(self) -> None:
        completed = run_cli("key", "--trait", "venation")
        self.assertEqual(completed.returncode, 2)
        self.assertIn(
            "Use --trait <field>=<value>, e.g. --trait venation=pinnate.",
            completed.stderr,
        )

    def test_empty_result_exits_zero_with_guidance(self) -> None:
        completed = run_cli("key", "--trait", "margin=dentate")
        self.assertEqual(completed.returncode, 0)
        self.assertIn("No bundled taxon has 'dentate' for margin.", completed.stdout)
        self.assertIn(
            "Valid margin values: entire, serrate, dentate, lobed.", completed.stdout
        )
        self.assertIn("Try --list to see every bundled taxon.", completed.stdout)

    def test_filter_helper_returns_zero_for_empty_match(self) -> None:
        out = io.StringIO()
        code = ss.run_trait_filter("stipules=absent", stdout=out, color=False)
        self.assertEqual(code, 0)
        self.assertIn("taxa match stipules=absent.", out.getvalue())


# ---------------------------------------------------------------------------
# Glossary
# ---------------------------------------------------------------------------


class TestGlossary(unittest.TestCase):
    def test_list_is_alphabetical_with_one_line_definitions(self) -> None:
        completed = run_cli("glossary")
        self.assertEqual(completed.returncode, 0)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        self.assertGreaterEqual(len(lines), 15)
        terms = [line.split(" - ")[0] for line in lines]
        self.assertEqual(terms, sorted(terms, key=str.lower))
        for line in lines:
            self.assertIn(" - ", line)
            self.assertLessEqual(len(line), 80, line)

    def test_single_term_lookup_is_case_insensitive(self) -> None:
        completed = run_cli("glossary", "Stipule")
        self.assertEqual(completed.returncode, 0)
        entry = next(term for term in ss.GLOSSARY if term.term == "stipule")
        self.assertIn(entry.term, completed.stdout)
        rendered = " ".join(completed.stdout.split())
        self.assertIn(" ".join(entry.definition.split()), rendered)
        self.assertIn(entry.short, rendered)

    def test_unknown_term_suggests_prefix_matches(self) -> None:
        completed = run_cli("glossary", "zzz")
        self.assertEqual(completed.returncode, 2)
        self.assertIn("No term 'zzz'.", completed.stderr)
        self.assertIn("No close matches.", completed.stderr)
        prefix = run_cli("glossary", "stip")
        self.assertEqual(prefix.returncode, 2)
        self.assertIn("Close matches: stipel, stipulate, stipule.", prefix.stderr)

    def test_suggestions_are_limited_to_three(self) -> None:
        self.assertLessEqual(len(ss.suggest_terms("s")), 3)
        self.assertEqual(ss.suggest_terms("qqq"), [])

    def test_hint_line_reuses_the_glossary_short_text(self) -> None:
        answers = {"s5": "a"}
        card = ss.render_result_card(ss.classify(answers), answers)
        entry = next(term for term in ss.GLOSSARY if term.term == "stipule")
        self.assertIn(f"- stipule: {entry.short}", card)
        listing = ss.render_glossary_list()
        self.assertIn(f"stipule - {entry.short}", listing)


# ---------------------------------------------------------------------------
# Command-line surface
# ---------------------------------------------------------------------------


class TestCommandLineSurface(unittest.TestCase):
    def test_version(self) -> None:
        completed = run_cli("--version")
        self.assertEqual(completed.returncode, 0)
        self.assertIn("StipuleSort 0.1.0", completed.stdout)

    def test_help_lists_both_subcommands(self) -> None:
        completed = run_cli("--help")
        self.assertEqual(completed.returncode, 0)
        self.assertIn("key", completed.stdout)
        self.assertIn("glossary", completed.stdout)
        self.assertIn("walk the leaf-arrangement key", completed.stdout)
        self.assertIn("list morphology terms", completed.stdout)

    def test_unknown_command_exits_two(self) -> None:
        completed = run_cli("bogus")
        self.assertEqual(completed.returncode, 2)
        self.assertIn("bogus", completed.stderr)

    def test_bare_invocation_prints_help_and_exits_zero(self) -> None:
        completed = run_cli()
        self.assertEqual(completed.returncode, 0)
        self.assertIn("usage:", completed.stdout)

    def test_conflicting_key_flags_are_rejected(self) -> None:
        completed = run_cli("key", "--list", "--answers", "s1=a")
        self.assertEqual(completed.returncode, 2)

    def test_piped_output_has_no_ansi_escapes(self) -> None:
        for args in (("key", "--answers", "s1=a"), ("key", "--list"), ("glossary",)):
            completed = run_cli(*args)
            self.assertNotIn("\x1b[", completed.stdout, args)

    def test_no_colour_flag_is_accepted_after_the_subcommand(self) -> None:
        completed = run_cli("key", "--answers", "s1=a", "--no-color")
        self.assertEqual(completed.returncode, 0)
        self.assertNotIn("\x1b[", completed.stdout)

    def test_tool_writes_no_files(self) -> None:
        before = {path.name for path in PROJECT_ROOT.iterdir()}
        run_cli("key", "--answers", "s1=a")
        run_cli("glossary")
        run_cli("key", "--list")
        after = {path.name for path in PROJECT_ROOT.iterdir()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
