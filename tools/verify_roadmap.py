#!/usr/bin/env python3
"""Oracoli separati, replay dei certificati e controllo del grafo dopo la suite completa."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


FILES = ("quaerens/main.c", "quaerens/checker.c", "quaerens/tests/all_tests.c", "quaerens/tests/all.tex")


def fingerprints(root):
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in FILES}


def block_items(master, name):
    marker = "% FILE: " + name + "\n"
    if master.count(marker) != 1:
        raise ValueError("missing or duplicated corpus block: " + name)
    block = master.split(marker, 1)[1].split("\n% FILE: ", 1)[0]
    items = re.findall(r"\\item\s+\$(.*?)\$", block, re.S)
    if not items:
        raise ValueError("no statements found in " + name)
    return [re.sub(r"^\s*\\displaystyle\s*", "", item).strip() for item in items]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True, help="successful tools/verify.py output")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    build, output = args.build.resolve(), args.output.resolve()
    if output == root or root in output.parents:
        parser.error("verification output must be outside the source directory")
    baseline = json.loads((build / "verification.json").read_text())
    before = fingerprints(root)
    if not baseline.get("passed") or baseline.get("after") != before:
        parser.error("the complete strict suite must have passed on these exact source files")
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "verification.json"
    if receipt.exists():
        parser.error("choose a fresh output directory to preserve previous evidence")
    temporary = output / "tmp"
    temporary.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["TMPDIR"] = str(temporary)
    state = {"source": str(root), "strict_gate": str(build), "before": before,
             "steps": [], "issues": [], "complete": False, "passed": False}

    def save():
        receipt.write_text(json.dumps(state, indent=2) + "\n")

    def run(name, command, accepted=(0,)):
        log = output / (name + ".log")
        step = {"name": name, "command": [str(x) for x in command], "log": log.name}
        state["steps"].append(step)
        save()
        print("Running " + name, flush=True)
        start = time.monotonic()
        with log.open("w") as stream:
            result = subprocess.run(step["command"], cwd=root, env=env,
                                    stdout=stream, stderr=subprocess.STDOUT)
        step.update(exit_code=result.returncode, seconds=round(time.monotonic() - start, 3))
        good = result.returncode in accepted
        if not good:
            state["issues"].append(name + " failed")
        save()
        print(f"{name}: {'PASS' if good else 'FAIL'} ({step['seconds']} s)", flush=True)
        return good

    try:
        engine, checker = build / "quaerens", build / "checker"
        run("foundation_fuzz", [sys.executable, "-I", root / "tools/fuzz/fuzz_foundations.py",
                                "--engine", engine, "--checker", checker,
                                "--output", output / "foundations"])
        run("function_fuzz", [sys.executable, "-I", root / "tools/fuzz/fuzz_functions.py",
                              "--engine", engine, "--checker", checker, "--require-countermodels",
                              "--output", output / "functions"])
        state["functions"] = json.loads((output / "functions/result.json").read_text())
        run("analytic_fuzz", [sys.executable, "-I", root / "tools/fuzz/fuzz_analytic_partitions.py",
                              engine, output / "analytic"])
        run("analytic_certificate_replay", [checker, output / "analytic/certificates.txt"])
        analytic = json.loads((output / "analytic/summary.json").read_text())
        state["analytic"] = analytic
        if analytic.get("suspects") or analytic.get("certified") != 12 or analytic.get("families") != 12:
            state["issues"].append("analytic default corpus lost complete certified coverage")
        run("trigonometric_fuzz", [sys.executable, "-I", root / "tools/fuzz/fuzz_trig_preimages.py",
                                   "--work", output / "trigonometry"])
        trig = json.loads((output / "trigonometry/summary.json").read_text())
        state["trigonometry"] = trig
        if (trig.get("bugs") or trig.get("cases") != 144 or trig.get("compared_points", 0) < 5600
                or trig.get("certified_cases", 0) < 109 or trig.get("skipped_cases", 145) > 26):
            state["issues"].append("trigonometric default corpus lost its recorded coverage")

        master = (root / "quaerens/tests/all.tex").read_text()
        cases = []
        for name, wanted, count in (("direct_trig_preimages", "SOLVED", 8),
                                    ("arbitrary_function_germs", "PROVED", 12),
                                    ("arbitrary_function_cases", "PROVED", 9)):
            items = block_items(master, name)
            if len(items) != count:
                raise ValueError("the curated statement count changed in " + name)
            cases.extend({"name": f"{name}/{i + 1}", "formula": formula, "expected": wanted,
                          "certificate": True} for i, formula in enumerate(items))
        false_items = block_items(master, "false_arbitrary_function_germs")
        for i in list(range(8)) + [10]:
            cases.append({"name": f"function_model/{i + 1}", "formula": false_items[i],
                          "expected": "FALSE", "certificate": True})
        analytic_targets = [
            r"\{x\in[0,3]\mid e^x>4x\}",
            r"\{x\in[1,4]\mid x^x>10\}",
            r"\{x\in[-3,3]\mid \sin x>x/2\}",
            r"\{x\in\mathbb{R}\mid e^x>4x\}",
            r"\{x\in\mathbb{R}\mid x^x>10\}",
            r"\{x\in\mathbb{R}\mid \sin x>x/2\}",
            r"\{x\in\mathbb{R}\mid \ln x>\cos(x\ln(1/x))\}",
        ]
        cases.extend({"name": f"analytic_target/{i + 1}", "formula": formula,
                      "expected": "SOLVED", "certificate": True}
                     for i, formula in enumerate(analytic_targets))
        cases.append({"name": "ordinary_after_new_methods", "formula": "1+1=2",
                      "expected": "PROVED", "certificate": False})
        (output / "statement_manifest.json").write_text(json.dumps(cases, indent=2) + "\n")
        corpus, certificates, graph = output / "roadmap.tex", output / "roadmap.cert", output / "roadmap.jsonl"
        corpus.write_text("\\begin{enumerate}\n" + "\n".join(
            "\\item \\[" + case["formula"] + "\\]" for case in cases) + "\n\\end{enumerate}\n")
        # La CLI ordinaria ritorna zero soltanto se tutti gli enunciati
        # sono PROVED o SOLVED. Le confutazioni intenzionali richiedono 1;
        # restano obbligatori esiti, ordine, certificati e assenza di errori.
        expected_exit = int(any(case["expected"] not in ("PROVED", "SOLVED") for case in cases))
        state["curated_expected_exit_code"] = expected_exit
        run("roadmap_cli", [engine, "--certificates", certificates, "--graph-json", graph, corpus],
            accepted=(expected_exit,))
        text = (output / "roadmap_cli.log").read_text()
        if re.search(r"^(?:ERROR:|WARNING:)", text, re.M):
            state["issues"].append("roadmap CLI emitted an error or an independent-check warning")
        found = re.findall(r"^\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)([^\n]*)", text, re.M)
        if len(found) != len(cases):
            state["issues"].append("roadmap CLI did not report every curated statement")
        for expected_number, ((number, outcome, suffix), case) in enumerate(zip(found, cases), 1):
            if int(number) != expected_number:
                state["issues"].append(case["name"] + ": statement numbering or order changed")
            if outcome != case["expected"] or (case["certificate"] and "certificate checked" not in suffix):
                state["issues"].append(case["name"] + ": missing expected verdict or certificate")
        state["curated_statements"] = len(cases)
        state["curated_certificates_required"] = sum(case["certificate"] for case in cases)
        run("roadmap_certificate_replay", [checker, certificates])
        replay_text = (output / "roadmap_certificate_replay.log").read_text()
        replay = re.search(r"^Summary: (\d+) certificates accepted, 0 not\.$", replay_text, re.M)
        if replay:
            state["curated_certificates_verified"] = int(replay.group(1))
        else:
            state["issues"].append("the standalone checker did not confirm the entire curated certificate stream")

        records = [json.loads(line) for line in graph.read_text().splitlines() if line.strip()]
        headers = [x for x in records if x.get("record") == "header"]
        items = [x for x in records if x.get("record") == "item"]
        if len(headers) != 1 or headers[0].get("schema") != "quaerens-graph" or headers[0].get("version") != 5:
            state["issues"].append("graph header is not schema version 5")
        if len(items) != len(cases):
            state["issues"].append("graph export did not cover every curated statement")
        node_kinds = set()
        for item in items:
            nodes, edges = item.get("nodes", []), item.get("edges", [])
            ids = {x["id"] for x in nodes}
            if len(ids) != len(nodes) or any(x["src"] not in ids or x["dst"] not in ids for x in edges):
                state["issues"].append("graph contains duplicate nodes or dangling edges")
            node_kinds.update(x.get("kind") for x in nodes)
        for required in ("trig_preimage", "analytic_partition", "arbitrary_function_calculus",
                         "epsilon_delta_inference", "function_case_composition", "exhaustive_witness_cases"):
            if required not in node_kinds:
                state["issues"].append("missing structured graph family: " + required)
        if items:
            stale = {"trig_preimage", "analytic_partition", "arbitrary_function_calculus", "function_case_composition"}
            if any(x.get("kind") in stale for x in items[-1].get("nodes", [])):
                state["issues"].append("the ordinary statement inherited a previous specialized graph")
        state["graph_items"] = len(items)
        state["graph_node_kinds"] = sorted(x for x in node_kinds if x)
        state["after"] = fingerprints(root)
        state["sources_unchanged_during_verification"] = before == state["after"]
        if before != state["after"]:
            state["issues"].append("source files changed during the extended checks")
        state["complete"] = True
        state["passed"] = not state["issues"]
        save()
        print(json.dumps({key: value for key, value in state.items()
                          if key not in ("before", "after", "steps", "graph_node_kinds")}, indent=2))
        return 0 if state["passed"] else 1
    except (OSError, ValueError, KeyError) as error:
        state["issues"].append(str(error))
        save()
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
