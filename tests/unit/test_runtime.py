"""T2 synthetic data. Curated local plugins only; no database or provider calls."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import multiprocessing
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest

from research_contracts import validate_bundle

from decision_runtime import Runtime
from decision_runtime.adapters import Classical, Mock
from decision_runtime.fixtures import NumericDomain, observation, prepare
from decision_runtime.policies import harness
from decision_runtime.runtime import configuration
from decision_runtime.trace import artifact, digest, encode, read_journal
from decision_runtime.verification import verify


def lookup(arguments):
    return {"scope": "synthetic-site", "available_at": "2026-01-01T00:00:00Z", "value": arguments["value"]}


def future(arguments):
    return {"scope": "synthetic-site", "available_at": "2027-01-01T00:00:00Z", "value": 7}


def foreign(arguments):
    return {"scope": "other-site", "available_at": "2026-01-01T00:00:00Z", "value": 7}


def hang(arguments):
    time.sleep(3600)


def network(arguments):
    socket.socket()


def tool(function=lookup):
    return {"lookup": {"call": function, "version": "lookup-v1", "mode": "synthetic_read_only",
                       "schema": {"type": "object", "properties": {"value": {"type": "number"}},
                                  "required": ["value"], "additionalProperties": False}}}


class Infeasible(NumericDomain):
    def validate(self, obs, action):
        return False


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fnd02-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def execute(self, script=None, *, domain=None, **kwargs):
        domain = domain or NumericDomain()
        adapter = Classical(domain.propose) if script is None else Mock(script)
        req, config, bindings = prepare(self.root, adapter, domain, **kwargs)
        result = Runtime(self.root).run(req, config, adapter, domain, tools=kwargs.get("tools"))
        self.last = (req, config, bindings, adapter, domain)
        return result

    def records(self):
        return read_journal(next(self.root.glob("operations/*/journal.jsonl")))

    def test_classical_and_full_portable_bundle(self):
        result = self.execute()
        req, _, bindings, _, _ = self.last
        from decision_runtime.trace import read_ref
        self.assertEqual(result["action"], {"action": 2})
        errors = validate_bundle({"experiment": read_ref(self.root, req["experiment_ref"]),
            "decision-request": req, "decision-response": result,
            "trace-events": [r["event"] for r in self.records()], "bindings": bindings}, root=self.root)
        self.assertEqual(errors, [])
        self.assertEqual(verify(self.root)["model_calls"], 1)

    def test_invalid_numeric_and_claimed_validity_cannot_pass(self):
        for value in [999, True, "2", -1]:
            with self.subTest(value=value):
                result = self.execute([{"action": {"action": value, "valid": True}}], identity="bad" + str(value))
                self.assertEqual(result["status"], "fallback")
                self.assertEqual(result["action"], {"action": 0})

    def test_parser_failure_and_retry_counted(self):
        result = self.execute(["bad", {"action": {"action": 2}}], policy=harness(retries=1))
        self.assertEqual(result["status"], "proposed")
        self.assertEqual(result["usage"]["model_calls"], 2)
        self.assertIn("parser_failure", [r["event"]["message"] for r in self.records()])

    def test_unreachable_adapter_retains_all_attempts(self):
        result = self.execute(["unreachable"], policy=harness(retries=2))
        self.assertEqual(result["usage"]["model_calls"], 3)
        self.assertEqual(result["status"], "fallback")

    def test_no_feasible_fallback_abstains(self):
        result = self.execute([{"action": {"action": 999}}], domain=Infeasible())
        self.assertEqual((result["status"], result["action"], result["reason"]),
                         ("abstain", None, "no_feasible_fallback"))

    def test_budget_is_shared_across_retries(self):
        adapter = Mock(["bad"])
        req, config, _ = prepare(self.root, adapter, policy=harness(retries=4))
        req["budget"] = deepcopy(req["budget"])
        req["budget"]["max_model_calls"] = 1
        result = Runtime(self.root).run(req, config, adapter, NumericDomain())
        self.assertEqual(result["usage"]["model_calls"], 1)
        self.assertEqual(result["status"], "fallback")
        self.assertEqual(verify(self.root)["model_calls"], 1)

    def test_request_cannot_raise_registered_budget(self):
        adapter = Mock(["bad"])
        req, config, _ = prepare(self.root, adapter)
        req["budget"] = deepcopy(req["budget"])
        req["budget"]["max_model_calls"] = 100
        with self.assertRaisesRegex(ValueError, "budget_escalation"):
            Runtime(self.root).run(req, config, adapter, NumericDomain())

    def test_idempotent_across_runtime_instances_and_conflict(self):
        result = self.execute()
        req, config, _, adapter, domain = self.last
        before = next(self.root.glob("operations/*/journal.jsonl")).read_bytes()
        self.assertEqual(Runtime(self.root).run(req, config, adapter, domain), result)
        self.assertEqual(next(self.root.glob("operations/*/journal.jsonl")).read_bytes(), before)
        req["deadline"] = (datetime.now(timezone.utc) + timedelta(seconds=120)).isoformat()
        with self.assertRaisesRegex(ValueError, "idempotency_conflict"):
            Runtime(self.root).run(req, config, adapter, domain)

    def test_recovery_does_not_reissue_reserved_call(self):
        self.execute()
        req, config, _, adapter, domain = self.last
        path = next(self.root.glob("operations/*/journal.jsonl"))
        path.write_bytes(b"\n".join(path.read_bytes().splitlines()[:2]) + b"\n")
        result = Runtime(self.root).run(req, config, adapter, domain)
        self.assertEqual(result["reason"], "recovery_uncertain_no_reissue")
        self.assertEqual(result["usage"]["model_calls"], 1)
        self.assertEqual(verify(self.root)["model_calls"], 1)

    def test_journal_corruption_fails_closed(self):
        self.execute()
        path = next(self.root.glob("operations/*/journal.jsonl"))
        path.write_bytes(path.read_bytes().replace(b"snapshot_bound", b"tampered"))
        with self.assertRaisesRegex(ValueError, "journal_integrity"):
            verify(self.root)

    def test_hung_adapter_and_late_output_are_bounded(self):
        started = time.monotonic()
        result = self.execute(["hang"], policy=harness(fallback=False))
        self.assertLess(time.monotonic() - started, 2)
        self.assertIsNone(result["action"])
        self.assertEqual(result["usage"]["model_calls"], 1)
        self.assertFalse(multiprocessing.active_children())

    def test_cancel_inflight(self):
        event = threading.Event()
        adapter = Mock(["hang"])
        req, config, _ = prepare(self.root, adapter)
        timer = threading.Timer(0.05, event.set)
        timer.start()
        try:
            result = Runtime(self.root).run(req, config, adapter, NumericDomain(), cancel=event.is_set)
        finally:
            timer.join()
        self.assertEqual((result["status"], result["reason"]), ("error", "cancelled"))
        self.assertEqual(result["usage"]["model_calls"], 1)
        self.assertFalse(multiprocessing.active_children())

    def test_expired_deadline_does_not_start_call(self):
        adapter = Mock(["hang"])
        req, config, _ = prepare(self.root, adapter)
        req["deadline"] = "2026-01-02T00:00:00Z"
        result = Runtime(self.root).run(req, config, adapter, NumericDomain())
        self.assertEqual(result["reason"], "deadline")
        self.assertEqual(result["usage"]["model_calls"], 0)

    def test_stale_and_foreign_observations_rejected(self):
        for extra in [{"scope": "foreign"}, {"available_at": "2027-01-01T00:00:00Z"}]:
            result = self.execute(obs=observation(**extra), identity=digest(extra)[:8])
            self.assertEqual(result["status"], "error")
            self.assertEqual(result["usage"]["model_calls"], 0)

    def test_tool_authorization_and_malformed_arguments(self):
        for query in [{"name": "write", "arguments": {}}, {"name": "lookup", "arguments": {"unknown": 1}}]:
            result = self.execute([{"tool": query}], tools=tool(), policy=harness(tools=["lookup"]),
                                  identity=digest(query)[:8])
            self.assertEqual(result["usage"]["tool_calls"], 0)
            self.assertEqual(result["status"], "fallback")

    def test_tool_budget_and_authorized_plan_execute(self):
        result = self.execute([{"tool": {"name": "lookup", "arguments": {"value": 2}}},
                               {"action": {"action": 2}}], tools=tool(), policy=harness(tools=["lookup"]))
        self.assertEqual(result["status"], "proposed")
        self.assertEqual(result["usage"]["tool_calls"], 1)
        self.assertEqual(verify(self.root)["tool_calls"], 1)

    def test_future_and_cross_scope_retrieval_rejected(self):
        for function in [future, foreign]:
            result = self.execute([{"tool": {"name": "lookup", "arguments": {"value": 2}}}],
                tools=tool(function), policy=harness(tools=["lookup"]), identity=function.__name__)
            self.assertEqual(result["status"], "fallback")
            records = read_journal(next(p for p in self.root.glob("operations/*/journal.jsonl")
                                  if b'retrieval_scope_or_time_rejected' in p.read_bytes()))
            self.assertTrue(any(r["event"]["stage"] == "retrieval" and r["event"]["status"] == "rejected" for r in records))

    def test_hung_and_network_tool_terminated(self):
        for function in [hang, network]:
            result = self.execute([{"tool": {"name": "lookup", "arguments": {"value": 2}}}],
                tools=tool(function), policy=harness(tools=["lookup"]), identity=function.__name__)
            if function is hang:
                self.assertIsNone(result["action"])
            else:
                self.assertEqual(result["status"], "fallback")
            self.assertEqual(result["usage"]["tool_calls"], 1)
        self.assertFalse(multiprocessing.active_children())

    def test_capability_or_source_changes_rejected(self):
        adapter = Mock([{"action": {"action": 2}}])
        req, config, _ = prepare(self.root, adapter)
        adapter.script = [{"action": {"action": 5}}]
        with self.assertRaisesRegex(ValueError, "plugin_or_configuration_changed"):
            Runtime(self.root).run(req, config, adapter, NumericDomain())
        adapter.capabilities = {**adapter.capabilities, "revision": "unresolved-alias"}
        req, config, _ = prepare(self.root, adapter, identity="alias")
        with self.assertRaisesRegex(ValueError, "unsupported_adapter_capability"):
            Runtime(self.root).run(req, config, adapter, NumericDomain())

    def test_tool_budget_exhaustion_and_no_authority_expansion(self):
        adapter = Mock([{"tool": {"name": "lookup", "arguments": {"value": 2}}}])
        req, config, _ = prepare(self.root, adapter, policy=harness(tools=["lookup"]), tools=tool())
        req["budget"] = deepcopy(req["budget"])
        req["budget"]["max_tool_calls"] = 0
        result = Runtime(self.root).run(req, config, adapter, NumericDomain(), tools=tool())
        self.assertEqual(result["usage"]["tool_calls"], 0)
        self.assertEqual(result["status"], "fallback")

    def test_fallback_disabled_abstains(self):
        result = self.execute([{"action": {"action": 999}}], policy=harness(fallback=False))
        self.assertEqual((result["status"], result["action"]), ("abstain", None))

    def test_changed_domain_contract_rejected(self):
        adapter = Mock(["bad"])
        req, config, _ = prepare(self.root, adapter)
        req["constraints"][0]["threshold"] = -100
        with self.assertRaisesRegex(ValueError, "domain_contract_mismatch"):
            Runtime(self.root).run(req, config, adapter, NumericDomain())

    def test_symlink_journal_cannot_escape_root(self):
        adapter = Mock(["bad"])
        req, config, _ = prepare(self.root, adapter)
        key = digest([req["run_id"], req["request_id"], "decision"])
        directory = self.root / "operations" / key
        directory.mkdir(parents=True)
        (directory / "journal.jsonl").symlink_to(self.root.parent / "forbidden-fnd02-journal")
        with self.assertRaisesRegex(ValueError, "reference_outside_root"):
            Runtime(self.root).run(req, config, adapter, NumericDomain())

    def test_oversized_model_output_is_a_counted_failure(self):
        result = self.execute([{"action": {"action": "x" * 70000}}], policy=harness(fallback=False))
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["usage"]["model_calls"], 1)
        self.assertIn("output_too_large", [r["event"]["message"] for r in self.records()])

    def test_payload_tamper_and_root_escape(self):
        adapter = Mock(["bad"])
        req, config, _ = prepare(self.root, adapter)
        req["observation"]["locator"] = "../outside.json"
        with self.assertRaises(ValueError):
            Runtime(self.root).run(req, config, adapter, NumericDomain())


if __name__ == "__main__":
    unittest.main()
