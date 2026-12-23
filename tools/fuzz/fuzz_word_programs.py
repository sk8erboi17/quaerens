"""Programmi di trasferimenti contro un simulatore con tanti mondi.
Uso: python3 -I fuzz_word_programs.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo tiene i programmi come alberi, mai come testo, e li esegue con gli
interi di Python: l'aritmetica con segno viene dalla definizione. Ciò che la
sorgente non dà si riempie in più modi a caso: se le risposte cambiano il
motore non deve dare un valore, e ogni risposta particolare va rifiutata.
"""

import argparse
from pathlib import Path
import random
import re
import subprocess

LIMIT = 3000
SIGNS = {"=": lambda a, b: a == b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
         r"\ne": lambda a, b: a != b, r"\le": lambda a, b: a <= b, r"\ge": lambda a, b: a >= b}
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, r"\cdot": lambda a, b: a * b, r"\land": lambda a, b: a & b,
       r"\lor": lambda a, b: a | b, r"\oplus": lambda a, b: a ^ b, r"\ll": lambda a, b: a * 2 ** min(b, 80), r"\gg": lambda a, b: a // 2 ** min(b, 80)}


class Wrong(Exception):
    """L'esecuzione non è definita dal programma."""


def grow(rng, depth):
    """Un'espressione a caso, come albero."""
    if depth == 0 or rng.random() < 0.25:
        return rng.choice([("n", rng.randrange(12)), ("r", rng.randrange(4)), ("r", rng.randrange(4)), ("p",)])
    kind = rng.random()
    if kind < 0.15:
        return ("m", grow(rng, depth - 1))
    if kind < 0.3:
        return ("[", rng.choice(list(SIGNS)), grow(rng, depth - 1), grow(rng, depth - 1))
    if kind < 0.4:
        return (rng.choice(["not", "neg"]), grow(rng, depth - 1))
    return (rng.choice(list(OPS) + [r"\ggg"]), grow(rng, depth - 1), grow(rng, depth - 1))


def show(tree):
    head = tree[0]
    if head == "n":
        return str(tree[1])
    if head == "r":
        return "r_%d" % tree[1]
    if head == "p":
        return "p"
    if head == "m":
        return "m_{%s}" % show(tree[1])
    if head == "[":
        return "[%s%s %s]" % (show(tree[2]), tree[1], show(tree[3]))
    if head == "not":
        return r"\neg(%s)" % show(tree[1])
    if head == "neg":
        return "(-(%s))" % show(tree[1])
    return "((%s)%s(%s))" % (show(tree[1]), head, show(tree[2]))


class Long(Exception):
    """L'esecuzione supera il limite dell'oracolo: il caso si scarta."""


class World:
    """Una macchina con ogni posto riempito; reads conta le letture."""

    def __init__(self, bits, step, regs, memory, start, rng):
        self.bits, self.step, self.p = bits, step, start
        self.regs = [regs.get(i, rng.randrange(2 ** bits)) for i in range(4)]
        self.memory, self.rng, self.counts = dict(memory), rng, [0, 0, 0]

    def signed(self, value):
        return value - 2 ** self.bits if value >= 2 ** (self.bits - 1) else value

    def value(self, tree):
        head = tree[0]
        if head == "n":
            result = tree[1]
        elif head == "r":
            result = self.regs[tree[1]]
        elif head == "p":
            result = self.p
        elif head == "m":
            address = self.value(tree[1])
            self.counts[1] += 1
            if address % self.step:
                raise Wrong
            result = self.memory.setdefault(address, self.rng.randrange(2 ** self.bits))
        elif head == "[":
            result = int(SIGNS[tree[1]](self.signed(self.value(tree[2])), self.signed(self.value(tree[3]))))
        elif head == "not":
            result = 2 ** self.bits - 1 - self.value(tree[1])
        elif head == "neg":
            result = -self.value(tree[1])
        elif head == r"\ggg":
            result = self.signed(self.value(tree[1])) // 2 ** min(self.value(tree[2]), 80)
        else:
            result = OPS[head](self.value(tree[1]), self.value(tree[2]))
        return result % 2 ** self.bits

    def run(self, program, stop, times):
        """Esegue fino alla fine o al passaggio richiesto. Solleva Wrong o Long."""
        while True:
            if self.p not in program:
                raise Wrong
            line = program[self.p]
            if times and self.p == stop:
                times -= 1
                if not times:
                    return
            if not line:
                if times:
                    raise Wrong
                return
            if self.counts[0] == LIMIT:
                raise Long
            effects = []
            for test, place, tree in line:
                if test and not SIGNS[test[0]](self.signed(self.value(test[1])), self.signed(self.value(test[2]))):
                    continue
                result = self.value(tree)
                where = (place[0], self.value(place[1]) if place[0] == "m" else place[1] if place[0] == "r" else 0)
                if where in [w for w, _ in effects] or (place[0] == "m" and (where[1] % self.step or where[1] in program)):
                    raise Wrong
                effects.append((where, result))
            self.p = (self.p + self.step) % 2 ** self.bits
            for (kind, index), result in effects:
                if kind == "p":
                    self.p = result
                elif kind == "r":
                    self.regs[index] = result
                else:
                    self.memory[index] = result
                    self.counts[2] += 1
            self.counts[0] += 1


