import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.jobs import Busy, Jobs


class JobTests(unittest.TestCase):
    def test_serialized_cancellation_is_durable(self):
        actual_popen = subprocess.Popen
        def slow_child(argv, **kwargs):
            return actual_popen([sys.executable, "-c", "import time; time.sleep(30)"], **kwargs)
        with tempfile.TemporaryDirectory() as d:
            jobs = Jobs(d)
            try:
                with patch("backend.jobs.subprocess.Popen", side_effect=slow_child):
                    key = jobs.start("industrial")["id"]
                    with self.assertRaises(Busy):
                        jobs.start("industrial")
                    jobs.cancel(key)
                    jobs.worker.join(5)
                self.assertEqual(jobs.get(key)["status"], "cancelled")
            finally:
                jobs.close()
            reopened = Jobs(d)
            try:
                self.assertEqual(reopened.get(key)["status"], "cancelled")
            finally:
                reopened.close()

    def test_one_job_store_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            jobs = Jobs(directory)
            try:
                with self.assertRaises(BlockingIOError):
                    Jobs(directory)
            finally:
                jobs.close()
