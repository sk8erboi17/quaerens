"""Verifica confronti differiti con potenze di razionali di grado piccolo.

Uso: python3 -I fuzz_deferred_powers.py MOTORE CHECKER SEME NUMERO CARTELLA [--logarithms | --modular]
"""

import argparse
from fractions import Fraction
from math import gcd
from pathlib import Path
import random
import re
import subprocess


def tex(value):
    if value.denominator == 1:
        return str(value.numerator)
    return rf"\frac{{{value.numerator}}}{{{value.denominator}}}"


def examples(rng, count, logarithms):
    for i in range(count):
        b = Fraction(rng.randrange(5, 25), rng.randrange(1, 5))
        a = b + Fraction(rng.randrange(1, 15), rng.randrange(1, 8))
        m = rng.choice([1, 3, 5, 7])
        n = m + rng.choice([2, 4, 8]) if i % 4 == 2 else m + rng.randrange(1, 10)
        g = gcd(m, n)
        m, n = m//g, n//g
        # I due esponenti piccoli sono coprimi. L'ordine si ottiene
        # moltiplicando direttamente frazioni di questo grado.
        if i % 9 == 0:
            b = Fraction(rng.randrange(2, 8))
            a, m, n = b**2, 1, 2
        k = rng.randrange(22, 126)
        d = 2**k + 1
        if logarithms:
            ratio = a**m/b**n
            # a^(mD+1)/b^(nD) = a (a^m/b^n)^D.
            # Per R < 1, Bernoulli dà R^(-D) >= 1 + D(1/R-1).
            if ratio < 1:
                while 1 + d*(1/ratio-1) <= a:
                    k += 1
                    d = 2**k + 1
            factor = str(d) if i % 2 else rf"(2^{{{k}}}+1)"
            left = rf"({tex(a)})^{{{m}\cdot {factor}+1}}"
            right = rf"({tex(b)})^{{{n}\cdot {factor}}}"
            comparison = rng.choice(["<", ">", "=", r"\ne"])
            truth = {"<": ratio < 1, ">": ratio >= 1, "=": False, r"\ne": True}[comparison]
            yield rf"\displaystyle {left}{comparison}{right}", truth, None
            continue
        factor = str(d) if i % 2 else f"(2^{{{k}}}+1)"
        exponent_sign = -1 if i % 4 in (1, 3) else 1
        left_sign = right_sign = ""
        if i % 4 == 2 and m % 2 and n % 2:
            a, b = -a, -b
        if i % 4 == 3:
            left_sign = right_sign = "-"
        x, y = a**(exponent_sign*m), b**(exponent_sign*n)
        if left_sign:
            x, y = -x, -y
        sign = "-" if exponent_sign<0 else ""
        left = rf"{left_sign}({tex(a)})^{{{sign}{m}\cdot {factor}}}"
        right = rf"{right_sign}({tex(b)})^{{{sign}{n}\cdot {factor}}}"
        comparison = rng.choice(["=", "<", ">", r"\ne", r"\le", r"\ge"])
        truth = {"=": x==y, "<": x<y, ">": x>y, r"\ne": x!=y, r"\le": x<=y, r"\ge": x>=y}[comparison]
        yield rf"\displaystyle {left}{comparison}{right}", truth, d


def modular_examples(rng, count):
    """Confronta col calcolo modulare degli interi Python."""
    for i in range(count):
        k = rng.randrange(8200, 17000)
        offset = rng.randrange(4, 100)
        delta = rng.randrange(-8, 9)
        sign = "-" if i % 3 == 0 else ""
        if i % 2:
            modulus = 2**k + offset
            base = 2**k + offset + delta
            a, m = f"({sign}(2^{{{k}}}{offset+delta:+d}))", rf"({sign}(2^{{{k}}}+{offset}))"
            if sign:
                base = -base
            exponent = rng.randrange(0, 5)
            e = str(exponent)
        else:
            modulus = offset
            base = rng.randrange(-40, 41)
            a, m = f"({base})", f"({sign}{modulus})"
            exponent = 2**k + offset
            e = rf"2^{{{k}}}+{offset}"
        value = pow(base,exponent,modulus)
        truth = bool(i % 5)
        if not truth:
            value += 1
        right = f"2^{{{k}}}+({value-2**k})" if value.bit_length() > 160 else str(value)
        yield rf"\displaystyle {a}^{{{e}}}\bmod {m}={right}", truth, None


