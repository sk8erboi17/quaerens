r"""Fuzzing differenziale dei limiti di successioni di integrali (30p).

Uso: python3 -I fuzz_integral_limits.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera integrali I_n = \int_a^b A(n) P(x) Q(n, x) dx su un intervallo
(a, b) tra (0, 1), (1, 2), (0, +\infty), (1, +\infty), (2, +\infty), a volte
scritto al contrario, con:

  A(n): 1, 1/n, 1/n^2, oppure n (solo con Q = e^{-nx});
  P(x): 1, x^{-1/2}, x^{-1}, x^{-3/2}, x^{-2}, e^{-x}, 1/(1 + x^2), positiva;
  Q(n, x): \sin(nx), \cos(nx), \cos(n x^2), e^{-nx}, 1/(n + x), 1/(1 + nx),
           \sin(x/n), che tendono a 0 o oscillano; \arctan(nx), e^{-x/n},
           nx/(1 + nx), che tendono a un limite positivo.

L'ORACOLO

Il limite lo decide questo script con i teoremi classici, senza chiedere
nulla al programma e senza le sue maggiorazioni:

  - P integrabile sull'intervallo (in 0 l'esponente alpha < 1, o a > 0; a
    +\infty la decrescita beta > 1, o b finito), e |Q| <= 1 (o <= pi/2):
    per il teorema della convergenza dominata, con la funzione dominante
    P, il limite è A_\infty volte l'integrale del limite puntuale di Q P;
    per le Q che oscillano (\sin(nx), \cos(nx), \cos(n x^2)) il lemma di
    Riemann-Lebesgue dà 0 (per \cos(n x^2) dopo la sostituzione u = x^2,
    con P(\sqrt{u})/(2\sqrt{u}) ancora integrabile). Il limite è 0 se A
    tende a 0 o se il limite puntuale di Q è 0; altrimenti è un multiplo
    positivo di \int P > 0, quindi non è 0;
  - A = n, Q = e^{-nx}: n e^{-nx} è un'approssimazione dell'identità in 0.
    Con a = 0 il limite è P(0^+) se P è continua in 0 (1 per 1, e^{-x},
    1/(1 + x^2)), +\infty se P(0^+) = +\infty: mai 0. Con a > 0, n e^{-nx}
    <= 1/(e a) e tende a 0: convergenza dominata, il limite è 0;
  - P non integrabile, e Q che in quel punto non la salva (Q(0) > 0 vicino
    a 0; Q >= c > 0, o Q ~ 1/x, o Q che oscilla senza decrescere vicino a
    +\infty): gli integrali non esistono per nessun n. Negli altri casi
    (un \sin(nx) che cancella una singolarità x^{-1}, un'oscillazione che
    converge solo condizionatamente) l'oracolo non sa: "unknown".

Sugli intervalli limitati l'oracolo si ricontrolla con i numeri:
quadratura di Gauss-Legendre composta a n = 10 e n = 40 (con x = u^2 per la
singolarità x^{-1/2} in 0): se dice 0, |I_40| deve essere piccolo rispetto a
|I_10|; se dice "non 0", |I_40| non deve essere vicino a 0. Altrimenti
l'oracolo ha sbagliato, e il caso si scarta con una riga ORACLE.

GLI ENUNCIATI

Per ogni integrale: il limite "= 0", un valore diverso da 0, "= +\infty",
e la richiesta senza valore. Righe stampate: BUG quando il programma
dimostra un falso, dichiara falso un vero, risolve con un valore sbagliato,
o smentisce dicendo che gli integrali tendono a 0 quando non tendono a 0 o
non esistono; SUSPECT quando l'oracolo non sa e il programma decide, o il
programma scarta un passo della sua dimostrazione; ORACLE quando l'oracolo
non supera il proprio ricontrollo. In fondo il riepilogo dei verdetti.

I file (gli enunciati, l'uscita del programma) vanno nella cartella di
lavoro, fuori dal repository.
"""
import math
import os
import random
import re
import subprocess
import sys

# Le funzioni P: (LaTeX, alpha in 0, beta a +\infty, P(0^+) o None se
# infinito, funzione per i numeri).
PS = [
    ("1", 0, 0, 1.0, lambda x: 1.0),
    ("\\frac{1}{\\sqrt{x}}", 0.5, 0.5, None, lambda x: x ** -0.5),
    ("\\frac{1}{x}", 1, 1, None, lambda x: 1 / x),
    ("\\frac{1}{x^{\\frac{3}{2}}}", 1.5, 1.5, None, lambda x: x ** -1.5),
    ("\\frac{1}{x^{2}}", 2, 2, None, lambda x: x ** -2),
    ("e^{-x}", 0, math.inf, 1.0, lambda x: math.exp(-x)),
    ("\\frac{1}{1 + x^{2}}", 0, 2, 1.0, lambda x: 1 / (1 + x * x)),
]

