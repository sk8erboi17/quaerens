"""Mappe delle pagine contro tutte le recenze possibili.
Uso: python3 -I fuzz_page_maps.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo prova ogni ordine di recenza compatibile con quello dato e simula
gli accessi con liste. Se le risposte coincidono sempre, il motore può dare
quella; se differiscono deve dire che la recenza non basta. Un ordine dato
in parte ma ininfluente può restare senza risposta. Le risposte degli altri
ordini, e una riga alterata, danno certificati che vanno rifiutati.
"""

import argparse
import itertools
from pathlib import Path
import random
import re
import subprocess


def replay(bits, size, pages, order, held, recent, accesses):
    """Righe, mappa e scritture con le due recenze complete, dalla più vecchia."""
    place = {v: [f, d] for v, f, d in pages}
    order, recent, held = list(order), list(recent), set(held)
    rows, writes = [], []
    for kind, address in accesses:
        page, offset = divmod(address, 2 ** bits)
        fault, hit = page not in place, page in held
        if fault:
            old = order.pop(0)
            frame, dirty = place.pop(old)
            writes += [frame] if dirty else []
            place[page] = [frame, 0]
            if old in held:
                held.remove(old)
                recent.remove(old)
        else:
            order.remove(page)
        order.append(page)
        if hit:
            recent.remove(page)
        elif len(held) == size:
            held.remove(recent.pop(0))
        held.add(page)
        recent.append(page)
        place[page][1] |= kind == "w"
        rows.append((int(hit), int(fault), place[page][0] * 2 ** bits + offset))
    return rows, [(v, f, int(d)) for v, (f, d) in sorted(place.items())], writes


def show(value):
    return "(" + ",".join(show(x) if isinstance(x, (tuple, list)) else str(x) for x in value) + ")"


def certificate(source, answer):
    return "certificate page-map\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (
        len(source), source.encode().hex(), len(answer), answer.encode().hex())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    repo = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == repo or repo in work.parents:
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    questions, wanted, forged = [], [], []
    for _ in range(args.count):
        bits, count = rng.randrange(0, 5), rng.randrange(1, 6)
        virtual = rng.sample(range(8), count)
        pages = [(v, f, rng.randrange(2)) for v, f in zip(virtual, rng.sample(range(9), count))]
        known = rng.sample(virtual, rng.randrange(count + 1))
        size = rng.randrange(1, 5)
        held = rng.sample(virtual, min(size, rng.randrange(count + 1)))
        oldest = rng.sample(held, rng.randrange(len(held) + 1))
        accesses = [(rng.choice("irw"), rng.randrange(8 * 2 ** bits)) for _ in range(rng.randrange(1, 9))]
        rest, free = [v for v in virtual if v not in known], [v for v in held if v not in oldest]
        orders = [known + list(o) for o in itertools.permutations(rest)]
        recents = [oldest + list(o) for o in itertools.permutations(free)]
        body = "(%s,%s," % (show(pages), show(known))
        trace = "(" + ",".join("(%s,%d)" % a for a in accesses) + "))"
        for kind in range(4):
            if kind == 3:
                source = r"\operatorname{TLBRows}_{(%d,%d)}" % (bits, size) + body + show(held) + "," + show(oldest) + "," + trace
                answers = {show(replay(bits, size, pages, o, held, r, accesses)[0]) for o in orders for r in recents}
            else:
                source = r"\operatorname{%s}_{%d}" % (("PageRows", "PageMap", "PageWrites")[kind], bits) + body + trace
                results = [replay(bits, 1, pages, o, [], [], accesses) for o in orders]
                answers = {show([row[1:] for row in r[0]] if kind == 0 else r[kind]) for r in results}
            questions.append(source)
            wanted.append(answers)
            if len(answers) > 1:
                # Qualunque risposta particolare va rifiutata.
                forged += [certificate(source, a) for a in sorted(answers)[:3]]
                continue
            right = answers.copy().pop()
            digits = [m.start() for m in re.finditer(r"\d", right)]
            if digits:
                at = rng.choice(digits)
                forged.append(certificate(source, right[:at] + str((int(right[at]) + rng.randrange(1, 9)) % 10) + right[at + 1:]))
            claim = right if rng.random() < 0.5 or not digits else right[:at] + str((int(right[at]) + 1) % 10) + right[at + 1:]
            if not re.search(r"[(,]0\d", claim):
                questions.append(source + "=" + claim)
                wanted.append(claim == right)

    tex, cert, bad = work / "pages.tex", work / "pages.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = open_order = decided = undecided = 0
    for i, (question, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        unknown = verdict == "NOT PROVED" and "recency order" in tail
        if unknown:
            open_order += 1
            undecided += isinstance(want, bool) or len(want) == 1
            good = True
        elif isinstance(want, bool):
            good = verdict == ("PROVED" if want else "FALSE")
        else:
            good = verdict == "SOLVED" and want == {tail.split("checked: ")[-1].strip()}
        decided += not unknown
        if int(index) != i or not good:
            print(f"BUG {i} {question}: got {verdict} {tail}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    if replayed.returncode or accepted != decided:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {decided}")
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {open_order} left open for unknown recency "
          f"({undecided} with one possible answer), {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
