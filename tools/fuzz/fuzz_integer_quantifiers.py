#!/usr/bin/env python3
"""Check alternating integer quantifiers against an exact independent oracle."""

import argparse
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import time


# L'oracolo interpreta i coefficienti generati, non il testo del motore.
# Gli interi Python sono esatti; non si usano float, eval o librerie esterne.
@dataclass(frozen=True)
class Atom:
    coefficients: tuple
    constant: int
    relation: str

    def holds(self, values):
        value = self.constant + sum(a * x for a, x in zip(self.coefficients, values))
        if self.relation == '=':
            return value == 0
        if self.relation == '!=':
            return value != 0
        if self.relation == '<':
            return value < 0
        if self.relation == '<=':
            return value <= 0
        if self.relation == '>':
            return value > 0
        if self.relation == '>=':
            return value >= 0
        raise ValueError('unknown relation')

    def text(self, names):
        terms = []
        for coefficient, name in zip(self.coefficients, names):
            if coefficient:
                term = name if abs(coefficient) == 1 else f'{abs(coefficient)} {name}'
                terms.append((coefficient < 0, term))
        if self.constant or not terms:
            terms.append((self.constant < 0, str(abs(self.constant))))
        expression = ''
        for negative, term in terms:
            expression += (' - ' if negative else ' + ') if expression else ('-' if negative else '')
            expression += term
        relation = {'=': '=', '!=': r'\neq', '<': '<', '<=': r'\le', '>': '>', '>=': r'\ge'}[self.relation]
        return f'({expression} {relation} 0)'

    def record(self):
        return {'coefficients': list(self.coefficients), 'constant': self.constant, 'relation': self.relation}


@dataclass(frozen=True)
class Predicate:
    connective: str
    atoms: tuple

    def holds(self, values):
        if self.connective == 'and':
            return all(atom.holds(values) for atom in self.atoms)
        if self.connective == 'or':
            return any(atom.holds(values) for atom in self.atoms)
        raise ValueError('unknown connective')

    def text(self, names):
        if not self.atoms:
            return '(0 = 0)' if self.connective == 'and' else '(0 = 1)'
        joiner = r' \land ' if self.connective == 'and' else r' \lor '
        return '(' + joiner.join(atom.text(names) for atom in self.atoms) + ')'

    def record(self):
        return {'connective': self.connective, 'atoms': [atom.record() for atom in self.atoms]}


