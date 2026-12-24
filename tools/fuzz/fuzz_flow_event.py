r"""Prove degli eventi certificati, con istanti ed estremi calcolati in modo indipendente.

Uso: python3 -I tools/fuzz/fuzz_flow_event.py PROGRAM CHECKER COUNT SEED FOLDER

L'oracolo usa soluzioni chiuse razionali e l'ordine degli zeri lungo il
verso chiesto. Per un intervallo di dati verifica entrambi gli estremi
effettivi del primo tempo e dello stato, anche quando cadono su pannelli
distinti. La cartella di lavoro si riusa a blocchi per limitare il disco.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path


def ordered(a, b):
    return min(a, b), max(a, b)


def generate(rng):
    """Genera attraversamenti, eventi al bordo e domini in cui non tutti i dati arrivano."""
    x, p = rng.sample('abcdfgijkmnpqrsuvwxyz', 2)
    dx, dp = rf'\dot{{{x}}}', rf'\dot{{{p}}}'
    hz, sec = r'\,\mathrm{Hz}', r'\,\mathrm{s}'
    shape = rng.randrange(15)
    a, d = rng.randint(-4, 4), rng.choice((-1, 1))
    v, k = rng.randint(1, 3), rng.randint(-4, 4)
    h, steps, cells = 4, rng.choice((4, 8, 16)), rng.choice((0, 0, 1, 2, 3))
    speed = d*v
    box, laws = {x:(k, k+1)}, [rf'{dx}={speed}{hz}']
    guard = f'{x}={k+2}'
    answer = None
    if shape == 0:
        answer = {'t':ordered(a+Q(d,v), a+Q(2*d,v)), x:(k+2, k+2)}
    elif shape == 1:
        # Due zeri in direzione opposta. Il primo è quello con distanza minore.
        k2 = k+3
        guard = f'({x}-({k+2}))({x}-({k2}))=0'
        box[x] = k, k
        answer = {'t':(a+Q(2*d,v),)*2, x:(k+2,)*2}
    elif shape in (2, 3):
        # Zero della sola coordinata temporale, indipendente dal campo.
        if shape == 2:
            time = a+Q(d,3)
            guard = rf'3t={3*a+d}{sec}'
        else:
            time = a+d
            guard = rf'(t-({a+d}){sec})(t-({a+3*d}){sec})=0'
        change = speed*(time-a)
        answer = {'t':(time, time), x:(k+change,k+1+change)}
    elif shape == 4:
        box[x], guard = (k,k), f'{x}={k}'
        answer = {'t':(a,a), x:(k,k)}
    elif shape == 5:
        # Parametro incerto nella velocità.
        box = {x:(k,k), p:(1,2)}
        laws = [rf'{dx}=({d}){p}{hz}', f'{dp}=0']
        answer = {'t':ordered(a+d,a+2*d), x:(k+2,)*2, p:(1,2)}
    elif shape == 6:
        # Parametro incerto nella matrice delle velocità.
        box = {x:(k,k), p:(1,2)}
        guard = f'{x}={k+1}'
        laws = [rf'{p}{dx}={d}{hz}', f'{dp}=0']
        answer = {'t':ordered(a+d,a+2*d), x:(k+1,)*2, p:(1,2)}
    elif shape == 7:
        box = {x:(k,k), p:(v*k,v*k)}
        laws = [rf'{dx}={d}{hz}', f'{p}={v}{x}']
        guard = f'{p}={v*(k+2)}'
        answer = {'t':(a+2*d,)*2, x:(k+2,)*2, p:(v*(k+2),)*2}
    elif shape == 8:
        # Lo zero precede un polo della soluzione, con distanza temporale 1/3.
        h, steps, cells = 2, 16, 0
        box, laws = {x:(1,1)}, [rf'{dx}=({d}){x}^2{hz}']
        guard = rf'2{x}=3'
        answer = {'t':(a+Q(d,3),)*2, x:(Q(3,2),)*2}
    elif shape == 9:
        # Curva a legge quadratica, con secondo stato integrale del primo.
        box = {x:(0,0), p:(0,0)}
        laws = [rf'{dx}={d}{hz}', rf'{dp}=({2*d}){x}{hz}']
        guard = f'{p}=1'
        answer = {'t':(a+d,)*2, x:(1,1), p:(1,1)}
    elif shape == 10:
        # Solo parte della scatola arriva alla guardia.
        box[x] = k, k+3
    elif shape == 11:
        laws = [f'{dx}=0']
    elif shape == 12:
        box[x] = k, k
        guard = f'({x}-({k+2}))^2=0'
    elif shape == 13:
        box[x] = k, k
        guard = rf'\frac{{{x}-({k+2})}}{{{x}-({k+1})}}=0'
    else:
        # Zero a tempo iniziale per parte dei dati, con tempi negli estremi opposti.
        guard = f'{x}={k+1}'
        answer = {'t':ordered(a,a+Q(d,v)), x:(k+1,)*2}
    rel = r'\le' if d > 0 else r'\ge'
    b = a+d*h
    if '=' in guard and rng.randrange(2):
        lhs, rhs = guard.split('=')
        guard = rhs+'='+lhs
    fields = [rf'{name}\in[{lo},{hi}]' for name,(lo,hi) in box.items()]
    rng.shuffle(fields)
    names = list(box)
    rng.shuffle(names)
    rng.shuffle(laws)
    src = (rf'\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {",".join(names)}\colon 1;'
           rf'\ \mathbf{{laws}}\ {",".join(laws)};\ \mathbf{{box}}\ {",".join(fields)};'
           rf'\ \mathbf{{enclose}}\ {a}{sec}{rel} t{rel} {b}{sec}\ \mathbf{{steps}}\ {steps}')
    if cells and any(lo < hi for lo,hi in box.values()):
        src += rf'\ \mathbf{{cells}}\ {cells}'
    return src+rf'\ \mathbf{{until}}\ {guard}', ['t']+names, answer, shape


def verify(text, names, expected, shape):
    """La larghezza ammessa deriva dalla griglia per le leggi esatte, dal resto per il caso razionale non lineare."""
    if not expected:
        return False
    parts = text.split(', ')
    if len(parts) != len(names):
        return False
    for name,field in zip(names,parts):
        m = re.fullmatch(r'([a-z]) \\in \[(-?[0-9.]+),(-?[0-9.]+)\]', field)
        if not m or m[1] != name:
            return False
        lo, hi = Q(m[2]), Q(m[3])
        a, b = expected[name]
        if not lo <= a <= b <= hi:
            return False
        if name == 't' and hi-lo-(b-a) > (Q(1,100) if shape==8 else Q(1,10**8)):
            return False
    return True


def corrupted(cert):
    """Cambia tempo, guardia, verso del segno o ultima prova di esistenza."""
    lines = cert.splitlines()
    def change(i, line):
        return '\n'.join(lines[:i]+[line]+lines[i+1:])+'\n'
    old = bytes.fromhex(lines[3].split()[2]).decode()
    false = ('t \\in [99,99], '+old.split(', ',1)[1]).encode()
    yield change(3, f'answer {len(false)} {false.hex()}')
    src = bytes.fromhex(lines[2].split()[2]).decode().split(r'\mathbf{until}')[0]
    src = (src+r'\mathbf{until}\ 1=0').encode()
    yield change(2, f'source {len(src)} {src.hex()}')
    yield '\n'.join(lines[:-2]+['end'])+'\n'
    for i, line in enumerate(lines):
        if line.startswith('cross '):
            words = line.split()
            words[1] = str(-int(words[1]))
            yield change(i, ' '.join(words))
            yield change(i, 'clear')
            break
        if line == 'initial':
            yield change(i, 'away')
            break


def main(program, checker, count, seed, folder):
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    total = blocked = errors = mutations = initial = reverse = cells = 0
    for start in range(0, count, 96):
        data = [generate(rng) for _ in range(min(count-start, 96))]
        doc, cert, forged = folder/'events.tex', folder/'events.cert', folder/'changed.cert'
        doc.write_text('\\begin{enumerate}\n'+''.join('\\item $'+s+'$\n' for s,*_ in data)+'\\end{enumerate}\n')
        result = subprocess.run([program, '--physics', '--certificates', cert, doc], stdout=subprocess.PIPE, text=True)
        doc.with_suffix('.log').write_text(result.stdout)
        rows = result.stdout.splitlines()
        if result.returncode not in (0,1) or len(rows) != len(data):
            raise RuntimeError(f'unexpected row count {len(rows)} or status {result.returncode}')
        originals = cert.read_text().split('end\n')
        trial, accepted = [], 0
        for i, (row,(source,names,expected,shape)) in enumerate(zip(rows,data)):
            if 'SOLVED ' not in row:
                if expected or 'NOT PROVED' not in row:
                    print('UNDECIDED', start+i, shape, row, source)
                    errors += 1
                else:
                    blocked += 1
                continue
            answer = row.split(': ',1)[1]
            if not verify(answer, names, expected, shape):
                print('BUG', start+i, shape, answer, expected, source)
                errors += 1
            text = originals[accepted]+'end\n'
            lines = text.splitlines()
            if bytes.fromhex(lines[2].split()[2]).decode() != source or bytes.fromhex(lines[3].split()[2]).decode() != answer:
                raise RuntimeError('wrong binding')
            accepted += 1
            trial.extend(corrupted(text))
            initial += '\ninitial\n' in text
            cells += '\npartition ' in text
            reverse += r'\ge t\ge' in source
        if len(originals) != accepted+1 or originals[-1]:
            raise RuntimeError('invalid certificate count')
        total += accepted
        mutations += len(trial)
        forged.write_text(''.join(trial))
        for path, target, size in [(cert,accepted,accepted),(forged,0,len(trial))]:
            if not size:
                continue
            run = subprocess.run([checker,path],stdout=subprocess.PIPE,text=True)
            if run.returncode not in (0,1) or len(run.stdout.splitlines()) != size+1:
                raise RuntimeError('standalone checker execution failed')
            if run.stdout.count('. ACCEPTED') != target or run.stdout.count('. REJECTED') != size-target:
                print('BUG unexpected checker verdicts', path)
                errors += 1
            (folder/(path.stem+'-checker.log')).write_text(run.stdout)
        if errors:
            break
    print(f'seed={seed} cases={count} certified={total} initial={initial} backward={reverse} '
          f'partition={cells} expected_open={blocked} mutations={mutations} errors={errors}')
    return 1 if errors else 0


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
