"""Standalone offline demo and read-only journal verification."""

import argparse
import json
from pathlib import Path

from .adapters import Classical, Mock
from .fixtures import NumericDomain, prepare
from .runtime import Runtime
from .verification import verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["demo", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--policy", choices=["classical", "mock-invalid"], default="classical")
    args = parser.parse_args()
    if args.mode == "verify":
        print(json.dumps(verify(args.root), sort_keys=True))
        return
    args.root.mkdir(parents=True, exist_ok=True)
    domain = NumericDomain()
    adapter = Classical(domain.propose) if args.policy == "classical" else Mock([{"action": {"action": 999}}])
    req, config, _ = prepare(args.root, adapter, domain)
    print(json.dumps(Runtime(args.root).run(req, config, adapter, domain), sort_keys=True))
