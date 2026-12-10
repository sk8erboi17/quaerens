#!/usr/bin/env python3
"""Freeze, audit, run and compare equivalent-form pairs for Quaerens.

Uses only the Python standard library. Unknown source syntax is excluded
explicitly. An undecided answer is never treated as a truth value. Reuse the
same frozen corpus for comparisons; place all output outside the source tree.
"""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import time


FAMILIES = ("double_negation", "de_morgan", "quantifier_duality", "neg_lnot_alias",
            "positive_domain_guard", "affine_abs_cases", "redundant_parentheses")
RULES = {
    "double_negation": "P iff not(not P); no atom is complemented.",
    "de_morgan": "A and B iff not(not A or not B), and its dual; binders stay in place.",
    "quantifier_duality": "Q x in D P iff not(Q-dual x in D not P); D and binder position are unchanged.",
    "neg_lnot_alias": "The commands neg and lnot denote the same Boolean negation.",
    "positive_domain_guard": "forall x in R+ P iff forall x in R (x>0 implies P); exists uses and.",
    "affine_abs_cases": "For total affine w, A(|w|) iff (w>=0 and A(w)) or (w<0 and A(-w)).",
    "redundant_parentheses": "Parenthesizing the complete formula leaves its scope unchanged.",
}
COMMANDS = {r"\forall", r"\exists", r"\in", r"\mathbb", r"\neg", r"\lnot",
            r"\land", r"\wedge", r"\lor", r"\vee", r"\implies", r"\Rightarrow",
            r"\Longrightarrow", r"\iff", r"\Leftrightarrow", r"\Longleftrightarrow",
            r"\ne", r"\neq", r"\le", r"\leq", r"\ge", r"\geq",
            r"\frac", r"\cdot", r"\times"}
REL = {"=": "=", "<": "<", ">": ">", r"\ne": "!=", r"\neq": "!=",
       r"\le": "<=", r"\leq": "<=", r"\ge": ">=", r"\geq": ">="}


class Rejected(ValueError):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def outside_repository(path):
    # Anche un link simbolico viene risolto prima del controllo: corpus,
    # log e binari non devono comparire fra i sorgenti della consegna.
    path = path.resolve()
    root = Path(__file__).resolve().parents[2]
    if path == root or root in path.parents:
        raise SystemExit("The output must be outside the repository: " + str(path))
    return path


def frozen_corpus(path):
    data = path.read_bytes()
    corpus = json.loads(data)
    if corpus.get("schema") != 1:
        raise SystemExit("Unsupported frozen-corpus schema.")
    statements, pairs = corpus["statements"], corpus["pairs"]
    if (len(statements) != corpus["statement_count"] or
            len(pairs) != corpus["pair_count"] or not statements or not pairs):
        raise SystemExit("The frozen corpus has inconsistent or empty counts.")
    by_id, pair_ids, referenced = {}, set(), set()
    for row in statements:
        identifier, formula = row["id"], row["formula"]
        if (not re.fullmatch(r"s[0-9]+", identifier) or identifier in by_id or
                not isinstance(formula, str) or not formula or len(formula) > 3500):
            raise SystemExit("Invalid or duplicated statement in the frozen corpus.")
        by_id[identifier] = formula
    for pair in pairs:
        if (not re.fullmatch(r"p[0-9]+", pair["id"]) or pair["id"] in pair_ids or
                pair["family"] not in FAMILIES or pair["origin"] not in ("all.tex", "random")):
            raise SystemExit("Invalid or duplicated pair in the frozen corpus.")
        pair_ids.add(pair["id"])
        for side in ("left", "right"):
            if by_id.get(pair[side + "_id"]) != pair[side]:
                raise SystemExit("A pair is not bound to its frozen statement: " + pair["id"])
            referenced.add(pair[side + "_id"])
    if referenced != set(by_id):
        raise SystemExit("Every frozen statement must be referenced by an equivalent-form pair.")
    return data, corpus


def clean(text):
    text = re.sub(r"\\(?:displaystyle|textstyle|left|right)(?![A-Za-z])", "", text)
    text = re.sub(r"\\(?:quad|qquad)(?![A-Za-z])|\\[ ,;!:]", " ", text)
    text = re.sub(r"\\(?:dfrac|tfrac)(?![A-Za-z])", r"\\frac", text)
    return text.strip()


