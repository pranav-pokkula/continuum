import tempfile
import unittest
from fastapi.testclient import TestClient
from backend.api import create_app


class PassportApiTests(unittest.TestCase):
    def test_verified_blocked_and_missing_evidence_documents(self):
        with tempfile.TemporaryDirectory() as target, TestClient(create_app(target)) as client:
            for key, verdict in (("industrial", "PASS"), ("counter", "PASS"),
                                 ("industrial-pair", "PASS"), ("git-pick", "PASS"), ("counter-blind", "FAIL"), ("industrial-unobserved", "INCONCLUSIVE")):
                with self.subTest(key=key):
                    base = "/api/passports/" + key
                    response = client.get(base + "/passport.json")
                    self.assertEqual(200, response.status_code)
                    doc = response.json()
                    self.assertEqual(verdict, doc["verdict"])
                    self.assertEqual(verdict == "PASS", doc["approved"])
                    self.assertIn(doc["passport_id"], client.get(base + "/index.html").text)
                    evidence = client.get(base + "/evidence.json").json()
                    self.assertEqual(key != "industrial-unobserved", bool(evidence["events"]))
            self.assertEqual(404, client.get("/api/passports/unknown/passport.json").status_code)
