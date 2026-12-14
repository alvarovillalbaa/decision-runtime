"""Bounded copied synthetic operation, separate from historical evidence roots."""
from copy import deepcopy
import json
from pathlib import Path

from decision_runtime.trace import read_journal, digest, encode

OWNER = Path(__file__).resolve().parents[2]
SOURCE = "reports/main/ledger/operations/0124202005cece8d30251c8ec3473f26a4eaf29f8456d2ea587595d084c7b744/journal.jsonl"


def seed(root):
    base = OWNER / "reports/main/ledger"
    source = OWNER / SOURCE
    records = read_journal(source)
    copied = set()
    def references(value):
        if isinstance(value, dict):
            if "locator" in value and "sha256" in value:
                name = value["locator"]
                if name not in copied:
                    copied.add(name)
                    raw = (base / name).read_bytes()
                    target = root / name;target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes(raw)
                    references(json.loads(raw))
            for item in value.values():
                references(item)
        elif isinstance(value, list):
            for item in value:
                references(item)
    references(records)
    target = root / source.relative_to(base);target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes(source.read_bytes())
    return target, deepcopy(records)


def seal(path, records):
    previous = "0" * 64
    with path.open("wb") as stream:
        for original in records:
            row = deepcopy(original);row.pop("sha256", None);row["previous"] = previous
            row["sha256"] = digest(row);previous = row["sha256"]
            stream.write(encode(row) + b"\n")