class Parser:
    """Independent narrow parser for closed numerical first-order statements.

    Unknown notation is rejected rather than guessed. Arbitrary maps, sets,
    solver requests, derivatives, limits, recurrences and tensor syntax never
    enter this sample. Division is allowed; none of the Boolean rules replace
    a negated comparison by the opposite relation.
    """

    def __init__(self, text, max_tokens=2048):
        self.tokens = re.findall(r"\\[A-Za-z]+|\\.|[A-Za-z]|[0-9]+|[^\s]", clean(text))
        if any(t.startswith("\\") and t not in COMMANDS for t in self.tokens):
            raise Rejected("unsupported command")
        if len(self.tokens) > max_tokens:
            raise Rejected("too many tokens")
        self.tokens += ["EOF"]
        self.i = 0

    def peek(self):
        return self.tokens[self.i]

    def take(self, token):
        if self.peek() == token:
            self.i += 1
            return True
        return False

    def expect(self, token):
        if not self.take(token):
            raise Rejected("expected " + token)

    def formula(self, depth=0):
        if depth > 180:
            raise Rejected("deep formula")
        a = self.implication(depth + 1)
        while self.peek() in (r"\iff", r"\Leftrightarrow", r"\Longleftrightarrow"):
            self.i += 1
            a = ("iff", a, self.implication(depth + 1))
        return a

    def implication(self, depth):
        a = self.disjunction(depth + 1)
        if self.peek() in (r"\implies", r"\Rightarrow", r"\Longrightarrow"):
            self.i += 1
            return ("implies", a, self.implication(depth + 1))
        return a

    def disjunction(self, depth):
        a = self.conjunction(depth + 1)
        while self.peek() in (r"\lor", r"\vee"):
            self.i += 1
            a = ("or", a, self.conjunction(depth + 1))
        return a

    def conjunction(self, depth):
        a = self.unary(depth + 1)
        while self.peek() in (r"\land", r"\wedge"):
            self.i += 1
            a = ("and", a, self.unary(depth + 1))
        return a

    def unary(self, depth):
        if depth > 180:
            raise Rejected("deep formula")
        if self.peek() in (r"\neg", r"\lnot"):
            self.i += 1
            return ("not", self.unary(depth + 1))
        if self.peek() in (r"\forall", r"\exists"):
            kind = "forall" if self.peek() == r"\forall" else "exists"
            self.i += 1
            names = []
            while True:
                name = self.peek()
                if not re.fullmatch("[a-z]", name):
                    raise Rejected("bound letter")
                names.append(name)
                self.i += 1
                if not self.take(","):
                    break
            self.expect(r"\in")
            self.expect(r"\mathbb")
            self.expect("{")
            domain = self.peek()
            self.i += 1
            if domain not in ("R", "Q", "Z", "N"):
                raise Rejected("numeric domain")
            self.expect("}")
            if self.take("^"):
                grouped = self.take("{")
                self.expect("+")
                if grouped:
                    self.expect("}")
                if domain not in ("R", "Q"):
                    raise Rejected("positive domain")
                domain += "+"
            elif self.take("_"):
                grouped = self.take("{")
                self.expect("0")
                if grouped:
                    self.expect("}")
                if domain != "N":
                    raise Rejected("zero subscript")
                domain = "N0"
            body = self.unary(depth + 1)
            for name in reversed(names):
                body = (kind, name, domain, body)
            return body
        mark = self.i
        try:
            left = self.expr()
            if self.peek() not in REL:
                raise Rejected("comparison required")
            atoms = []
            while self.peek() in REL:
                relation = REL[self.peek()]
                self.i += 1
                right = self.expr()
                atoms.append(("atom", relation, left, right))
                left = right
            result = atoms[0]
            for atom in atoms[1:]:
                result = ("and", result, atom)
            return result
        except Rejected:
            self.i = mark
        if self.take("("):
            result = self.formula(depth + 1)
            self.expect(")")
            return result
        raise Rejected("formula expected")

    def expr(self, stops=frozenset(), depth=0):
        if depth > 100:
            raise Rejected("deep expression")
        a = self.product(stops, depth + 1)
        while self.peek() not in stops and self.peek() in ("+", "-"):
            op = self.peek()
            self.i += 1
            a = ("op", op, a, self.product(stops, depth + 1))
        return a

    def product(self, stops, depth):
        start = self.i
        a = self.factor(stops, depth + 1)
        def bare_number(begin, end):
            tokens = self.tokens[begin:end]
            while tokens and tokens[0] in ("+", "-"):
                tokens = tokens[1:]
            return len(tokens) == 1 and tokens[0].isdigit()
        previous_number = bare_number(start, self.i)
        while self.peek() not in stops:
            t = self.peek()
            implicit = False
            if t == "*":
                raise Rejected("an asterisk is not a numeric product in Quaerens")
            if t in ("/", r"\cdot", r"\times"):
                self.i += 1
                op = "/" if t == "/" else "*"
                if self.peek() in ("+", "-"):
                    raise Rejected("a signed factor after a product needs parentheses")
            elif t in ("(", "{", "|", r"\frac") or re.fullmatch(r"[a-z]|[0-9]+", t):
                op = "*"
                implicit = True
                if previous_number and t.isdigit():
                    raise Rejected("adjacent bare numerals are not a product")
            else:
                break
            start = self.i
            b = self.factor(stops, depth + 1)
            if (implicit and previous_number and t == r"\frac" and
                    b[:2] == ("op", "/") and b[2][0] == b[3][0] == "num"):
                raise Rejected("a bare numeral followed by a numeric fraction is a mixed-number writing")
            previous_number = bare_number(start, self.i)
            a = ("op", op, a, b)
        return a

    def factor(self, stops, depth):
        if depth > 100:
            raise Rejected("deep expression")
        if self.take("+"):
            return self.factor(stops, depth + 1)
        if self.take("-"):
            return ("minus", self.factor(stops, depth + 1))
        t = self.peek()
        if t.isdigit():
            self.i += 1
            if int(t) > 100:
                raise Rejected("large numeral")
            a = ("num", int(t))
        elif re.fullmatch("[a-z]", t):
            self.i += 1
            a = ("var", t)
        elif t in ("(", "{"):
            self.i += 1
            close = ")" if t == "(" else "}"
            a = self.expr(frozenset({close}), depth + 1)
            self.expect(close)
        elif self.take("|"):
            a = ("abs", self.expr(frozenset({"|"}), depth + 1))
            self.expect("|")
        elif self.take(r"\frac"):
            self.expect("{")
            top = self.expr(frozenset({"}"}), depth + 1)
            self.expect("}")
            self.expect("{")
            bottom = self.expr(frozenset({"}"}), depth + 1)
            self.expect("}")
            a = ("op", "/", top, bottom)
        else:
            raise Rejected("arithmetic term")
        if self.take("^"):
            grouped = self.take("{")
            t = self.peek()
            if not t.isdigit() or int(t) > 4:
                raise Rejected("power outside 0..4")
            self.i += 1
            if grouped:
                self.expect("}")
            a = ("power", a, int(t))
        return a

    def parse(self):
        result = self.formula()
        self.expect("EOF")
        validate(result, set())
        if quantifier_count(result) > 3:
            raise Rejected("more than three quantifiers")
        return result