def call(args, work, name):
    process = subprocess.run(args,cwd=work,text=True,capture_output=True)
    (work/name).write_text(process.stdout+process.stderr)
    if process.returncode < 0 or "runtime error:" in process.stderr or "AddressSanitizer:" in process.stderr:
        raise SystemExit(f"BUG: process failure in {name}")
    return process.stdout


def exercise(engine, checker, seed, count, work, logarithms, modular):
    work.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    cases = list(modular_examples(rng,count) if modular else examples(rng,count,logarithms))
    document, certificate = work/"powers.tex", work/"powers.cert"
    document.write_text("\\begin{enumerate}\n"+"".join("\\item $"+q+"$\n" for q, _, _ in cases)+"\\end{enumerate}\n")
    search_work = "30000000" if modular else "100000"
    checker_work = "30000000" if modular else "10000"
    output = call([engine, "--search-work", search_work, "--checker-work", checker_work, "--certificates",
                   certificate, document],work,"engine.log")
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)",output,re.M)
    if len(results) != count:
        raise SystemExit("GAP: missing engine results")
    for j, ((query, truth, _), (actual, detail)) in enumerate(zip(cases,results),1):
        if actual not in ("PROVED","FALSE") or "certificate checked" not in detail:
            raise SystemExit(f"GAP {j}: {actual} for {query}")
        if (actual == "PROVED") != truth:
            raise SystemExit(f"BUG {j}: unexpected {actual} for {query}")
    frames = re.findall(r"(?ms)^certificate .*?^end$",certificate.read_text())
    if len(frames)!=count:
        raise SystemExit("GAP: missing deferred power certificates")
    wrong = work/"wrong.cert"
    mutations = []
    for (query, truth, divisor), frame in zip(cases,frames):
        before, after = ("true","false") if truth else ("false","true")
        evidence = "by-modular-evaluation\n" if modular else "by-logarithms " if logarithms else f"by-common-exponent {divisor}\n"
        if evidence not in frame or f"result {before}\n" not in frame or f"\n{query}\n" not in frame:
            raise SystemExit(f"GAP: incomplete arithmetic evidence for {query}")
        mutations.append(frame.replace(f"result {before}\n",f"result {after}\n"))
        if not logarithms and not modular:
            # d+1 non può dividere entrambi: d è il MCD e d+1 è maggiore.
            mutations.append(frame.replace(evidence,f"by-common-exponent {divisor+1}\n"))
    wrong.write_text("\n\n".join(mutations)+"\n")
    for path, want, total in ((certificate,"ACCEPTED",count),(wrong,"REJECTED",len(mutations))):
        output=call([checker,"--checker-work",checker_work,path],work,path.stem+"-checker.log")
        if len(re.findall(r"^\s*\d+\. "+want+r"\b",output,re.M))!=total:
            raise SystemExit(f"BUG: expected {total} {want} responses in {path.name}")
    method = "wide residues" if modular else "logarithmic bounds" if logarithms else "common exponents"
    print(f"Seed {seed}: {count} comparisons verified with {method} and {len(mutations)} rejected mutations")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("engine",type=Path)
    parser.add_argument("checker",type=Path)
    parser.add_argument("seed",type=int)
    parser.add_argument("count",type=int)
    parser.add_argument("work",type=Path)
    methods = parser.add_mutually_exclusive_group()
    methods.add_argument("--logarithms",action="store_true")
    methods.add_argument("--modular",action="store_true")
    args=parser.parse_args()
    exercise(args.engine.resolve(),args.checker.resolve(),args.seed,args.count,args.work.resolve(),args.logarithms,args.modular)
