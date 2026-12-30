"""Check the six interface lemmas with Lean. Optionally replay their export."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOTS = ["TantSHAKE." + name for name in (
    "readLength", "recordLength", "absorbEq", "chunkedEq", "takeRead", "commonPrefix"
)]
REPLAYS = [
    ["nanoda_bin", "nanoda.json"],
    ["leanchecker", "--from-export", "model.ndjson"],
    ["leanchecker-paranoid", "--from-export", "model.ndjson"],
    ["lean4lean", "--import", "model.ndjson"],
    ["con-ron", "model.ndjson"],
    ["con-leche", "model.ndjson"],
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_export(path):
    """Require theorem declarations for all requested roots in lean4export v3."""
    names = {0: ""}
    found = set()
    meta = {}
    with path.open(encoding="utf-8") as data:
        for line in data:
            row = json.loads(line)
            if "meta" in row:
                meta = row["meta"]
            if "in" in row and "str" in row:
                part = row["str"]
                parent = names.get(part["pre"])
                if parent is not None:
                    names[row["in"]] = (parent + "." if parent else "") + part["str"]
            if "thm" in row:
                found.add(names.get(row["thm"]["name"]))
    missing = set(ROOTS) - found
    if missing or not meta:
        raise RuntimeError(f"Incomplete export, missing metadata or roots {sorted(missing)}")
    return meta


def check(work, external):
    source = work / "Conformance.lean"
    source.write_bytes(Path(__file__).with_name(source.name).read_bytes())
    env = dict(os.environ, LEAN_PATH=str(work))

    def run(cmd):
        proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, check=False)
        if proc.returncode:
            detail = (proc.stderr + proc.stdout).decode("utf-8", errors="replace")
            raise RuntimeError(f"{cmd[0]} failed ({proc.returncode})\n{detail[-1500:]}")
        return proc.stdout

    version = run(["lean", "--version"]).decode().strip()
    report = run(["lean", "-DwarningAsError=true", "-o", "Conformance.olean",
                  source.name]).decode().splitlines()
    for name in ROOTS:
        if report.count(f"'{name}' does not depend on any axioms") != 1:
            raise RuntimeError(f"No unique empty axiom report for {name}")
    result = {
        "scope": "Abstract stream interface only",
        "lean": version, "source_sha256": sha256(source),
        "axioms": {name: [] for name in ROOTS},
    }
    if external:
        export = work / "model.ndjson"
        export.write_bytes(run(["leanexport", "Conformance", "--", *ROOTS]))
        result["export_info"] = inspect_export(export)
        result["export_sha256"] = sha256(export)
        (work / "nanoda.json").write_text(json.dumps({
            "export_file_path": export.name, "permitted_axioms": [],
            "unpermitted_axiom_hard_error": True, "num_threads": 1,
            "nat_extension": True, "string_extension": True,
            "print_success_message": True, "pp_to_stdout": True, "print_axioms": True,
        }), encoding="utf-8")
        result["replays"] = []
        for cmd in REPLAYS:
            run(cmd)
            if sha256(export) != result["export_sha256"]:
                raise RuntimeError(f"Export changed during {cmd[0]}")
            result["replays"].append({"command": cmd, "exit_code": 0})
    result["result"] = "pass"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--external", action="store_true", help="Run all six replay commands")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable result")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = check(Path(tmp), args.external)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["lean"])
        print(f"PASS  {len(ROOTS)} abstract interface lemmas with empty axiom lists")
        if args.external:
            print(f"PASS  {len(REPLAYS)} replay commands, export SHA-256 {result['export_sha256']}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        sys.exit(1)