def term_variables(n):
    if n[0] == "var":
        return {n[1]}
    if n[0] == "num":
        return set()
    if n[0] == "op":
        return term_variables(n[2]) | term_variables(n[3])
    return term_variables(n[1])


def validate(n, scope):
    kind = n[0]
    if kind == "atom":
        if not (term_variables(n[2]) | term_variables(n[3])) <= scope:
            raise Rejected("free variable")
    elif kind in ("forall", "exists"):
        if n[1] in scope:
            raise Rejected("shadowed binder")
        validate(n[3], scope | {n[1]})
    elif kind == "not":
        validate(n[1], scope)
    else:
        validate(n[1], scope)
        validate(n[2], scope)


def quantifier_count(n):
    if n[0] == "atom":
        return 0
    if n[0] in ("forall", "exists"):
        return 1 + quantifier_count(n[3])
    return quantifier_count(n[1]) + (quantifier_count(n[2]) if len(n) == 3 else 0)


def term(n):
    kind = n[0]
    if kind == "num":
        return str(n[1])
    if kind == "var":
        return n[1]
    if kind == "minus":
        return "(-" + term(n[1]) + ")"
    if kind == "abs":
        return "|" + term(n[1]) + "|"
    if kind == "power":
        return "(" + term(n[1]) + ")^{" + str(n[2]) + "}"
    if n[1] == "/":
        return r"\frac{" + term(n[2]) + "}{" + term(n[3]) + "}"
    op = r"\cdot" if n[1] == "*" else n[1]
    return "(" + term(n[2]) + " " + op + " " + term(n[3]) + ")"


def render(n):
    kind = n[0]
    if kind == "atom":
        relation = {"!=": r"\neq", "<=": r"\le", ">=": r"\ge"}.get(n[1], n[1])
        return "(" + term(n[2]) + " " + relation + " " + term(n[3]) + ")"
    if kind == "not":
        return r"\lnot (" + render(n[1]) + ")"
    if kind in ("forall", "exists"):
        domain = r"\mathbb{" + n[2][0] + "}"
        if n[2].endswith("+"):
            domain += "^{+}"
        elif n[2] == "N0":
            domain += "_{0}"
        return "\\" + kind + " " + n[1] + r" \in " + domain + " (" + render(n[3]) + ")"
    op = {"and": r"\land", "or": r"\lor", "iff": r"\iff", "implies": r"\implies"}[kind]
    return "(" + render(n[1]) + " " + op + " " + render(n[2]) + ")"


def map_first(n, rule):
    transformed = rule(n)
    if transformed is not None:
        return transformed, True
    if n[0] == "atom":
        return n, False
    indexes = (3,) if n[0] in ("forall", "exists") else (1,) if n[0] == "not" else (1, 2)
    for i in indexes:
        child, changed = map_first(n[i], rule)
        if changed:
            values = list(n)
            values[i] = child
            return tuple(values), True
    return n, False


def affine(n):
    """Return exact affine coefficients only for syntactically total terms."""
    if n[0] == "num":
        return {"": Fraction(n[1])}
    if n[0] == "var":
        return {n[1]: Fraction(1)}
    if n[0] == "minus":
        a = affine(n[1])
        return None if a is None else {k: -v for k, v in a.items()}
    if n[0] != "op":
        return None
    a, b = affine(n[2]), affine(n[3])
    if a is None or b is None:
        return None
    if n[1] in ("+", "-"):
        out = dict(a)
        for k, v in b.items():
            out[k] = out.get(k, 0) + (v if n[1] == "+" else -v)
        return {k: v for k, v in out.items() if v}
    const_a = not any(k and v for k, v in a.items())
    const_b = not any(k and v for k, v in b.items())
    if n[1] == "*" and (const_a or const_b):
        scalar, row = (a.get("", 0), b) if const_a else (b.get("", 0), a)
        return {k: scalar * v for k, v in row.items()}
    if n[1] == "/" and const_b and b.get("", 0):
        return {k: v / b[""] for k, v in a.items()}
    return None


def first_affine_abs(n):
    if n[0] == "abs" and affine(n[1]) is not None:
        return n
    indexes = (2, 3) if n[0] == "op" else (1,) if n[0] in ("abs", "minus", "power") else ()
    for i in indexes:
        found = first_affine_abs(n[i])
        if found is not None:
            return found
    return None


def replace_term(n, target, value):
    if n == target:
        return value
    indexes = (2, 3) if n[0] == "op" else (1,) if n[0] in ("abs", "minus", "power") else ()
    values = list(n)
    for i in indexes:
        values[i] = replace_term(n[i], target, value)
    return tuple(values)