@dataclass(frozen=True)
class FiniteCase:
    name: str
    mode: str
    outer_bounds: tuple
    inner_bounds: tuple
    predicate: Predicate
    guard: Predicate = Predicate('and', ())
    negated: bool = False
    required_search: bool = False
    outside_search: bool = False

    @property
    def outer(self):
        return len(self.outer_bounds)

    @property
    def inner(self):
        return len(self.inner_bounds)

    @property
    def family(self):
        return f'{self.mode}_{self.outer}x{self.inner}'

    def outer_points(self):
        return product(*(range(low, high + 1) for low, high in self.outer_bounds))

    def inner_points(self):
        return product(*(range(low, high + 1) for low, high in self.inner_bounds))

    def outer_allowed(self, values):
        return (len(values) == self.outer and
                all(low <= x <= high for x, (low, high) in zip(values, self.outer_bounds)) and
                self.guard.holds(values))

    def inner_value(self, outer_values):
        # B contiene TUTTE le coordinate interne. Fuori da B, un esiste
        # non ha testimoni e l'implicazione del per-ogni e' vacua.
        values = (self.predicate.holds(outer_values + inner_values) for inner_values in self.inner_points())
        return any(values) if self.mode == 'forall_exists' else all(values)

    def oracle(self):
        # Fuori da G, l'universale e' vacuo e l'esistenziale e' impossibile.
        # Per questo il risultato e' globale su Z, non una congettura
        # fondata sulla sola dimensione della finestra enumerata.
        checked = 0
        decisive = None
        base = self.mode == 'forall_exists'
        for values in self.outer_points():
            if not self.outer_allowed(values):
                continue
            checked += 1
            inner = self.inner_value(values)
            if self.mode == 'forall_exists' and not inner:
                base, decisive = False, values
                break
            if self.mode == 'exists_forall' and inner:
                base, decisive = True, values
                break
        return {'truth': not base if self.negated else base,
                'base_truth': base, 'decisive_outer': decisive,
                'outer_vectors_examined': checked, 'complete_global_oracle': True}

    def vector_valid(self, values):
        if not self.outer_allowed(values):
            return False
        inner = self.inner_value(values)
        return not inner if self.mode == 'forall_exists' else inner

    def text(self):
        outer_names = ('a', 'b')[:self.outer]
        inner_names = ('c', 'd')[:self.inner]

        def bounds_text(bounds, names):
            return r' \land '.join(f'({low} \\le {name} \\land {name} \\le {high})'
                                   for (low, high), name in zip(bounds, names))

        guard = '(' + bounds_text(self.outer_bounds, outer_names) + r' \land ' + self.guard.text(outer_names) + ')'
        inner_guard = '(' + bounds_text(self.inner_bounds, inner_names) + ')'
        predicate = self.predicate.text(outer_names + inner_names)
        if self.mode == 'forall_exists':
            formula = (r'\forall ' + ', '.join(outer_names) + r' \in \mathbb{Z}\ (' + guard +
                       r' \implies \exists ' + ', '.join(inner_names) + r' \in \mathbb{Z}\ (' +
                       inner_guard + r' \land ' + predicate + '))')
        else:
            formula = (r'\exists ' + ', '.join(outer_names) + r' \in \mathbb{Z}\ (' + guard +
                       r' \land \forall ' + ', '.join(inner_names) + r' \in \mathbb{Z}\ (' +
                       inner_guard + r' \implies ' + predicate + '))')
        return r'\lnot (' + formula + ')' if self.negated else formula

    def record(self):
        return {'name': self.name, 'family': self.family, 'mode': self.mode,
                'outer_bounds': self.outer_bounds, 'inner_bounds': self.inner_bounds,
                'guard': self.guard.record(), 'predicate': self.predicate.record(),
                'negated': self.negated, 'required_search': self.required_search,
                'outside_search': self.outside_search, 'formula': self.text()}


@dataclass(frozen=True)
class KnownCase:
    name: str
    formula: str
    truth: bool
    reason: str

    def text(self):
        return self.formula

    def oracle(self):
        return {'truth': self.truth, 'complete_global_oracle': True,
                'analytic_argument': self.reason}

    def record(self):
        return {'name': self.name, 'family': 'analytic_unbounded',
                'formula': self.formula, 'truth': self.truth, 'reason': self.reason}


def pred(connective, *atoms):
    return Predicate(connective, tuple(Atom(tuple(c), k, relation) for c, k, relation in atoms))


