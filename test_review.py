"""Offline checks for the public examples and invalid AI responses."""

import io
import json
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from pathlib import Path

review = import_module("skills.second-read.scripts.review")
EXAMPLES = Path(__file__).parent / "examples"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.case = review.read(EXAMPLES / "case.json")
        self.answer = review.read(EXAMPLES / "a.json")
        self.case_id, self.prompt = review.prepare(self.case)

    def checked(self, **changes):
        return review.check(self.answer | changes, self.case, self.case_id)

    def test_prompt_matches_saved_answer(self):
        self.assertIn(self.answer["case_id"], self.prompt)
        self.assertIn(self.case["claim"], self.prompt)
        self.assertEqual(self.checked(), ("contradicted", {"log"}, 0))

    def test_changed_input_breaks_comparison(self):
        for change in ({"claim": "Fewer errors"}, {"metric": "Count"}, {"sources": {"log": "new"}}):
            other_id, _ = review.prepare(self.case | change)
            with self.assertRaisesRegex(ValueError, "case ID"):
                review.check(self.answer, self.case, other_id)

    def test_canonical_source_order(self):
        reversed_sources = dict(reversed(list(self.case["sources"].items())))
        self.assertEqual(review.prepare(self.case | {"sources": reversed_sources}),
                         (self.case_id, self.prompt))

    def test_no_implicit_or_empty_sources(self):
        for sources in ({}, {"": "x"}, {"id": " "}, ["x"]):
            with self.assertRaises(ValueError):
                review.prepare({"claim": "x", "sources": sources})
        with self.assertRaises(ValueError):
            json.loads('{"s": "first", "s": "second"}', object_pairs_hook=review.unique_keys)

    def test_unresolved_can_abstain(self):
        self.assertEqual(self.checked(verdict="unresolved", evidence=[], value=None),
                         ("unresolved", set(), None))
        with self.assertRaises(ValueError):
            self.checked(evidence=[])

    def test_invalid_replies(self):
        for change in ({"reason": " "}, {"verdict": "likely"}, {"evidence": [None]},
                       {"evidence": [{"source": "log", "quote": " "}]},
                       {"evidence": [{"source": "log", "quote": "40% fewer picking errors"}]},
                       {"evidence": [{"source": "unknown", "quote": "audit"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.checked(**change)

    def test_numeric_contract(self):
        for value in (True, float("nan"), float("inf"), "40%"):
            with self.assertRaises(ValueError):
                self.checked(value=value)
        del self.case["metric"]
        with self.assertRaises(ValueError):
            self.checked(value=0)
        self.assertIsNone(self.checked(value=None)[2])

    def test_disagreement_survives_exact_quote_check(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = review.compare(self.case, self.case_id,
                                    [EXAMPLES / f"{x}.json" for x in "abc"])
        self.assertEqual(status, 0)
        self.assertIn("contradicted 2, supported 1", output.getvalue())
        self.assertIn("Range 40", output.getvalue())

    def test_invalid_files_do_not_manufacture_agreement(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = review.compare(self.case, self.case_id,
                                    [EXAMPLES / x for x in ("a.json", "a.json", "missing")])
        self.assertEqual(status, 1)
        self.assertIn("1/3 files passed", output.getvalue())
        self.assertNotIn("Range", output.getvalue())
