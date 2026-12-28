"""Archived-only T2 diagnostics; no worker invocation or old evidence writes."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from decision_runtime.trace import digest
from decision_runtime.verification import verify as old_verify
from bound_journal import HERE, PROFILE, verify_bound
from probes import OWNER, SOURCE, seed, seal

ROOTS=("reports/main/ledger","reports/pilot/ledger","reports/consumers")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive_identity(name):
    root=OWNER/name
    paths=sorted(list(root.glob("artifacts/*"))+list(root.glob("operations/*/journal.jsonl")))
    files={p.relative_to(root).as_posix():sha(p) for p in paths if p.is_file()}
    return {"files":len(files),"file_set_sha256":digest(files)}


def check_freeze():
    freeze=json.loads((HERE/"freeze.json").read_text())
    actual={p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file() and p.suffix in {'.py','.json'} and p.name!='freeze.json' and 'results' not in p.relative_to(HERE).parts}
    if actual!=set(freeze["files"]):raise ValueError("Successor source discovery changed")
    for name,expected in freeze["files"].items():
        if sha(HERE/name)!=expected:raise ValueError("Successor source changed: "+name)
    for name,expected in freeze["archives"].items():
        if archive_identity(name)!=expected:raise ValueError("Archived operation input set changed: "+name)
    original=json.loads((OWNER/"experiments/freeze.json").read_text())
    for name,expected in original["files"].items():
        if sha(OWNER/name)!=expected:raise ValueError("Original frozen source changed: "+name)
    return freeze


def probes():
    definitions=(("intact",None),("detail-action","completion.binding"),("fingerprint","request.fingerprint"),
                 ("foreign-run","identity.event"),("duplicate-key","json.duplicate_key"),
                 ("malformed-json","input.invalid"),("corrupt-chain","journal.integrity"),("journal-escape","path.escape"))
    results=[]
    for name,code in definitions:
        with tempfile.TemporaryDirectory(prefix="fnd02-bound-diagnostic-") as directory:
            root=Path(directory)/"root";root.mkdir();path,records=seed(root)
            if name=="detail-action":
                records[-1]["detail"]["response"]["action"]={"action":999};seal(path,records)
            elif name=="fingerprint":
                records[0]["detail"]["fingerprint"]="0"*64;seal(path,records)
            elif name=="foreign-run":
                records[2]["event"]["run_id"]="invented-foreign-run";seal(path,records)
            elif name=="duplicate-key":path.write_bytes(path.read_bytes().replace(b'{',b'{"previous":"ambiguous",',1))
            elif name=="malformed-json":path.write_bytes(b'{\n')
            elif name=="corrupt-chain":path.write_bytes(path.read_bytes().replace(b"snapshot_bound",b"tampered"))
            elif name=="journal-escape":
                outside=Path(directory)/"outside.jsonl";outside.write_bytes(path.read_bytes());path.unlink();path.symlink_to(outside)
            before={p.relative_to(root).as_posix():(sha(p),p.stat().st_mtime_ns) for p in root.rglob('*') if p.is_file() and not p.is_symlink()}
            try:
                old=old_verify(root);legacy={"valid":True,"report":old}
            except (ValueError,TypeError,KeyError,OSError) as exc:
                legacy={"valid":False,"exception_type":type(exc).__name__}
            result=verify_bound(root)
            after={p.relative_to(root).as_posix():(sha(p),p.stat().st_mtime_ns) for p in root.rglob('*') if p.is_file() and not p.is_symlink()}
            if before!=after:raise ValueError("Checker changed input files")
            if result["valid"]!=(code is None) or (code and code not in {e["code"] for e in result["errors"]}):raise ValueError("Unexpected diagnostic: "+name)
            results.append({"case":name,"expected_code":code,"legacy":legacy,"bound":result,
                            "prepared_regular_files_sha256":digest({k:v[0] for k,v in before.items()}),"input_files_unchanged":True})
    return results


def run():
    freeze=check_freeze()
    with patch("socket.socket",side_effect=AssertionError("network forbidden")),patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
        diagnostic=probes();replays={}
        for name in ROOTS:
            result=verify_bound(OWNER/name)
            if not result["valid"]:raise ValueError("Original archived root refused: "+name+str(result["errors"]))
            replays[name]=result
    return {"profile":PROFILE,"source_freeze":freeze,"source_operation":SOURCE,"source_operation_sha256":sha(OWNER/SOURCE),
            "diagnostics":diagnostic,"archived_replays":replays,"all_expected":True,"network_and_dns_denied":True,
            "fresh_execution_calls":0,"new_empirical_observations":0,"new_independent_confirmatory_units":0,
            "classification":"Exposed authored synthetic semantic-consistency diagnostics and archived replay only",
            "claim_limit":"No authenticity, complete-study discovery, actual plugin reexecution, domain/physical authority, human audit or execution permission"}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.check==(args.out is not None):parser.error("Choose exactly --check or an explicit new --out")
    if args.check:check_freeze();print(json.dumps({"source_freeze_exact":True}));return
    if args.out.exists():parser.error("Refusing to overwrite bound-journal evidence")
    result=run();args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as stream:json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({"diagnostics":len(result['diagnostics']),"archived_decisions":sum(r['original_verification']['decisions'] for r in result['archived_replays'].values()),"all_expected":True}))


if __name__=='__main__':main()