def certificate(source, answer):
    return "certificate word-run\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (
        len(source), source.encode().hex(), len(answer), answer.encode().hex())


def written(place):
    return "p" if place[0] == "p" else show(place)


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
    while len(questions) < args.count:
        bits, step, size = rng.choice([4, 5, 8, 16, 32, 63]), rng.choice([1, 1, 2, 4]), rng.randrange(1, 7)
        if step * size > 2 ** bits:
            continue
        program = {}
        for k in range(size):
            line = []
            for _ in range(0 if k == size - 1 else rng.choice([1, 1, 1, 2, 3])):
                kind = rng.random()
                if kind < 0.2:
                    place, tree = ("p",), ("n", step * rng.randrange(size))
                elif kind < 0.4:
                    place, tree = ("m", grow(rng, 1) if rng.random() < 0.3 else ("n", step * rng.randrange(size, size + 3))), grow(rng, 2)
                else:
                    place, tree = ("r", rng.randrange(4)), grow(rng, 2)
                test = (rng.choice(list(SIGNS)), grow(rng, 1), grow(rng, 1)) if rng.random() < (0.8 if kind < 0.2 else 0.2) else None
                line.append((test, place, tree))
            program[step * k] = line
        regs = {i: rng.randrange(2 ** min(bits, 6)) for i in range(4) if rng.random() < 0.8}
        memory = {step * rng.randrange(size, size + 3): rng.randrange(2 ** bits) for _ in range(rng.randrange(3))}
        memory = {a: v for a, v in memory.items() if a < 2 ** bits}
        kind = rng.choice(["WordRun", "WordRun", "WordBreak", "WordCounts"])
        stop, times = (step * rng.randrange(size), rng.randrange(1, 4)) if kind == "WordBreak" else (0, 0)
        asked = [grow(rng, 1) for _ in range(rng.randrange(1, 4))]
        # Quattro mondi riempiono in modo diverso ciò che non è dato.
        seen, long = [], False
        for _ in range(4):
            world = World(bits, step, regs, memory, 0, rng)
            try:
                world.run(program, stop, times)
                done = list(world.counts)
                seen.append(tuple(done if kind == "WordCounts" else [world.value(t) for t in asked]))
            except Wrong:
                seen.append(None)
            except Long:
                long = True
        if long:
            continue
        state = ",".join(["p=0"] + ["r_%d=%d" % x for x in sorted(regs.items())] + ["m_{%d}=%d" % x for x in sorted(memory.items())])
        rows = ",".join("(%s)" % ",".join([str(a)] + [("%s%s %s\\implies " % (show(t[1]), t[0], show(t[2])) if t else "") + written(pl) + r"\leftarrow " + show(e)
                                                       for t, pl, e in line]) for a, line in program.items())
        subscript = "%d,%d" % (bits, step) + (",%d,%d" % (stop, times) if times else "")
        source = r"\operatorname{%s}_{(%s)}((%s),(%s)" % (kind, subscript, state, rows)
        source += ")" if kind == "WordCounts" else ",(" + ",".join(map(show, asked)) + "))"
        questions.append(source)
        write = lambda row: "(" + ",".join(map(str, row)) + ")"
        if len(set(seen)) > 1 or seen[0] is None:
            wanted.append(None)
            forged += [certificate(source, write(row)) for row in sorted(set(filter(None, seen)))[:2]]
            if seen[0] is None:
                forged.append(certificate(source, write([0] * (3 if kind == "WordCounts" else len(asked)))))
            continue
        right = list(seen[0])
        wanted.append(write(right))
        at = rng.randrange(len(right))
        near = right[:at] + [right[at] + rng.choice([1, 2, 2 ** bits])] + right[at + 1:]
        forged += [certificate(source, write(near)), certificate(source, write(right + [0]))]
        claim = right if rng.random() < 0.5 else near
        spell = [v - 2 ** bits if kind != "WordCounts" and 2 ** (bits - 1) <= v < 2 ** bits and rng.random() < 0.5 else v for v in claim]
        if all(abs(v) < 2 ** 63 for v in spell):
            questions.append(source + "=" + write(spell))
            wanted.append(claim == right)

    tex, cert, bad = work / "words.tex", work / "words.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = decided = left_open = cautious = 0
    for i, (question, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        if verdict == "NOT PROVED":
            # Un valore ignoto può non contare (per esempio moltiplicato per
            # zero): il motore può astenersi, e il caso si conta a parte.
            left_open += 1
            cautious += want is not None
            good = True
        else:
            decided += 1
            good = want is not None and (verdict == ("PROVED" if want else "FALSE") if isinstance(want, bool)
                                         else verdict == "SOLVED" and tail.split("checked: ")[-1].strip() == want)
        if int(index) != i or not good:
            print(f"BUG {i} {question}: got {verdict} {tail}, wanted {want}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    if replayed.returncode or accepted != decided:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {decided}")
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    passed = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if passed or not rejected:
        print(f"BUG the checker accepted {passed} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {left_open} left open ({cautious} with one sampled answer), "
          f"{rejected} of {len(forged)} forgeries rejected and {passed} accepted, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
