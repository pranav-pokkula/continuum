import copy
from pathlib import Path
import unittest
from unittest.mock import patch
from engine.scenario import load, parse_json
from engine.release_certificate import verify

ROOT=Path(__file__).resolve().parents[2]


class ReleaseWitnessTests(unittest.TestCase):
    def setUp(self):
        self.spec=load(ROOT/"scenarios/examples/industrial.json")
        self.bundle=ROOT/"evidence/samples/qnx-industrial"
        self.cert=parse_json((ROOT/"evidence/certificates/industrial.json").read_bytes())

    def test_checker_works_with_planner_unavailable(self):
        with patch("engine.planner.plan",side_effect=AssertionError("checker invoked planner")):
            self.assertEqual(verify(self.spec,self.bundle,self.cert)["visited"],8)

    def test_omission_cycle_identity_unrelated_evidence(self):
        cases=[("snapshot_ready","branches",{"normal":self.cert["nodes"]["snapshot_ready"]["branches"]["normal"]}),
               ("snapshot_ready","rank",1),("protected","action","blind-retry"),
               ("restored","state_sha256",self.cert["nodes"]["protected"]["state_sha256"]),
               ("desired","health",self.cert["nodes"]["restored"]["health"])]
        for node,key,value in cases:
            with self.subTest(node=node,key=key):
                bad=copy.deepcopy(self.cert);bad["nodes"][node][key]=value
                with self.assertRaises(ValueError):verify(self.spec,self.bundle,bad)
        with self.assertRaisesRegex(ValueError,"experiment"):
            verify(self.spec,ROOT/"evidence/reproduction/qnx-industrial",self.cert)
