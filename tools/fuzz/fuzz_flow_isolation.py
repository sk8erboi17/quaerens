r"""Controlli indipendenti di copertura, separazione e numero di equilibri.

Uso: python3 -I tools/fuzz/fuzz_flow_isolation.py PROGRAM CHECKER COUNT SEED FOLDER

L'oracolo usa fattori con zeri scelti prima della scrittura del problema
e sistemi equivalenti per sostituzione. Confronta gli intervalli stampati
con le coordinate razionali esatte di tutti gli zeri. Il verificatore
autonomo riceve anche risposte false e alberi di copertura incompleti.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Costruisce il problema, l'ordine degli assi e l'insieme degli zeri distinti."""
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    a, b = rng.randint(-4, 4), rng.randint(-4, 4)
    d = rng.choice((-3, -2, -1, 1, 2, 3))
    shape = rng.randrange(11)
    u, v = f"({x}-({a}))", f"({y}-({b}))"
    names, boxes = [x], [rf"{x}\in[-4,4]"]
    if shape == 0:
        roots = [(z,) for z in rng.sample(range(-4, 5), rng.randrange(1, 5))]
        product = "".join(f"({x}-({r}))" for r, in roots)
        laws = [product + "=0"]
    elif shape == 1:
        roots = [(a,)]
        laws = [rf"\dot{{{x}}}={u}^{rng.randint(2, 5)}\,\mathrm{{Hz}}"]
    elif shape == 2:
        roots = []
        laws = [rf"{x}={x}+({d})"]
    elif shape == 3:
        # Il polo non può essere trattato come assenza di zeri regolare.
        roots = None
        laws = [rf"\frac{{{d}}}{{{u}}}=0"]
    elif shape == 4:
        roots = None
        laws = [f"{x}={x}"]
    elif shape == 5:
        roots = [(Fraction(a, 3),)]
        laws = [f"3{x}={a}"]
        boxes = [rf"{x}\in[\frac{{{a}}}{{3}},4]"]
    elif shape == 6:
        roots = None
        laws = [rf"{x}=t\,\mathrm{{Hz}}"]
    else:
        names.append(y)
        boxes = [rf"{x}\in[{a-2},{a+2}]", rf"{y}\in[{b-2},{b+2}]"]
        if shape == 7:
            # La sostituzione di v=d*u/|d| dà due radici.
            sign = 1 if d > 0 else -1
            roots = [(a+k, b+sign*k) for k in (-1, 1)]
            laws = [rf"{u}^2=1", rf"{v}=({sign}){u}"]
        elif shape == 8:
            # L'unica soluzione delle due equazioni lineari ha u=±3.
            sign = 3 if d > 0 else -3
            roots = []
            laws = [f"{u}+{v}={sign}", f"{u}-{v}={sign}"]
        elif shape == 9:
            roots = [(a+k, b+j) for k in (-2, 2) for j in (-2, 2)]
            laws = [f"{u}^2=4", f"{v}^2=4"]
        else:
            roots = [(a+2, b+2)]
            laws = [f"3{u}+2{v}=10", f"{u}={v}"]
        rng.shuffle(laws)
        rng.shuffle(boxes)
        if rng.randrange(2):
            names.reverse()
            roots = [r[::-1] for r in roots]
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {','.join(names)}\colon 1;"
              rf"\ \mathbf{{laws}}\ {','.join(laws)};\ \mathbf{{box}}\ {','.join(boxes)};\ \mathbf{{isolate}}")
    return source, names, roots


def verify(answer, names, roots):
    """Richiede una biiezione tra le scatole disgiunte e le radici vere."""
    if roots is None:
        return False
    if not roots:
        return answer == r"\varnothing"
    boxes, seen = [], set()
    for part in answer.split(r" \lor "):
        if not part.startswith("(") or not part.endswith(")"):
            return False
        fields = part[1:-1].split(", ")
        if len(fields) != len(names):
            return False
        box = []
        for field, name in zip(fields, names):
            m = re.fullmatch(r"([a-z]) \\in \[(-?[0-9.]+),(-?[0-9.]+)\]", field)
            if not m or m[1] != name:
                return False
            box.append((Fraction(m[2]), Fraction(m[3])))
        if any(all(lo <= d and c <= hi for (lo, hi), (c, d) in zip(box, b)) for b in boxes):
            return False
        contained = [p for p in roots if all(lo <= q <= hi for q, (lo, hi) in zip(p, box))]
        if len(contained) != 1 or contained[0] in seen:
            return False
        boxes.append(box)
        seen.add(contained[0])
    return seen == set(roots)