# Le funzioni Q: (LaTeX, limite puntuale per x > 0: "zero" | "positive",
# come si comporta in 0: "positive" (Q(0) > 0) | "linear" (Q ~ c x), e a
# +\infty: "decays" (esponenziale), "inverse" (~ 1/x), "positive"
# (>= c > 0), "oscillates"; funzione per i numeri).
QS = [
    ("\\sin(nx)", "zero", "linear", "oscillates", lambda n, x: math.sin(n * x)),
    ("\\cos(nx)", "zero", "positive", "oscillates", lambda n, x: math.cos(n * x)),
    ("\\cos(n x^{2})", "zero", "positive", "oscillates", lambda n, x: math.cos(n * x * x)),
    ("e^{-nx}", "zero", "positive", "decays", lambda n, x: math.exp(-n * x)),
    ("\\frac{1}{n + x}", "zero", "positive", "inverse", lambda n, x: 1 / (n + x)),
    ("\\frac{1}{1 + nx}", "zero", "positive", "inverse", lambda n, x: 1 / (1 + n * x)),
    ("\\sin\\left(\\frac{x}{n}\\right)", "zero", "linear", "oscillates", lambda n, x: math.sin(x / n)),
    ("\\arctan(nx)", "positive", "linear", "positive", lambda n, x: math.atan(n * x)),
    ("e^{-\\frac{x}{n}}", "positive", "positive", "decays", lambda n, x: math.exp(-x / n)),
    ("\\frac{nx}{1 + nx}", "positive", "linear", "positive", lambda n, x: n * x / (1 + n * x)),
]

AS = [("", lambda n: 1.0, 1), ("\\frac{1}{n}", lambda n: 1.0 / n, 0), ("\\frac{1}{n^{2}}", lambda n: 1.0 / n ** 2, 0)]
INTERVALS = [(0, 1), (1, 2), (0, math.inf), (1, math.inf), (2, math.inf)]


def end_text(v):
    return "+\\infty" if v == math.inf else str(v)


def end_truth(alpha_or_beta, behaviour, at_zero):
    """Ritorna "ok", "none" (l'integrale non esiste per nessun n) o
    "unknown" per un estremo cattivo di P, dato come si comporta Q lì."""
    if at_zero:
        # P ~ x^{-alpha} con alpha >= 1: Q(0) > 0 lascia la singolarità;
        # Q ~ c x la abbassa a x^{1 - alpha}, integrabile se alpha < 2.
        if behaviour == "positive":
            return "none"
        return "none" if alpha_or_beta >= 2 else "unknown"
    # P ~ x^{-beta} con beta <= 1 a +\infty.
    if behaviour == "decays":
        return "unknown"
    if behaviour == "positive":
        return "none"
    if behaviour == "inverse":
        return "none" if alpha_or_beta == 0 else "unknown"
    return "none" if alpha_or_beta == 0 else "unknown"


def truth(p, q, a_kind, interval):
    """Ritorna "zero", "nonzero", "none" o "unknown" (vedi l'oracolo)."""
    a, b = interval
    _, alpha, beta, p0, _ = p
    _, limit, near0, far, _ = q
    bad = []
    if a == 0 and alpha >= 1:
        bad.append(end_truth(alpha, near0, True))
    if b == math.inf and beta <= 1:
        bad.append(end_truth(beta, far, False))
    if "none" in bad:
        return "none"
    if bad:
        return "unknown"
    if a_kind == "n":
        return "nonzero" if a == 0 else "zero"
    if a_kind == 0 or limit == "zero":
        return "zero"
    return "nonzero"


