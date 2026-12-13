import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from engine import plan
from engine.__main__ import main
from engine.evidence import read_events, seal_bundle, verify_bundle
from engine.scenario import load

ROOT = Path(__file__).resolve().parents[2]


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.s = load(ROOT / "scenarios/examples/industrial.json")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bundle = Path(self.tmp.name) / "run"
        shutil.copytree(ROOT/"scenarios/fixtures/industrial",self.bundle)

    def test_recorded_posix_run_supports_host_verdict(self):
        report = plan(self.s,ROOT/"evidence/samples/host-industrial")
        self.assertEqual(report["classification"],"actual_host")
        self.assertEqual(report["verdict"],"PASS")
        self.assertEqual(report["coverage"]["evidenced_edges"],11)
        self.assertEqual(report["policy"]["protected"]["action"],"restore-and-rollback")
        self.assertEqual({c["action"] for c in report["counterexamples"]},{"rollback","upgrade-sensor"})
        counterexample = next(c for c in report["counterexamples"] if c["action"] == "rollback")
        self.assertEqual(counterexample["branch"], "exposed_interruption")
        self.assertEqual(counterexample["trace_scope"], "observed_in_one_branch")
        self.assertEqual(len(counterexample["trace"]),len(counterexample["trace_evidence"]))
        self.assertEqual(report["record"]["classification"],"actual_host")

    def test_sealed_fixture(self):
        self.assertEqual(verify_bundle(self.bundle)["classification"],"synthetic_fixture")
        self.assertTrue(read_events(self.bundle))

    def test_tampered_event(self):
        with (self.bundle/"events.jsonl").open("a") as f:
            f.write('{}\n')
        with self.assertRaisesRegex(ValueError,"mismatch"):
            plan(self.s,self.bundle)

    def test_unexpected_added_file(self):
        (self.bundle/"extra.txt").write_text("unexpected")
        with self.assertRaisesRegex(ValueError,"mismatch"):
            verify_bundle(self.bundle)

    def test_missing_raw_file(self):
        (self.bundle/"events.jsonl").unlink()
        with self.assertRaisesRegex(ValueError,"mismatch"):
            verify_bundle(self.bundle)

    def test_different_scenario_cannot_borrow_observations(self):
        self.s["states"]["initial"]["workload"]["temperature_mC"] = "9"
        with self.assertRaisesRegex(ValueError,"different scenario"):
            plan(self.s,self.bundle)

    def test_immutable_seal(self):
        with self.assertRaisesRegex(ValueError,"already sealed"):
            seal_bundle(self.bundle)

    def test_symlink_refused(self):
        (self.bundle/"foreign").symlink_to(self.bundle.parent/"outside")
        with self.assertRaisesRegex(ValueError,"regular file"):
            verify_bundle(self.bundle)

    def test_incomplete_suite_cannot_be_promoted(self):
        m = json.loads((self.bundle/"metadata.json").read_text())
        m["complete"] = False
        (self.bundle/"metadata.json").write_text(json.dumps(m))
        (self.bundle/"manifest.json").unlink()
        seal_bundle(self.bundle)
        self.assertEqual(plan(self.s,self.bundle)["verdict"],"INCONCLUSIVE")

    def test_native_metadata_requires_identity(self):
        m = json.loads((self.bundle/"metadata.json").read_text())
        m["classification"] = "actual_native_qnx"
        (self.bundle/"metadata.json").write_text(json.dumps(m))
        (self.bundle/"manifest.json").unlink()
        with self.assertRaisesRegex(ValueError,"target"):
            seal_bundle(self.bundle)

    def test_replay_classification_and_mode(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["replay",str(self.bundle),"--json"]),0)
        replay = json.loads(out.getvalue())
        self.assertEqual((replay["mode"],replay["classification"]),("recorded_event_replay","synthetic_fixture"))

    def test_cli_inconclusive_exit(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(["plan",str(ROOT/"scenarios/examples/industrial.json"),"--json"])
        self.assertEqual((code,json.loads(out.getvalue())["verdict"]),(2,"INCONCLUSIVE"))

    def test_report_file_never_overwritten(self):
        out = Path(self.tmp.name)/"existing.json"
        out.write_text("preserve")
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["report",str(ROOT/"scenarios/examples/industrial.json"),"--output",str(out),"--json"])
        self.assertEqual(code,3)
        self.assertEqual(out.read_text(),"preserve")