def transform(source, tree, family):
    if family == "double_negation":
        return source, r"\lnot (\lnot (" + source + "))"
    if family == "redundant_parentheses":
        return source, "((" + source + "))"
    if family == "neg_lnot_alias":
        if re.search(r"\\(?:neg|lnot)(?![A-Za-z])", source):
            left = re.sub(r"\\(?:neg|lnot)(?![A-Za-z])", lambda m: r"\neg", source)
        else:
            left = r"\neg (\neg (" + source + "))"
        return left, re.sub(r"\\neg(?![A-Za-z])", lambda m: r"\lnot", left)

    def rule(n):
        kind = n[0]
        if family == "de_morgan" and kind in ("and", "or"):
            return ("not", ("or" if kind == "and" else "and", ("not", n[1]), ("not", n[2])))
        if family == "quantifier_duality" and kind in ("forall", "exists"):
            return ("not", ("exists" if kind == "forall" else "forall", n[1], n[2], ("not", n[3])))
        if family == "positive_domain_guard" and kind in ("forall", "exists") and n[2] == "R+":
            guard = ("atom", ">", ("var", n[1]), ("num", 0))
            return (kind, n[1], "R", ("implies" if kind == "forall" else "and", guard, n[3]))
        if family == "affine_abs_cases" and kind == "atom":
            target = first_affine_abs(n[2]) or first_affine_abs(n[3])
            if target is None:
                return None
            w, zero = target[1], ("num", 0)
            yes = ("atom", n[1], replace_term(n[2], target, w), replace_term(n[3], target, w))
            no = ("atom", n[1], replace_term(n[2], target, ("minus", w)), replace_term(n[3], target, ("minus", w)))
            return ("or", ("and", ("atom", ">=", w, zero), yes), ("and", ("atom", "<", w, zero), no))
        return None

    changed, applied = map_first(tree, rule)
    return (source, render(changed)) if applied else None


def parse_sources(path):
    text = path.read_text()
    block, item = "before_first_block", 0
    coverage = Counter()
    candidates = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.strip() == r"\end{document}":
            break
        mark = re.match(r"\s*% FILE:\s*(.+)", line)
        if mark:
            block, item = mark.group(1).strip(), 0
        if not re.match(r"\s*\\item\b", line):
            continue
        coverage["item_lines_before_end_document"] += 1
        item += 1
        m = re.fullmatch(r"\s*\\item\s*\$(.*?)\$\s*(?:%.*)?", line)
        if not m:
            coverage["not_simple_single_line_math"] += 1
            continue
        coverage["single_line_math_items"] += 1
        source = clean(m.group(1))
        if len(source) > 320:
            coverage["longer_than_320_characters"] += 1
            continue
        try:
            tree = Parser(source, max_tokens=160).parse()
            if not quantifier_count(tree):
                raise Rejected("no explicit numeric quantifier")
        except (Rejected, RecursionError, IndexError) as error:
            coverage["rejected:" + str(error)] += 1
            continue
        coverage["eligible_closed_numeric_statements"] += 1
        candidates.append({"block": block, "item": item, "line": line_no, "formula": source, "tree": tree})
    return candidates, dict(coverage)


def sample_by_block(items, limit, seed, family):
    groups = defaultdict(list)
    for item in items:
        groups[item[0]["block"]].append(item)
    key = lambda value: sha256((str(seed) + family + value).encode())
    for block, rows in groups.items():
        rows.sort(key=lambda row: key(str(row[0]["line"])))
    selected = []
    blocks = sorted(groups, key=key)
    while len(selected) < limit and any(groups.values()):
        for block in blocks:
            if groups[block] and len(selected) < limit:
                selected.append(groups[block].pop(0))
    return selected


