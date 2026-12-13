import copy
import itertools
import json
import random
import unittest
from pathlib import Path
from engine import plan
from engine.baselines import compare
from engine.evidence import read_bundle
from engine.planner import analyse
from engine.scenario import digest, load, parse_json, state_id, validate_scenario

ROOT = Path(__file__).resolve().parents[2]


def example(name="industrial"):
    scenario = load(ROOT / "scenarios/examples" / (name + ".json"))
    _, events = read_bundle(ROOT / "scenarios/fixtures" / name)
    return scenario, events


class PlannerTest(unittest.TestCase):
    def setUp(self):
        self.s, self.events = example()

    def run_plan(self):
        validate_scenario(self.s)
        return analyse(self.s, self.events, "synthetic_fixture", "test")

    def override(self, key, verdict):
        next(e for e in self.events if e["check"] == key)["verdict"] = verdict

    def test_safe_order_and_rank(self):
        r = self.run_plan()
        self.assertEqual(r["normal_sequence"], ["upgrade-controller","upgrade-sensor","upgrade-config","take-snapshot","migrate"])
        self.assertEqual(r["policy"]["protected"]["action"],"restore-and-rollback")
        for n, choice in r["policy"].items():
            for b in choice["branches"]:
                self.assertLess(r["policy"].get(b["to"],{"rank":0})["rank"], choice["rank"])

    def test_dependency_baseline_misses_persistence(self):
        self.s["actions"] = [a for a in self.s["actions"] if a["id"] != "take-snapshot"]
        r = self.run_plan()
        scores = compare(self.s,r)
        self.assertEqual([scores[k] for k in ("final_release_only","dependency_dag","normal_cross_version")],["PASS"]*3)
        self.assertEqual(scores["immediate_rollback"],"FAIL")
        self.assertEqual(r["verdict"],"FAIL")

    def test_no_observations(self):
        r = plan(self.s)
        self.assertEqual((r["verdict"],r["classification"],r["coverage"]["evidenced_edges"]),("INCONCLUSIVE","unavailable",0))
        self.assertEqual(r["policy"],{})

    def test_absent_terminal_health(self):
        self.events = [e for e in self.events if e["check"] != "desired.health"]
        self.assertEqual(self.run_plan()["verdict"],"INCONCLUSIVE")

    def test_fail_health(self):
        self.override("restored.health","FAIL")
        self.assertEqual(self.run_plan()["verdict"],"FAIL")

    def test_unknown_checkpoint(self):
        self.override("protected_migrate.interrupt","UNKNOWN")
        self.assertEqual(self.run_plan()["verdict"],"INCONCLUSIVE")

    def test_counterexample_refs(self):
        r = self.run_plan()
        c = next(c for c in r["counterexamples"] if c["action"] == "rollback")
        self.assertEqual(c["trace"][-2:], ["migrate.interrupt","rollback.exposed"])
        self.assertIn("config 1 rejects schema 2",c["observed"])
        self.assertIn("/events.jsonl#",c["evidence"][0])

    def test_no_counterexample_on_unobserved_prefix(self):
        self.override("controller.upgrade","UNKNOWN")
        self.assertFalse(any(c["action"] == "rollback" for c in self.run_plan()["counterexamples"]))

    def test_different_history_different_state(self):
        base = self.s["states"]["config_ready"]
        changed = copy.deepcopy(base)
        changed["history"].append("aborted_write")
        self.assertNotEqual(state_id(base), state_id(changed))

    def test_version_tuple_does_not_collapse_different_data(self):
        a,b = [self.s["states"][k] for k in ("sensor_ready","bad_rollback")]
        self.assertEqual(a["versions"],b["versions"])
        self.assertNotEqual(state_id(a),state_id(b))

    def test_stable_identity(self):
        a = self.s["states"]["initial"]
        reordered = {k:a[k] for k in reversed(list(a))}
        reordered["contracts"] = list(reversed(a["contracts"]))
        self.assertEqual(state_id(a),state_id(reordered))

    def test_states_limited(self):
        self.s["limits"]["states"] = 1
        r = self.run_plan()
        self.assertEqual((r["coverage"]["explored_states"],r["verdict"]),(1,"INCONCLUSIVE"))
        self.assertTrue(r["coverage"]["unexplored_states"])

    def test_edges_limited(self):
        self.s["limits"]["edges"] = 1
        r = self.run_plan()
        self.assertEqual((len(r["edges"]),r["verdict"]),(1,"INCONCLUSIVE"))

    def test_repeated_observation_conflict(self):
        self.events.append({"check":"sensor.upgrade","verdict":"FAIL","observed":"inconsistent"})
        self.assertEqual(self.run_plan()["verdict"],"FAIL")
        self.events.reverse()
        self.assertEqual(self.run_plan()["verdict"],"FAIL")

    def test_intermediate_explicit_health_failure_blocks_route(self):
        self.s["states"]["sensor_ready"]["health"] = "intermediate.health"
        self.s["checks"]["intermediate.health"] = {"contract":"service_health","expected":"active components healthy"}
        self.events.append({"check":"intermediate.health","verdict":"FAIL","observed":"self-check failed"})
        self.assertEqual(self.run_plan()["verdict"],"FAIL")
        self.events.pop()
        self.assertEqual(self.run_plan()["verdict"],"INCONCLUSIVE")

    def test_initial_failure_overrides_successful_path(self):
        self.override("initial.health","FAIL")
        self.assertEqual(self.run_plan()["verdict"],"FAIL")

    def test_independent_second_workload(self):
        self.s,self.events = example("relay")
        r = self.run_plan()
        self.assertEqual(r["normal_sequence"],["upgrade-consumer","drain-queue"])
        self.assertEqual(r["policy"]["uncertain"]["action"],"retry-delivery")

    def test_determinism_under_action_permutation(self):
        before = self.run_plan()
        self.s["actions"].reverse()
        after = self.run_plan()
        self.assertEqual(before["policy"],after["policy"])
        self.assertEqual(before["edges"],after["edges"])

    def test_budget_does_not_reset(self):
        self.s["states"]["protected"]["fault_budget"] = 1
        with self.assertRaisesRegex(ValueError,"fault budget"):
            self.run_plan()

    def test_unsupported_operation(self):
        self.s["actions"][0]["kind"] = "run-shell"
        with self.assertRaisesRegex(ValueError,"action.kind"):
            self.run_plan()

    def test_action_must_have_normal_outcome(self):
        self.s["actions"][0]["outcomes"] = {"failed_restart":self.s["actions"][0]["outcomes"]["normal"]}
        with self.assertRaisesRegex(ValueError,"normal"):
            self.run_plan()

    def test_terminal_requires_evidence(self):
        self.s["states"]["desired"]["health"] = None
        with self.assertRaisesRegex(ValueError,"health"):
            self.run_plan()

    def test_recovery_requires_fault(self):
        self.s["approved_recovery"] = ["initial"]
        with self.assertRaisesRegex(ValueError,"consumed"):
            self.run_plan()

    def test_duplicate_state_cannot_alias_coverage(self):
        self.s["states"]["another"] = copy.deepcopy(self.s["states"]["protected"])
        with self.assertRaisesRegex(ValueError,"duplicate canonical state"):
            self.run_plan()

    def test_distinct_trajectories_need_own_evidence(self):
        normal = self.s["actions"][1]["outcomes"]["normal"]
        normal["check"] = self.s["actions"][0]["outcomes"]["normal"]["check"]
        with self.assertRaisesRegex(ValueError,"evidence"):
            self.run_plan()

    def test_strict_integer(self):
        self.s["revision"] = True
        with self.assertRaisesRegex(ValueError,"integer"):
            self.run_plan()

    def test_malformed_scenario_field(self):
        self.s["shell"] = "command"
        with self.assertRaisesRegex(ValueError,"unexpected"):
            self.run_plan()

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            parse_json('{"id":2,"id":3}')

    def test_nonfinite_number(self):
        with self.assertRaisesRegex(ValueError,"invalid JSON number"):
            parse_json('{"float":NaN}')


