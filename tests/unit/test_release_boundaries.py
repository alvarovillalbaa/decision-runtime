"""T2 synthetic post-study verification; does not alter the frozen interventions."""

import fcntl
from pathlib import Path
import tempfile
import time
import unittest

from decision_runtime import Runtime
from decision_runtime.adapters import Mock
from decision_runtime.fixtures import NumericDomain, prepare
from decision_runtime.policies import harness
from decision_runtime.trace import digest


class LateValid(Mock):
    def decide(self, observation, history, attempt):
        time.sleep(0.8)
        return {"action": {"action": 2}}


class ReleaseBoundaries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fnd02-release-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_late_valid_response_never_accepted(self):
        adapter = LateValid([])
        req, config, _ = prepare(self.root, adapter, policy=harness(fallback=False))
        started = time.monotonic()
        response = Runtime(self.root).run(req, config, adapter, NumericDomain())
        self.assertLess(time.monotonic() - started, 1.8)
        self.assertIsNone(response["action"])
        self.assertEqual(response["reason"], "deadline")
        self.assertEqual(response["usage"]["model_calls"], 1)

    def test_concurrent_identity_is_rejected_before_call(self):
        adapter = Mock([{"action": {"action": 2}}])
        req, config, _ = prepare(self.root, adapter)
        key = digest([req["run_id"], req["request_id"], "decision"])
        directory = self.root / "operations" / key
        directory.mkdir(parents=True)
        with (directory / "lock").open("a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaisesRegex(ValueError, "operation_in_progress"):
                Runtime(self.root).run(req, config, adapter, NumericDomain())
            self.assertFalse((directory / "journal.jsonl").exists())
