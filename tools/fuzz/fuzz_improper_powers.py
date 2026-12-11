"""Ricontrolla i domini di convergenza con il cambio di variabile nell'integrale beta.

Uso: python3 -I fuzz_improper_powers.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
import operator
from pathlib import Path
import random
import re
import subprocess


RELATIONS = {"<": operator.lt, ">": operator.gt, r"\le": operator.le,
             r"\ge": operator.ge, "=": operator.eq, r"\ne": operator.ne}


def fraction_tex(value):
    if value.denominator == 1:
        return str(value.numerator)
    sign = "-" if value < 0 else ""
    return rf"{sign}\frac{{{abs(value.numerator)}}}{{{value.denominator}}}"


def examples(rng, count):
    """Porta tutto su (0,1). L'integrale beta positivo è finito se e solo
    se entrambi i parametri sono positivi, anche quando uno è costante.
    Con x=t/(1-t), il secondo parametro contiene il Jacobiano (1-t)^-2.
    """
    for j in range(count):
        x, p = rng.choice("xyt"), rng.choice("abpq")
        a, c = (rng.randrange(-5, 6) for _ in range(2))
        b, d = (rng.randrange(-6, 7) for _ in range(2))
        alpha, beta = f"({a}){p}{b:+d}", f"({c}){p}{d:+d}"
        if j % 2:
            low, high = "0", r"+\infty"
            term = rf"\frac{{{x}^{{{alpha}}}}}{{(1+{x})^{{{beta}}}}}"
            constraints = [(a, b+1), (c-a, d-b-1)]
        else:
            shift, width = rng.randrange(0, 7), rng.randrange(1, 8)
            low, high = str(shift), str(shift+width)
            term = rf"({x}-{low})^{{{alpha}}}({high}-{x})^{{{beta}}}"
            constraints = [(a, b+1), (c, d+1)]
        if j % 7 == 0:
            low, high = high, low
        cuts = sorted({Fraction(-k, m) for m, k in constraints if m})
        threshold = rng.choice(cuts) if cuts and j % 3 else Fraction(rng.randrange(-5, 6), rng.randrange(1, 5))
        relation = rng.choice(list(RELATIONS))
        member = rng.choice((True, False))
        symbol = r"\in" if member else r"\notin"
        source = (rf"\forall {p}\in\mathbb{{R}}\ (\int_{{{low}}}^{{{high}}}{term}"
                  rf"\,d{x}{symbol}\mathbb{{R}}\iff {p}{relation}{fraction_tex(threshold)})")
        yield source, constraints, member, relation, threshold


def agrees(case, point):
    _, constraints, member, relation, threshold = case
    beta_finite = all(m*point+k > 0 for m, k in constraints)
    return (beta_finite == member) == RELATIONS[relation](point, threshold)


def universal(case):
    _, constraints, _, _, threshold = case
    cuts = sorted({threshold} | {Fraction(-k, m) for m, k in constraints if m})
    points = [cuts[0]-1, *cuts, cuts[-1]+1]
    points.extend((a+b)/2 for a, b in zip(cuts, cuts[1:]))
    return all(agrees(case, point) for point in points)


def prefix_number(text):
    """Legge solo il testimone razionale del certificato."""
    integer = re.fullmatch(r"-?\d+", text)
    if integer:
        return Fraction(text)
    quotient = re.fullmatch(r"\(/ (-?\d+) (\d+)\)", text)
    if quotient:
        return Fraction(int(quotient[1]), int(quotient[2]))
    raise ValueError(f"Unknown witness {text}")


def parameter_domain(constraints, member, letter):
    """Interseca le condizioni dei parametri beta e ne scrive il complementare
    invertendo separatamente le due disuguaglianze strette."""
    lower = [Fraction(-k, m) for m, k in constraints if m > 0]
    upper = [Fraction(-k, m) for m, k in constraints if m < 0]
    empty = any(m == 0 and k <= 0 for m, k in constraints)
    if lower and upper and max(lower) >= min(upper):
        empty = True
    if empty or not (lower or upper):
        op = "=" if empty != member else r"\ne"
        return f"{letter} {op} {letter}"
    pieces = []
    if lower:
        op = ">" if member else r"\le"
        pieces.append(f"{letter} {op} {fraction_tex(max(lower))}")
    if upper:
        op = "<" if member else r"\ge"
        pieces.append(f"{letter} {op} {fraction_tex(min(upper))}")
    return (r" \land " if member else r" \lor ").join(pieces)


def verify_sets(engine, checker, work, data):
    """L'insieme atteso è ricavato dall'integrale beta; cambiarlo nel
    complementare altera sempre il risultato sulla retta reale."""
    cases = []
    for query, constraints, member, _, _ in data:
        letter = query.split(" ", 1)[1][0]
        integrand = query[query.index(r"\int_"):query.index(r"\iff")]
        source = rf"\{{{letter}\in\mathbb{{R}}\mid{integrand}\}}"
        cases.append((source, parameter_domain(constraints, member, letter),
                      parameter_domain(constraints, not member, letter)))
    source, cert = work/"sets.tex", work/"sets.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", cert, source], cwd=work, text=True, capture_output=True)
    (work/"set-engine.log").write_text(run.stdout + run.stderr)
    rows = re.findall(r"^\s*\d+\. SOLVED .*certificate checked: (.*)$", run.stdout, re.M)
    if len(rows) != len(cases):
        raise SystemExit(f"GAP: received {len(rows)} of {len(cases)} certified domains")
    frames = re.findall(r"(?ms)^certificate .*?^end$", cert.read_text())
    if len(frames) != len(rows):
        raise SystemExit("Missing set certificates")
    changes = []
    for j, ((query, expected, opposite), got, frame) in enumerate(zip(cases, rows, frames), 1):
        line = f"answer {len(expected)} {expected.encode().hex()}"
        original = r"\displaystyle " + query
        if got != expected or line not in frame or f"source {len(original)} {original.encode().hex()}\n" not in frame:
            raise SystemExit(f"BUG {j}: {query}: expected {expected}, got {got}")
        changes.append(frame.replace(line, f"answer {len(opposite)} {opposite.encode().hex()}"))
    wrong = work/"set-mutants.cert"
    wrong.write_text("\n\n".join(changes)+"\n")
    for path, want in [(cert, "ACCEPTED"), (wrong, "REJECTED")]:
        run = subprocess.run([checker, path], cwd=work, text=True, capture_output=True)
        (work/(path.stem + ".log")).write_text(run.stdout + run.stderr)
        if len(re.findall(r"^\s*\d+\. " + want + r"\b", run.stdout, re.M)) != len(cases):
            raise SystemExit(f"BUG: standalone checker on {path.name}, expected {want} for every set")


def verify_values(engine, checker, work, rng, count):
    """Con x=t^d l'integranda diviene una potenza intera di t. I bordi
    sono costruiti a partire da t, quindi non occorre estrarre radici.
    In tre casi si confrontano tagli simmetrici con il singolo lato.
    """
    cases = []
    for j in range(count):
        x = rng.choice("xyt")
        c = rng.choice([-5, -2, -1, 1, 2, 7])
        a = Fraction(rng.randrange(1, 5), rng.randrange(1, 4))
        b = a + Fraction(rng.randrange(1, 4), rng.randrange(1, 4))
        d = rng.randrange(2, 8)
        n = d * rng.randrange(-3, 3) + 1
        if j % 3 == 0:
            a, n = Fraction(0), rng.randrange(0, 3)*d + 1
        if j % 3 == 1:
            b, n = None, 1 - rng.randrange(2, 5)*d
        low = fraction_tex(a**d)
        high = fraction_tex(b**d) if b is not None else r"+\infty"
        term = rf"({c}){x}^{{{fraction_tex(Fraction(n, d))}}}"
        beta = n+d
        integral = Fraction(c*d, beta)*((b**beta if b is not None else 0)-a**beta)
        if j % 2:
            low, high, integral = high, low, -integral
        raw = rf"\int_{{{low}}}^{{{high}}}{term}\,d{x}"
        mode = j % 6
        if mode == 0:
            outcome, answer = "SOLVED", fraction_tex(integral)
        elif mode in (1, 2):
            correct = mode == 1
            raw += "=" + fraction_tex(integral + (0 if correct else 1))
            outcome, answer = ("PROVED" if correct else "FALSE"), None
        else:
            half_width = rng.randrange(1, 12)
            factors = r"\,".join([x]*rng.choice([1, 3, 5]))
            raw = rf"\int_{{-{half_width}}}^{{{half_width}}}\frac{{{c}}}{{{factors}}}\,d{x}"
            if mode == 3:
                raw += r"\in\mathbb{R}"
                outcome, answer = "FALSE", None
            elif mode == 4:
                raw = r"\operatorname{PV}"+raw
                outcome, answer = "SOLVED", "0"
            else:
                raw = r"\operatorname{PV}"+raw+"=1"
                outcome, answer = "FALSE", None
        cases.append((raw, outcome, answer))
    source, cert = work/"values.tex", work/"values.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", cert, source], cwd=work, text=True, capture_output=True)
    (work/"value-engine.log").write_text(run.stdout+run.stderr)
    rows = re.findall(r"^\s*\d+\. (SOLVED|PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", run.stdout, re.M)
    if len(rows) != len(cases):
        raise SystemExit("Incomplete exact-integral feedback")
    frames = re.findall(r"(?ms)^certificate .*?^end$", cert.read_text()) if cert.exists() else []
    changes = []
    for j, ((query, want, answer), (got, detail)) in enumerate(zip(cases, rows), 1):
        if got != want or "certificate checked" not in detail or (answer and not detail.endswith("certificate checked: "+answer)):
            raise SystemExit(f"BUG/GAP {j}: {query}: expected {want} {answer}, got {got}{detail}")
        if j > len(frames) or not frames[j-1].startswith("certificate power-integral\n"):
            raise SystemExit(f"Missing endpoint integral certificate at {j}")
        frame = frames[j-1]
        if answer:
            bogus = "1" if answer == "0" else "0"
            altered = frame.replace(f"\nanswer {len(answer)} {answer.encode().hex()}\n", f"\nanswer 1 {bogus.encode().hex()}\n")
        else:
            altered = frame.replace("\nresult true\n", "\nresult false\n") if want == "PROVED" else frame.replace("\nresult false\n", "\nresult true\n")
        if frame == altered:
            raise SystemExit(f"Unexpected certificate format at {j}")
        changes.append(altered)
    wrong = work/"value-mutants.cert"
    wrong.write_text("\n\n".join(changes)+"\n")
    for path, want in [(cert, "ACCEPTED"), (wrong, "REJECTED")]:
        run = subprocess.run([checker, path], cwd=work, text=True, capture_output=True)
        (work/(path.stem + ".log")).write_text(run.stdout+run.stderr)
        if len(re.findall(r"^\s*\d+\. " + want + r"\b", run.stdout, re.M)) != count:
            raise SystemExit(f"BUG: {path.name}, expected {want} for every integral")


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
        parser.error("use a positive count and a work directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(examples(random.Random(args.seed), args.count))
    source, cert = work/"source.tex", work/"proofs.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + case[0] + "$\n" for case in data
    ) + "\\end{enumerate}\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, source], cwd=work, text=True, capture_output=True)
    (work/"engine.log").write_text(result.stdout + result.stderr)
    rows = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)([^\n]*)", result.stdout, re.M)
    frames = re.findall(r"(?ms)^certificate .*?^end$", cert.read_text()) if cert.exists() else []
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)} cases")
    positives = 0
    for j, (case, (outcome, detail)) in enumerate(zip(data, rows), 1):
        truth = universal(case)
        positives += truth
        if outcome != ("PROVED" if truth else "FALSE") or "certificate checked" not in detail:
            raise SystemExit(f"{'GAP' if outcome in ('NOT PROVED', 'UNSUPPORTED') else 'BUG'} {j}: {case[0]} returned {outcome}{detail}")
    if len(frames) != len(data):
        raise SystemExit("Missing certificate frames")
    mutations = []
    for j, (frame, case) in enumerate(zip(frames, data), 1):
        original = r"\displaystyle " + case[0]
        if not frame.startswith("certificate integral-power-test\n") or f"\nsource {len(original)} {original.encode().hex()}\n" not in frame:
            raise SystemExit(f"Unbound certificate at case {j}")
        if universal(case):
            changed = frame.replace("\nresult true\n", "\nresult false\nwitness 0\n")
        else:
            witness = re.search(r"^witness (.*)$", frame, re.M)
            if not witness or agrees(case, prefix_number(witness[1])):
                raise SystemExit(f"BUG {j}: invalid witness for {case[0]}")
            changed = re.sub(r"\nresult false\nwitness [^\n]+\n", "\nresult true\n", frame)
        if changed == frame:
            raise SystemExit(f"Unknown certificate verdict at case {j}")
        mutations.append(changed)
    wrong = work/"wrong.cert"
    wrong.write_text("\n\n".join(mutations) + "\n")
    for path, want in [(cert, "ACCEPTED"), (wrong, "REJECTED")]:
        run = subprocess.run([args.checker.resolve(), path], cwd=work, text=True, capture_output=True)
        (work/(path.stem + ".log")).write_text(run.stdout + run.stderr)
        if len(re.findall(r"^\s*\d+\. " + want + r"\b", run.stdout, re.M)) != len(data):
            raise SystemExit(f"BUG: standalone checker on {path.name}, expected {want} for every case")
    verify_sets(args.engine.resolve(), args.checker.resolve(), work, data)
    verify_values(args.engine.resolve(), args.checker.resolve(), work, random.Random(args.seed), args.count)
    print(f"Seed {args.seed}: {positives} proofs, {len(data)-positives} checked witnesses, "
          f"{len(data)} solved parameter sets, {len(data)} ordinary or principal-value integrals, {3*len(data)} rejected mutations")


if __name__ == "__main__":
    main()