def exhaustive_policy_oracle(s, events):
    """Enumerate positional policies, then DFS their entire outcome tree, rejecting cycles."""
    by_check = {e["check"]:e["verdict"] for e in events}
    groups = {}
    for a in s["actions"]:
        groups.setdefault(a["from"],[]).append(a)
    keys = list(groups)
    def exists(optimistic):
        good = {"PASS","UNKNOWN"} if optimistic else {"PASS"}
        if by_check.get(s["states"][s["initial"]]["health"],"UNKNOWN") not in good:
            return False
        for assignment in itertools.product(*(groups[k] for k in keys)):
            policy = dict(zip(keys,assignment))
            def visit(n, stack):
                if n in stack:
                    return False
                if n in [s["desired"],*s["approved_recovery"]]:
                    return by_check.get(s["states"][n]["health"],"UNKNOWN") in good
                if n not in policy:
                    return False
                return all(by_check.get(e["check"],"UNKNOWN") in good and visit(e["to"],stack|{n})
                           for e in policy[n]["outcomes"].values())
            if visit(s["initial"],set()):
                return True
        return False
    return "PASS" if exists(False) else "INCONCLUSIVE" if exists(True) else "FAIL"


class OracleTest(unittest.TestCase):
    def test_fixed_point_matches_exhaustive_policy_enumeration(self):
        rng = random.Random(419)
        counts = {"PASS":0,"FAIL":0,"INCONCLUSIVE":0}
        for i in range(200):
            s, events = example("relay")
            # Add two other controller choices, optionally non-progressing under normal or fault outcomes.
            for j,n in enumerate(("legacy","reader_ready","uncertain")):
                targets = [k for k,v in s["states"].items() if v["fault_budget"] == s["states"][n]["fault_budget"]]
                a = {"id":"alternate","kind":"probe","service":"relay","from":n,"outcomes":{}}
                for event, choices in [("normal",targets),("ipc_loss",["uncertain","drained"] if s["states"][n]["fault_budget"] else [])]:
                    if choices:
                        c = f"random.{j}.{event}"
                        a["outcomes"][event] = {"check":c,"to":rng.choice(choices)}
                        s["checks"][c] = {"contract":"delivery","expected":"declared target state reached"}
                        events.append({"check":c,"verdict":"PASS","observed":"oracle fixture"})
                s["actions"].append(a)
            for e in events:
                e["verdict"] = rng.choice(["PASS","PASS","PASS","UNKNOWN","FAIL"])
            validate_scenario(s)
            expected = exhaustive_policy_oracle(s,events)
            observed = analyse(s,events,"synthetic_fixture",str(i))["verdict"]
            self.assertEqual(observed,expected,i)
            counts[observed] += 1
        self.assertTrue(all(counts.values()),counts)
