#!/usr/bin/env python3
"""Oracolo numerico indipendente di regressione per preimmagini trigonometriche esatte.

Uso: python3 -I tools/fuzz/fuzz_trig_preimages.py --work /percorso/assoluto/fuzz-trig
Con --reciprocal genera fasi reciproche e include un campione sul polo.
Usa soltanto la libreria standard di Python. Il campionamento puo' scoprire un
difetto, ma non dimostra un teorema e non sostituisce checker.c.
Tutti i file C generati, gli eseguibili e i risultati vanno fuori dal repository.
"""
import argparse
import json
import math
from pathlib import Path
import random
import subprocess
import sys

HARNESS = r'''
#define main quaerens_application_main
#include SOURCE
#undef main
int main(int argc, char **argv) {
    engine_init();
    int reciprocal = argc == 2 && !strcmp(argv[1], "reciprocal");
    /* I tentativi non risolti vicino al polo non hanno bisogno di una
     * partizione numerica estesa per questo confronto di preimmagini. */
    if (reciprocal) qa_search_limit = 30000;
    int last = reciprocal ? 8 : 40;
    char line[12000];
    while (fgets(line, sizeof line, stdin)) {
        char *tab = strchr(line, '\t');
        if (!tab) return 2;
        *tab++ = 0;
        char question[4096];
        if (snprintf(question, sizeof question, "\\{x \\in \\mathbb{R} \\mid %s\\}", line) >= (int)sizeof question) return 2;
        Verdict v = prove(question, 'n', 0, 0);
        int accepted = 0;
        if (v.certificate) { const char *at = v.certificate, *why = NULL; accepted = ck_check(&at, &why, 0) == CK_ACCEPTED; }
        printf("%d %d ", v.outcome, accepted);
        if (v.outcome != SOLVED || !v.detail || strstr(v.detail, "r_{")) { puts("SKIP"); continue; }
        int all = !strncmp(v.detail, "\\forall", 7), none = !strncmp(v.detail, "\\nexists", 8);
        Formula *written = all || none ? NULL : condition_reread(v.detail);
        if (!all && !none && !written) { puts("UNREADABLE"); continue; }
        int first = v.note && strstr(v.note, "nonnegative") ? 0 : v.note && strstr(v.note, "positive") ? 1 : -40;
        char *at = tab;
        while (*at && *at != '\n') {
            char *end;
            long num = strtol(at, &end, 10);
            if (end == at || *end != '/') return 2;
            at = end + 1;
            long den = strtol(at, &end, 10);
            if (den <= 0) return 2;
            at = end; while (*at == ' ') at++;
            int found = all, unknown = 0;
            if (!all && !none) {
                Scratch mark = scratch_mark();
                for (int k = first; k <= last && !found; k++) {
                    Node *number = node_rational((Wide){k, 1});
                    const Formula *instance = formula_with(written, 'k', number);
                    int member = range_truth(instance, 'x', range_ratio(num, den), 0);
                    if (member < 0) {
                        failure = NULL; member = numeric_holds_at(instance, 'x', frac_make(num, den), 0);
                        if (failure) member = -1;
                        failure = NULL;
                    }
                    found |= member == 1; unknown |= member < 0;
                }
                scratch_drop(mark); failure = NULL;
            }
            putchar(found ? '1' : unknown ? '?' : '0');
        }
        putchar('\n');
    }
    return 0;
}
'''


