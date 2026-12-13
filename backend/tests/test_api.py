import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.api import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.client = TestClient(create_app(self.tmp.name))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_catalog_and_observed_policy(self):
        catalog = self.client.get("/api/catalog").json()
        self.assertEqual({"industrial", "relay"}, {s["id"] for s in catalog["scenarios"]})
        body = self.client.get("/api/scenarios/industrial/analysis?bundle=host-industrial").json()
        self.assertEqual("actual_host", body["report"]["classification"])
        self.assertEqual(44, len(body["events"]))
        self.assertEqual("verified", body["integrity"])
        self.assertEqual("PASS", body["report"]["verdict"])

    def test_missing_evidence_and_report_download(self):
        response = self.client.get("/api/scenarios/industrial/report")
        self.assertEqual("INCONCLUSIVE", response.json()["verdict"])
        self.assertIn("attachment", response.headers["content-disposition"])

    def test_validate_edited_scenario(self):
        obj = self.client.get("/api/scenarios/relay").json()
        self.assertTrue(self.client.post("/api/validate", json=obj).json()["valid"])
        obj["arbitrary_command"] = "unsupported"
        self.assertEqual(422, self.client.post("/api/validate", json=obj).status_code)

    def test_cannot_run_unsupported_or_unavailable(self):
        self.assertEqual(422, self.client.post("/api/experiments", json={"scenario": "relay"}).status_code)
        with patch("backend.api.readiness", return_value={"target_ready": False, "artifacts_ready": True, "detail": "offline"}):
            response = self.client.post("/api/experiments", json={"scenario": "industrial"})
            self.assertEqual(409, response.status_code)
        self.assertEqual([], self.client.get("/api/experiments").json())

    def test_unknown_experiment_or_source(self):
        self.assertEqual(404, self.client.get("/api/experiments/missing").status_code)
        self.assertEqual(404, self.client.get("/api/scenarios/relay/analysis?bundle=host-industrial").status_code)

    def test_cross_site_mutations_rejected(self):
        response = self.client.post("/api/experiments", json={"scenario": "industrial"}, headers={"origin": "https://example.org"})
        self.assertEqual(403, response.status_code)


def test_counter_verification_uses_submitted_candidate_without_planning(tmp_path):
    from unittest.mock import patch
    from backend.research import stored_certificate
    cert = stored_certificate("diagnosis")
    with TestClient(create_app(tmp_path)) as client, patch("engine.challenges.planner.solve", side_effect=AssertionError):
        url = "/api/research/counter/check/diagnosis/original"
        assert client.post(url,json=cert).json()["result"] == "ACCEPTED"
        cert["nodes"]["after+before"]["branches"].pop("applied")
        assert client.post(url,json=cert).json()["result"] == "REJECTED"
