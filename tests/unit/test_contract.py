import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from engine import contract
from engine.challenges import verify_certificate
from engine.evidence import seal_bundle
from engine.passport import build_passport
from engine.registry import ADAPTERS, ROOT


class Contracts(unittest.TestCase):
    def test_registered_starters_and_receipts(self):
        for name, entry in ADAPTERS.items():
            with self.subTest(adapter=name):
                self.assertIs(contract.validate(contract.starter(name)), entry)
                contract.checked_inputs(entry, ROOT / entry["bundle"])

    def test_closed_schema(self):
        c = contract.starter("git-pick-v1")
        for change in ({"format":"v0"}, {"application":"another"}, {"adapter":"untrusted"}, {"run":"unused"},
                       {"model":{}}, {"enabled":["unknown"]}, {"adapter":[]}, {"enabled":None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                contract.validate({**c, **change})
        del c["model"]["initial"]
        with self.assertRaises(ValueError):
            contract.validate(c)

    def test_changed_observer_or_receipt_cannot_promote(self):
        entry = ADAPTERS["git-pick-v1"]
        with tempfile.TemporaryDirectory() as tmp:
            b = Path(tmp) / "bundle"
            shutil.copytree(ROOT / entry["bundle"], b)
            meta = json.loads((b / "metadata.json").read_bytes())
            meta["id"] = "self-declared"
            (b / "metadata.json").write_text(json.dumps(meta))
            (b / "manifest.json").unlink()
            seal_bundle(b)
            p = build_passport(ROOT / entry["model"], b, require_native=True)
            self.assertEqual((p["verdict"],p["approved"]), ("INCONCLUSIVE",False))
            meta["binary_sha256"]["git"] = "0"*64
            (b/"metadata.json").write_text(json.dumps(meta))
            build = json.loads((b/"build.json").read_bytes())
            build["binary_sha256"] = meta["binary_sha256"]
            (b/"build.json").write_text(json.dumps(build))
            (b/"manifest.json").unlink()
            seal_bundle(b)
            with self.assertRaises(ValueError):
                build_passport(ROOT / entry["model"], b, require_native=True)

    def test_paired_witness(self):
        entry = ADAPTERS["industrial-pair-v1"]
        model = contract.starter("industrial-pair-v1")["model"]
        bundle = ROOT / entry["bundle"]
        cert = json.loads((ROOT / "evidence/certificates/industrial-pair.json").read_bytes())
        self.assertTrue(verify_certificate(model,bundle,cert)["accepted"])
        for defect in ("omit","history","action","rank","fault_budget","digest","evidence","goal","hidden"):
            bad = copy.deepcopy(cert)
            root = bad["nodes"]["after+before"]
            if defect == "omit": del root["branches"]["schema2"]
            if defect == "history": root["members"] = ["before"]
            if defect == "action": root["action"] = "legacy"
            if defect == "rank": root["rank"] = 0
            if defect == "fault_budget": bad["fault_budget"] += 1
            if defect == "digest": root["identities"]["after"] = "0"*64
            if defect == "evidence": root["proof"][0]["lines"] = [1]
            if defect == "goal": bad["goal"] = {"deployment":"pending"}
            if defect == "hidden": bad["initial"] = {"schema1":["before"],"schema2":["after"]}
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                verify_certificate(model,bundle,bad)

    def test_measured_policy_against_exhaustive_two_history_choices(self):
        entry = ADAPTERS["industrial-pair-v1"]
        rows = [json.loads(s) for s in (ROOT / entry["bundle"] / "events.jsonl").read_text().splitlines()]
        # Enumerate the four mappings from observed schema to final executable.
        # Score against raw blind-action rows, separately acquired from diagnostic trials.
        wins = [(v1,v2) for v1 in (1,2) for v2 in (1,2) if
                all(row["verdict"] == "PASS" for row in rows if row["diagnosis"] == 0 and
                    row["config"] == (v1,v2)[row["schema"]-1])]
        self.assertEqual(wins, [(1,2)])
        p = build_passport(ROOT / entry["model"],ROOT / entry["bundle"],enabled=["inspect"],require_native=True)
        policy = p["recovery"]["policy"]
        for label, dest in policy["after+before"]["branches"].items():
            expected = wins[0][int(label[-1])-1]
            self.assertEqual(policy[dest]["action"], {1:"legacy",2:"current"}[expected])
        self.assertEqual(build_passport(ROOT/entry["model"], ROOT/entry["bundle"])["verdict"],"FAIL")

    def test_gate_exit_codes_on_incomplete_unsupported_and_incompatible_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            c = tmp/"recovery.contract.json"
            pair = contract.starter("industrial-pair-v1")
            c.write_text(json.dumps(pair))
            def gate(name, *opts):
                return contract.main(["gate", str(c), "--output", str(tmp/name), *map(str,opts)])
            self.assertEqual(gate("ok"), 0)
            self.assertEqual(gate("missing","--bundle",tmp/"missing-bundle"), 2)
            self.assertEqual(gate("unrelated","--bundle",ROOT/"evidence/challenges/qnx-git-pick"), 3)
            self.assertEqual(gate("bad-proof","--certificate",ROOT/"evidence/certificates/counter-diagnosis.json"), 3)
            original = ROOT / ADAPTERS["industrial-pair-v1"]["bundle"]
            for case in ("partial","unsupported","missing-outcome"):
                b = tmp / (case+"-bundle")
                shutil.copytree(original,b)
                (b/"manifest.json").unlink()
                if case == "partial":
                    meta = json.loads((b/"metadata.json").read_bytes())
                    meta["complete"] = False
                    (b/"metadata.json").write_text(json.dumps(meta))
                else:
                    rows = (b/"events.jsonl").read_text().splitlines()
                    if case == "unsupported":
                        rows[0] = rows[0].replace("before.inspect","before.invented")
                    else:
                        rows.pop()
                    for filename in ("runner.stdout","events.jsonl"):
                        (b/filename).write_text("\n".join(rows)+"\n")
                seal_bundle(b)
                self.assertEqual(gate(case,"--bundle",b), 2 if case=="partial" else 3)
            pair["enabled"] = []
            c.write_text(json.dumps(pair))
            self.assertEqual(gate("incompatible"), 1)