def random_tree(rng, family):
    count = rng.choice((1, 2))
    names = ("x", "y")[:count]

    def linear():
        values = [("op", "*", ("num", rng.randint(1, 3)), ("var", name)) for name in names]
        value = values[0]
        for other in values[1:]:
            value = ("op", rng.choice(("+", "-")), value, other)
        return ("op", rng.choice(("+", "-")), value, ("num", rng.randint(0, 3)))

    def atom(force_abs=False):
        a = linear()
        if force_abs or rng.randrange(5) == 0:
            a = ("abs", a)
        return ("atom", rng.choice(("=", "!=", "<", "<=", ">", ">=")), a, linear())

    body = (rng.choice(("and", "or", "implies", "iff")), atom(family == "affine_abs_cases"), atom())
    if rng.randrange(4) == 0:
        body = ("not", body)
    for position, name in reversed(list(enumerate(names))):
        domain = "R+" if family == "positive_domain_guard" and position == 0 else rng.choice(("R", "Z", "N0", "R+"))
        body = (rng.choice(("forall", "exists")), name, domain, body)
    return body


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def generate(args):
    out = outside_repository(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "corpus.json").exists():
        raise SystemExit("Refusing to overwrite an existing frozen corpus; choose another output directory.")
    sources, extraction = parse_sources(args.all_tex)
    pairs, seen = [], set()
    selection = {}

    def add(family, left, right, origin, metadata):
        identity = (family, left, right)
        if left == right or identity in seen or max(len(left), len(right)) > 3500:
            return False
        # Rileggere entrambi prova solo la correttezza della costruzione nel
        # sotto-linguaggio, senza ricorrere al parser/normalizzatore del motore.
        Parser(left).parse()
        Parser(right).parse()
        seen.add(identity)
        pairs.append({"id": f"p{len(pairs)+1:04d}", "family": family, "origin": origin,
                      "equivalence": RULES[family], "left": left, "right": right, **metadata})
        return True

    for family in FAMILIES:
        candidates = []
        for source in sources:
            pair = transform(source["formula"], source["tree"], family)
            if pair is not None:
                candidates.append((source, pair))
        selected = sample_by_block(candidates, args.per_family, args.seed, family)
        count = 0
        for source, pair in selected:
            count += add(family, *pair, "all.tex", {"source_block": source["block"],
                         "source_item": source["item"], "source_line": source["line"],
                         "source_formula": source["formula"]})
        selection[family] = {"applicable_source_statements": len(candidates), "selected_source_pairs": count,
                             "selected_source_blocks": sorted({s[0]["block"] for s in selected})}
        rng = random.Random(args.seed + 7919 * FAMILIES.index(family))
        count, tries = 0, 0
        while count < args.random_per_family:
            tries += 1
            if tries > 1000:
                raise RuntimeError("could not generate enough distinct random cases")
            tree = random_tree(rng, family)
            source = render(tree)
            pair = transform(source, tree, family)
            if pair is not None:
                count += add(family, *pair, "random", {"random_trial": tries, "source_formula": source})
        selection[family]["random_pairs"] = count

    # Identita stabile e ordine congelato anche quando piu coppie condividono
    # una formula; ogni esecuzione usa questo stesso elenco, mai nuovi random.
    statements, mapping = [], {}
    for pair in pairs:
        for side in ("left", "right"):
            formula = pair[side]
            if formula not in mapping:
                mapping[formula] = f"s{len(statements)+1:04d}"
                statements.append({"id": mapping[formula], "formula": formula})
            pair[side + "_id"] = mapping[formula]
    corpus = {"schema": 1, "seed": args.seed, "source_file": str(args.all_tex.resolve()),
              "source_sha256": sha256(args.all_tex.read_bytes()), "selection": selection,
              "extraction": extraction, "pair_count": len(pairs), "statement_count": len(statements),
              "limitations": ["Deterministic sample, not the full regression corpus.",
                  "Only single-line inline-math items before end{document} are extracted.",
                  "At most 320 source characters, 160 tokens, three binders and powers 0..4.",
                  "Only closed numerical first-order formulas in the documented small parser are selected.",
                  "No expected mathematical verdict is assumed; opposite decided verdicts require investigation.",
                  "An equal verdict does not prove semantic equivalence or complete normalization."],
              "pairs": pairs, "statements": statements}
    write_json(out / "corpus.json", corpus)
    document = [r"\begin{enumerate}"]
    for statement in statements:
        document += ["% " + statement["id"], r"\item $\displaystyle " + statement["formula"] + "$"]
    document += [r"\end{enumerate}", ""]
    (out / "corpus.tex").write_text("\n".join(document))
    write_json(out / "selection.json", {k: v for k, v in corpus.items() if k not in ("pairs", "statements")})
    print(json.dumps({"corpus": str(out / "corpus.json"), "pairs": len(pairs), "statements": len(statements),
                      "eligible_sources": extraction.get("eligible_closed_numeric_statements"), "selection": selection}, indent=2))


def run_one(statement, binary, out, timeout):
    identifier = statement["id"]
    path = out / "inputs" / (identifier + ".tex")
    path.write_text("\\begin{enumerate}\n\\item $\\displaystyle " + statement["formula"] + "$\n\\end{enumerate}\n")
    begin = time.monotonic()
    try:
        p = subprocess.run([str(binary), str(path)], cwd=out, text=True, capture_output=True, timeout=timeout)
        stdout, stderr, returncode = p.stdout, p.stderr, p.returncode
        outcome = None
        matched = re.findall(r"^\s*(\d+)\.\s*(PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)\b([^\n]*)", stdout, re.M)
        if "the \\item does not start with a formula in display style" in stdout:
            status = "HARNESS_INPUT_REJECTED"
        elif returncode not in (0, 1) or stderr or re.search(r"^\s*(?:ERROR|WARNING):", stdout, re.M):
            status = "PROCESS_ERROR"
        elif len(matched) != 1:
            status = "MISSING_OUTPUT" if not matched else "DUPLICATE_OUTPUT"
        elif matched[0][0] != "1":
            status = "INVALID_ITEM_NUMBER"
        elif matched[0][1] == "SOLVED":
            status = "UNEXPECTED_SOLVED"
        elif returncode != int(matched[0][1] != "PROVED"):
            status = "INCONSISTENT_EXIT_STATUS"
        else:
            status = "OK"
            outcome = {"FALSE": "REFUTED", "NOT PROVED": "NOT_PROVED"}.get(matched[0][1], matched[0][1])
        line = (matched[0][1] + matched[0][2]) if matched else None
    except subprocess.TimeoutExpired as e:
        status, outcome, line, returncode = "TIMEOUT", None, None, None
        stdout = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
    except OSError as e:
        status, outcome, line, returncode = "PROCESS_ERROR", None, None, None
        stdout, stderr = "", str(e)
    log = stdout + ("\nSTDERR:\n" + stderr if stderr else "")
    (out / "raw" / (identifier + ".log")).write_text(log)
    return {"id": identifier, "status": status, "outcome": outcome, "verdict": line,
            "returncode": returncode, "seconds": round(time.monotonic() - begin, 4),
            "unjustified_warning": bool(re.search(r"did not pass the independent check|unjustified steps?", stdout + stderr, re.I))}


