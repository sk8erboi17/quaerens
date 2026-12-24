r"""Controlli indipendenti delle traiettorie incerte e delle loro partizioni.

Uso: python3 -I tools/fuzz/fuzz_flow_transport.py PROGRAM CHECKER COUNT SEED FOLDER [BASE]
L'oracolo chiude analiticamente sistemi triangolari non commutativi,
rotazioni, decadimenti, leggi non lineari e vincoli. Per seno, coseno
ed esponenziale usa serie razionali scalari con un maggiorante esplicito.
L'eventuale programma BASE misura la copertura e l'ampiezza precedenti.
Per contenere il consumo di disco i file di lavoro si riusano a blocchi.
"""
import itertools
import random
import re
import statistics
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path


def scalar_series(x, mode):
    """Per |x| <= 4 la coda assoluta dopo il grado 44 è al più due volte il primo termine tralasciato."""
    assert abs(x) <= 4
    s, t = Q(0), Q(1)
    for k in range(45):
        if mode == 'exp':
            s += t
        elif k % 2 == (mode == 'sin'):
            s += t * (-1)**(k//2)
        t *= Q(x, k+1)
    return s, 2*abs(t)


def hull(points, extra=0):
    """Estremi su tutti i vertici di un rettangolo per un'applicazione affine."""
    return [(min(a)-extra, max(a)+extra) for a in zip(*points)]


def generate(rng):
    """Varia segni, estremi, coordinate, direzione, passi, tagli, leggi ed etichette."""
    x, y, p = rng.sample('abcdfgijkmnpqrsuvwxyz', 3)
    dx, dy, dp = [rf'\dot{{{v}}}' for v in (x, y, p)]
    hz = r'\,\mathrm{Hz}'
    h = rng.choice((-1, 1))
    steps = rng.choice((3, 4, 6, 8))
    cells = rng.choice((0, 0, 1, 2, 3, 4))
    a, b, d, e = (rng.choice((-2, -1, 1, 2)) for _ in range(4))
    xp, yp, pp = [(rng.randint(-3, 0), rng.randint(1, 3)) for _ in range(3)]
    names, boxes = [x, y, p], [xp, yp, pp]
    shape = rng.randrange(12)
    target = None
    if shape == 0:
        # Legge triangolare. I due coefficienti dipendono in modo diverso dal tempo.
        laws = [rf'{dx}=(({a}+({b})t{hz}){y}+{p}){hz}',
                rf'{dy}=({d}+({e})t{hz}){p}{hz}', f'{dp}=0']
        aa, bb = a*h+Q(b, 2), d*h+Q(e, 2)
        cc = h+Q(a*d, 2)+Q((a*e+2*b*d)*h, 6)+Q(b*e, 8)
        target = hull((u+aa*v+cc*w, v+bb*w, w) for u, v, w in itertools.product(*boxes))
    elif shape in (1, 2):
        names, boxes = [x, y], [xp, yp]
        b = b if shape == 1 else 0
        # Le armoniche hanno angolo integrale a*h+b*h^2/2.
        omega = rf'({a}+({b})t{hz})'
        laws = [rf'{dx}={omega}{y}{hz}', rf'{dy}=-{omega}{x}{hz}']
        angle = a*h+Q(b, 2)
        c, err = scalar_series(angle, 'cos')
        s, _ = scalar_series(angle, 'sin')
        target = hull(((c*u+s*v, -s*u+c*v) for u, v in itertools.product(*boxes)), 6*err)
    elif shape == 3:
        names, boxes = [x, p], [xp, pp]
        laws = [rf'{dx}=({a})({x}-{p}){hz}', f'{dp}=0']
        c, err = scalar_series(a*h, 'exp')
        target = hull(((w+c*(u-w),) for u, w in itertools.product(*boxes)), 6*err)+[pp]
    elif shape == 4:
        names, boxes = [x], [(1, 2)]
        h, steps, cells = abs(a)*2, abs(a)*8, 4
        laws = [rf'{dx}=-{x}^2{hz}']
        target = [(Q(1, 1+h), Q(2, 1+2*h))]
    elif shape == 5:
        # Un estremo è interno. Due soli campionamenti lo perderebbero.
        names, boxes = [x, p], [xp, pp]
        laws = [rf'{dx}=({a}){p}^2{hz}', f'{dp}=0']
        target = hull((u+h*a*w*w,) for u in xp for w in (*pp, 0))+[pp]
    elif shape == 6:
        names, boxes = [x, p], [xp, (-2, 2)]
        cells, steps = 8, 1
        laws = [rf'{dx}=\frac{{{d}}}{{{p}-{p}+1}}{hz}', f'{dp}=0']
        target = [(xp[0]+d*h, xp[1]+d*h), (-2, 2)]
    elif shape == 7:
        # Un vincolo e un parametro costante, inizialmente compatibili.
        boxes = [(a, a), (2*a, 2*a), pp]
        cells, steps = 3, 2
        laws = [rf'{dx}={p}{hz}', f'{y}=2{x}', f'{dp}=0']
        target = hull((a+h*w, 2*(a+h*w), w) for w in pp)
    elif shape == 8:
        names, boxes = [x, p], [xp, pp]
        cells, steps = 2, 2
        laws = [rf'{dx}={p}{hz}', f'{dp}=0']
        target = hull((u+h*w, w) for u, w in itertools.product(*boxes))
    else:
        # Polo interno, faccia condivisa o matrice dei tassi singolare.
        names, boxes = [x, p], [xp, (-2, 2)]
        cells, steps = rng.choice((2, 4, 8)), 1
        root = rng.choice(('0', '1', r'\frac{1}{3}'))
        law = rf'({p}-{root}){dx}={a}{hz}' if shape == 9 else rf'{dx}=\frac{{{d}}}{{{p}-{root}}}{hz}'
        if shape == 11:
            law = rf'{dx}=\frac{{{d}}}{{3t{hz}-({h})}}{hz}'
        laws = [law, f'{dp}=0']
    indices = list(range(len(names)))
    rng.shuffle(indices)
    if target:
        target = [target[j] for j in indices]
    box = [rf'{name}\in[{lo},{hi}]' for name, (lo, hi) in zip(names, boxes)]
    names = [names[j] for j in indices]
    rng.shuffle(laws)
    rng.shuffle(box)
    rel = r'\ge' if h < 0 else r'\le'
    source = (rf'\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {",".join(names)}\colon 1;'
              rf'\ \mathbf{{laws}}\ {",".join(laws)};\ \mathbf{{box}}\ {",".join(box)};'
              rf'\ \mathbf{{enclose}}\ 0{rel} t{rel} {h}\,\mathrm{{s}}\ \mathbf{{steps}}\ {steps}')
    full = source + (rf'\ \mathbf{{cells}}\ {cells}' if cells else '')
    return full, source, names, target, shape


def parse(row, names):
    """Gli estremi stampati sono decimali esatti in SI."""
    parts = row.split(': ', 1)[1].split(', ')
    assert len(parts) == len(names)
    result = []
    for name, interval in zip(names, parts):
        m = re.fullmatch(r'([a-z]) \\in \[(-?[0-9.]+),(-?[0-9.]+)\]', interval)
        if not m or m[1] != name:
            raise ValueError(f'bad coordinate {interval}')
        result.append((Q(m[2]), Q(m[3])))
    return result


def mutate(text, names):
    """Cambia risposta, taglio, punto di riferimento o ultimo testimone."""
    lines = text.splitlines()
    other = lines.copy()
    false = ', '.join(rf'{name} \in [99,99]' for name in names).encode()
    other[3] = f'answer {len(false)} {false.hex()}'
    yield '\n'.join(other)+'\n'
    yield '\n'.join(lines[:-2]+['end'])+'\n'
    if lines[4].startswith('partition '):
        other = lines.copy()
        other[4] = 'partition '+str(int(lines[4].split()[1])+1)
        yield '\n'.join(other)+'\n'
    for i, line in enumerate(lines):
        if line.startswith('base '):
            other = lines.copy()
            other[i] = 'base 1 200 '+' '.join(line.split()[3:])
            yield '\n'.join(other)+'\n'
            break
    for i, line in enumerate(lines):
        if line.startswith('split '):
            other = lines.copy()
            other[i] = 'split '+str(len(names)+1)
            yield '\n'.join(other)+'\n'
            break


def run(program, path, proofs, data):
    """Legge tutte le risposte attraverso il comando pubblico."""
    path.write_text('\\begin{enumerate}\n'+''.join('\\item $'+s+'$\n' for s in data)+'\\end{enumerate}\n')
    cmd = [program, '--physics'] + (['--certificates', proofs] if proofs else []) + [path]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    path.with_suffix('.log').write_text(result.stdout)
    rows = result.stdout.splitlines()
    if result.returncode not in (0, 1) or len(rows) != len(data):
        raise RuntimeError(f'unexpected engine status {result.returncode} or row count {len(rows)}')
    return rows


def main(program, checker, count, seed, folder, base=None):
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    solved = blocked = errors = mutations = baseline = recovered = centered = partition = 0
    ratios = []
    for start in range(0, count, 96):
        data = [generate(rng) for _ in range(min(count-start, 96))]
        proofs, forged = folder/'genuine.cert', folder/'forged.cert'
        rows = run(program, folder/'current.tex', proofs, [t[0] for t in data])
        old = run(base, folder/'base.tex', None, [t[1] for t in data]) if base else None
        certs = proofs.read_text().split('end\n')
        trial, accepted = [], 0
        for i, (row, (source, _, names, target, shape)) in enumerate(zip(rows, data)):
            if 'SOLVED ' not in row:
                if target is not None or 'NOT PROVED' not in row:
                    print('UNDECIDED', start+i, shape, row, source)
                    errors += 1
                else:
                    blocked += 1
                continue
            bounds = parse(row, names)
            if not target or not all(a <= u <= v <= b for (a, b), (u, v) in zip(bounds, target)):
                print('BUG', start+i, shape, source, row, target)
                errors += 1
            cert = certs[accepted]+'end\n'
            accepted += 1
            fields = cert.splitlines()
            if bytes.fromhex(fields[2].split()[2]).decode() != source or bytes.fromhex(fields[3].split()[2]).decode() != row.split(': ', 1)[1]:
                raise RuntimeError(f'unbound certificate for item {start+i}')
            centered += '\ntransport ' in cert
            partition += '\npartition ' in cert
            trial.extend(mutate(cert, names))
            if old:
                if 'SOLVED ' in old[i]:
                    baseline += 1
                    of = parse(old[i], names)
                    for (l, h), (lo, hi) in zip(bounds, of):
                        if hi > lo:
                            ratios.append((h-l)/(hi-lo))
                else:
                    recovered += 1
        if not accepted or len(certs) != accepted+1 or certs[-1]:
            raise RuntimeError('invalid certificate count')
        solved += accepted
        mutations += len(trial)
        forged.write_text(''.join(trial))
        for path, valid, size in [(proofs, accepted, accepted), (forged, 0, len(trial))]:
            result = subprocess.run([checker, path], text=True, stdout=subprocess.PIPE)
            path.with_suffix('.log').write_text(result.stdout)
            if result.returncode not in (0, 1) or len(result.stdout.splitlines()) != size+1:
                raise RuntimeError('standalone checker execution failed')
            if result.stdout.count('. ACCEPTED') != valid or result.stdout.count('. REJECTED') != size-valid:
                print('BUG unexpected checker verdicts', path)
                errors += 1
        if errors:
            break
    print(f'seed={seed} cases={count} certified={solved} transport={centered} partition={partition} '
          f'expected_refusals={blocked} mutations={mutations} errors={errors}')
    if base and ratios:
        smaller = [x for x in ratios if x < 1]
        median = f'{float(statistics.median(smaller)):.7f}' if smaller else 'n/a'
        print(f'baseline={baseline} recovered={recovered} axes={len(ratios)} '
              f'narrower={len(smaller)} wider={sum(x > 1 for x in ratios)} '
              f'median_ratio_if_improved={median}')
    return 1 if errors else 0


if __name__ == '__main__':
    if len(sys.argv) not in (6, 7):
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]), *sys.argv[6:]))
