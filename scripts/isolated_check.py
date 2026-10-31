"""Run from a gitless export using only explicitly supplied dependencies."""

import argparse
import contextlib
import io
from pathlib import Path
import runpy
import socket
import sys
import tempfile
import unittest


def denied(*args, **kwargs):
    raise PermissionError("verification_network_disabled")


class DisabledSocket(socket.socket):
    def __new__(cls, *args, **kwargs):
        raise PermissionError("verification_network_disabled")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts-src", required=True)
    parser.add_argument("--site-packages", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), args.contracts_src, args.site_packages]
    socket.socket = DisabledSocket
    socket.create_connection = denied
    import decision_runtime
    import research_contracts
    if not Path(decision_runtime.__file__).is_relative_to(root):
        raise ValueError("runtime_imported_from_original_checkout")
    suite = unittest.defaultTestLoader.discover(str(root / "tests/unit"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        raise ValueError("isolated_tests_failed")
    sys.argv = [str(root / "experiments/study.py"), "replay"]
    runpy.run_path(sys.argv[0], run_name="__main__")
    from decision_runtime.cli import main as cli
    with tempfile.TemporaryDirectory(prefix="fnd02-export-demo-") as tmp:
        for policy in ["classical", "mock-invalid"]:
            directory = Path(tmp) / policy
            with contextlib.redirect_stdout(io.StringIO()):
                sys.argv = ["decision-runtime", "demo", str(directory), "--policy", policy]
                cli()
                sys.argv = ["decision-runtime", "verify", str(directory)]
                cli()
    print({"status": "PASS", "tests": result.testsRun, "network": "disabled",
           "runtime_from_export": True, "contracts_dependency": "explicit-existing-source",
           "fresh_installation": False, "cli_policies": 2})


if __name__ == "__main__":
    main()