def classify(a, b):
    if a["status"] != "OK" or b["status"] != "OK":
        return "OUTPUT_OR_PROCESS_ISSUE"
    outcomes = {a["outcome"], b["outcome"]}
    if outcomes == {"PROVED", "REFUTED"}:
        return "BUG_OPPOSITE_DECIDED"
    decided = {"PROVED", "REFUTED"}
    if (a["outcome"] in decided) != (b["outcome"] in decided):
        return "GAP_DECIDED_OPEN"
    if a["outcome"] != b["outcome"]:
        return "OPEN_STATUS_DIFFERENCE"
    return "SAME_DECIDED" if a["outcome"] in decided else "SAME_OPEN"


def finite_value(n, env):
    kind = n[0]
    if kind == "num":
        return Fraction(n[1])
    if kind == "var":
        return env[n[1]]
    a = finite_value(n[2] if kind == "op" else n[1], env)
    if a is None:
        return None
    if kind == "minus":
        return -a
    if kind == "abs":
        return abs(a)
    if kind == "power":
        return a ** n[2]
    b = finite_value(n[3], env)
    if b is None:
        return None
    return a + b if n[1] == "+" else a - b if n[1] == "-" else a * b if n[1] == "*" else a / b if b else None


def finite_truth(n, env, grid):
    kind = n[0]
    if kind == "atom":
        a, b = finite_value(n[2], env), finite_value(n[3], env)
        if a is None or b is None:
            return False
        return {"=": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[n[1]]
    if kind in ("forall", "exists"):
        domain = n[2]
        values = [v for v in grid if
                  (domain not in ("Z", "N", "N0") or v.denominator == 1) and
                  (domain != "N" or v >= 1) and (domain != "N0" or v >= 0) and
                  (not domain.endswith("+") or v > 0)]
        truths = [finite_truth(n[3], dict(env, **{n[1]: value}), grid) for value in values]
        return all(truths) if kind == "forall" else any(truths)
    a = finite_truth(n[1], env, grid)
    if kind == "not":
        return not a
    b = finite_truth(n[2], env, grid)
    return a and b if kind == "and" else a or b if kind == "or" else (not a or b) if kind == "implies" else a == b


def validate_corpus(args):
    data, corpus = frozen_corpus(args.corpus)
    output = outside_repository(args.output)
    if output.exists():
        raise SystemExit("Refusing to overwrite an existing validation receipt.")
    # Universi comuni ai due lati. Le griglie negative e vuote verificano
    # anche il caso in cui un dominio positivo non ha elementi nel campione.
    grids = [(), (Fraction(-1), Fraction(0)),
             tuple(map(Fraction, (-2, -1, 0, 1, 2))),
             tuple(Fraction(a, b) for a, b in ((-3, 1), (-1, 1), (-1, 2), (0, 1), (1, 2), (1, 1), (3, 1)))]
    trees = {}
    roundtrip_errors = []
    for statement in corpus["statements"]:
        tree = Parser(statement["formula"]).parse()
        trees[statement["id"]] = tree
        if Parser(render(tree)).parse() != tree:
            roundtrip_errors.append(statement["id"])
    disagreements = []
    for pair in corpus["pairs"]:
        for i, grid in enumerate(grids):
            a = finite_truth(trees[pair["left_id"]], {}, grid)
            b = finite_truth(trees[pair["right_id"]], {}, grid)
            if a != b:
                disagreements.append({"pair_id": pair["id"], "grid": i, "left": a, "right": b})
    result = {"corpus_sha256": sha256(data), "pair_count": len(corpus["pairs"]),
              "pair_grid_checks": len(corpus["pairs"]) * len(grids),
              "statement_parse_print_parse_checks": len(trees),
              "grids": [[str(v) for v in grid] for grid in grids],
              "roundtrip_errors": roundtrip_errors, "disagreements": disagreements,
              "method": "Independent exact Fraction evaluation; undefined atoms are false; same finite universe on both sides.",
              "limit": "Checks implementation of the stated equivalences on finite universes; does not decide the original infinite-domain theorems."}
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, result)
    print(json.dumps(result, indent=2))
    return int(bool(roundtrip_errors or disagreements))


