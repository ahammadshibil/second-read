"""Offline checks for the public examples and invalid AI responses."""

import io
import json
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from pathlib import Path

review = import_module("skills.second-read.scripts.review")
EXAMPLES = Path(__file__).parent / "examples"


class BacktestTests(unittest.TestCase):
    def test_separate_idea_team_and_access(self):
        vote = dict(idea="yes", bet="yes", call="invest", offer="priced")
        votes = {"a": vote, "b": vote | dict(call="pass"),
                 "c": vote | dict(offer="missing", call="unpriced"),
                 "d": vote | dict(offer="closed", call="pass"),
                 "e": vote | dict(idea="unclear", bet="no", call="pass", offer="missing")}
        history = dict(a="pass", b="invest", c="invest", d=None, e="pass")
        with redirect_stdout(io.StringIO()) as report:
            review.backtest(votes, history)
        result = report.getvalue()
        self.assertIn("Ideas yes 4/5 | teams yes 4/5 | invest 1/2 priced", result)
        self.assertIn("Missing terms 2 | closed 1", result)
        self.assertIn("Both invest 0 | both pass 0 | different 2 | excluded 3", result)
        self.assertIn("Reviewer only 1 | committee only 1", result)

    def test_no_priced_offers(self):
        vote = dict(idea="yes", bet="yes", call="unpriced", offer="missing")
        with redirect_stdout(io.StringIO()) as report:
            review.backtest({"a": vote}, {"a": "invest"})
        self.assertIn("no priced offers", report.getvalue())
        self.assertIn("excluded 1", report.getvalue())

    def test_inconsistent_entries_are_rejected(self):
        vote = dict(idea="yes", bet="yes", call="invest", offer="priced")
        for change in ({"bet": "no"}, {"offer": "closed"}, {"offer": "missing"},
                       {"offer": "guessed"}, {"idea": "fund"}, {"call": "unpriced"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.backtest({"a": vote | change}, {"a": "invest"})
        with self.assertRaises(ValueError):
            review.backtest({"a": "pass", "b": vote}, {"a": None, "b": "pass"})

    def test_compare_investment_votes(self):
        votes = {"a": "invest", "b": "unpriced", "c": "pass", "d": "pass", "e": "pass"}
        recorded = {"a": "invest", "b": "invest", "c": None, "d": "invest", "e": "pass"}
        with redirect_stdout(io.StringIO()) as report:
            review.backtest(votes, recorded)
        self.assertIn("d | reviewer pass | committee invest", report.getvalue())
        self.assertIn("Both invest 1 | both pass 1 | different 1 | excluded 2", report.getvalue())

    def test_mismatched_or_invalid_votes(self):
        for votes, recorded in [({"a": "pass"}, {"b": "invest"}),
                                ({"a": "advance"}, {"a": "invest"}),
                                ({"a": "pass"}, {"a": 0})]:
            with self.assertRaises(ValueError):
                review.backtest(votes, recorded)

    def test_paired_and_missing(self):
        with redirect_stdout(io.StringIO()) as report:
            review.forecast({"a": 50, "b": 0}, {"b": 100, "a": 80}, {"a": 1, "b": None})
        self.assertIn("Resolved 1/2 | unknown IDs: b", report.getvalue())
        self.assertIn("before 0.25000 | after 0.04000", report.getvalue())
        self.assertIn("-0.60500 to +0.39500", report.getvalue())

    def test_no_resolved_events(self):
        with redirect_stdout(io.StringIO()) as report:
            review.forecast({"a": 60}, {"a": 20}, {"a": None})
        self.assertNotIn("Brier", report.getvalue())
        self.assertIn("-0.32000 to +0.48000", report.getvalue())

    def test_reject_invalid_pairs(self):
        for changed, outcome in [({"b": 50}, 0), ({"a": True}, 1), ({"a": 101}, 0),
                                 ({"a": 30}, False), ({"a": 30}, "unknown")]:
            with self.assertRaises(ValueError):
                review.forecast({"a": 50}, changed, {"a": outcome})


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

    def test_deep_tech_is_opt_in(self):
        guide = review.DEEP_TECH.read_text(encoding="utf-8").strip()
        claim_id, prompt = review.prepare(self.case | {"mode": "deep-tech"})
        self.assertIn(guide, prompt)
        self.assertNotIn(guide, self.prompt)
        sectors = review.SECTORS.read_text(encoding="utf-8").strip()
        self.assertIn(sectors, prompt)
        self.assertNotIn(sectors, self.prompt)
        self.assertNotEqual(claim_id, self.case_id)
        with self.assertRaisesRegex(ValueError, "case ID"):
            review.check(self.answer, self.case, claim_id)
        with self.assertRaisesRegex(ValueError, "mode"):
            review.prepare(self.case | {"mode": "typo"})

    def test_deep_tech_answer_contract(self):
        case = review.read(EXAMPLES / "deep-tech.json")
        answer = review.read(EXAMPLES / "deep-tech-answer.json")
        case_id, _ = review.prepare(case)
        self.assertEqual(review.check(answer, case, case_id),
                         ("contradicted", {"line", "bench"}, None))
        for key in ("comparison", "limit", "next_check"):
            for invalid in ("  ", None, 1):
                with self.subTest(key=key, invalid=invalid), self.assertRaisesRegex(ValueError, key):
                    review.check(answer | {key: invalid}, case, case_id)
        with self.assertRaisesRegex(ValueError, "quote"):
            review.check(answer | {"evidence": [{"source": "line", "quote": "matched accuracy"}]},
                         case, case_id)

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


class PreSeedTests(unittest.TestCase):
    def setUp(self):
        self.case = review.read(EXAMPLES / "pre-seed.json")
        self.answer = review.read(EXAMPLES / "pre-seed-answer.json")
        self.case_id, self.prompt = review.prepare(self.case)

    def test_sector_context_precedes_scores(self):
        for case in (self.case, self.case | {"mode": "round", "stage": "seed"}):
            _, prompt = review.prepare(case)
            self.assertIn(review.SECTORS.read_text(encoding="utf-8").strip(), prompt)
        result = review.check(self.answer, self.case, self.case_id)
        for field in ("comparison", "limit"):
            self.assertLess(result.index(self.answer[field]), result.index("Science |"))
            with self.assertRaisesRegex(ValueError, "comparison and limit"):
                review.check(self.answer | {field: " "}, self.case, self.case_id)

    def test_other_three_scores_from_marks(self):
        self.assertIn(review.PRE_SEED.read_text(encoding="utf-8").strip(), self.prompt)
        result = review.check(self.answer, self.case, self.case_id)
        self.assertIn("Science | 8/10", result)
        self.assertIn("Differentiation | 7/10", result)
        self.assertIn("Potential defensibility | 3/10", result)
        for key in review.AXES:
            self.assertIn(self.answer[key]["proof"], result)

    def test_idea_leads_and_needs_its_own_basis(self):
        result = review.check(self.answer, self.case, self.case_id)
        self.assertLess(result.index("Ambition | 6/10"), result.index("Comparison |"))
        uncertain = self.answer["idea"] | {"points": [2, 2, 1, None, 1], "verdict": "unclear"}
        result = review.check(self.answer | {"idea": uncertain}, self.case, self.case_id)
        self.assertIn("Ambition | 6-8/10", result)
        self.assertIn("Science | 8/10", result)
        for change in ({"verdict": "invest"}, {"insight": " "}, {"change": None},
                       {"value": ""}, {"ceiling": ""}, {"evidence": []},
                       {"points": [2] * 4}, {"confidence": "certain"},
                       {"evidence": [{"source": "team", "quote": "Infinite savings"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.check(self.answer | {"idea": self.answer["idea"] | change}, self.case, self.case_id)

    def test_unknown_and_adverse_are_different(self):
        for last, expected in [(None, "6-8/10"), (0, "6/10"), (2, "8/10")]:
            axis = self.answer["science"] | {"points": [2, 2, 1, 1, last]}
            result = review.check(self.answer | {"science": axis}, self.case, self.case_id)
            self.assertIn("Science | " + expected, result)
            self.assertIn("Differentiation | 7/10", result)

    def test_invalid_scorecards(self):
        for key in review.AXES:
            with self.assertRaises(ValueError):
                review.check({k: v for k, v in self.answer.items() if k != key}, self.case, self.case_id)
        for change in ({"points": [1]}, {"points": [1, 1, 1, True, 1]},
                       {"points": [2, 2, -1, 1, 1]}, {"points": [0, 0, 3, 2, 2]},
                       {"proof": " "}, {"reason": ""}, {"confidence": "certain"},
                       {"next_check": None}, {"evidence": []},
                       {"evidence": [{"source": "site", "quote": "Guaranteed savings"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                row = self.answer["differentiation"] | change
                review.check(self.answer | {"differentiation": row}, self.case, self.case_id)

    def test_company_is_part_of_prompt_id(self):
        other_id, _ = review.prepare(self.case | {"company": "Another team"})
        with self.assertRaisesRegex(ValueError, "case ID"):
            review.check(self.answer, self.case, other_id)
        for change in ({"company": ""}, {"claim": "a single claim"}, {"metric": "percent"}):
            with self.assertRaises(ValueError):
                review.prepare(self.case | change)


class RoundTests(unittest.TestCase):
    def setUp(self):
        self.case = review.read(EXAMPLES / "pre-seed.json") | {
            "mode": "round", "stage": "seed", "scores": True, "pricing": True}
        self.case_id, _ = review.prepare(self.case)
        self.decision = dict(bet="yes", call="unpriced", entry="Seed proposal, undated",
                             price="Need the offer and capital to reach a plant decision",
                             reversal="Pass if joint losses erase the savings",
                             team=dict(judgment=None, growth=None, evidence=[],
                                       coaching="I can introduce a plant manager. The founders must choose what to learn.",
                                       revisit="What would make you keep a sealed panel?"),
                             business="Storage panels",
                             opening="Factory requires 12% savings at equal uptime",
                             bridge="Panel access alone leaves rivals free to copy",
                             miss="We could overlook how downtime keeps small plants out of this market.",
                             countercase="The supplier could give the same service access to every competitor.",
                             evidence=[{"source": "team", "quote": "No company prototype or sales."}])
        self.answer = review.read(EXAMPLES / "pre-seed-answer.json") | {
            "case_id": self.case_id, "decision": self.decision}

    def test_founder_observation_is_separate_from_the_vote_and_scores(self):
        source = "I kept the cheaper design after the plant showed me its repair logs."
        case = self.case | {"sources": self.case["sources"] | {"meeting": source}}
        key, prompt = review.prepare(case)
        self.assertIn("decision.team", prompt)
        self.assertIn("Who Gets to Build", prompt)
        team = self.decision["team"] | dict(
            judgment="The founder used plant records to defend a choice.",
            evidence=[{"source": "meeting", "quote": source}])
        answer = self.answer | {"case_id": key, "decision": self.decision | {"team": team}}
        result = review.check(answer, case, key)
        self.assertIn("sources meeting", result)
        self.assertIn(team["judgment"], result)
        self.assertIn("Change over time | Not established", result)
        self.assertIn(team["coaching"], result)
        self.assertIn(team["revisit"], result)
        self.assertIn("Ambition | 6/10", result)
        self.assertIn("Back the bet: yes", result)

    def test_both_perspectives_start_from_one_checked_passage_before_either_vote(self):
        quote = "A fitter offered her weekend to inspect our drawing after I showed her the repair logs."
        case = dict(mode="round", stage="pre-seed", company=self.case["company"],
                    sources=self.case["sources"] | {"interview": quote})
        key, _ = review.prepare(case)
        citation = {"source": "interview", "quote": quote}
        idea = {k: v for k, v in self.answer["idea"].items() if k not in ("points", "confidence")}
        decision = {k: v for k, v in self.decision.items() if k not in ("call", "price")}
        decision.update(
            evidence=[citation, *decision["evidence"]],
            miss="The founder could bring repair expertise into design before hiring a team.",
            countercase="The fitter may be doing a friend a favour.",
            team=decision["team"] | dict(judgment="Used repair logs to interest a fitter.", evidence=[citation]))
        answer = dict(case_id=key, idea=idea, decision=decision)
        for vote in ("yes", "no"):
            opening = ("Worth risking a one-off favour." if vote == "yes"
                       else "The case depends too heavily on continued access.")
            result = review.check(answer | {"decision": decision | dict(bet=vote, opening=opening)}, case, key)
            self.assertEqual(result.count(quote), 1)
            for field in ("miss", "countercase"):
                self.assertLess(result.index(quote), result.index(decision[field]))
                self.assertLess(result.index(decision[field]), result.index("Back the bet: " + vote))
            self.assertIn(opening, result)
            self.assertIn("Change over time | Not established", result)
        duplicate = "  " + decision["miss"].upper() + "  "
        with self.assertRaisesRegex(ValueError, "distinct"):
            review.check(answer | {"decision": decision | dict(countercase=duplicate)}, case, key)
        with self.assertRaisesRegex(ValueError, "quote"):
            changed = [citation | dict(quote="The fitter joined full time."), *decision["evidence"][1:]]
            review.check(answer | {"decision": decision | dict(evidence=changed)}, case, key)

    def test_change_can_be_documented_in_one_dated_account(self):
        source = "In May I asked about power. By June I asked what a shutdown cost."
        case = self.case | {"sources": {"meeting": source, **self.case["sources"]}}
        key, _ = review.prepare(case)
        team = self.decision["team"] | dict(
            growth="The founder reports changing the question from power to downtime.",
            evidence=[{"source": "meeting", "quote": source}])
        answer = self.answer | {"case_id": key, "decision": self.decision | {"team": team}}
        self.assertIn(team["growth"], review.check(answer, case, key))
        for field in ("growth", "judgment"):
            incomplete = {k: v for k, v in team.items() if k != field}
            with self.assertRaises(ValueError):
                review.check(answer | {"decision": self.decision | {"team": incomplete}}, case, key)

    def test_founder_claim_needs_its_own_quotes_and_a_way_to_reconsider(self):
        for delta in ({"signal": "positive"}, {"growth": "Learned rapidly"}, {"growth": " "},
                      {"judgment": "Original thinker"}, {"judgment": ""}, {"coaching": " "}, {"revisit": None},
                      {"judgment": "Reconsidered", "evidence": [{"source": "team", "quote": "Open to advice"}]}):
            team = self.decision["team"] | delta
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                review.check(self.answer | {"decision": self.decision | {"team": team}}, self.case, self.case_id)

    def test_round_label_does_not_move_marks(self):
        early = self.case | {"stage": "pre-seed"}
        early_id, _ = review.prepare(early)
        self.assertNotEqual(early_id, self.case_id)
        with self.assertRaisesRegex(ValueError, "case ID"):
            review.check(self.answer, early, early_id)
        for case, key in [(early, early_id), (self.case, self.case_id)]:
            output = review.check(self.answer | {"case_id": key}, case, key)
            self.assertIn("Science | 8/10", output)
            self.assertIn("Differentiation | 7/10", output)
            self.assertIn("Potential defensibility | 3/10", output)
            self.assertIn(case["stage"].capitalize() + " | Back the bet: yes | Cheque: unpriced", output)

    def test_round_defaults_to_a_qualitative_vote(self):
        case = {k: v for k, v in self.case.items() if k not in ("pricing", "scores")}
        decision = {k: v for k, v in self.decision.items() if k not in ("call", "price")}
        for scored in (False, True):
            packet = case | {"scores": True} if scored else case
            key, prompt = review.prepare(packet)
            self.assertNotIn("Calculate the initial stake", prompt)
            self.assertNotIn("call to invest", prompt)
            answer = self.answer | {"decision": decision, "case_id": key}
            if not scored:
                idea = {k: v for k, v in answer["idea"].items() if k not in ("points", "confidence")}
                answer = dict(case_id=key, idea=idea, decision=decision)
            result = review.check(answer, packet, key)
            if not scored:
                self.assertNotIn(" confidence", result)
                self.assertNotIn("Set signal", prompt)
            for field in ("miss", "countercase"):
                self.assertIn(decision[field], result)
                self.assertLess(result.index(decision[field]), result.index("Back the bet:"))
                with self.assertRaises(ValueError):
                    review.check(answer | {"decision": decision | {field: ""}}, packet, key)
            self.assertIn("Back the bet: yes", result)
            self.assertEqual("/10" in result, scored)
            self.assertNotIn("Cheque:", result)
            self.assertNotIn("Price |", result)
            for field in ("call", "price"):
                with self.assertRaisesRegex(ValueError, "pricing"):
                    review.check(answer | {"decision": decision | {field: self.decision[field]}}, packet, key)
        with self.assertRaisesRegex(ValueError, "pricing"):
            review.prepare(case | {"pricing": "false"})

    def test_investment_without_scores(self):
        case = self.case | {"scores": False, "stage": "pre-seed"}
        key, prompt = review.prepare(case)
        self.assertIn("Omit scores and forecasts", prompt)
        self.assertNotIn("Pre-seed deep-tech scorecard", prompt)
        self.assertNotIn("Include one object per axis", prompt)
        for bet, call in [("yes", "invest"), ("yes", "pass"), ("yes", "unpriced"), ("no", "pass")]:
            idea = {k: v for k, v in self.answer["idea"].items() if k not in ("points", "confidence")}
            answer = {"case_id": key, "idea": idea, "decision": self.decision | {"bet": bet, "call": call}}
            result = review.check(answer, case, key)
            self.assertIn(f"Back the bet: {bet} | Cheque: {call}", result)
            self.assertIn("Worth pursuing: yes", result)
            self.assertNotIn("/10", result)
        with self.assertRaises(ValueError):
            review.check(answer | {"idea": self.answer["idea"]}, case, key)
        with self.assertRaises(ValueError):
            review.check({"case_id": key, "decision": self.decision}, case, key)
        with self.assertRaises(ValueError):
            review.prepare(case | {"scores": 0})
        with self.assertRaises(ValueError):
            review.check(answer | {"science": {}}, case, key)

    def test_same_idea_survives_a_price_pass(self):
        self.assertIn("idea", self.answer)
        for call, price in (("invest", "Affordable"), ("pass", "Too expensive")):
            decision = self.decision | {"call": call, "price": price}
            result = review.check(self.answer | {"decision": decision}, self.case, self.case_id)
            self.assertLess(result.index("Ambition | 6/10"), result.index("Cheque: " + call))
            self.assertIn(self.answer["idea"]["value"], result)
            self.assertIn(price, result)

    def test_answers_are_thesis_specific(self):
        component = self.case | {"thesis": "Replaceable panel"}
        system = self.case | {"thesis": "Whole factory savings"}
        key, prompt = review.prepare(component)
        other, _ = review.prepare(system)
        self.assertIn(component["thesis"], prompt)
        answer = self.answer | {"case_id": key}
        result = review.check(answer, component, key)
        for detail in (component["thesis"], self.decision["bridge"], self.decision["opening"],
                       answer["science"]["reason"], answer["science"]["next_check"]):
            self.assertIn(detail, result)
        with self.assertRaisesRegex(ValueError, "case ID"):
            review.check(answer, system, other)
        with self.assertRaisesRegex(ValueError, "thesis"):
            review.prepare(self.case | {"thesis": " "})

    def test_stage_and_cited_decision_required(self):
        for stage in ("growth", "", None):
            with self.assertRaisesRegex(ValueError, "stage"):
                review.prepare(self.case | {"stage": stage})
        for change in ({"call": "advance"}, {"call": "hold"}, {"bet": "maybe"},
                       {"bet": "no", "call": "invest"}, {"bet": "no", "call": "unpriced"},
                       {"price": ""}, {"reversal": ""}, {"entry": ""}, {"team": " "}, {"miss": None},
                       {"opening": ""}, {"bridge": None}, {"business": ""}, {"countercase": 4}, {"evidence": []},
                       {"evidence": [{"source": "team", "quote": "Fully funded"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.check(self.answer | {"decision": self.decision | change},
                             self.case, self.case_id)
