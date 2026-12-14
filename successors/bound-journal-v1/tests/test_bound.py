from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from decision_runtime.trace import read_ref, artifact
from decision_runtime.verification import verify
from bound_journal import verify_bound
from probes import seed, seal


class BoundJournalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="fnd02-bound-");self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"root";self.root.mkdir()
        self.path,self.records=seed(self.root)

    def issue(self,code):
        report=verify_bound(self.root)
        self.assertFalse(report["valid"])
        self.assertIn(code,{e["code"] for e in report["errors"]})

    def test_original_binds_and_inputs_remain_unchanged_without_network(self):
        before={p.relative_to(self.root).as_posix():(p.read_bytes(),p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()}
        with patch("socket.socket",side_effect=AssertionError("network forbidden")),patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
            report=verify_bound(self.root)
        self.assertTrue(report["valid"],report["errors"])
        self.assertEqual(report["original_verification"],verify(self.root))
        self.assertEqual(before,{p.relative_to(self.root).as_posix():(p.read_bytes(),p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()})
        self.assertFalse(report["domain_validation"])

    def test_detail_response_disagreement_is_retained_legacy_false_pass(self):
        rows=deepcopy(self.records);rows[-1]["detail"]["response"]["action"]={"action":999};seal(self.path,rows)
        self.assertEqual(verify(self.root)["status"],"PASS")
        self.issue("completion.binding")

    def test_rehashed_fingerprint_and_event_identity_disagreement(self):
        for mutate,code in ((lambda r:r[0]["detail"].update(fingerprint="0"*64),"request.fingerprint"),
                            (lambda r:r[2]["event"].update(run_id="foreign-run"),"identity.event"),
                            (lambda r:r[1]["event"].update(input_refs=list(reversed(r[1]["event"]["input_refs"]))),"request.references")):
            rows=deepcopy(self.records);mutate(rows);seal(self.path,rows);self.issue(code)

    def test_completion_structure_and_multiple_terminals(self):
        rows=deepcopy(self.records);rows[-1]["event"]["output_refs"]=[];seal(self.path,rows);self.issue("completion.shape")
        rows=deepcopy(self.records);rows[2]["event"]["stage"]="completion";seal(self.path,rows);self.issue("journal.boundary")

    def test_duplicate_malformed_and_nonfinite_json(self):
        original=self.path.read_bytes()
        for raw in (original.replace(b'{',b'{"previous":"ambiguous",',1),b'{\n',b'{"value":NaN}\n',b'{"value":1e999}\n'):
            self.path.write_bytes(raw);self.assertFalse(verify_bound(self.root)["valid"])
        self.path.write_bytes(original)
        ref=self.records[-1]["event"]["output_refs"][0]
        payload=read_ref(self.root,ref);raw=(self.root/ref["locator"]).read_bytes()
        self.assertIsInstance(payload,dict)
        (self.root/ref["locator"]).write_bytes(raw.replace(b'{',b'{"action":null,',1))
        self.issue("reference.digest")

    def test_correct_hash_does_not_admit_duplicate_artifact_keys(self):
        rows=deepcopy(self.records);old=rows[-1]["event"]["output_refs"][0];path=self.root/old["locator"]
        raw=path.read_bytes().replace(b'{',b'{"action":null,',1)
        import hashlib
        name="artifacts/ambiguous.json";(self.root/name).write_bytes(raw)
        rows[-1]["event"]["output_refs"]=[{**old,"locator":name,"sha256":hashlib.sha256(raw).hexdigest()}]
        seal(self.path,rows);self.issue("json.duplicate_key")

    def test_root_escape_for_journal_and_artifacts(self):
        saved=self.path.read_bytes();outside=self.root.parent/"outside.jsonl";outside.write_bytes(saved)
        self.path.unlink();self.path.symlink_to(outside);self.issue("path.escape")
        self.path.unlink();self.path.write_bytes(saved)
        rows=deepcopy(self.records);rows[-1]["event"]["output_refs"][0]["locator"]="../outside.jsonl";seal(self.path,rows);self.issue("path.invalid")

    def test_resource_bounds_and_source_binding(self):
        for name,value,code in (("MAX_OPERATIONS",0,"resource.operations"),("MAX_EVENTS",1,"resource.events"),
                                ("MAX_FILE_BYTES",1,"resource.bytes"),("MAX_TOTAL_BYTES",1,"resource.bytes"),
                                ("MAX_ARTIFACTS",0,"resource.artifacts")):
            with patch("bound_journal."+name,value):self.issue(code)
        with patch("bound_journal.BINDING_SHA256","0"*64):self.issue("source.binding")
        self.assertFalse(verify_bound(self.root/"missing")["valid"])

    def test_corrupt_chain_and_payload_refuse(self):
        self.path.write_bytes(self.path.read_bytes().replace(b"snapshot_bound",b"tampered"));self.issue("journal.integrity")

    def test_nested_response_payload_is_raw_bound_and_confined(self):
        import hashlib
        body=b"invented,raw,payload\n1,2,3\n";payload=self.root/"payload.csv";payload.write_bytes(body)
        rows=deepcopy(self.records)
        rows[-1]["detail"]["response"]["action"]["payload_path"]="payload.csv"
        rows[-1]["detail"]["response"]["action"]["payload_sha256"]=hashlib.sha256(body).hexdigest()
        rows[-1]["event"]["output_refs"]=[artifact(self.root,rows[-1]["detail"]["response"])]
        seal(self.path,rows)
        report=verify_bound(self.root)
        self.assertTrue(report["valid"],report["errors"])
        self.assertEqual(report["input_files"]["payload.csv"],hashlib.sha256(body).hexdigest())
        huge=b"X"*2_000_001;payload.write_bytes(huge)
        rows[-1]["detail"]["response"]["action"]["payload_sha256"]=hashlib.sha256(huge).hexdigest()
        rows[-1]["event"]["output_refs"]=[artifact(self.root,rows[-1]["detail"]["response"])]
        seal(self.path,rows);self.issue("resource.bytes")
        payload.unlink();outside=self.root.parent/"outside.csv";outside.write_bytes(body);payload.symlink_to(outside)
        self.issue("path.escape")

    def test_missing_configuration_checksum_refuses_before_file_read(self):
        rows=deepcopy(self.records);(self.root/"oversized.dat").write_bytes(b"X"*2_000_001)
        rows[-1]["detail"]["response"]["action"]["configuration_ref"]="oversized.dat"
        rows[-1]["event"]["output_refs"]=[artifact(self.root,rows[-1]["detail"]["response"])]
        seal(self.path,rows);report=verify_bound(self.root)
        self.assertEqual(report["errors"],[{"code":"reference.invalid"}])
        self.assertNotIn("oversized.dat",report["input_files"])


if __name__=="__main__":
    unittest.main()
