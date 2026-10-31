"""Verify a committed source export; never install or alter dependencies."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts-src", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    import jsonschema
    site = Path(jsonschema.__file__).resolve().parent.parent
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    archive = subprocess.check_output(["git", "archive", "HEAD"], cwd=root)
    with tempfile.TemporaryDirectory(prefix="fnd02-release-") as tmp:
        exported = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
            stream.extractall(exported, filter="data")
        command = [sys.executable, "-I", str(exported / "scripts/isolated_check.py"),
                   "--contracts-src", str(args.contracts_src.resolve()), "--site-packages", str(site)]
        completed = subprocess.run(command, cwd=exported, capture_output=True, text=True, timeout=120)
        replacements = {str(exported): "<source-export>", str(exported.resolve()): "<source-export>",
                        str(root): "<source-repository>", str(site): "<validator-site-packages>",
                        sys.base_prefix: "<python-base>"}
        def portable_log(value):
            for original in sorted(replacements, key=len, reverse=True):
                value = value.replace(original, replacements[original])
            return value
        stdout, stderr = portable_log(completed.stdout), portable_log(completed.stderr)
    receipt = {"status": "PASS" if completed.returncode == 0 else "FAIL", "source_revision": revision,
               "source_archive_sha256": hashlib.sha256(archive).hexdigest(), "python": sys.version,
               "network": "disabled-in-verifier-and-workers", "fresh_installation": False,
               "mode": "Gitless source export with explicit existing FND-01 source and read-only installed validator dependencies",
               "temporary_resources_removed": True, "stdout": stdout, "stderr": stderr,
               "returncode": completed.returncode}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print({k: v for k, v in receipt.items() if k not in {"stdout", "stderr"}})
    if completed.returncode:
        print(completed.stderr)
        raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
