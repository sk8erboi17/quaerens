#!/usr/bin/env python3
"""Build rigorose e suite integrale, con impronte prima e dopo la verifica."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def fingerprints(root):
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ("quaerens/main.c", "quaerens/checker.c", "quaerens/tests/all_tests.c", "quaerens/tests/all.tex")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--label", default="integrated")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    if output == root or root in output.parents:
        parser.error("verification output must be outside the source directory")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    output.mkdir(parents=True, exist_ok=True)
    temporary = output / "tmp"
    temporary.mkdir(exist_ok=True)
    environment = os.environ.copy()
    environment["TMPDIR"] = str(temporary)
    receipt = output / "verification.json"
    if receipt.exists():
        parser.error("choose a fresh output directory to preserve previous evidence")
    state = {
        "label": args.label,
        "source": str(root),
        "temporary_directory": str(temporary),
        "before": fingerprints(root),
        "steps": [],
        "complete": False,
        "passed": False,
    }

    def save():
        receipt.write_text(json.dumps(state, indent=2) + "\n")

    def run(name, command):
        log = output / (name + ".log")
        step = {"name": name, "command": command, "log": log.name}
        state["steps"].append(step)
        save()
        print("Running " + name, flush=True)
        start = time.monotonic()
        with log.open("w") as stream:
            result = subprocess.run(command, cwd=root, env=environment,
                                    stdout=stream, stderr=subprocess.STDOUT)
        step.update(exit_code=result.returncode, seconds=round(time.monotonic() - start, 3))
        save()
        print(f"{name}: {'PASS' if result.returncode == 0 else 'FAIL'} ({step['seconds']} s)", flush=True)
        return result.returncode == 0

    save()
    flags = ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    suite = str(output / "all_tests")
    checker = str(output / "checker")
    engine = str(output / "quaerens")
    try:
        built = run("build_tests", flags + ["-o", suite, "quaerens/tests/all_tests.c"])
        suite_ok = False
        if built:
            listed = run("test_inventory", [suite, "--list"])
            suite_ok = run("full_suite", [suite, "--jobs", str(args.jobs)])
            inventory = (output / "test_inventory.log").read_text().splitlines()
            registered = [line.split()[0] for line in inventory if line.strip()]
            result_text = (output / "full_suite.log").read_text()
            found = re.findall(r"^=== ([^ :]+): (PASS|FAIL)(?: |,)", result_text, re.M)
            completed = [name for name, _ in found]
            state["registered_groups"] = len(registered)
            state["passed_groups"] = sum(answer == "PASS" for _, answer in found)
            state["failed_groups"] = [name for name, answer in found if answer != "PASS"]
            state["blocked_groups"] = re.findall(
                r"^=== ([^ :]+): FAIL[^\n]*(?:not run|exit code 127)[^\n]*$", result_text, re.M
            )
            state["all_groups_executed_once"] = (
                listed and not state["blocked_groups"] and
                sorted(completed) == sorted(registered) and len(set(completed)) == len(completed)
            )
            state["checker_alone_built"] = "=== build with -DCHECKER_ALONE: PASS" in result_text
            suite_ok = suite_ok and state["all_groups_executed_once"] and state["checker_alone_built"]
        checker_ok = run("build_checker", flags + ["-o", checker, "quaerens/checker.c"])
        engine_ok = run("build_engine", flags + ["-o", engine, "quaerens/main.c"])
        state["after"] = fingerprints(root)
        state["sources_unchanged_during_verification"] = state["before"] == state["after"]
        state["complete"] = True
        state["passed"] = bool(built and suite_ok and checker_ok and engine_ok and state["sources_unchanged_during_verification"])
        save()
        print(json.dumps({key: value for key, value in state.items() if key not in ("before", "after", "steps")}, indent=2))
        return 0 if state["passed"] else 1
    except (OSError, KeyboardInterrupt) as error:
        state["error"] = str(error)
        state["after"] = fingerprints(root)
        save()
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