def sentinels():
    # Otto decisioni di controllo, una per ciascuna forma e dimensione.
    # Anche gli interni di due lettere sono verificati completamente.
    return [
        FiniteCase('core_forall_1x1', 'forall_exists', ((-2, 2),), ((-5, 5),),
                   pred('and', ((-1, 2), 0, '=')), required_search=True),
        FiniteCase('core_forall_1x2', 'forall_exists', ((-2, 2),), ((-5, 5), (-5, 5)),
                   pred('and', ((1, -1, 0), 0, '<'), ((0, 1, -1), 0, '<'), ((-1, 0, 1), -2, '<')),
                   required_search=True),
        FiniteCase('core_forall_2x1', 'forall_exists', ((-2, 2), (-2, 2)), ((-5, 5),),
                   pred('and', ((1, 0, -1), 0, '<'), ((0, -1, 1), 0, '<')),
                   pred('and', ((1, -1), 0, '<')), required_search=True),
        FiniteCase('core_forall_2x2', 'forall_exists', ((-2, 2), (-2, 2)), ((-5, 5), (-5, 5)),
                   pred('and', ((1, 0, -1, 0), 0, '<'), ((0, 0, 1, -1), 0, '<'), ((0, -1, 0, 1), 0, '<')),
                   pred('and', ((1, -1), 0, '<')), required_search=True),
        FiniteCase('core_exists_1x1', 'exists_forall', ((-2, 2),), ((-5, 5),),
                   pred('and', ((-1, 2), 0, '!=')), required_search=True),
        FiniteCase('core_exists_1x2', 'exists_forall', ((-2, 2),), ((-5, 5), (-5, 5)),
                   pred('or', ((-1, 1, 0), 0, '<='), ((-1, 1, 0), -1, '>'),
                        ((0, -1, 1), 0, '>='), ((-1, 0, 1), 0, '<=')), required_search=True),
        FiniteCase('core_exists_2x1', 'exists_forall', ((-2, 2), (-2, 2)), ((-5, 5),),
                   pred('or', ((-1, 0, 1), 0, '<='), ((0, -1, 1), 0, '>=')),
                   pred('and', ((1, -1), 0, '<')), required_search=True),
        FiniteCase('core_exists_2x2', 'exists_forall', ((-2, 2), (-2, 2)), ((-5, 5), (-5, 5)),
                   pred('or', ((-1, 0, 1, 0), 0, '<='), ((0, 0, 1, -1), 0, '>='), ((0, -1, 0, 1), 0, '>=')),
                   pred('and', ((1, -1), 0, '<')), required_search=True),
        FiniteCase('counterexample_only_at_outer_four', 'forall_exists', ((-5, 5),), ((0, 0),),
                   pred('and', ((1, 0), -4, '!=')), outside_search=True),
        FiniteCase('witness_only_at_outer_four', 'exists_forall', ((-6, 6),), ((-9, 9),),
                   pred('and', ((1, 0), -4, '=')), outside_search=True),
        FiniteCase('inner_counterexample_at_four', 'exists_forall', ((0, 0),), ((-9, 9),),
                   pred('and', ((0, 1), -4, '!='))),
        FiniteCase('inner_witness_at_four', 'forall_exists', ((0, 0),), ((-9, 9),),
                   pred('and', ((0, 1), -4, '='))),
        FiniteCase('empty_outer_universal', 'forall_exists', ((2, 1),), ((-9, 9),),
                   pred('and', ((0, 0), 1, '='))),
        FiniteCase('empty_outer_existential', 'exists_forall', ((2, 1),), ((-9, 9),),
                   pred('and', ((0, 0), 0, '='))),
        FiniteCase('empty_inner_existential', 'forall_exists', ((-6, 6),), ((2, 1),),
                   pred('and', ((0, 0), 0, '='))),
        FiniteCase('empty_inner_universal', 'exists_forall', ((-6, 6),), ((2, 1),),
                   pred('and', ((0, 0), 1, '='))),
        FiniteCase('negated_integer_parity', 'forall_exists', ((-6, 6),), ((-9, 9),),
                   pred('and', ((-1, 2), 0, '=')), negated=True, required_search=True),
        FiniteCase('negated_existential_odd', 'exists_forall', ((-6, 6),), ((-9, 9),),
                   pred('and', ((-1, 2), 0, '!=')), negated=True, required_search=True),
        FiniteCase('guard_sum_five', 'exists_forall', ((-6, 6), (-6, 6)), ((-9, 9),),
                   pred('or', ((0, 0, 1), 0, '<='), ((0, 0, 1), -1, '>=')),
                   pred('and', ((1, 1), -5, '=')), required_search=True),
        KnownCase('unbounded_successor', r'\forall a \in \mathbb{Z}\ \exists c \in \mathbb{Z}\ (c > a + 4)', True,
                  'For each integer a, the integer c=a+5 is a witness.'),
        KnownCase('unbounded_upper_bound', r'\exists a \in \mathbb{Z}\ \forall c \in \mathbb{Z}\ (c <= a + 4)'.replace('<=', r'\le'), False,
                  'For each integer a, c=a+5 violates the claimed bound.'),
        KnownCase('unbounded_two_inner', r'\forall a \in \mathbb{Z}\ \exists c, d \in \mathbb{Z}\ (c > a \land d = c + 1)', True,
                  'The integers c=a+1 and d=a+2 witness every a.'),
        KnownCase('mixed_real_inner', r'\forall a \in \mathbb{Z}\ \exists c \in \mathbb{R}\ (2 c = a)', True,
                  'The real c=a/2 exists for every integer a; an integer search must not change its domain.'),
        KnownCase('real_gap_never_integer', r'\exists a \in \mathbb{Z}\ \forall c \in \mathbb{R}\ \lnot (a < c \land c < a + 1)', False,
                  'The real c=a+1/2 lies in every such gap.'),
    ]


