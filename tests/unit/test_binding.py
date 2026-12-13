"""Synthetic wire-record tests of the native adapter. No native execution in this module."""
import copy
import unittest
from engine.native_adapter import bind_native, require_supported
from tests.unit.test_engine import example


class BindingTest(unittest.TestCase):
    def setUp(self):
        self.scenario,_ = example()
        self.event={"check":"protected_migrate.interrupt","branch":"protected_interruption","verdict":"PASS",
                    "observed":"config_exited_after_commit_before_reply","versions":{"sensor":2,"controller":2,"config":2},
                    "pids":{"sensor":101,"controller":102,"config":0},"state_read":"ok","schema":2,"threshold_mc":45000,
                    "snapshot_read":"ok","snapshot_schema":1,"snapshot_threshold_mc":45000}

    def bound_verdict(self):
        return bind_native(self.scenario,[self.event])[0]["verdict"]

    def test_verified_native_shape(self):
        self.assertEqual(self.bound_verdict(),"PASS")

    def test_missing_snapshot_invalidates_protected_branch(self):
        self.event["snapshot_read"] = "snapshot_missing"
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_mixed_process_identity(self):
        self.event["pids"]["sensor"] = 102
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_checkpoint_not_observed(self):
        self.event["pids"]["config"] = 103
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_before_commit_not_after_commit(self):
        self.event["schema"] = 1
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_normal_branch_record_cannot_cover_fault(self):
        self.event["branch"] = "protected_normal"
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_version_mismatch(self):
        self.event["versions"]["config"] = 1
        self.assertEqual(self.bound_verdict(),"UNKNOWN")

    def test_health_requires_wire_value(self):
        self.event.update(check="desired.health",branch="direct_normal",snapshot_read="snapshot_missing",observed="ok",
                          pids={"sensor":101,"controller":102,"config":103},received_mc=42,wire_encoding=2)
        self.assertEqual(self.bound_verdict(),"UNKNOWN")
        self.event["received_mc"] = 42000
        self.assertEqual(self.bound_verdict(),"PASS")

    def test_modified_native_workload_cannot_relabel_evidence(self):
        self.scenario["states"]["initial"]["workload"]["temperature_mC"] = "7"
        with self.assertRaisesRegex(ValueError,"no native adapter"):
            require_supported(self.scenario)
