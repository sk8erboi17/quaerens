"""Uso: python3 -I tools/fuzz/fuzz_formal_coefficients.py motore checker seme numero cartella.

Oracolo combinatorio. Conta cicli di permutazioni, scelte di sottoinsiemi
e partizioni pesate per ricavare i coefficienti richiesti. Non effettua
prodotti di vettori troncati e non usa ricorrenze differenziali.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def logarithmic(order, degree):
    """I coefficienti di (-ln(1-z))^m contano permutazioni con m cicli."""
    if degree < 0:
        return Fraction(0)
    # Aggiungendo una lettera o si avvia un ciclo, o si sceglie dopo
    # quale delle lettere già presenti inserirla all'interno di un ciclo.
    cycles = [1] + [0] * order
    for j in range(degree):
        cycles = [j * value + (cycles[k - 1] if k else 0)
                  for k, value in enumerate(cycles)]
    return Fraction(cycles[order] * math.factorial(order), math.factorial(degree))


def latex(q):
    """Forma canonica della risposta attesa, compreso il segno esterno."""
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + rf"\frac{{{abs(q.numerator)}}}{{{q.denominator}}}"


def generate(rng, index):
    """Famiglie distinte. I gradi, le costanti e i nomi variano col seme."""
    n = rng.randrange(0, 17)
    m, k = rng.randint(1, 6), rng.randint(1, 7)
    a = rng.choice([-3, -2, -1, 1, 2, 3])
    b = rng.randint(1, 4)
    z = rng.choice("zuxvwt")
    kind = index % 7

    def coefficient(degree, body):
        return rf"\operatorname{{Coefficient}}_{{{z},{degree}}}({body})"

    log = rf"(-\ln(1-{z}))"
    if kind == 0:
        return coefficient(n, f"{log}^{m}"), logarithmic(m, n)
    if kind == 1:
        # Lo stimatore della massa di un'osservazione, anche fuori supporto.
        n = max(n, m)
        source = (rf"\frac{{{coefficient(n-k, f'{log}^{m-1}')}}}"
                  rf"{{{k}{coefficient(n, f'{log}^{m}')}}}")
        return source, logarithmic(m - 1, n - k) / (k * logarithmic(m, n))
    if kind == 2:
        # Decomposizione per il numero di coppie nel prodotto esponenziale.
        value = sum(Fraction(a ** (n - 2*j) * b**j,
                             math.factorial(n-2*j) * math.factorial(j))
                    for j in range(n//2 + 1))
        return coefficient(n, rf"\exp(({a}){z}+{b}{z}^2)"), value
    if kind == 3:
        # Decomposizioni ordinate di n in parti 1 e 2.
        value = sum(math.comb(n-j, j) * a ** (n-2*j) * b**j
                    for j in range(n//2 + 1))
        return coefficient(n, rf"1/(1-({a}){z}-{b}{z}^2)"), Fraction(value)
    if kind == 4:
        # La binomiale generalizzata segue dalla composizione inversa.
        value = math.comb(m+n-1, n) * a**n
        return coefficient(n, rf"\exp(-{m}\ln(1-({a}){z}))"), Fraction(value)
    if kind == 5:
        value = Fraction(math.comb(m+n-1, n) * a**n, b ** (m+n))
        return coefficient(n, rf"({b}-({a}){z})^{{-{m}}}"), value
    n = max(n, m)
    value = sum((-1)**j * math.comb(k, j) * logarithmic(m, n-j)
                for j in range(k+1))
    top = coefficient(n, f"(1-{z})^{k}{log}^{m}")
    bottom = coefficient(n, f"{log}^{m}")
    return rf"\frac{{{top}}}{{{bottom}}}", value / logarithmic(m, n)


def replace_field(proof, field, content):
    """Ricalcola anche la lunghezza per non limitarsi a errori di formato."""
    row = f"\n{field} {len(content)} {content.encode().hex()}\n"
    return re.sub(r"\n" + field + r" .*?\n", row, proof)


def main():
    """Controllo del percorso effettivo e delle alterazioni nel checker."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [(r"\displaystyle " + source, value)
            for source, value in (generate(rng, i) for i in range(int(count)))]
    source, cert = work / "series.tex", work / "series.ck"
    source.write_text("\\begin{enumerate}\n" + "".join("\\item $" + s + "$\n" for s, _ in data)
                      + "\\end{enumerate}\n")
    result = subprocess.run([engine, "--certificates", str(cert), str(source)],
                            text=True, capture_output=True)
    (work / "series.log").write_text(result.stdout + result.stderr)
    proofs = re.findall(r"certificate formal-coefficients\n.*?\nend\n", cert.read_text(), re.S)
    answers = re.findall(r"^ *\d+\. SOLVED .*?certificate checked: (.+)$", result.stdout, re.M)
    if result.returncode or len(data) != len(proofs) or len(answers) != len(proofs):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    for i, ((statement, expected), proof, answer) in enumerate(zip(data, proofs, answers)):
        if answer != latex(expected):
            raise SystemExit(f"BUG {seed} item {i+1}: {statement} returned {answer} instead of {latex(expected)}")
        for field, value in (("source", statement), ("answer", answer)):
            if f"\n{field} {len(value)} {value.encode().hex()}\n" not in proof:
                raise SystemExit(f"BUG {seed} item {i+1}: {field} mismatch")
        shifted = replace_field(proof, "source", statement + "+1")
        altered = replace_field(proof, "answer", latex(expected - 1))
        for label, blob in (("original", proof), ("statement", shifted), ("value", altered)):
            path = work / f"{i}-{label}.ck"
            path.write_text(blob)
            out = subprocess.run([checker, str(path)], text=True, capture_output=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in out.stdout
            if out.returncode < 0 or "Summary:" not in out.stdout or accepted != (label == "original"):
                raise SystemExit(f"BUG {path}: {out.stdout} {out.stderr}")
    print(f"seed {seed}: {len(data)} exact coefficients checked, {len(data)*2} alterations refused")


if __name__ == "__main__":
    main()
