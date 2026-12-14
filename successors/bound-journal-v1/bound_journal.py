"""Opt-in read-only semantic binding of archived synthetic operation journals."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re

import decision_runtime
import research_contracts
from research_contracts import validator as contracts
from decision_runtime.trace import digest, encode
from decision_runtime.verification import verify as original_verify

PROFILE = "fnd02-bound-journal/1.0.0"
HERE = Path(__file__).resolve().parent
BINDING_SHA256 = "3e5660566c750614e506e57e1223ce00a59b2b49b9f00a9a2b35a51b09d975d3"
MAX_OPERATIONS, MAX_EVENTS = 512, 4096
MAX_FILE_BYTES, MAX_TOTAL_BYTES = 2_000_000, 64_000_000
MAX_ARTIFACTS = 8192


def require(condition, code):
    if not condition:
        raise ValueError(code)


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "json.duplicate_key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("json.nonfinite")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject)
    def finite(item):
        if isinstance(item, float):
            require(math.isfinite(item), "json.nonfinite")
        elif isinstance(item, dict):
            for child in item.values():
                finite(child)
        elif isinstance(item, list):
            for child in item:
                finite(child)
    finite(value)
    return value


def source_binding():
    raw = (HERE / "baseline.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == BINDING_SHA256, "source.binding")
    baseline = json.loads(raw)
    roots = {"decision_runtime": Path(decision_runtime.__file__).resolve().parent,
             "research_contracts": Path(research_contracts.__file__).resolve().parent}
    actual = {}
    for package, root in roots.items():
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix in {".py", ".json"}:
                actual[package + "/" + path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    require(actual == baseline["package_files"], "source.implementation")
    return {"baseline_sha256": BINDING_SHA256, "package_files": actual,
            "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def verify_bound(root):
    """Verify the caller's existing root without executing plugins or writing files.

    Acceptance concerns semantic consistency of supplied evidence only. A local
    storage owner can rewrite a mutually consistent history and hashes.
    """
    inputs, total, cache, errors, summaries = {}, 0, {}, [], []
    parsed, artifacts = {}, set()
    report = {"profile": PROFILE, "valid": False, "source_binding": None,
              "limits": {"operations": MAX_OPERATIONS, "events_per_operation": MAX_EVENTS,
                         "bytes_per_file": MAX_FILE_BYTES, "total_unique_file_bytes": MAX_TOTAL_BYTES,
                         "unique_artifacts": MAX_ARTIFACTS},
              "domain_validation": False, "physical_validation": False,
              "claim_limit": "Semantic consistency of supplied local evidence; no authenticity, complete study discovery, domain/physical authority or execution authorization"}

    def local(locator):
        require(isinstance(locator, str) and locator and not any(c in locator for c in ("\\", ":", "%", "?", "#")), "path.invalid")
        name = PurePosixPath(locator)
        require(not name.is_absolute() and all(p not in {".", ".."} for p in locator.split("/")), "path.invalid")
        path = (allowed / locator).resolve(strict=True)
        require(path.is_relative_to(allowed) and path.is_file(), "path.escape")
        return path

    def raw_file(locator):
        nonlocal total
        path = local(locator)
        if path in cache:
            return cache[path]
        size = path.stat().st_size
        require(size <= MAX_FILE_BYTES and total + size <= MAX_TOTAL_BYTES, "resource.bytes")
        raw = path.read_bytes()
        require(len(raw) == size, "input.changed")
        total += len(raw);cache[path] = raw
        inputs[path.relative_to(allowed).as_posix()] = hashlib.sha256(raw).hexdigest()
        return raw

    def raw_reference(ref):
        require(isinstance(ref, dict) and isinstance(ref.get("sha256"), str)
                and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]), "reference.invalid")
        path = local(ref.get("locator"))
        require(path in artifacts or len(artifacts) < MAX_ARTIFACTS, "resource.artifacts")
        raw = raw_file(ref.get("locator"))
        require(hashlib.sha256(raw).hexdigest() == ref["sha256"], "reference.digest")
        artifacts.add(path)
        return path, raw

    def reference(ref):
        path, raw = raw_reference(ref)
        if path in parsed:
            return parsed[path]
        parsed[path] = strict_json(raw)
        return parsed[path]

    def preflight(document):
        # Exactly the source-pinned standard references verify_payloads walks.
        # Raw payload/configuration bytes need not be JSON. Only manifest refs
        # and the runtime's directly loaded JSON artifacts are interpreted.
        for _, item in contracts._walk(document):
            if not isinstance(item, dict):
                continue
            if {"artifact_id", "locator", "sha256", "hash_scope"} <= item.keys():
                raw_reference(item)
                if item["hash_scope"] == "manifest":
                    reference(item)
            if {"payload_path", "payload_sha256"} <= item.keys():
                raw_reference({"locator": item["payload_path"], "sha256": item["payload_sha256"]})
            if "configuration_ref" in item:
                raw_reference({"locator": item["configuration_ref"], "sha256": item.get("configuration_sha256")})

    try:
        report["source_binding"] = source_binding()
        allowed = Path(root).resolve(strict=True)
        require(allowed.is_dir(), "root.invalid")
        paths = sorted(allowed.glob("operations/*/journal.jsonl"))
        require(paths and len(paths) <= MAX_OPERATIONS, "resource.operations")
        seen = set()
        for path in paths:
            locator = path.relative_to(allowed).as_posix()
            resolved = local(locator)
            require(resolved not in seen, "journal.alias")
            seen.add(resolved)
            records = [strict_json(line) for line in raw_file(locator).splitlines()]
            require(records and len(records) <= MAX_EVENTS, "resource.events")
            previous = "0" * 64
            for index, record in enumerate(records):
                require(isinstance(record, dict) and set(record) == {"previous", "event", "detail", "sha256"}, "journal.shape")
                body = {k: v for k, v in record.items() if k != "sha256"}
                require(record["previous"] == previous and digest(body) == record["sha256"], "journal.integrity")
                previous = record["sha256"]
                require(isinstance(record["event"], dict) and isinstance(record["detail"], dict), "journal.shape")
                require(record["event"].get("sequence") == index, "journal.sequence")
            first, terminal = records[0]["event"], records[-1]["event"]
            require(first.get("stage") == "observation_received" and terminal.get("stage") == "completion"
                    and sum(r["event"].get("stage") == "completion" for r in records) == 1, "journal.boundary")
            refs = first.get("input_refs")
            require(isinstance(refs, list) and len(refs) == 4, "request.references")
            request, config = reference(refs[0]), reference(refs[1])
            require(isinstance(request, dict) and isinstance(config, dict), "request.shape")
            require(refs[2] == request.get("observation") and refs[3] == request.get("experiment_ref"), "request.references")
            require(records[0]["detail"].get("fingerprint") == digest({"request": request, "config": config}), "request.fingerprint")
            preflight(request)
            for record in records:
                event = record["event"]
                require(event.get("run_id") == request.get("run_id") and event.get("request_id") == request.get("request_id"), "identity.event")
                require(event.get("input_refs") == refs, "request.references")
                preflight(event)
                for ref in event["input_refs"] + event.get("output_refs", []):
                    reference(ref)
            response = records[-1]["detail"].get("response")
            outputs = terminal.get("output_refs")
            require(isinstance(response, dict) and isinstance(outputs, list) and len(outputs) == 1, "completion.shape")
            require(encode(response) == encode(reference(outputs[0])), "completion.binding")
            preflight(response)
            require(response.get("run_id") == request.get("run_id") and response.get("request_id") == request.get("request_id"), "identity.response")
            summaries.append({"journal": locator, "events": len(records), "request_sha256": refs[0]["sha256"],
                              "configuration_sha256": refs[1]["sha256"], "response_sha256": outputs[0]["sha256"]})
        # The original validator retains its accounting and terminal-null-action
        # timeout/recovery exceptions. No plugin or feasibility function is run.
        report["original_verification"] = original_verify(allowed)
    except ValueError as exc:
        errors.append({"code": str(exc) if re.fullmatch(r"[a-z_]+(?:\.[a-z_]+)+", str(exc)) else "input.invalid"})
    except (TypeError, KeyError, AttributeError, OSError, RuntimeError, RecursionError, OverflowError, UnicodeError):
        errors.append({"code": "input.invalid"})
    report.update(valid=not errors, errors=errors, operations=summaries, input_files=inputs,
                  input_sha256=digest(inputs), unique_input_bytes=total,
                  limitations=["Declared operation journals only; missing studies/operations are not discovered without an external expected registry.",
                               "Original resource reconciliation is retained; no new plugin execution or domain-feasibility proof.",
                               "Caller root must not be adversarially mutated during validation; no atomic filesystem snapshot."])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    result = verify_bound(args.root)
    print(json.dumps(result, sort_keys=True, indent=2))
    raise SystemExit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