def main():
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--source', type=Path, default=repository / 'quaerens' / 'main.c')
    parser.add_argument('--seed', type=int, default=730031)
    parser.add_argument('--cases', type=int, default=144)
    parser.add_argument('--samples', type=int, default=48)
    parser.add_argument('--reciprocal', action='store_true',
                        help='generate translated reciprocal phases and include their poles')
    args = parser.parse_args()
    source_path = args.source.resolve()
    work = args.work.resolve()
    if any(work == root or root in work.parents for root in (repository, source_path.parent)):
        parser.error('--work must be outside the source tree')
    work.mkdir(parents=True, exist_ok=True)
    source = work / 'preimage_oracle_harness.c'
    source.write_text(HARNESS.replace('SOURCE', json.dumps(str(source_path))))
    binary = work / 'preimage_oracle_harness'
    build = subprocess.run(['cc', '-std=c11', '-O0', '-Wall', '-Wextra', '-Werror', '-o', str(binary), str(source)], capture_output=True, text=True)
    (work / 'build.log').write_text(build.stdout + build.stderr)
    if build.returncode:
        print('BUILD FAILED; see', work / 'build.log')
        return 2
    rng = random.Random(args.seed)
    inners = [('x', lambda x: x), ('2x+\\pi/3', lambda x: 2*x + math.pi/3),
              ('-2x+\\pi/3', lambda x: -2*x + math.pi/3),
              ('x^{2}', lambda x: x*x), ('x^{3}', lambda x: x*x*x),
              ('e^{x}', math.exp), ('\\ln x', math.log),
              ('\\sqrt{2x+1}', lambda x: math.sqrt(2*x+1))]
    cases = []
    for i in range(args.cases):
        arg, inner = inners[i % len(inners)]
        pole = 0
        if args.reciprocal:
            pole = rng.choice([0, 32, 64])
            slope = rng.choice([-4, -2, 2, 4])
            intercept = -slope * pole // 64
            numerator = rng.choice([-3, -2, -1, 1, 2, 3])
            arg = f'\\frac{{{numerator}}}{{{slope}x+({intercept})}}'
            inner = lambda x, a=slope, b=intercept, c=numerator: c / (a*x + b)
        outer = ('sin', 'cos', 'tan')[i % 3]
        fun = {'sin': math.sin, 'cos': math.cos, 'tan': math.tan}[outer]
        a, b, c = rng.choice([0, 1, 2]), rng.choice([-3, -1, 1, 3]), rng.choice([-2, -1, 0, 1, 2])
        term = f'\\{outer}({arg})'
        relation = ('>', r'\ge', '<', r'\le', '=', r'\neq')[(i // 3) % 6]
        window = (i // 6) % 3
        condition = f'{a}({term})^{{2}}+({b})({term})+({c}){relation}0'
        if window:
            guard = r'0\le x\land x\le1' if window == 1 else r'0<x\land x<2'
            condition = f'({guard})\\land({condition})'
        points = [pole] + [rng.randrange(-256, 257) for _ in range(max(0, args.samples - 1))]
        expected = []
        for num in points:
            x = num / 64
            try:
                if (window == 1 and not 0 <= x <= 1) or (window == 2 and not 0 < x < 2):
                    expected.append(False); continue
                u = inner(x)
                # Oltre questo limite l'interprete non prova tutti gli
                # indici della famiglia. L'oracolo evita quei campioni.
                if args.reciprocal and abs(u) >= 8*math.pi:
                    expected.append(None); continue
                if outer == 'tan' and abs(math.cos(u)) < 1e-8:
                    expected.append(None); continue
                t = fun(u)
                gap = a*t*t + b*t + c
                if abs(gap) < 1e-6 and u != 0:
                    expected.append(None); continue
                comparison = {'>': gap > 0, r'\ge': gap >= 0, '<': gap < 0, r'\le': gap <= 0, '=': gap == 0, r'\neq': gap != 0}
                expected.append(comparison[relation])
            except (ValueError, OverflowError, ZeroDivisionError):
                expected.append(False)
        cases.append((condition, points, expected))
    request = ''.join(c + '\t' + ' '.join(f'{x}/64' for x in points) + '\n' for c, points, _ in cases)
    command = [str(binary)] + (['reciprocal'] if args.reciprocal else [])
    run = subprocess.run(command, input=request, capture_output=True, text=True, timeout=600)
    (work / 'observations.log').write_text(run.stdout + run.stderr)
    (work / 'cases.json').write_text(json.dumps({'seed': args.seed, 'cases': cases}, indent=2))
    if run.returncode:
        print('HARNESS FAILED', run.returncode); return 2
    lines = run.stdout.splitlines()
    if len(lines) != len(cases):
        print('HARNESS FAILED: output length'); return 2
    compared = skipped = bugs = certified = 0
    for number, (line, case) in enumerate(zip(lines, cases), 1):
        condition, points, expected = case
        try:
            outcome, checked, membership = line.split(' ', 2)
        except ValueError:
            print('HARNESS FAILED:', line); return 2
        certified += checked == '1'
        if membership in ('SKIP', 'UNREADABLE'):
            skipped += 1; continue
        if len(membership) != len(points):
            print('HARNESS FAILED: membership length'); return 2
        for num, want, seen in zip(points, expected, membership):
            if want is None or seen == '?': continue
            compared += 1
            if (seen == '1') != want:
                print(f'BUG case {number}: x={num}/64; expected {want}, answer {seen}; {condition}')
                bugs += 1
    report = {'seed': args.seed, 'cases': len(cases), 'compared_points': compared, 'skipped_cases': skipped,
              'certified_cases': certified, 'bugs': bugs, 'proof_oracle': False}
    (work / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, sort_keys=True))
    return 1 if bugs or compared < args.samples else 0


if __name__ == '__main__':
    sys.exit(main())