# La quadratura di Gauss-Legendre a 20 punti, con i nodi trovati con il
# metodo di Newton sul polinomio di Legendre.
def gl_nodes(m):
    xs, ws = [], []
    for i in range(1, m + 1):
        x = math.cos(math.pi * (i - 0.25) / (m + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, m + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = m * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-16:
                break
        xs.append(x)
        ws.append(2 / ((1 - x * x) * dp * dp))
    return xs, ws


NODES, WEIGHTS = gl_nodes(20)


def quadrature(f, lo, hi, pieces):
    h = (hi - lo) / pieces
    total = 0.0
    for k in range(pieces):
        mid = lo + (k + 0.5) * h
        total += h / 2 * sum(w * f(mid + h / 2 * t) for t, w in zip(NODES, WEIGHTS))
    return total


def numeric(p, q, a_fn, interval, n):
    """L'integrale a n fissato, su un intervallo limitato: con x = u^2 se P
    ha la singolarità x^{-1/2} in 0."""
    a, b = interval
    f = lambda x: a_fn(n) * p[4](x) * q[4](n, x)
    pieces = int(20 * n * (b - a)) + 50
    if a == 0 and p[1] > 0:
        return quadrature(lambda u: f(u * u) * 2 * u if u > 0 else 0.0, 0.0, math.sqrt(b), pieces)
    return quadrature(f, float(a), float(b), pieces)


def oracle_checked(p, q, a_fn, interval, verdict):
    """Ricontrolla con i numeri il verdetto dell'oracolo su un intervallo
    limitato. Ritorna None se va bene, altrimenti il motivo."""
    if interval[1] == math.inf or verdict not in ("zero", "nonzero"):
        return None
    i10, i40 = abs(numeric(p, q, a_fn, interval, 10)), abs(numeric(p, q, a_fn, interval, 40))
    if verdict == "zero" and i40 > 0.6 * i10 + 0.02:
        return "the oracle says 0, but |I_40| = %.4g and |I_10| = %.4g" % (i40, i10)
    if verdict == "nonzero" and i40 < 0.05:
        return "the oracle says not 0, but |I_40| = %.4g" % i40
    return None


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(seed)
    cases = []  # (testo, verità dell'oracolo, che cosa afferma: "zero" | "other" | "request")
    while len(cases) < 4 * count:
        p, q, interval = rnd.choice(PS), rnd.choice(QS), rnd.choice(INTERVALS)
        if q[0] == "e^{-nx}" and rnd.random() < 0.3:
            a_text, a_fn, a_kind = "n", (lambda n: float(n)), "n"
        else:
            a_text, a_fn, a_kind = rnd.choice(AS)
        verdict = truth(p, q, a_kind, interval)
        problem = oracle_checked(p, q, a_fn, interval, verdict)
        integrand = " ".join(t for t in (a_text, p[0] if p[0] != "1" else "", q[0]) if t) or "1"
        lo, hi = interval
        if rnd.random() < 0.2:
            lo, hi = hi, lo
        limit = "\\lim_{n \\to +\\infty} \\int_{%s}^{%s} %s \\, dx" % (end_text(lo), end_text(hi), integrand)
        if problem:
            print("ORACLE: %s\n   %s" % (problem, limit))
            continue
        other = rnd.choice(["1", "\\frac{1}{2}", "-1", "\\frac{\\pi}{3}", "2"])
        cases += [(limit + " = 0", verdict, "zero"), (limit + " = " + other, verdict, "other"),
                  (limit + " = +\\infty", verdict, "other"), (limit, verdict, "request")]

    path = os.path.join(work, "integral_limits_%d.tex" % seed)
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for text, _, _ in cases:
            f.write("\\item $\\displaystyle %s$\n" % text)
        f.write("\\end{enumerate}\n")
    run = subprocess.run([binary, path], capture_output=True, text=True)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, verdict, claim), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        outcome = "NOT PROVED" if answer.startswith("NOT PROVED") else answer.split(" ")[0].rstrip(":")
        says_zero = (outcome == "PROVED" and claim == "zero") or (outcome == "FALSE" and "tend to 0" in answer) or \
                    (outcome == "SOLVED" and answer.rstrip().endswith("= 0"))
        decisive = outcome in ("PROVED", "FALSE", "SOLVED")

        # Che cosa dice il programma, confrontato con l'oracolo.
        if verdict == "zero":
            wrong = (outcome == "PROVED" and claim == "other") or (outcome == "FALSE" and claim == "zero") or \
                    (outcome == "SOLVED" and not answer.rstrip().endswith("= 0"))
        elif verdict == "nonzero":
            wrong = says_zero
        elif verdict == "none":
            wrong = outcome == "PROVED" or outcome == "SOLVED" or says_zero
        else:
            wrong = False
            if decisive:
                print("SUSPECT: statement %d, the oracle does not know, the program says %s\n   %s" % (number, answer[:160], text))
        if wrong:
            print("BUG: statement %d (the limit is %s) but the program says %s\n   %s" % (number, verdict, answer[:200], text))
        tally[(verdict, outcome)] = tally.get((verdict, outcome), 0) + 1
    if "WARNING" in run.stdout:
        print("SUSPECT: the program discarded a step of its own proof: %s" % [l for l in run.stdout.splitlines() if "WARNING" in l])
    print("seed %d:" % seed, ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))


if __name__ == "__main__":
    main()
