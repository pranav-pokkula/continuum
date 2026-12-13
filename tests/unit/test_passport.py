import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from engine.evidence import seal_bundle
from engine.challenges.evidence import catalog_probes
from engine.passport import DEFAULT_BUNDLE, DEFAULT_MODEL, ROOT, build_passport


class RecordedGateTests(unittest.TestCase):
    def cli(self,*args):
        return subprocess.run([sys.executable,"-m","engine.passport",*map(str,args)],cwd=ROOT,capture_output=True,text=True)

    def test_native_release_and_challenge(self):
        self.assertEqual(self.cli().returncode,0)
        self.assertEqual(self.cli("challenges/counter.json","--bundle","evidence/challenges/qnx-counter").returncode,1)

    def test_missing_or_partial_evidence_is_inconclusive(self):
        for path in ("missing","evidence/api/cancelled"):
            with self.subTest(path=path):
                self.assertEqual(self.cli(DEFAULT_MODEL,"--bundle",path).returncode,2)

    def test_negative_certificate_and_mismatched_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            original=json.loads((ROOT/"evidence/certificates/industrial.json").read_bytes())
            bad=Path(d)/"witness.json"
            for defect in ("omitted_branch","artifact"):
                cert=copy.deepcopy(original)
                if defect=="omitted_branch":
                    cert["nodes"]["snapshot_ready"]["branches"].pop("normal")
                else:
                    cert["binary_sha256"]["continuum-runner"]="0"*64
                bad.write_text(json.dumps(cert))
                self.assertEqual(self.cli(DEFAULT_MODEL,"--bundle",DEFAULT_BUNDLE,"--certificate",bad).returncode,3)

    def test_native_promotion_and_incompatible_release(self):
        fixture = ROOT / "scenarios/fixtures/industrial"
        self.assertEqual(self.cli("--require-native").returncode, 0)
        result = self.cli(DEFAULT_MODEL, "--bundle", fixture, "--require-native", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(json.loads(result.stdout)["approved"])
        with tempfile.TemporaryDirectory() as work:
            bundle = Path(work) / "observations"
            shutil.copytree(fixture, bundle)
            events = bundle / "events.jsonl"
            rows = [json.loads(line) for line in events.read_text().splitlines()]
            for row in rows:
                if row["check"] == "restored.health":
                    row.update(verdict="FAIL", observed="Authored incompatible restored configuration")
            events.write_text("".join(json.dumps(row) + "\n" for row in rows))
            (bundle / "manifest.json").unlink()
            seal_bundle(bundle)
            self.assertEqual(self.cli(DEFAULT_MODEL, "--bundle", bundle).returncode, 1)

    def test_duplicate_and_missing_catalog_checks(self):
        rows=[json.loads(s) for s in (ROOT/"evidence/challenges/qnx-sqlite-catalog/events.jsonl").read_text().splitlines()]
        for invalid in (rows[:-1],rows+[rows[-1]]):
            with self.assertRaises(ValueError):
                catalog_probes(invalid)

    def test_repeatable_export(self):
        a=build_passport(DEFAULT_MODEL,DEFAULT_BUNDLE)
        self.assertEqual(a,build_passport(DEFAULT_MODEL,DEFAULT_BUNDLE))
        self.assertTrue(a["approved"])
