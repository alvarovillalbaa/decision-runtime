"""Canonical immutable artifacts and fsynced, hash-chained operation journals."""

import hashlib
import json
import os
from pathlib import Path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(encode(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def resolve(root, locator):
    if not isinstance(locator, str) or Path(locator).is_absolute() or ":" in locator:
        raise ValueError("invalid_local_reference")
    path = (root / locator).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("reference_outside_root")
    return path


def read_ref(root, ref):
    data = resolve(root, ref["locator"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise ValueError("artifact_digest_mismatch")
    return json.loads(data)


def artifact(root, value, *, scope="payload"):
    data = encode(value)
    sha = hashlib.sha256(data).hexdigest()
    locator = f"artifacts/{sha}.json"
    path = resolve(root, locator)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError("immutable_artifact_corrupted")
    return {"artifact_id": "sha256:" + sha, "sha256": sha,
            "hash_scope": scope, "locator": locator}


def read_journal(path):
    if not path.exists():
        return []
    records, previous = [], "0" * 64
    for line in path.read_bytes().splitlines():
        record = json.loads(line)
        seal = record.pop("sha256")
        if record["previous"] != previous or digest(record) != seal:
            raise ValueError("journal_integrity_failure")
        if record["event"]["sequence"] != len(records):
            raise ValueError("journal_sequence_failure")
        record["sha256"] = seal
        records.append(record)
        previous = seal
    return records


def append(path, records, event, detail):
    created = not path.exists()
    record = {"previous": records[-1]["sha256"] if records else "0" * 64,
              "event": event, "detail": detail}
    record["sha256"] = digest(record)
    with path.open("ab") as stream:
        stream.write(encode(record) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    if created:
        descriptor = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    records.append(record)