def run(args):
    corpus_bytes, corpus = frozen_corpus(args.corpus)
    out, binary = outside_repository(args.output), args.binary.resolve()
    if args.jobs < 1 or args.timeout <= 0:
        raise SystemExit("Jobs and timeout must be positive.")
    out.mkdir(parents=True, exist_ok=True)
    if (out / "results.json").exists():
        raise SystemExit("Refusing to overwrite a completed run; choose another output directory.")
    (out / "inputs").mkdir(exist_ok=True)
    (out / "raw").mkdir(exist_ok=True)
    # La verifica delle riscritture precede l'esecuzione del prover: un
    # errore del generatore non puo' essere contato come gap del motore.
    if validate_corpus(argparse.Namespace(corpus=args.corpus, output=out / "pair_audit.json")):
        raise SystemExit("The independent audit rejected the frozen pairs.")
    start = time.monotonic()
    results = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = {pool.submit(run_one, s, binary, out, args.timeout): s["id"] for s in corpus["statements"]}
        for future in as_completed(pending):
            row = future.result()
            results[row["id"]] = row
            if len(results) % 50 == 0:
                print(f"Completed {len(results)}/{len(pending)} statements", flush=True)
    rows = []
    for pair in corpus["pairs"]:
        left, right = results[pair["left_id"]], results[pair["right_id"]]
        rows.append({"id": pair["id"], "family": pair["family"], "origin": pair["origin"],
                     "classification": classify(left, right), "left_id": left["id"], "right_id": right["id"],
                     "left_outcome": left["outcome"], "right_outcome": right["outcome"],
                     "left_status": left["status"], "right_status": right["status"]})
    counts = dict(Counter(r["classification"] for r in rows))
    by_family = {f: dict(Counter(r["classification"] for r in rows if r["family"] == f)) for f in FAMILIES}
    by_origin = {o: dict(Counter(r["classification"] for r in rows if r["origin"] == o)) for o in ("all.tex", "random")}
    summary = {"corpus_sha256": sha256(corpus_bytes), "binary": str(binary), "binary_sha256": sha256(binary.read_bytes()),
               "timeout_seconds_per_statement": args.timeout, "jobs": args.jobs,
               "execution": "One fresh process per unique frozen statement; no hidden engine state is shared.",
               "seconds": round(time.monotonic() - start, 3), "pair_count": len(rows), "statement_count": len(results),
               "classifications": counts, "by_family": by_family, "by_origin": by_origin,
               "statement_statuses": dict(Counter(r["status"] for r in results.values())),
               "statement_outcomes": dict(Counter(r["outcome"] for r in results.values() if r["outcome"])),
               "statements_with_unjustified_warnings": [r["id"] for r in results.values() if r["unjustified_warning"]]}
    write_json(out / "summary.json", summary)
    write_json(out / "results.json", {"summary": summary, "statements": [results[s["id"]] for s in corpus["statements"]], "pairs": rows})
    issues = [r for r in rows if r["classification"] not in ("SAME_DECIDED", "SAME_OPEN")]
    write_json(out / "differences.json", issues)
    report = ["# Metamorphic equivalent-form results", "", f"Frozen corpus: `{args.corpus.resolve()}`.",
              f"Corpus SHA-256: `{summary['corpus_sha256']}`.", "",
              f"Pairs: **{len(rows)}**; distinct executed statements: **{len(results)}**.",
              "No expected theorem verdict is assumed. The counts compare only mathematically equivalent pairs.", "",
              "| Family | Opposite P/F | Decided/open gap | Output/process issue | Same decided | Same open | Open-status difference |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for family in FAMILIES:
        values = by_family[family]
        report.append("| " + family + " | " + " | ".join(str(values.get(k, 0)) for k in
            ("BUG_OPPOSITE_DECIDED", "GAP_DECIDED_OPEN", "OUTPUT_OR_PROCESS_ISSUE", "SAME_DECIDED", "SAME_OPEN", "OPEN_STATUS_DIFFERENCE")) + " |")
    report += ["", "## Sampling and limits", ""] + ["- " + t for t in corpus["limitations"]]
    report += ["", "## Reusing this exact corpus", "", "Run the `run` subcommand with the same corpus.json and a different binary/output path. Do not regenerate the corpus for the after comparison.",
               "", "Raw output is retained per statement. Ordinary process exit 1 is expected for false or open statements; it is not itself a process error.",
               "Missing output, timeout, nonstandard exit, duplicate output and unexpected SOLVED are separated from coverage gaps.", ""]
    (out / "report.md").write_text("\n".join(report))
    print(json.dumps(summary, indent=2))
    return int(bool(counts.get("BUG_OPPOSITE_DECIDED", 0) or
                    counts.get("OUTPUT_OR_PROCESS_ISSUE", 0) or
                    summary["statements_with_unjustified_warnings"]))


def compare(args):
    data, corpus = frozen_corpus(args.corpus)
    out = outside_repository(args.output)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("Refusing to overwrite a comparison; choose an empty output directory.")
    out.mkdir(parents=True, exist_ok=True)
    before, after = json.loads(args.before.read_text()), json.loads(args.after.read_text())
    fingerprint = sha256(data)
    expected = {s["id"] for s in corpus["statements"]}

    def checked_rows(run):
        if run["summary"]["corpus_sha256"] != fingerprint:
            raise SystemExit("Before and after must use the exact same frozen corpus bytes.")
        if not re.fullmatch(r"[0-9a-f]{64}", run["summary"].get("binary_sha256", "")):
            raise SystemExit("A run must identify its exact binary by SHA-256.")
        rows = {r["id"]: r for r in run["statements"]}
        if set(rows) != expected or len(run["statements"]) != len(expected):
            raise SystemExit("A run is missing, duplicating or adding frozen statements.")
        statuses = {"OK", "HARNESS_INPUT_REJECTED", "PROCESS_ERROR", "MISSING_OUTPUT",
                    "DUPLICATE_OUTPUT", "INVALID_ITEM_NUMBER", "UNEXPECTED_SOLVED",
                    "INCONSISTENT_EXIT_STATUS", "TIMEOUT"}
        outcomes = {"PROVED", "REFUTED", "NOT_PROVED", "UNSUPPORTED"}
        for row in rows.values():
            if (row.get("status") not in statuses or
                    row["status"] == "OK" and row.get("outcome") not in outcomes or
                    row["status"] != "OK" and row.get("outcome") is not None):
                raise SystemExit("A run contains an invalid statement status or verdict.")
            if row["status"] == "OK" and row.get("returncode") != int(row["outcome"] != "PROVED"):
                raise SystemExit("A successful statement has an inconsistent process exit status.")
        return rows

    previous, current = checked_rows(before), checked_rows(after)
    counts = {"before": Counter(), "after": Counter()}
    by_family = {f: {"before": Counter(), "after": Counter()} for f in FAMILIES}
    changes, gaps, issues = [], [], []
    for pair in corpus["pairs"]:
        classifications = {}
        for label, rows in (("before", previous), ("after", current)):
            category = classify(rows[pair["left_id"]], rows[pair["right_id"]])
            classifications[label] = category
            counts[label][category] += 1
            by_family[pair["family"]][label][category] += 1
        row = dict(pair, classifications=classifications)
        if classifications["before"] != classifications["after"]:
            changes.append(row)
        if classifications["after"] == "GAP_DECIDED_OPEN":
            gaps.append(row)
        if any(c in ("BUG_OPPOSITE_DECIDED", "OUTPUT_OR_PROCESS_ISSUE") for c in classifications.values()):
            issues.append(row)
    decided = {"PROVED", "REFUTED"}
    upgrades, losses, opposite, warnings = [], [], [], []
    for statement in corpus["statements"]:
        identifier = statement["id"]
        a, b = previous[identifier], current[identifier]
        row = dict(statement, before=a["outcome"], after=b["outcome"],
                   before_status=a["status"], after_status=b["status"],
                   before_verdict=a["verdict"], after_verdict=b["verdict"])
        if a.get("unjustified_warning") or b.get("unjustified_warning"):
            warnings.append(row)
        if a["status"] != "OK" or b["status"] != "OK":
            continue
        if a["outcome"] not in decided and b["outcome"] in decided:
            upgrades.append(row)
        if a["outcome"] in decided and b["outcome"] not in decided:
            losses.append(row)
        if {a["outcome"], b["outcome"]} == decided:
            opposite.append(row)
    summary = {
        "corpus_sha256": fingerprint,
        "before_binary_sha256": before["summary"]["binary_sha256"],
        "after_binary_sha256": after["summary"]["binary_sha256"],
        "same_frozen_corpus": True, "pair_count": len(corpus["pairs"]),
        "statement_count": len(expected), "classifications": counts,
        "by_family": by_family, "newly_decided_statements": len(upgrades),
        "lost_decisions": len(losses), "opposite_decisions": len(opposite),
        "pair_issues": len(issues), "unjustified_warnings": len(warnings),
        "passed": not (losses or opposite or issues or warnings),
        "limit": "Agreement is a regression observation, not an independent proof of an infinite-domain theorem.",
    }
    write_json(out / "summary.json", summary)
    write_json(out / "changed_pairs.json", changes)
    write_json(out / "remaining_gaps.json", gaps)
    write_json(out / "newly_decided.json", upgrades)
    write_json(out / "issues.json", {"lost_decisions": losses, "opposite_decisions": opposite,
                                    "pair_issues": issues, "unjustified_warnings": warnings})
    lines = ["# Equivalent-form comparison", "", "The same frozen corpus was used on both executables.", "",
             f"Corpus SHA-256: `{fingerprint}`.", "",
             "| Family | Opposite before | Opposite after | Gaps before | Gaps after |",
             "|---|---:|---:|---:|---:|"]
    for family, values in by_family.items():
        a, b = values["before"], values["after"]
        lines.append(f"| {family} | {a['BUG_OPPOSITE_DECIDED']} | {b['BUG_OPPOSITE_DECIDED']} | "
                     f"{a['GAP_DECIDED_OPEN']} | {b['GAP_DECIDED_OPEN']} |")
    lines += ["", f"Newly decided statements: **{len(upgrades)}**. Lost decisions: **{len(losses)}**. "
              f"Opposite decisions: **{len(opposite)}**.", "", "## Remaining gaps", ""]
    for gap in gaps:
        lines += [f"### {gap['id']} — {gap['family']}", "", "```tex", gap["left"], gap["right"], "```", ""]
    if not gaps:
        lines += ["No decided/open gap remains in this frozen sample.", ""]
    lines += ["## Scope of the result", "", summary["limit"], "",
              "The JSON files contain every changed pair, newly decided statement, loss and process issue.", ""]
    (out / "report.md").write_text("\n".join(lines))
    print(json.dumps(summary, indent=2))
    return int(not summary["passed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    g = commands.add_parser("generate", help="Create a frozen corpus; no engine is invoked.")
    g.add_argument("--all-tex", type=Path, required=True)
    g.add_argument("--output", type=Path, required=True)
    g.add_argument("--seed", type=int, default=5971)
    g.add_argument("--per-family", type=int, default=32)
    g.add_argument("--random-per-family", type=int, default=32)
    r = commands.add_parser("run", help="Run exactly the previously frozen corpus.")
    r.add_argument("--corpus", type=Path, required=True)
    r.add_argument("--binary", type=Path, required=True)
    r.add_argument("--output", type=Path, required=True)
    r.add_argument("--jobs", type=int, default=2)
    r.add_argument("--timeout", type=float, default=8)
    v = commands.add_parser("validate", help="Check the frozen pair constructions independently on exact finite universes.")
    v.add_argument("--corpus", type=Path, required=True)
    v.add_argument("--output", type=Path, required=True)
    c = commands.add_parser("compare", help="Compare two runs on the exact same frozen corpus.")
    c.add_argument("--corpus", type=Path, required=True)
    c.add_argument("--before", type=Path, required=True)
    c.add_argument("--after", type=Path, required=True)
    c.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return {"generate": generate, "validate": validate_corpus, "run": run, "compare": compare}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