def random_case(rng, index):
    # Un giro di otto copre tutte le combinazioni forma x 1/2 x 1/2.
    slot = index % 8
    mode = 'forall_exists' if slot < 4 else 'exists_forall'
    outer, inner = 1 + (slot % 4) // 2, 1 + slot % 2
    outer_bounds = tuple((-rng.randint(1, 6), rng.randint(1, 6)) for _ in range(outer))
    inner_bounds = tuple((-rng.randint(4, 9), rng.randint(4, 9)) for _ in range(inner))
    size = outer + inner
    style = (index // 8) % 6
    atoms = []
    if style < 2:
        for _ in range(rng.randint(1, 3)):
            coefficients = tuple(rng.randint(-3, 3) for _ in range(size))
            if not any(coefficients):
                coefficients = (1,) + coefficients[1:]
            atoms.append(Atom(coefficients, rng.randint(-7, 7), rng.choice(('=', '!=', '<', '<=', '>', '>='))))
    elif style == 2:
        coefficients = tuple(rng.choice((-2, -1, 1, 2)) for _ in range(outer)) + (0,) * inner
        point = tuple(rng.randint(low, high) for low, high in outer_bounds)
        atoms.append(Atom(coefficients, -sum(a * x for a, x in zip(coefficients, point)), '='))
    elif style == 3:
        coefficients = (0,) * outer + tuple(rng.choice((-2, -1, 1, 2)) for _ in range(inner))
        point = tuple(rng.randint(low, high) for low, high in inner_bounds)
        atoms.append(Atom(coefficients, -sum(a * x for a, x in zip(coefficients[outer:], point)), '!='))
    elif style == 4:
        coefficients = tuple(rng.choice((-2, -1, 1, 2)) for _ in range(outer)) + tuple(rng.choice((-2, -1, 1, 2)) for _ in range(inner))
        atoms.append(Atom(coefficients, rng.randint(-5, 5), rng.choice(('<', '<=', '>', '>='))))
    else:
        coefficients = (-1,) * outer + (1,) * inner
        atoms.append(Atom(coefficients, rng.randint(-4, 4), '='))
    predicate = Predicate('or' if style == 1 else 'and', tuple(atoms))
    return FiniteCase(f'random_{index:04d}', mode, outer_bounds, inner_bounds, predicate,
                      negated=(index // 8) % 7 == 6)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def certificate_vector(text, outer):
    entries = re.findall(r'^witness\s+(\d+)\s+(-?\d+(?:/\d+)?)\s*$', text, re.M)
    values = {}
    for number, token in entries:
        number = int(number)
        value = Fraction(token)
        if number in values or number >= outer or value.denominator != 1:
            raise ValueError('duplicate, inner, foreign or noninteger certificate witness')
        values[number] = int(value)
    if set(values) != set(range(outer)):
        raise ValueError('the certificate does not assign exactly the outer block')
    return tuple(values[number] for number in range(outer))


def reported_vector(node, outer):
    text = node.get('values', '')
    entries = [part.strip() for part in text.split(',')]
    values = {}
    for entry in entries:
        match = re.fullmatch(r'([ab])\s*=\s*(-?\d+)', entry)
        if not match or match[1] in values:
            raise ValueError('malformed or duplicated reported outer witness')
        values[match[1]] = int(match[2])
    names = ('a', 'b')[:outer]
    if set(values) != set(names):
        raise ValueError('reported witness names do not match the outer block')
    return tuple(values[name] for name in names)


def run(command, cwd, log, timeout):
    started = time.monotonic()
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    log.write_text(result.stdout + result.stderr)
    return {'command': command, 'exit': result.returncode, 'seconds': round(time.monotonic() - started, 3), 'log': log.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--checker', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cases', type=int, default=192)
    parser.add_argument('--seed', type=int, default=20261207)
    parser.add_argument('--timeout', type=int, default=180)
    parser.add_argument('--characterize-baseline', action='store_true',
                        help='record baseline coverage without requiring the new search rule')
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    if output == source or source in output.parents:
        parser.error('output must be outside the source directory')
    if args.cases < 8 or args.cases % 8:
        parser.error('--cases must be a positive multiple of eight')
    if args.timeout < 1:
        parser.error('--timeout must be positive')
    if (output / 'summary.json').exists():
        parser.error('choose a fresh output directory to preserve previous evidence')
    engine, checker = args.engine.resolve(), args.checker.resolve()
    if not engine.is_file() or not checker.is_file():
        parser.error('engine and checker binaries must exist')
    output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    cases = sentinels() + [random_case(rng, index) for index in range(args.cases)]
    models = [case.record() for case in cases]
    oracles = [case.oracle() for case in cases]
    corpus = output / 'statements.tex'
    corpus.write_text('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle ' + case.text() + '$\n' for case in cases) + '\\end{enumerate}\n')
    (output / 'models.json').write_text(json.dumps(models, indent=2) + '\n')
    cert = output / 'statements.cert'
    graph = output / 'statements.jsonl'
    summary = {'seed': args.seed, 'random_cases': args.cases, 'sentinels': len(cases) - args.cases,
               'total_cases': len(cases), 'engine': str(engine), 'checker': str(checker),
               'engine_sha256': sha256(engine), 'checker_sha256': sha256(checker),
               'corpus_sha256': sha256(corpus), 'characterize_baseline': args.characterize_baseline,
               'search_window': [-3, 3], 'oracle_outer_bounds': [-6, 6], 'oracle_inner_bounds': [-9, 9],
               'oracle_contract': 'exact global truth from explicit finite guards, plus analytic unbounded sentinels',
               'bugs': [], 'errors': [], 'steps': [], 'passed': False}
    try:
        step = run([str(engine), '--graph-json', str(graph), '--certificates', str(cert), str(corpus)],
                   output, output / 'engine.log', args.timeout)
        summary['steps'].append(step)
        if step['exit'] not in (0, 1):
            summary['errors'].append('engine failed with an unexpected exit code')
        diagnostics = re.findall(r'^.*(?:\bERROR\b|\bWARNING\b|unjustified steps?).*$',
                                 (output / 'engine.log').read_text(), re.M | re.I)
        if diagnostics:
            summary['errors'].extend('engine diagnostic: ' + line for line in diagnostics)
        rows = [json.loads(line) for line in graph.read_text().splitlines() if line.strip()]
        items = [row for row in rows if row.get('record') == 'item']
        if len(items) != len(cases) or [row.get('item') for row in items] != list(range(1, len(cases) + 1)):
            raise ValueError('graph items do not match the generated corpus')
        if cert.read_text().strip():
            checker_step = run([str(checker), str(cert)], output, output / 'checker.log', args.timeout)
            if checker_step['exit'] != 0:
                summary['errors'].append('standalone checker rejected at least one certificate')
        else:
            checker_step = {'exit': None, 'skipped': 'no certificates were emitted', 'log': 'checker.log'}
            (output / 'checker.log').write_text('No certificates were emitted; independent replay is not applicable.\n')
        summary['steps'].append(checker_step)
        expected_stream = ''
        results = []
        coverage = {}
        outcomes = {}
        for index, (case, model, oracle, item) in enumerate(zip(cases, models, oracles, items), 1):
            nodes = item.get('nodes', [])
            verdicts = [node for node in nodes if node.get('kind') == 'verdict' and node.get('layer') == 'result']
            if not verdicts:
                raise ValueError(f'no result verdict in item {index}')
            verdict = verdicts[0]
            outcome = verdict.get('outcome')
            if outcome not in ('proved', 'refuted', 'unsupported', 'not_proved', 'not proved'):
                raise ValueError(f'unexpected statement verdict {outcome!r} in item {index}')
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
            certificate_nodes = [node for node in nodes if node.get('kind') == 'certificate' and node.get('layer') == 'certified']
            certificates = '\n'.join(node.get('text', '') for node in certificate_nodes)
            expected_stream += ''.join(node.get('text', '') + '\n' for node in certificate_nodes)
            record = {'index': index, 'name': case.name, 'family': model['family'], 'oracle': oracle,
                      'outcome': outcome, 'certificate_present': bool(certificates),
                      'certificate_checked_independently': bool(certificates) and checker_step['exit'] == 0}
            wrong = outcome == 'proved' and not oracle['truth'] or outcome == 'refuted' and oracle['truth']
            if wrong:
                message = f'BUG item {index} {case.name}: {outcome}, exact oracle truth={oracle["truth"]}'
                summary['bugs'].append(message)
                print(message)
                (output / f'bug_{index:04d}.tex').write_text(case.text() + '\n')
                (output / f'bug_{index:04d}.cert').write_text(certificates)
            search_nodes = [node for node in nodes if node.get('kind') == 'integer_specialization']
            is_search = bool(search_nodes) or 'small integer' in str(verdict.get('method', ''))
            record['new_search_decision'] = is_search
            if is_search:
                try:
                    if not isinstance(case, FiniteCase):
                        raise ValueError('search cannot settle this true universal-existential or false existential-universal sentinel')
                    if len(search_nodes) != 1 or not certificates:
                        raise ValueError('new search decision requires one graph witness node and a certificate')
                    vector = certificate_vector(certificates, case.outer)
                    reported = reported_vector(search_nodes[0], case.outer)
                    if vector != reported:
                        raise ValueError('certificate witness and reported witness disagree')
                    if any(value < -3 or value > 3 for value in vector):
                        raise ValueError('engine reported a search witness outside its declared fixed window')
                    expected_outcome = 'refuted' if case.mode == 'forall_exists' else 'proved'
                    if case.negated:
                        expected_outcome = 'proved' if expected_outcome == 'refuted' else 'refuted'
                    if outcome != expected_outcome:
                        raise ValueError('failed search or a sampled inner statement became an unsupported direction of decision')
                    if not case.vector_valid(vector):
                        raise ValueError('outer witness fails its exact guard or complete inner oracle')
                    if case.outside_search:
                        raise ValueError('only decisive outer value is outside the search window')
                    record['reported_vector'] = vector
                    record['vector_verified_exactly'] = True
                    coverage[case.family] = coverage.get(case.family, 0) + 1
                except (ValueError, ZeroDivisionError) as error:
                    message = f'ERROR item {index} {case.name}: {error}'
                    summary['errors'].append(message)
                    record['vector_verified_exactly'] = False
                    print(message)
            if isinstance(case, FiniteCase) and case.required_search and not args.characterize_baseline and not is_search:
                message = f'ERROR item {index} {case.name}: required search coverage is missing'
                summary['errors'].append(message)
                print(message)
            results.append(record)
        expected_exit = 0 if all(record['outcome'] == 'proved' for record in results) else 1
        if step['exit'] != expected_exit:
            summary['errors'].append('engine exit code is inconsistent with its final statement verdicts')
        if expected_stream != cert.read_text():
            summary['errors'].append('graph certificates do not match the entire emitted certificate stream')
        expected_families = {f'{mode}_{outer}x{inner}' for mode in ('forall_exists', 'exists_forall') for outer in (1, 2) for inner in (1, 2)}
        if not args.characterize_baseline and set(coverage) != expected_families:
            summary['errors'].append('new-search witness coverage is incomplete across the eight generated families')
        summary.update({'outcomes': outcomes, 'new_search_coverage': coverage,
                        'new_search_decisions': sum(coverage.values()),
                        'exact_true_cases': sum(oracle['truth'] for oracle in oracles),
                        'exact_false_cases': sum(not oracle['truth'] for oracle in oracles),
                        'all_results_recorded': len(results) == len(cases)})
        (output / 'results.jsonl').write_text(''.join(json.dumps(record) + '\n' for record in results))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        summary['errors'].append(str(error))
        print('ERROR ' + str(error))
    summary['passed'] = not summary['bugs'] and not summary['errors']
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({key: value for key, value in summary.items() if key not in ('steps', 'bugs', 'errors')}, indent=2))
    print(f"BUG lines: {len(summary['bugs'])}; errors: {len(summary['errors'])}")
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