def alter(cert, answer, names):
    """Toglie una foglia, altera il numero e cancella o inventa soluzioni."""
    lines = cert.splitlines()
    wrong_count = lines.copy()
    wrong_count[4] = "isolate " + str(int(lines[4].split()[1])+1)
    yield "\n".join(wrong_count) + "\n"
    yield "\n".join(lines[:-2]+["end"]) + "\n"
    false = ("(" + ", ".join(rf"{x} \in [0,0]" for x in names) + ")"
             if answer == r"\varnothing" else r"\varnothing")
    changed = lines.copy()
    changed[3] = f"answer {len(false)} {false.encode().hex()}"
    yield "\n".join(changed) + "\n"
    if r" \lor " in answer:
        parts = answer.split(r" \lor ")
        parts[-1] = parts[0]
        duplicate = r" \lor ".join(parts).encode()
        changed[3] = f"answer {len(duplicate)} {duplicate.hex()}"
        yield "\n".join(changed) + "\n"


def main(program, checker, count, seed, folder):
    """Ripete tutte le prove vere e contraffatte tramite le interfacce pubbliche."""
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    data = [generate(rng) for _ in range(count)]
    document, proofs = folder/"isolate.tex", folder/"isolate.cert"
    document.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $" + source + "$\n" for source, *_ in data) + "\\end{enumerate}\n")
    run = subprocess.run([program, "--physics", "--certificates", proofs, document],
                         stdout=subprocess.PIPE, text=True)
    (folder/"engine.log").write_text(run.stdout)
    rows = run.stdout.splitlines()
    if run.returncode not in (0, 1) or len(rows) != count:
        raise RuntimeError(f"engine status {run.returncode}, expected {count} verdicts, got {len(rows)}")
    errors = refused = solved = empty = 0
    original = proofs.read_text().split("end\n")
    altered = []
    for index, ((source, names, roots), row) in enumerate(zip(data, rows), 1):
        if "SOLVED " not in row:
            if "NOT PROVED" not in row or roots is not None:
                print("UNDECIDED", index, row)
                refused += 1
            continue
        cert = original[solved]+"end\n"
        solved += 1
        fields = cert.splitlines()
        answer = row.split(": ", 1)[1]
        if bytes.fromhex(fields[2].split()[2]).decode() != source or bytes.fromhex(fields[3].split()[2]).decode() != answer:
            raise RuntimeError(f"unbound certificate for item {index}")
        if not verify(answer, names, roots):
            print("BUG", index, source, answer, roots)
            errors += 1
        empty += answer == r"\varnothing"
        altered.extend(alter(cert, answer, names))
    if len(original) != solved+1 or original[-1] or not solved:
        raise RuntimeError("incorrect number of certificates")
    forged = folder/"altered.cert"
    forged.write_text("".join(altered))
    for path, target in [(proofs, solved), (forged, 0)]:
        result = subprocess.run([checker, path], text=True, stdout=subprocess.PIPE)
        path.with_suffix(".log").write_text(result.stdout)
        expected = solved if target else len(altered)
        if len(result.stdout.splitlines()) != expected+1 or result.returncode not in (0, 1):
            raise RuntimeError(f"checker failed for {path.name}")
        if result.stdout.count(". ACCEPTED") != target or result.stdout.count(". REJECTED") != expected-target:
            print("BUG unexpected checker verdicts for", path.name)
            errors += 1
    print(f"seed={seed} cases={count} certified={solved} empty={empty} refused_as_expected={count-solved-refused} "
          f"unexpected_refusals={refused} mutations={len(altered)} errors={errors}")
    return int(bool(errors or refused))


if __name__ == "__main__":
    _, program, checker, count, seed, folder = sys.argv
    sys.exit(main(program, checker, int(count), int(seed), Path(folder)))
