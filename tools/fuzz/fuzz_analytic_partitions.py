#!/usr/bin/env python3
"""Independent numerical suspicion finder; samples are never a proof.
Run: python3 -I tools/fuzz/fuzz_analytic_partitions.py ENGINE OUTPUT_DIRECTORY
"""
import argparse
import fractions
import json
import math
from pathlib import Path
import random
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('engine', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
rng = random.Random(330836)
cases = []
for i in range(12):
    a, b = rng.randint(1, 3), rng.randint(2, 6)
    if i % 2:
        text = rf'\sin({a}x)>{b}x/4'
        fn = lambda x, a=a, b=b: b*x/4-math.sin(a*x)
    else:
        text = rf'e^{{{a}x}}>{b}x'
        fn = lambda x, a=a, b=b: b*x-math.exp(a*x)
    cases.append((text, fn))
request = args.output / 'requests.tex'
request.write_text('\\begin{enumerate}\n' + '\n'.join(
    rf'\item $\displaystyle \{{x\in[-2,3]\mid {text}\}}$' for text, _ in cases) + '\n\\end{enumerate}\n')
cert = args.output / 'certificates.txt'
run = subprocess.run([str(args.engine.resolve()), '--certificates', str(cert), str(request)], text=True, capture_output=True, timeout=60)
(args.output / 'run.log').write_text(run.stdout + run.stderr)
if run.returncode not in (0, 1):
    raise SystemExit(f'engine failed: {run.returncode}')
blocks = cert.read_text().split('certificate analytic-partition\n')[1:]
indices = [int(m.group(1))-1 for m in re.finditer(r'^\s*(\d+)\. .*certificate checked', run.stdout, re.M)]
if len(blocks) != len(indices):
    raise SystemExit(f'SUSPECT: expected {len(indices)} certified results, found {len(blocks)}')
checked = 0
suspects = []
complete = 0
root_comparisons = 0
oracle_roots = {}
for block, index in zip(blocks, indices):
    case = index + 1
    _, fn = cases[index]
    is_complete = '\ncomplete 1\n' in '\n' + block
    complete += is_complete
    roots = []
    for line in block.splitlines():
        fields = line.split()
        if len(fields) != 12 or fields[0] not in ('s', 'm'):
            continue
        values = [int(x) for x in fields[1:]]
        lo, hi = fractions.Fraction(*values[:2]), fractions.Fraction(*values[2:4])
        direction, left_sign, right_sign = values[4:7]
        root_lo, root_hi = fractions.Fraction(*values[7:9]), fractions.Fraction(*values[9:11])
        if fields[0] == 'm' and left_sign != right_sign:
            pair = (float(root_lo), float(root_hi))
            if pair not in roots:
                roots.append(pair)
        for j in range(1, 16):
            x = lo + (hi-lo)*fractions.Fraction(j,16)
            if fields[0]=='s' or left_sign==right_sign:
                expected = direction if fields[0]=='s' else left_sign
            elif x<root_lo:
                expected = -direction
            elif x>root_hi:
                expected = direction
            else:
                continue
            actual = fn(float(x))
            if abs(actual)<1e-8:
                continue
            checked += 1
            if (actual>0)-(actual<0) != expected:
                suspects.append({'case':case,'x':str(x),'expected_sign':expected,'value':actual})
    # L'oracolo non chiede al programma dove cercare: percorre l'intera
    # finestra con una griglia propria e biseziona i cambi di segno.
    independent = []
    before, f_before = -2.0, fn(-2.0)
    for j in range(1, 4097):
        after = -2.0 + 5.0*j/4096
        f_after = fn(after)
        if f_before == 0:
            candidate = before
        elif f_after == 0:
            candidate = after
        elif (f_before > 0) != (f_after > 0):
            left, right, f_left = before, after, f_before
            for _ in range(60):
                middle = (left + right)/2
                f_middle = fn(middle)
                if f_middle == 0:
                    left = right = middle
                    break
                if (f_middle > 0) == (f_left > 0):
                    left, f_left = middle, f_middle
                else:
                    right = middle
            candidate = (left + right)/2
        else:
            candidate = None
        if candidate is not None and not any(abs(candidate-r) < 1e-9 for r in independent):
            independent.append(candidate)
        before, f_before = after, f_after
    oracle_roots[str(case)] = independent
    if is_complete:
        for root in independent:
            root_comparisons += 1
            if not any(lo-1e-10 <= root <= hi+1e-10 for lo, hi in roots):
                suspects.append({'case':case,'oracle_root':root,'reason':'independent crossing absent from certified root boxes'})
        for lo, hi in roots:
            if not any(lo-1e-10 <= root <= hi+1e-10 for root in independent):
                suspects.append({'case':case,'root_box':[lo,hi],'reason':'certified simple root absent from dense independent oracle'})
report={'seed':330836,'families':len(cases),'certified':complete,'unresolved':len(cases)-complete,'checked_samples':checked,
        'oracle_root_comparisons':root_comparisons,'oracle_roots':oracle_roots,'suspects':suspects,
        'meaning':'Independent floating-point sampling and bisection detect possible disagreements; they do not certify the answers.'}
(args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
raise SystemExit(bool(suspects))
