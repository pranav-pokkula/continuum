import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from engine.challenges import analyze, certify, load_model, synthesize, validate_model, verify_certificate
from engine.challenges.evidence import native_counter

ROOT=Path(__file__).resolve().parents[2]
COUNTER=ROOT/"challenges/counter.json"
MAILBOX=ROOT/"challenges/mailbox.json"
FIXTURES=ROOT/"challenges/fixtures"
NATIVE=ROOT/"evidence/challenges/qnx-counter"


class ChallengeTests(unittest.TestCase):
    def test_blind_witness_and_conditional_resolution(self):
        m=load_model(COUNTER)
        r=analyze(m,FIXTURES/"counter")
        self.assertTrue(r["blind_spot"])
        self.assertEqual(r["witness"][0]["state_specific_actions"],{"before":"retry","after":"skip"})
        r=analyze(m,FIXTURES/"counter",["inspect"])
        self.assertEqual(r["policy"]["after+before"]["branches"],{"applied":"seen_applied","absent":"seen_absent"})
        self.assertEqual(r["policy"]["seen_absent"]["action"],"retry")
        self.assertEqual(r["policy"]["seen_applied"]["action"],"skip")

    def test_distinct_workload_and_multistep_policy(self):
        m=load_model(MAILBOX)
        c=certify(m,FIXTURES/"mailbox")
        self.assertEqual(set(c["nodes"]["staged"]["branches"]),{"copy_done","index_offline"})
        self.assertEqual(verify_certificate(m,FIXTURES/"mailbox",c)["choices"],4)

    def test_native_observations_support_both_counter_interventions(self):
        m=load_model(COUNTER)
        for bundle in (NATIVE,ROOT/"evidence/challenges/qnx-counter-repeat"):
            r=analyze(m,bundle)
            self.assertEqual(r["classification"],"actual_native_qnx")
            self.assertTrue(r["blind_spot"])
            for option,count in (("inspect",4),("receipt",2)):
                c=certify(m,bundle,[option])
                self.assertEqual(verify_certificate(m,bundle,c)["nodes"],count)

    def test_checker_never_asks_planner_for_a_decision(self):
        m=load_model(MAILBOX)
        c=certify(m,FIXTURES/"mailbox")
        with patch("engine.challenges.planner.solve",side_effect=RuntimeError("must not replan")):
            self.assertTrue(verify_certificate(m,FIXTURES/"mailbox",c)["accepted"])

    def test_different_acquisition_cannot_replace_certificate_source(self):
        m=load_model(COUNTER)
        c=certify(m,NATIVE,["receipt"])
        with self.assertRaisesRegex(ValueError,"experiment|manifest|evidence"):
            verify_certificate(m,ROOT/"evidence/challenges/qnx-counter-repeat",c)

    def test_missing_data_leaves_result_inconclusive(self):
        r=analyze(load_model(COUNTER),None)
        self.assertEqual((r["verdict"],r["blind_spot"]),("INCONCLUSIVE",False))

    def test_enumerated_cost_is_proven_only_in_catalog(self):
        m=load_model(COUNTER)
        r=synthesize(m,NATIVE)
        self.assertEqual((r["tested_sets"],r["minimum_cost"],r["solutions"]),(4,1,[["inspect"]]))
        self.assertEqual([c["validation"] for c in r["candidates"]],["rejected","experimentally_validated","experimentally_validated","model_validated"])

    def test_native_counter_rejects_full_but_wrong_terminal_measurement(self):
        data=[json.loads(line) for line in (NATIVE/"events.jsonl").read_text().splitlines()]
        row=next(x for x in data if x["check"]=="before.skip")
        row.update(final_count=2,observed="duplicate_effect",duplicate_count=1)
        with self.assertRaisesRegex(ValueError,"destination"):
            native_counter(data)

    def test_native_counter_rejects_unobserved_boundary(self):
        data=[json.loads(line) for line in (NATIVE/"events.jsonl").read_text().splitlines()]
        data[0]["exit_status"]=1
        with self.assertRaisesRegex(ValueError,"interrupted"):
            native_counter(data)

    def test_complete_native_acquisition_needs_all_cells(self):
        data=[json.loads(line) for line in (NATIVE/"events.jsonl").read_text().splitlines()]
        with self.assertRaisesRegex(ValueError,"eight"):
            native_counter(data[1:])

    def test_distinguishable_native_outcomes_split_initial_observation(self):
        data=[json.loads(line) for line in (NATIVE/"events.jsonl").read_text().splitlines()]
        for row in data:
            if row["boundary"]=="after":
                row["client_errno"]+=1
        _,vis=native_counter(data)
        self.assertNotEqual(vis["before"],vis["after"])

    def test_unsupported_or_ambiguous_inputs(self):
        m=load_model(COUNTER)
        m["actions"]["retry"]["from"]["before"][0]["shell"]="do-something"
        with self.assertRaisesRegex(ValueError,"unexpected"):
            validate_model(m)
        with self.assertRaisesRegex(ValueError,"unsupported intervention"):
            analyze(load_model(COUNTER),NATIVE,["invented"])


class IntermediateBlindSpotTests(unittest.TestCase):
    def test_distinct_outcomes_after_a_single_initial_state(self):
        from engine.challenges.evidence import context
        from engine.challenges.planner import _analyze
        model=load_model(COUNTER)
        ctx=context(model,FIXTURES/"counter")
        model["states"]["start"]=copy.deepcopy(model["states"]["before"])
        model["states"]["start"]["observation"]="ready"
        model["initial"]={"start":"issued"}
        model["actions"]["send"]={"requires":[],"from":{"start":[
            {"outcome":"exit-before","to":"before","check":"issued.before"},
            {"outcome":"exit-after","to":"after","check":"issued.after"}]}}
        validate_model(model)
        ctx["visible"]={"start":"ready"}
        for label in ("issued","issued.before","issued.after"):
            ctx["probes"][label]={"lines":[1],"verdict":"PASS"}
        result=_analyze(model,ctx,set())
        self.assertEqual(result["verdict"],"FAIL")
        self.assertTrue(result["blind_spot"])
        self.assertEqual(result["witness"][0]["path"][0]["action"],"send")
        self.assertEqual(result["witness"][0]["state_specific_actions"],{"before":"retry","after":"skip"})
