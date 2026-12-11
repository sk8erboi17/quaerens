# Instructions: how to write the input and how to use the engine

This document specifies the input of mathresearcher (Quaerens): what to
write, in which notation, and what to expect back.

One principle governs it: **the statement is given already formalized**.
Every letter is quantified (`\forall`, `\exists`) or declared by a
hypothesis. The set each letter ranges over is written (`\mathbb{N}`,
`\mathbb{Z}`, `\mathbb{R}`, ...). What is asked is inside the formula, not in
the words around it. The program reads no prose: an exercise written in
words, from a book or a photo, is formalized by whoever transcribes it
(section 6), and then the program reads it without guessing.

The verdict next to each example is the one the program gives today. Several
thousand more statements, true and false, are in `quaerens/tests/all.tex`, one
section per field. They are the most complete reference.

The program's messages are in English, and this document quotes them as
printed.

---

## 1. Building

You need a C compiler (GCC or Clang) and nothing else.

```sh
cc -std=c11 -O2 -o mathresearcher quaerens/main.c   # both engines: Quaerens Math, and Quaerens CS with --cs (main.c includes checker.c)
cc -std=c11 -O2 -o checker quaerens/checker.c       # the independent checker, on its own
```

Only the PDF document needs a LaTeX compiler (`tectonic` or `pdflatex`).
Without one, the `.tex` file is still written.

## 2. Using the program

```sh
./mathresearcher exercises.tex                                   # one verdict per statement
./mathresearcher --proofs results.pdf exercises.tex              # also the document with proofs and plots
./mathresearcher --svg figures.svg --proofs results.pdf exercises.tex  # the same figures in SVG and PDF
./mathresearcher --full-proofs results.pdf exercises.tex         # the document with the full record of steps
./mathresearcher --plain-proofs results.pdf exercises.tex        # the document with the proofs only, no explanations
./mathresearcher --certificates certificates.cert exercises.tex  # also writes the accepted certificates
./mathresearcher                                                 # a single statement, read from stdin
./checker certificates.cert                                      # re-checks the certificates without the engine
./mathresearcher --cs programs.tex                               # one verdict per Hoare triple (section 5.12)
./mathresearcher --cs --svg runs.svg --proofs programs.pdf programs.tex  # exact counterexample executions
./mathresearcher --cs --certificates programs.cert programs.tex  # also the certificates of the verification conditions
./mathresearcher --graph-json graph.jsonl exercises.tex          # also the semantic graph of each statement (section 9)
./mathresearcher --cs --graph-json programs.jsonl programs.tex   # also the graph of each triple (section 9)
./mathresearcher --at "x = -3/5, y = 1" exercises.tex            # no proof: each statement at those values
./mathresearcher --search-measures m.jsonl exercises.tex         # also the verdict and the work of each statement, as JSON lines
./mathresearcher --method signs exercises.tex                    # each statement to one method alone, through its contract
./mathresearcher --composition B exercises.tex                   # the search in depth after the dispatch (A: none, D: the default)
./mathresearcher --cs --at "x = 1, y = 0" programs.tex           # no proof: each triple run from that input
```

For a single certificate, an external caller can also specify the theorem
it expects. For example, the following verifies the original item and its
Boolean answer together.

```sh
./checker --expect '\displaystyle 0.1\overline{6}=\frac{1}{6}' true item.cert
```

Pass the exact source bytes recorded for the item, including any
`\displaystyle`. For a proposition the result is `true` or `false`.
For a value request supply the exact written answer. The checker verifies
the proof and compares the source and result of its outer conclusion.
For a `dag` it compares the selected goal. A different valid certificate,
a reversed verdict or an additional certificate fails this check.
Formats that certify only an internal term return `CANNOT CHECK` in this
mode. The ordinary stream check still verifies their documented theorem.

- **Options** go **before** the files, each followed by its value. Give
  only one kind of document (`--proofs`, `--full-proofs` or
  `--plain-proofs`). Several files can follow, and each one gets its own
  summary line.
- **From stdin** you type only the formula, on one line, without `\item` or
  `$...$`. For example: `\forall n \in \mathbb{N}\ (2^{n} \ge n + 1)`. The
  program prints the verdict and the proof.
- **The document**: if the name ends in `.pdf`, the program writes the
  `.tex` with the same name and compiles it. The plots are in a second PDF,
  `<name>-plots.pdf`, which the document includes. None of these files, and
  not the certificate file, may be one of the input files: the program
  refuses before writing anything (`--plain-proofs exercises.pdf
  exercises.tex` would overwrite the input). Only the name is compared, up to
  a leading `./`; the same file reached by another path is not recognised.
  In a worked induction, different rational forms of the two successor
  expressions can be joined by an extra rewrite. The engine reads back
  the displayed arithmetic and the checker verifies the resulting equality
  and the nonzero denominators on the stated integer range. The statement
  verdict and certificate are the same in worked and plain modes.
- **Figure export**: `--svg figures.svg` saves the available figures in
  a single SVG, stacked in exercise order. Use it alone or together with
  a proof document. Quaerens draws both the SVG and the PDF pages with its
  own C plot library. If no figure is available, the SVG is empty. The
  plots keep the mathematical verdict and certificates unchanged. See
  [figure coverage](docs/FIGURE_COVERAGE.md) for the subjects and evidence
  currently illustrated.
- **Counterexample figures in Quaerens CS**: the execution table shows the
  actual input, recorded changes and the event that breaks the Hoare
  triple's promise. Quaerens draws the table after replaying the concrete
  counterexample. Labels that exceed a column are abbreviated with
  an ellipsis. Use `--full-proofs` for all steps of long runs.
  `--plain-proofs` omits the execution table and worked trace.
- **Exit code**: 0 only if every statement is `PROVED` or `SOLVED`,
  otherwise 1. A false statement also gives 1. `checker`
  exits with 0 only if it accepts every certificate in the file.
- **At given values** (`--at`): the program proves nothing. It reads each
  statement and computes whether it holds at the values given to its
  letters. See below.
- **One method alone** (`--method NAME`): each item goes to one method
  through its contract, without the dispatch and without the compositional
  search. `NAME` is `signs` (sign tables, chapter 18), `integral` (chapter
  30), `spectral` (chapters 143 and 148), `sequence` (chapters 29 and 56) or
  `methods` (the whole dispatch). A request asks for the solutions, a term
  without a comparison (an integral, a limit, a spectrum) for its value,
  anything else for a proof or a refutation. The verdict says what the
  method gave and whether it is a fact the composition can use; a
  certificate is reported only if the checker accepts it.
- **Configurations of the search** (`--composition A|B|C|D`): what happens
  after the dispatch when no single method decides a statement. `A` stops
  there; without `--search-work`, `B` runs the compositional search in depth,
  in two rounds. With an explicit `--search-work` allowance, `B` uses the
  AND-OR scheduler instead, regardless of the order of those two options. `C`
  runs the AND-OR search, best first, without rounds: it shares
  the subgoals that are the same up to the names of their letters, closes a
  subgoal with a fact already proved under fewer hypotheses, and goes as deep
  as its budget allows. `D` (the default) is `C` with the strategies of
  the proof planner: the comparison by monotonicity, which proves
  `\int_{0}^{1} e^{-x^{2}} \, dx \le \int_{0}^{1} e^{-x^{4}} \, dx` from
  the comparison of the integrands on the interval, and
  `\forall n \in \mathbb{N}\ (\sum_{k=1}^{n} e^{-k^{2}} \le \sum_{k=1}^{n} e^{-k})`
  from the comparison of the terms; and the integer witness, which proves
  `\exists n \in \mathbb{N}\ (\sum_{k=1}^{n} \frac{1}{k} > 2)` from the
  computation at `n = 4`. Integer candidates are generated one at a time
  within the work budget, with no fixed attempt count or cutoff at 1000.
  A domain with a minimum is visited from that minimum upwards; all integers
  are visited in the fair order `0, 1, -1, 2, -2, ...`. The planner alternates
  generation with work on existing candidate obligations. Each candidate is
  a signed machine integer; exhausting that representation or the budget
  leaves the existence undecided. Every result of `B`, `C` and `D` is a
  composed certificate that the checker accepts; none ever turns a stop for
  the budget into a verdict.
- **Measures** (`--search-measures FILE`): one JSON line per input file and
  per statement, with the verdict and its cost in work units, dispatches,
  goals, method calls and proof steps (schema `quaerens-search-measures`,
  version 1). The same input gives the same file, byte for byte.
- **Budgets**: options that take a positive number. They are rarely needed.

  | Option | What it controls | Default |
  |---|---|---|
  | `--memory-budget BYTES` | byte allowance for the term arena and for each algebra workspace (Math and CS) | 256 MiB arena and 128 MiB algebra workspace |
  | `--checker-work N` | independent verification work passed to the certificate checker (Math and CS) | derived from the model-step allowance |
  | `--search-work N` | shared cooperative work allowance for each statement, including nested method search | legacy per-method defaults unless supplied |
  | `--model-work N` | work of the finite-model search (SAT) | 20,000,000 operations |
  | `--model-memory BYTES` | memory of that search | 128 MiB |
  | `--model-steps N` | re-evaluating a statement on a model that was found | 40,000,000 elements |
  | `--verification-work N` | numerical re-check of the proofs | 20,000,000 visits |
  | `--saturation-work N`, `--saturation-memory BYTES` | proofs by saturation | |
  | `--instance-work N` | proofs by instances on arbitrary sets | 5,000,000,000 steps |
  | `--telescoping-work N` | search for a creative telescoping relation (sums whose term depends on `n`) | 4,000,000,000 operations |
  | `--composition-work N` | the compositional search of one statement (configurations `B`, `C` and `D`), in work units of the engine, method calls included | 16,000,000 units |
  | `--stack-budget BYTES` | reading depth (nested parentheses) | 4 MiB |

  Exhaustion alone never proves falsity or nonexistence. An unfinished goal
  is reported as `NOT PROVED` with the exhausted resource named, while a previously established conclusion is preserved.
  When the compositional search stops at its budget, the reason says so.
  Independently certified partial results do not become complete proofs or
  solutions of unfinished goals. A larger budget permits additional search and computation;
  every result still has to satisfy the same independent verification rules. On a statement about arbitrary sets (5.8) that no search decides, the search by saturation and
  the search for finite models run a second time, with ten times their budgets.
  The elapsed time depends on the statement, configured budgets and hardware.

### 2.1 Deciding a statement at given values: `--at`

`--at` checks a counterexample proposed from outside the engine: a value is
a counterexample only if the statement is false there. The value of the
option is an assignment, `letter = value` separated by commas, with an
integer or a fraction `p/q` (a leading `-` if negative) for each letter,
and spaces where you like: `x = -3/5, y = 1`, `n = 3`. It is the form in
which the engine writes its own counterexamples, so a printed
counterexample can be given back.

```sh
./mathresearcher --at "x = 6" exercises.tex
```
```
   1. FALSE AT x = 6
   2. TRUE AT x = 6
   3. UNDECIDED AT x = 6: the quantified letter y has no value
Summary: 3 statements, 1 true, 1 false, 1 undecided at x = 6.
```

- **The statement** must begin with universal quantifiers, one group or
  several (`\forall n \in \mathbb{N}_{0}\ \forall x, y \in \mathbb{Z}\ \ldots`),
  that bind exactly the letters of the assignment, each once; no other
  letter may be free. Each value must belong to the set of its letter
  (`\mathbb{N}` starts at 1, `\mathbb{N}_{0}` at 0, removed points are
  excluded). A value outside its set gives `UNDECIDED`, never `FALSE`: the
  statement says nothing there.
- **What is computed.** The rest of the statement, with the values in
  place of the letters. Each comparison is computed exactly; where a value
  is not rational (a root, a logarithm, `2^{x}` at `x = \frac{1}{2}`,
  `\pi`) it is decided by intervals with a guaranteed error, and only when
  the sign is certain. Divisibility, congruences and membership are computed
  with the numbers. A comparison where a side has no value (a zero
  denominator, an even root of a negative number, the logarithm of a number
  that is not positive) does not hold, `\ne` included, as in section 7: so
  `\forall x \in \mathbb{R}\ (\frac{1}{x} \ne 0)` is `FALSE AT x = 0`.
- **Unknown parts.** What cannot be computed (a quantifier inside the
  statement, a sign the intervals cannot separate) is unknown, and the
  connectives follow three-valued logic: "false and unknown" is false,
  "true or unknown" is true, anything else with an unknown part stays
  unknown. The answer is `UNDECIDED` with the reason.
- `FALSE AT` is given only when the statement surely fails at those values.
  Requests `\{x \in \ldots \mid \ldots\}`, statements on sets,
  matrices, maps, and statements without quantifiers in front are
  `UNDECIDED`.
- `--at` writes no document, certificates or graph: asking for them with it
  is an error. **Exit code**: 0 if every statement is `TRUE AT` or
  `FALSE AT`, otherwise 1.

`mathresearcher --cs --at` runs each triple from the input given, with exact
integers, without verification conditions (section 5.12). The input gives
an integer to every input letter of the triple, once, and to no other
letter (the form of the input that a `FALSE` verdict writes):

```
   1. FALSE AT x = 1, y = 0: the run ends with x = 1, y = 2, where the postcondition fails
   2. NOT REFUTED AT x = 1, y = 0
   3. UNDECIDED AT x = 1: the input must give an integer to every input letter of the triple, once, and to no other letter; or the item is a request
Summary: 3 triples, 1 false, 1 not refuted, 1 undecided at x = 1, y = 0.
```

- `FALSE AT`: the run from that input ends where the postcondition is
  false, fails an assertion, takes a letter out of its set or divides by
  zero.
- `NOT REFUTED AT`: the run keeps the promise, or the precondition is false
  at that input (the triple then promises nothing), or the run exceeds its
  step bound: a run that is too long proves nothing, since it might end
  later.
- `UNDECIDED AT`: the triple or the input cannot be read, or the item is a
  request. It writes no certificates or graph; it exits with 0 if every
  triple is `FALSE AT` or `NOT REFUTED AT`.

## 3. The input file

The input is a LaTeX document, or just a fragment of one, containing a list.
Each `\item` is one statement. It starts with the formula in display style,
written in one of two forms.

```latex
\begin{enumerate}
\item $\displaystyle \forall n \in \mathbb{N}\ (2^{n} \ge n + 1)$
\item \[ \{x \in \mathbb{R} \mid x^{2} - 1 > 0\} \]
\end{enumerate}
```

Rules:

1. **One formula per `\item`**, right after `\item`. Spaces and `%`
   comments may come first. An `\item` that starts with text, or with
   `$...$` without `\displaystyle`, is not read: the answer is
   `UNSUPPORTED`. The only exception is a formula that starts with the sign
   of a derivative, such as `$\frac{d}{dx} x^{2} = 2x$`.
2. **Nothing after the formula**, except spaces, `%` comments and a final
   period. Any other text makes the answer `UNSUPPORTED`. Conditions go
   inside the formula, as the premise of an `\implies` or as the set of a
   quantifier (section 6).
3. **No `\item` outside the list.** The reader takes everything after an
   `\item` as a statement. `%` comments are ignored.
4. **LaTeX syntax only.** Do not use Unicode characters such as `ℕ`, `≤`
   or `∀`. A statement that has them is `UNSUPPORTED`, with the LaTeX
   command for each in the reason (section 7, correction hints).
5. **Function studies** label each item with its section, for example
   `\item[Positivity] $\displaystyle \{x \in \mathbb{R} \mid x^{2} - 1 > 0\}$`.
   The labels are the structure of the document, not mathematics. The
   document puts them in this order: `Domain`, `Symmetries`,
   `Intersections with the axes`, `Positivity`, `Negativity`, `Zeros`,
   `Limits and continuity`, `Asymptotes`, `First derivative`,
   `Second derivative`. The program adds the final graph itself.

## 4. The formal notation

### 4.1 Sets of numbers

| Written | Set |
|---|---|
| `\mathbb{N}` | natural numbers **from 1**: 1, 2, 3, ... |
| `\mathbb{N}_{0}` | natural numbers from 0 |
| `\mathbb{Z}` | integers |
| `\mathbb{Q}`, `\mathbb{Q}^{+}` | rationals, positive rationals |
| `\mathbb{R}`, `\mathbb{R}^{+}` | reals, positive reals |
| `A \setminus \{a, b\}` | `A` without the numbers `a` and `b` (can be repeated) |

So `\mathbb{N} \setminus \{1\}` is the integers from 2 on, and
`\mathbb{Z} \setminus \{0\}` the nonzero integers.

Intervals of real numbers can also be the domain immediately after quantified
letters or in a solution-set head. Use `[p,q]`, `(p,q)`, `[p,q)` or `(p,q]`,
with optional `\left` and `\right`. Unbounded sides use `-\infty` or
`+\infty` and must be open. Endpoints may be written numbers, including
`\pi`, `e` and positive real roots of nonnegative integer constants, or
arithmetic expressions in outer quantified letters with constant positive
integer divisors. A letter cannot occur in its own domain. An interval
with reversed endpoints is empty. Ordered pairs in relations are unchanged.

The reader preserves the interval and rewrites a universal domain as an
implication from its bounds, an existential domain as a conjunction with
its bounds, and a solution-set domain as additional conditions on the
unknown. The certificates check the resulting real-number formula. For
`--at`, a supplied point outside the declared interval is undecided.

### 4.2 Quantifiers and connectives

| Written | Meaning |
|---|---|
| `\forall x \in A\ P` | for every `x` in `A`, `P` |
| `\exists x \in A\ P` | there is an `x` in `A` with `P` |
| `\exists! x \in A\ P` | there is exactly one `x` in `A` with `P` |
| `\forall x, y \in A\ P` | several letters over the same set |
| `\lnot P` (or `\neg`) | not `P` |
| `P \land Q` (or `\wedge`) | `P` and `Q` |
| `P \lor Q` (or `\vee`) | `P` or `Q` |
| `P \implies Q` (or `\Rightarrow`) | if `P` then `Q` |
| `P \iff Q` (or `\Leftrightarrow`) | `P` if and only if `Q` |

Precedence, from weakest to strongest: `\iff`, then `\implies` (which groups
to the right), then `\lor`, then `\land`, then `\lnot` and the quantifiers.

A quantifier binds **what immediately follows it**, so put its body in
parentheses: `\forall x \in A\ (P \lor Q)`. The `\ ` after the set is only a
space, but it makes the formula readable.

Do not write `\nexists`; write `\lnot \exists` instead. Do not use `\to` as
implication: `\to` is only the arrow of a map, as in `f \colon A \to B`.

### 4.3 Comparisons and conditions

| Written | Meaning |
|---|---|
| `=`, `\neq` (or `\ne`) | equal, not equal |
| `<`, `>`, `\le`, `\ge` (or `\leq`, `\geq`) | order; comparisons can be chained, as in `0 < x < 1` |
| `a \mid b`, `a \nmid b` | `a` divides `b`, `a` does not divide `b` |
| `a \equiv b \pmod{m}` | `a` and `b` have the same remainder modulo `m` |
| `x \in A`, `x \notin A` | membership in a set of numbers |
| `\begin{cases} P \\ Q \end{cases}` | a system: `P` and `Q` together |

### 4.4 Expressions

The reader accepts:

- integers and fractions (`\frac{a}{b}`), letters, `+` and `-`. An integer
  may have any number of digits up to 1,152: the computations are exact,
  with integers up to 4,096 bits in the program and 8,192 bits in
  `checker`. Beyond them the verdict is `NOT PROVED`, with the reason
  `numbers too large for exact computation (resource limit: arithmetic
  width)` (section 7), never a rounded result. An integer beyond 64 bits is
  read in blocks of 18 digits, `b_0 10^{18} + b_1`; the elimination of
  Fourier and Motzkin computes with it as with any other number, and the
  certificates write it with its digits (`x > 10^{20}`, `2x \ge 2^{65}`);
  the sign table and the rule of the parameter compute with the integers of
  the machine, and leave such a statement to the elimination. Where a small integer is
  expected (an index, the size of a set, an exponent of a set) at most 18
  digits are read;
- products, by juxtaposition (`2x`) or with `\cdot` or `\times`. Two
  numbers are never juxtaposed: `1 2` and `1\,2` read as 12, or as a cycle
  of a permutation (section 5.13), and `3\frac{1}{2}` reads as the mixed number
  3 + 1/2, so all three are refused; write `1 \cdot 2`, `3 \cdot
  \frac{1}{2}` or `3 + \frac{1}{2}`. After a power a number is a factor
  again: `2^{3} 3^{2}` is 72;
- powers `a^{b}`, roots `\sqrt{x}` and `\sqrt[n]{x}`, and absolute value
  `|x|` or `\left|x\right|`;
- factorials `n!`, binomials `\binom{n}{k}`, Fibonacci numbers `F_{n}` and
  harmonic numbers `H_{n}`;
- the greatest common divisor `\gcd(a, b)` and the least common multiple
  `\operatorname{lcm}(a, b)`, always with two arguments in parentheses
  (`\lcm` is not a LaTeX command);
- on integers, the quotient `a \operatorname{div} b` and the remainder
  `a \bmod b` of Euclidean division, as in Dafny: for `b \ne 0`,
  `a = b (a \operatorname{div} b) + a \bmod b` with
  `0 \le a \bmod b < |b|`, so `-7 \operatorname{div} 2 = -4` and
  `-7 \bmod 2 = 1` once the sign is inside parentheses; for `b = 0`, the
  convention `a \operatorname{div} 0 = 0` and `a \bmod 0 = a`. They bind
  like `\cdot`, from the left, and a sign in front applies to the whole
  term: `-7 \bmod 2` is `-(7 \bmod 2) = -1`, the remainder of `-7` is
  `(-7) \bmod 2`. `a \operatorname{xor} b` is the bitwise exclusive or in
  two's complement with infinitely many sign bits (`-1 \operatorname{xor} 5
  = -6`); it binds less than everything and only between factors, so next
  to it sums, products and signs need parentheses:
  `(x + 1) \operatorname{xor} y`. `\oplus` is not the exclusive or: it is
  a declared operation of a structure (5.8);
- sums `\sum_{k=1}^{n}` and products `\prod_{k=1}^{n}`;
- the constants `\pi` and `e`;
- the functions `\sin`, `\cos`, `\tan`, `\cot`, `\arcsin`, `\arccos`,
  `\arctan`, `\arccot`, `\ln` (natural logarithm) and `\log_{b}` (base `b`);
- the closed arithmetic operators `\lceil u \rceil`, `\operatorname{floor}`,
  `\operatorname{ceil}`, `\operatorname{frac}`, `\min`, `\max`,
  `\operatorname{sgn}`, `\operatorname{round}`, the percentage `\%`,
  decimals without the leading zero (`.5`) and repeating decimals
  (`0.\overline{3}`): their exact meaning is in "Exact arithmetic
  foundations" below. With letters they are not decided (`UNSUPPORTED`);
- the integer part `\lfloor u \rfloor` (or `\left\lfloor u \right\rfloor`),
  and a function by cases, `\begin{cases} value & condition \\ value &
  condition \end{cases}`, with each condition an interval of one letter,
  `x < c`, `c \le x`, `c \le x < d`: they are handled only in an integral,
  by pieces (section 5.5). Of the environments only `cases` is an
  expression.

Note: `\log` without a base is base 10.

Parentheses `( )`, `\left( \right)` and `\{ \}` can be used freely for
grouping. A parenthesis around a whole comparison, or around a logical
combination of comparisons, groups formulas, also around the whole
statement and nested: `(2 = 2)`, `\left(2 = 2\right)` and `((2 = 2))` are
`2 = 2`, for every reader (rule 21c). The parentheses of a term stay a term:
`(1 + 1)^{2} = 4`, the interval of `\forall x \in (0, 1)`.

A product is written with `\cdot`, `\times` or the factors side by side
(`2 \cdot 16`, `2 \times 16`, `2(16)`, `x y`). The sign `*` is not a
product: `2*16` and `x*y` are refused with "the sign * is not a product:
write \cdot, \times or the factors side by side (2 \cdot 16, 2(16), x y)".
`\ast` is the symbol of an operation of a structure, and outside the premise
that declares it, `\ast \colon S \times S \to S` (section 5.8), it is refused
too: "\ast is an operation of a structure and is not declared here". A
starred name such as `R^{*}` is a superscript and stays legal (rule 9m).

### 4.5 Equivalent writings

Before any method runs, Quaerens checks the shape of the whole statement:
parentheses and braces that balance, every quantifier followed by its
letters, a set and a body, and nothing after the statement. A statement that
fails gets `UNSUPPORTED`, with the place of the problem, for instance "the
parentheses do not balance: one ')' too many (character 146, near ')')".

A well-formed statement is then brought to a canonical form, by steps that
keep its meaning:

- `\neg` and `\lnot` are the same negation, and a double negation is
  removed;
- a negation moves inside the connectives (De Morgan) and the quantifiers:
  `\lnot \exists x \in S\ P` becomes `\forall x \in S\ \lnot P`, and
  `\lnot \forall x \in S\ P` becomes `\exists x \in S\ \lnot P`;
- adjacent quantifiers of the same kind over the same set become one block:
  `\forall x \in \mathbb{Q}\ \forall y \in \mathbb{Q}` becomes
  `\forall x, y \in \mathbb{Q}`;
- the absolute value of an affine expression becomes its two cases, under
  `\forall` and under `\exists`;
- a letter with the hypothesis `\rho > 0` and a letter over `\mathbb{R}^{+}`
  at the same place of the prefix are the same;
- an interval domain becomes a condition on its letter, with each endpoint
  included or excluded as written.

The set of every letter and the order of the quantifiers never change. The
method decides the canonical form, and the proof shows both forms and each
step (section 7). Each statement below gets the verdict written next to it,
with a checked certificate:

```latex
\forall n \in \mathbb{Z}\ \neg \exists c \in \mathbb{Z}\ (n < c \land c < n + 1)   % proved
\forall r,s \in \mathbb{R}\ ((r > 0 \land s > 0) \implies \exists t \in \mathbb{R}\ (0 < |t| \land |t| < r \land |t| < s))   % proved
\forall a,b \in \mathbb{R}\ (a<b \implies \exists c \in (a,b)\ (c=c))   % proved
\forall a,b \in \mathbb{R}\ (a<b \implies \exists c \in \mathbb{R}\ (a<c \land c<b))   % proved: between two reals there is a third
\forall a,b \in \mathbb{Z}\ (a<b \implies \exists c \in \mathbb{Z}\ (a<c \land c<b))   % false: a = 0, b = 1
\neg \forall a,b \in \mathbb{Z}\ (a<b \implies \exists c \in \mathbb{Z}\ (a<c \land c<b))   % proved: witness a = 0, b = 1
```

What the canonical form does not change:

- **The order of the quantifiers.** A radius chosen after the parameter is
  not a radius chosen before it:

  ```latex
  \forall a \in \mathbb{R}\ \exists r \in \mathbb{R}^{+}\ (r>a)   % proved
  \forall a \in \mathbb{R}\ \exists r \in \mathbb{R}\ (r>0 \land r>a)   % proved
  \exists r \in \mathbb{R}^{+}\ \forall a \in \mathbb{R}\ (r>a)   % false
  ```
- **The place of a guard,** when the domain of an existential letter may be
  empty, as `(0, x)` is for `x \le 0`:

  ```latex
  \forall x \in \mathbb{R}\ (x>0 \implies \exists y \in (0,x)\ (y=y))   % proved
  \forall x \in \mathbb{R}\ \exists y \in (0,x)\ (x>0 \implies y=y)   % false: x = 0
  ```
- **A positive radius already in the prefix** can be the radius of a
  hypothesis on a neighbourhood: the proof chooses that radius; a universal
  letter never becomes an existential one.

  ```latex
  \forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c,L,\rho \in \mathbb{R}\ (((\lim_{x \to c} f(x)=L) \land (\rho>0) \land (\forall x \in \mathbb{R}\ (|x-c|<\rho \implies f(x)\ge0))) \implies L\ge0)   % proved
  \forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c,L \in \mathbb{R}\ \forall \rho \in \mathbb{R}^{+}\ (((\lim_{x \to c} f(x)=L) \land (\forall x \in \mathbb{R}\ (|x-c|<\rho \implies f(x)\ge0))) \implies L\ge0)   % proved
  ```
- **Full and punctured neighbourhoods.** `0 < |x - c|` excludes the centre,
  and the canonical form never adds or removes it:

  ```latex
  \forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c,L \in \mathbb{R}\ (((\lim_{x \to c} f(x)=L) \land (\exists r \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (|x-c|<r \implies f(x)\ge0))) \implies f(c)\ge0)   % proved
  \forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c,L \in \mathbb{R}\ (((\lim_{x \to c} f(x)=L) \land (\exists r \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ ((0<|x-c| \land |x-c|<r) \implies f(x)\ge0))) \implies f(c)\ge0)   % false
  ```
- **Undefined terms.** A negated comparison becomes the opposite comparison
  only when both sides are defined everywhere in their domains; a division
  by a letter can be undefined:

  ```latex
  \forall x \in \mathbb{R}\ (x=0 \implies \lnot (1/x<0))   % proved
  \forall x \in \mathbb{R}\ (x=0 \implies 1/x\ge0)   % false: x = 0
  ```

An integer exponent of zero, including `^{-0}`, gives one wherever its base
has a value. A zero of the base is allowed. For real `a` and `b`,
`(\sin(a+b))^{-0}` is defined everywhere, and `(\tan(a+b))^{-0}` is defined
exactly where `\cos(a+b)\ne0`.

## 5. Forms, by kind of exercise

Each line below is one statement, to be put in an `\item` as in section 3.

### 5.1 Induction on an integer

```latex
\forall n \in \mathbb{N}\ \left(\sum_{k=1}^{n} k = \frac{n(n+1)}{2}\right)       % proved, with a certificate
\forall n \in \mathbb{N}_{0}\ \left(\sum_{k=0}^{n} 2^{k} = 2^{n+1} - 1\right)     % base case n = 0
\forall n \in \mathbb{N}\ (n \ge 5 \implies 2^{n} > n^{2})                        % base case n = 5
\forall n \in \mathbb{Z}\ (n > 4 \implies 2^{n} > n^{2})                          % the same, over the integers
\forall n \in \mathbb{N}\ (n^{2} \ge 9 \implies 2^{n} > n^{2} - 5)                % premise solved: base case n = 3
\forall n \in \mathbb{N} \setminus \{1\}\ \left(\prod_{k=2}^{n} \left(1 - \frac{1}{k}\right) = \frac{1}{n}\right)
\forall n \in \mathbb{N}\ (2^{n} \ge n + 1) \land \forall n \in \mathbb{N}\ (n! \ge 1)  % two statements, one at a time
\forall n \in \mathbb{N}\ (2^{n} \ge n + 1 \land n! \ge 1)                         % the same, with one quantifier
\forall n \in \mathbb{N}\ (F_{n} F_{n+2} - F_{n+1}^{2} = (-1)^{n+1})              % Cassini's identity, with a certificate
\forall n \in \mathbb{N}\ \left(\sum_{k=0}^{n} \binom{n}{k}^{2} = \binom{2n}{n}\right)  % n in the term: creative telescoping
```

Some statements are proved by induction (rule 18n-2). They have this
shape:

- a `\forall n` over a set of integers that has a smallest element, or a
  premise that bounds `n` from below;
- followed by **a single comparison** (`=`, `<`, `\le`, `>`, `\ge`) that
  uses `n`.

The premise is written before an `\implies`. It is a condition on `n` alone,
made of comparisons between polynomials with integer coefficients, joined by
`\land`, `\lor` or `\lnot`: `n \ge 5`, `n > 4`, `n^{2} \ge 9`,
`n \ge 2 \land n^{2} > 10`. Its integer solutions in the set must be all the
integers from some point on; the program finds that point by an exact
count, and it is the base case.

**Finite cases and a tail (18n-4, 18n-5).** The guard may also have finitely
many integer solutions, or a finite part followed by a right-infinite tail.
For one integer variable with no free parameters, the engine uses the root
bound of the guard's integer polynomials and evaluates the finite cases with
exact rational arithmetic. An infinite right tail needs a checked induction.
A biconditional checks the finite region and the appropriate direction on
the tail. For example:

```latex
\forall n \in \mathbb{N}_{0}\ (2 \le n \le 4 \implies 2^{n} \le n^{2})
\forall n \in \mathbb{N}_{0}\ (2^{n} > n^{2} \iff n = 0 \lor n = 1 \lor n \ge 5)
\{n \in \mathbb{N}_{0} \mid 2^{n} > n^{2}\}
```

The first two are PROVED with an independent `integer-cases` certificate;
the third is SOLVED with `n = 0 \lor n = 1 \lor n \ge 5` after reading back
and certifying the equivalence. A wrong finite case gives FALSE with its
integer witness. The new method handles polynomial guards with comparisons
and Boolean connectives, and exact rational expressions with arithmetic,
integer powers and factorials in the finite region. Removed points, left
infinite tails in Z, unsupported expressions and work beyond the bound
are not established by this method. The solution search for N and N0 uses
33 initial values to propose an answer; this is never its proof. A failed
verification leaves the solution undecided.

**Integers where a term has no value (18p-261).** A universal statement over
`\mathbb{N}`, `\mathbb{N}_{0}` or `\mathbb{Z}` whose condition divides by a
polynomial in the letter is false at an integer of the set where that
divisor vanishes, if the condition is false there with the convention of
section 4.5 (a comparison with an undefined operand is false). The engine
looks for the integer zeros of every divisor within Cauchy's root bound,
also far from 0:

```latex
\forall n \in \mathbb{N}\ \left(\frac{n - 50}{n - 50} = 1\right)                 % false: n = 50
\forall n \in \mathbb{N}\ \left(n \neq 50 \implies \frac{n - 50}{n - 50} = 1\right)   % proved
\forall n \in \mathbb{N}\ \left(\lnot\left(\frac{1}{n - 7} = 0\right)\right)        % true: at n = 7 the comparison is false
\forall n \in \mathbb{Z}\ \left((n - 50)^{0} = 1\right)                         % proved: at n = 50, 0^{0} = 1
\forall n \in \mathbb{Z}\ \left(\left(\frac{1}{n - 50}\right)^{0} = 1\right)       % false: n = 50
```

A zero power of a defined base is `1`, also `0^{0}`, as everywhere else in
the program: only a negative power of `0`, or a divisor inside the base,
has no value.

The counterexample has an `integer-cases` certificate (`fails 50`), and the
checker recomputes the condition with the same convention (rule 20m-1 of
`checker.c`). The rule only refutes: where no divisor vanishes in the set,
the other rules decide. The notation for equality of
sets defined by comprehension has not changed.

Inequalities carry a certificate when the inductive step is made of
polynomials in `n` (rule 25d, section 15b of `checker.c`): `n! \ge 2^{n-1}`,
`2^{n} \ge n^{3}` from `n = 10`, `\sum_{k=1}^{n} \frac{1}{k^{2}} \le 2 - \frac{1}{n}`.
With a square root in the step, as in
`\sum_{k=1}^{n} \frac{1}{\sqrt{k}} \ge \sqrt{n}`, the statement is proved and
the verdict says why the certificate is missing.

A false statement gets `FALSE` with a counterexample:
`\forall n \in \mathbb{N}\ (2^{n} > n^{2})` gives
`FALSE: does not hold for n = 2`.

**Other letters.** A letter that no quantifier and no index binds is a
parameter, and the statement must hold for every value of it, where both
sides are defined. The letter of a derivative sign is the variable of the
function. A premise may also state hypotheses on the parameters, joined by
`\land`:

```latex
\forall n \in \mathbb{N}\ \left(\sum_{k=1}^{n} \sin(k x) = \frac{\sin\frac{n x}{2} \sin\frac{(n+1) x}{2}}{\sin\frac{x}{2}}\right)
\forall n \in \mathbb{N}\ \left(a \neq 1 \implies \sum_{k=1}^{n} a^{k} = \frac{a^{n+1} - a}{a - 1}\right)
\forall n \in \mathbb{N}_{0}\ \left(\frac{d^{n}}{dx^{n}} e^{2x} = 2^{n} e^{2x}\right)
```

A premise mixes no conditions: each one is either on `n` alone or on the
parameters alone. A proof that does not use the hypotheses holds with them
too, so the program may prove the statement without reading them. A
counterexample, instead, may fall outside the hypotheses: with hypotheses
on the parameters a statement is never declared `FALSE`, and the answer is
`NOT PROVED`. Two hypotheses are used by the rules: `p > 0` for a letter
`p`, and `0 < x < \frac{\pi}{2}` when it is the only one.

**Real letters of an inequality.** In an inequality proved by induction,
up to three letters may be bound by their own `\forall` over `\mathbb{R}`
or `\mathbb{Q}`, next to the one over the integers and in either order.
Their hypotheses are bounds by a number, `x \ge -1`, `x > -1`,
`-\frac{1}{2} \le x`, `x \le 4`, joined by `\land`:

```latex
\forall n \in \mathbb{N}\ \forall x \in \mathbb{R}\ (x \ge -1 \implies (1 + x)^{n} \ge 1 + n x)       % Bernoulli, with a certificate
\forall n \in \mathbb{N}\ \forall x \in \mathbb{R}\ (x \ge 0 \land x \le 1 \implies x^{n} \le 1)
\forall n \in \mathbb{N}\ \forall x \in \mathbb{R}\ \forall y \in \mathbb{R}\ (x \ge 0 \land y \ge 0 \implies (1 + x)^{n} (1 + y)^{n} \ge 1 + n x)
```

The inductive step is then an inequality in `n` and in the letters, and
its signs are given by writing each polynomial in powers of `n - n_{1}` and
of the distances of the letters from their bounds (rule 25f, section 15c
of `checker.c`): for Bernoulli, `D_{n+1} = (x + 1) D_{n} + n x^{2}`, with
`x + 1 \ge 0` and `n x^{2} = (n - 1) x^{2} + x^{2} \ge 0`. A false statement
gets `FALSE` with the values of the letters, which satisfy the bounds:
`x \ge -3` in place of `x \ge -1` gives `FALSE: does not hold for n = 5,
x = -3`. A hypothesis that is not a bound by a number, such as
`x^{2} \le 1`, is not used, and then a counterexample gives `NOT PROVED`.

**Divisibility.** `d \mid X` says that `X` is an integer multiple of `d`,
so also that `X` is an integer: "`X` is an even integer" is `2 \mid X`, and
"`Y` is an odd integer" is `2 \mid Y - 1`.

```latex
\forall n \in \mathbb{N}_{0}\ \left(2 \mid (1 + \sqrt{3})^{n} + (1 - \sqrt{3})^{n}\right)
```

Universal divisibility by a fixed positive integer also admits a modular
recurrence certificate. Over a natural half-line, sums and products of
integer literals, the index, nonnegative fixed powers and geometric terms
with integral affine exponents have finite-dimensional linear representations
modulo the divisor. A geometric exponent must be nonnegative throughout the
domain. For example, `\forall n\in\mathbb{N}\ (7\mid (2^{3n}-1))`
has a proof with two initial residues. The checker rereads the written
lower endpoint and either checks the complete initial segment required by
the recurrence or checks the nonzero remainder at a reported index.


**The imaginary unit.** A free `i`, or `\mathrm{i}`, is the imaginary unit,
unless a hypothesis speaks of it: the statement then goes to the rules on
complex powers, and is never read as if `i` were a real number.

```latex
\forall n \in \mathbb{N}_{0}\ \left((\cos x + i \sin x)^{n} = \cos(n x) + i \sin(n x)\right)
```

An identity without quantifiers in other letters, such as a factorization
over `\mathbb{C}`, holds for every value of the letters where both sides are
defined. There `i` is computed only in sums, products, powers with a written
integer exponent and numerators, not inside a root, an absolute value or a
denominator:

```latex
x^{3} - 5 = (x - \sqrt[3]{5})\left(x - \frac{-1 + i\sqrt{3}}{2}\sqrt[3]{5}\right)\left(x - \frac{-1 - i\sqrt{3}}{2}\sqrt[3]{5}\right)
```

With letters over `\mathbb{N}`, `\mathbb{Z}` or `\mathbb{Q}`, `\mathrm{i}` and
square roots of positive integers can be used in equations and in `\neq`, as
in the Gaussian integers and in the rings `\mathbb{Z}[\sqrt{-k}]`; an order
or a divisibility between such numbers is not read:

```latex
\forall a, b, c, d \in \mathbb{Z}\ \exists p, q \in \mathbb{Z}\ ((a + \mathrm{i} b)(c + \mathrm{i} d) = p + \mathrm{i} q)
\lnot \exists a, b, c, d \in \mathbb{Z}\ (5(a + b\sqrt{6}\mathrm{i}) + (2 + \sqrt{6}\mathrm{i})(c + d\sqrt{6}\mathrm{i}) = 1)
```

**A sequence defined by a recurrence.** The first values and the rule,
under a quantifier that says from which `n` it holds, joined by `\land`,
imply the claims, under a quantifier that gives the base case:

```latex
a_{0} = 1 \land \forall n \in \mathbb{N}_{0}\ (a_{n+1} = 2 a_{n} + 1) \implies \forall n \in \mathbb{N}_{0}\ (a_{n} = 2^{n+1} - 1)
a_{0} = 0 \land a_{1} = 1 \land \forall n \in \mathbb{N}\ (a_{n+1} = a_{n} + a_{n-1}) \implies \forall n \in \mathbb{N}_{0}\ (a_{n} = F_{n})
0 < x < \frac{\pi}{2} \land a_{0} = \cos x \land \forall n \in \mathbb{N}_{0}\ \left(a_{n+1} = \sqrt{\frac{1 + a_{n}}{2}}\right)
    \implies \forall n \in \mathbb{N}_{0}\ \left(a_{n} = \cos\frac{x}{2^{n}}\right)
```

The quantifiers range over `\mathbb{N}` or `\mathbb{N}_{0}`, possibly with
a premise `n \ge q`, and use the same letter. The rule must hold exactly
from the first `n` at which it defines a term after the initial values;
otherwise the sequence is not defined and the answer is `UNSUPPORTED`.
Besides the first values and the rule, the premise may give `a_{0} > 0`,
an interval of the angle (`0 < x < \frac{\pi}{2}` or `0 \le x \le \pi`)
and other hypotheses; as above, with hypotheses a statement is never
declared `FALSE`.

These are not taken as inductions. Other rules decide them, or the answer is
`UNSUPPORTED`.

- A set with no smallest element and no premise:
  `\forall n \in \mathbb{Z}\ (2^{n} \ge -n)`.
- A premise whose integer solutions leave a hole or stop:
  `n^{2} \ne 4`, `n \le 10`.
- A set with an integer removed at or after the base case:
  `\mathbb{N} \setminus \{2, 3, 4\}`.

Two or more statements joined by `\land`, each with its own quantifiers, are
proved one part at a time (rule 20a), when no rule reads them all together.
So are claims joined by `\land` under the same `\forall` (rule 20a-4): the
quantifier is repeated in front of each part, because
`\forall n\ (A \land B)` holds exactly when `\forall n\ A` and
`\forall n\ B` both hold. An `\exists` is never split this way.
The verdict lists the parts,
`PROVED one part at a time: [1: ...] [2: ...]`, and the certificate is
the certificates of the parts, one after the other; it is missing if one
part has none. If a part is false, the whole statement is false, and the
verdict says which part.

### 5.2 Integers: order, divisibility, remainders

```latex
\forall n \in \mathbb{Z}\ (n^{2} \ge n)                                   % proved by a complete count, with a certificate
\exists n \in \mathbb{Z}\ (n^{2} - 5n + 6 < 1)                             % proved by the complete count
\lnot \exists n \in \mathbb{N}\ (n^{2} > 3 \land n < 3)                    % false, counterexample n = 2
\forall x \in \mathbb{Z}\ (6 \mid x^{3} - x)                               % by cases on the remainder
\forall x \in \mathbb{Z}\ \exists y \in \mathbb{Z}\ (x = 2y \lor x = 2y + 1)
\{x \in \mathbb{Z} \mid x \equiv 1 \pmod{3}\}                              % solved: x \equiv 1 \pmod{3}
\gcd(84, 30) = 6                                                        % by computation, with the Bezout identity
\operatorname{lcm}(-4, 6) = 12                                          % never negative
\gcd(84, 30) \cdot \operatorname{lcm}(84, 30) = 84 \cdot 30
```

Rule 18p-18 decides statements with one integer variable, also after a
`\lnot`, when the comparisons are between polynomials with integer
coefficients. It tries every integer up to the bound where the roots lie,
and the checker repeats the count.

`\forall n \in \mathbb{Z}\ \exists k \in \mathbb{Z}\ (B)`, with `B` made of
equations joined by `\land` and `\lor`, gets its certificate from the
remainders of `n` (rule 18p-267): for a modulus `M` up to 30, each remainder
`R` has a witness, `k` as a polynomial in the quotient `q` of `n = M q + R`
with integer coefficients, that makes `B` an identity in `q`. The
certificate carries the entries `residues` and `residue` (161 of
`checker.c`):

```latex
\forall n \in \mathbb{Z}\ \exists k \in \mathbb{Z}\ (n(n + 1) = 2k)    % proved: k = 2q^2 + q, k = 2q^2 + 3q + 1
\forall n \in \mathbb{Z}\ \exists k \in \mathbb{Z}\ (n^{3} - n = 6k)    % proved: six remainders modulo 6
```

Rule 18p-23 decides statements with quotients, remainders and exclusive
or (4.4): each quotient and remainder of `A` by `B` becomes two new letters
`q` and `r` with the definition of Euclidean division as hypotheses
(`A = B q + r` and `0 \le r < |B|`, or the convention when `B = 0`); each
chain of `\operatorname{xor}` is reduced by the group laws (equal leaves
cancel, numbers are combined) and what remains of it becomes a new letter
that may take any value; the rest is the elimination of 18p-20. The
checker repeats the reduction by itself (rule 20k), and the computations
with numbers only by rule 8k. A statement true only because of the bits
of an exclusive or (`x \operatorname{xor} y \le x + y` on natural
numbers) is left `NOT PROVED`. A division by a number `m` that divides
the dividend `A` at every integer (`A` a polynomial with integer
coefficients in the letters of the statement, `i(i + 1)` by `2`,
`n^{5} - n` by `30`) is exact (18p-23d): the rule of the remainders decides
that `m \mid A` on the `|m|^{k}` tuples of remainders, and, if the whole
definitions do not prove the statement, the elimination is tried again
with the definition `A = m q` and `r = 0`, so that `A \operatorname{div} m`
is `A/m`. The certificate
declares it with the entry `exact J`, which the checker confirms by trying
the remainders again (20k-f).

```latex
\forall x \in \mathbb{Z}\ (0 \le x \bmod 3 \land x \bmod 3 < 3)                  % proved by 18p-23
\forall x, y \in \mathbb{Z}\ (y \ne 0 \implies x = y(x \operatorname{div} y) + x \bmod y)
\forall x, y \in \mathbb{Z}\ ((x \operatorname{xor} y) \operatorname{xor} y = x)
\forall s, i \in \mathbb{Z}\ (6s = i^{3} - i \implies 6(s + i(i + 1) \operatorname{div} 2) = (i + 1)^{3} - (i + 1))   % 18p-23d
\forall n, s \in \mathbb{Z}\ (n \ge 2 \land s = (n^{3} - n) \operatorname{div} 6 \implies s \ge 1)                          % 18p-28c
```

With the exact definition, the elimination among the integers also
multiplies the rows (18p-28c): the bounded Positivstellensatz of 18p-28b on
the real relaxation, sound because an integer point is a real point. So
`s = (n^{3} - n) \operatorname{div} 6 \ge 1` from `n \ge 2`, since
`n^{3} - n - 6 = (n - 2)^{3} + 6(n - 2)^{2} + 11(n - 2)`; from `n \ge 1` the
statement is false at `n = 1`. The checker accepts the entries
`positive-product` and `positive-square` among the integers too (20i-f-2).

Rule 18r-c decides the remainders of polynomials with integer coefficients
by numbers, where the elimination does not: `p(n_1, \ldots, n_k) \bmod m`
depends only on the remainders of the letters modulo `m`, so trying every
tuple of remainders modulo a common multiple `M` of the moduli decides the
statement, true or false. A remainder `P \bmod m` (with `m` a nonzero
number) is read as a new letter, and a quotient `P \operatorname{div} m`
as `(P - P \bmod m)/m`; a comparison enters when its letters cancel
outside the remainders. Congruences, divisibility, `\nmid` and parity can
stand beside them, under any quantifiers over sets of integers. A false
statement that begins with "for every" gets the smallest non-negative
counterexample. The certificate is a `numbers` certificate with the
entries `period M` and one `class` row per tuple of remainders, with the
remainder of every term (202 of `checker.c`): the checker proves by itself
that the statement has period `M` and recomputes every row. Up to 4,096
rows are written; beyond, the verdict says that the certificate is
missing. A quotient inside a remainder, `(n \operatorname{div} 2) \bmod
2`, is of the family: its dividend `(n - n \bmod 2)/2` has the
denominator `2`, and the period is `2 \cdot 2 = 4`. A written fraction under
a remainder, `\frac{n(n + 1)}{2} \bmod 2`, or a letter outside the
remainders, like `n \bmod 2 \le n`, is not. A finite sum with a
polynomial value is cut by the compositional search, and the polynomial
left is decided by this rule.

```latex
\forall n \in \mathbb{Z}\ (n(n - 1) \bmod 2 = 0)                                 % proved by 18r-c, period 2
\forall n \in \mathbb{Z}\ (n(n - 1) = 2 \cdot (n(n - 1) \operatorname{div} 2))
\forall a, b \in \mathbb{Z}\ (3 \mid ab(a^{2} - b^{2}))                          % nine rows
\forall n \in \mathbb{Z}\ (12 \mid n^{3} - n)                                     % false, counterexample n = 2
\forall n \in \mathbb{N}\ \left(\left(\sum_{k=1}^{n} 2(2k-1)\right) \bmod 3 \ne 1\right)   % composed: the sum is 2n^2
```

`\gcd(a, b)` is never negative, and `\gcd(0, 0) = 0`;
`\operatorname{lcm}(a, b)` is never negative, and is `0` when `a` or `b`
is `0`. Their arguments must be integers given as numbers, or computations
that give one (`\gcd(2^{10}, 6!)`): the extended Euclidean algorithm finds
`u` and `v` with `g = u a + v b`, the proof writes them, and the
certificate carries them, so the checker only has to see that `g` divides
`a` and `b`. With letters over `\mathbb{N}` they are decided by rule
18p-70 when the statement has the form of section 5.25 (the lattice of the
positive divisors).

**Quantifiers that alternate over the integers** (rules 18p-37 to 18p-39
of `main.c`). A negation in front of a quantifier is first moved inside, as
in section 4.5. A statement of the form "for all ... there is ..." or "there
is ... for all ...", with two blocks of one or two integer letters each, is
then tried with small values of the outer letters: every vector with entries
in `[-3, 3]`, in the fixed order `0, 1, -1, 2, -2, 3, -3` (with two letters
the first varies more slowly). For each vector that satisfies the guard, the
inner statement, with numbers in place of the outer letters, is decided
completely: by counting the integers it allows, or by Fourier–Motzkin
elimination, never only inside the window. A vector for which the inner
statement fails refutes a "for all ... there is ...", and a vector for which
it holds proves a "there is ... for all ...". The certificate carries the
vector and the inner certificate.

A search that finds no vector proves nothing: the statement stays
`NOT PROVED`, true or false. The answers, all with checked certificates when
decided:

```latex
\forall a, b \in \mathbb{Z}\ (a < b \implies \exists c \in \mathbb{Z}\ (a < c \land c < b))   % false: a = 0, b = 1
\neg \forall a, b \in \mathbb{Z}\ (a < b \implies \exists c \in \mathbb{Z}\ (a < c \land c < b))   % proved: witness a = 0, b = 1
\exists a, b \in \mathbb{Z}\ (a < b \land \forall c \in \mathbb{Z}\ \lnot (a < c \land c < b))   % proved: witness a = 0, b = 1
\neg \exists c \in \mathbb{Z}\ (2 < c \land c < 3)   % proved: by counting
\forall a, b \in \mathbb{Z}\ (a + 1 < b \implies \exists c \in \mathbb{Z}\ (a < c \land c < b))   % not proved (true: c = a + 1)
\forall n \in \mathbb{Z}\ \exists m \in \mathbb{Z}\ (m > n)   % not proved (true: m = n + 1)
\exists n \in \mathbb{Z}\ \forall m \in \mathbb{Z}\ (m \le n)   % not proved (false)
\exists a\in\mathbb{Z}\ (a>3\land\forall c\in\mathbb{Z}\ (c\le a\lor c\ge a+1))   % not proved (true at a = 4, outside the window)
```

The real case is a different statement and keeps its method:
`\forall a, b \in \mathbb{R}\ (a < b \implies \exists c \in \mathbb{R}\ (a < c \land c < b))` is proved by the real quantifier projection
(section 5.3), which is never applied to integer letters.

### 5.3 Real equations and inequalities

```latex
\forall x \in \mathbb{R}\ (x^{2} + 1 > 0)                                  % proved with the sign table
\forall x \in \mathbb{R}\ (0 < x < 1 \implies x^{2} < x)
\{x \in \mathbb{R} \mid x^{2} - 1 > 0\}                                    % solved: x < -1 \lor x > 1
\{x \in \mathbb{R} \mid \sqrt{x + 3} < x + 1\}                             % with roots
\forall a \in \mathbb{R}\ \{x \in \mathbb{R} \mid a x > 1\}                % solved by cases on the parameter a
\forall x \in \mathbb{R}\ \left(\frac{x - 2}{x + 1} \ge 0 \iff x < -1 \lor x \ge 2\right)   % checks a given solution
```

`\{x \in \mathbb{R} \mid C\}` asks for the solution set of `C`. The verdict
is `SOLVED`, and the solutions are written as a textbook would write them.
A fraction in an answer gets the sign placement of the books: among
`\frac{N}{D}`, `-\frac{-N}{D}`, `\frac{-N}{-D}` and `-\frac{N}{-D}`, the one
with the fewest minus signs, then without a minus at the head of the
denominator or of the numerator, then without a minus in front: `g > \frac{29e}{476 - 29e}`,
not `g > -\frac{29e}{29e - 476}`; `x < -\frac{1 + \sqrt{5}}{2}`, not
`x < \frac{-1 - \sqrt{5}}{2}`; `-\frac{3}{a}` stays as it is (rule 18t-e1).
The value never changes, and the answer is read back as always.

To check a textbook's answer, write the equivalence
`\forall x \in \mathbb{R}\ (C \iff \text{solutions})`.

**Interval domains and real existential quantifiers (17z-1, 18p-27).**

```latex
\forall x \in [0,1]\ (x^2\le x)                         % PROVED
\exists c \in (2,3)\ (2c=4)                            % FALSE (open endpoint)
\{x\in[0,3)\mid x^2\ge4\}                              % SOLVED: 2 <= x < 3
\forall a,b\in\mathbb{R}\ (a<b\implies\exists c\in(a,b)\ (2c=a+b)) % PROVED
\forall a\in\mathbb{R}\ \exists c\in\mathbb{R}\ (a<c\land c<a+1) % PROVED
```

For closed affine comparisons with distinct quantified real letters, the
engine eliminates inner quantifiers exactly. In each conjunction, all
lower bounds on the eliminated letter must precede all upper bounds,
strictly if either bound is open. The negation of the projected statement
is checked by the existing Fourier--Motzkin/Farkas rules. The `numbers`
certificate with a `projection` entry lets the independent checker
reconstruct the projection from the original condition, then check every
case or a refuting assignment to the remaining outer universal letters.
This is not a virtual-substitution witness certificate: the existential
witness is justified by the midpoint or one-sided-bound construction in
the rule, rather than supplied as a separate symbolic term per case.

Projection is not applied to integers or mixed numeric domains, nor to
non-affine conditions. The budget of 20,000 projection visits, at most
128 Boolean cases and 64 rows per projected case can prevent a decision.

Constants beyond `10^{17}` in affine comparisons (since 10 December 2026,
rule 18p-20m) are decided exactly, with the certificate checked: powers
with large or negative exponents, `2^{70}`, `2^{-53}`, `2^{-1075}`,
`2^{1024} - 2^{970}`, and integers written with more digits:

```latex
\forall x, r \in \mathbb{R}\ (0 \le x \le 1 \land r - x \le 2^{-53} x + 2^{-1075} \land x - r \le 2^{-53} x + 2^{-1075}
  \implies r \le 1 + 2^{-53} + 2^{-1075})      % PROVED
\forall x, y \in \mathbb{R}\ (x \le y \land y \le 2^{1024} - 2^{970} \implies x < 2^{1024} - 2^{970})   % FALSE
```

The checker reads integers up to about `10^{17}` and powers up to the 16th,
and computes with big numbers: the certificate writes a larger integer in
base `10^9`, a power beyond the 16th as a power of powers, and `m^{-e}`
as a power of `1/m`. Counterexample reconstruction keeps both rational and
integer coordinates in the exact multiprecision representation. Integer
bounds use exact floor and ceiling, including negative values and strict
endpoints; a threshold beyond `2^{61}` or the machine integer range does
not prevent finding a point. Every coordinate must belong to its original
quantified domain, and the independent checker reevaluates the complete
original statement at the written point before accepting a refutation.

Integer backtracking uses the shared residual allowance when `--search-work`
is supplied, charging each visited reconstruction step and candidate. The
historical default of 4096 candidate assignments is used only without an
explicit shared budget; the search does not silently take the smaller of
that default and the supplied allowance. Candidate distances are exact
integers as well. Exhaustion yields no mathematical conclusion. The existing
row, column, storage and exact-number representation limits of the
Fourier--Motzkin backend still apply; this reconstruction is not a complete
decision procedure for arbitrary integer linear systems.

**Polynomial positivity and symbolic division (18p-28, 18p-29).**

```latex
\forall h,q,y\in\mathbb{R}\ (h>0\land qh=y\land y\le0\implies q\le0) % PROVED
\forall h,q,y\in\mathbb{R}\ (h\ge0\land qh=y\land y\le0\implies q\le0) % FALSE: h=0, q=1, y=0
\forall h,y\in\mathbb{R}\ (h>0\land y\le0\implies \frac{y}{h}\le0) % PROVED
\forall h,y\in\mathbb{R}\ (h\neq0\implies \frac{yh}{h}=y) % PROVED
\forall h,y\in\mathbb{R}\ (\frac{yh}{h}=y) % FALSE at h=0
```

For universal real polynomial claims, the negated cases can be augmented
with pairwise products of initial inequalities and nonnegative monomial
squares, as well as explicit written squares and fourth powers of polynomials
of degree at most two. A product is strict only if both factors have a strict
sign. Exact nonnegative linear combinations then certify contradictions. The
search keeps products in existing monomial columns, of total degree at
most four, with at most 512 pair attempts and 128 additional rows. This
is a bounded positivity method, not general nonlinear quantifier
elimination. The independent checker reconstructs each product or square
from the case, rather than trusting a polynomial supplied by the engine.
A refutation must satisfy the original constraints at an exact point.

A symbolic real division introduces a fresh value `q`, defined by `q D = N`
only when numerator and denominator are defined and `D` is nonzero.
The condition of definition stays attached to every original comparison
before logical connectives are evaluated. As specified in section 7, a
comparison with an undefined operand is false; the rule does not silently
restrict an unconditional statement to its defined points. Write the
nonzero hypothesis explicitly if that is the intended domain. The checker
rebuilds the reduction and checks all cases or evaluates the original
formula at an exact refuting point. When the elimination does not decide
and another rule finds the refuting point (the cases on a parameter, the
rewriting with fewer letters), the counterexample keeps the same
certificate, the original formula with its quotients evaluated at the point:
`\forall x, y \in \mathbb{R}\ (\frac{1}{x - y - 83} = \frac{1}{x - y - 83})`
is FALSE at `x = 0, y = -83`, with the certificate. The new path covers universally
quantified real polynomial and rational expressions, with distinct bound
letters, at most eight symbolic divisions and the existing elimination
budgets. Inner quantifiers, arbitrary analytic expressions, divisions
inside map arguments and division in general quantified map hypotheses are
not handled by this reduction. An undecided case is not a proof.

**Clearing denominators (18p-29a).** Where the fresh values of 18p-29 leave
the elimination open, the denominators are cleared instead:

```latex
\forall t, s, c, d \in \mathbb{R}\ \left(c > 0 \land d > 0 \land t - \frac{s}{d} c > 0 \implies \frac{t}{c} > \frac{s}{d}\right) % PROVED
\forall t, s, c, d \in \mathbb{R}\ \left(c < 0 \land d > 0 \land t - \frac{s}{d} c > 0 \implies \frac{t}{c} < \frac{s}{d}\right) % PROVED: the order flips
\forall x, y \in \mathbb{R}\ \left(\frac{x}{y} > 0 \implies x y > 0\right)                                                       % PROVED, case by case on y
\forall t, s, c, d \in \mathbb{R}\ \left(d > 0 \land t - \frac{s}{d} c > 0 \implies \frac{t}{c} > \frac{s}{d}\right)             % FALSE at c = 0
```

Each side of a comparison is written as a polynomial over a product of
powers of the denominators `D_1, ..., D_k` met in the statement (two
denominators with the same polynomial are one). For each combination of
signs of the denominators (positive, negative or zero: `3^k` combinations,
at most `k = 4`), a comparison with a side divided by a zero denominator is
false, and every other comparison is multiplied by the common denominator of
its two sides: its direction is kept where that product is positive and
reversed where it is negative. The statement holds exactly when every
combination implies its rewritten condition, a statement without quotients
that Fourier-Motzkin elimination with the bounded positivity of 18p-28
decides. The hypotheses that give the signs are not searched for: in a
combination that contradicts one, such as `c < 0` next to `c > 0`, the case
closes like any other, and the certificate shows it. The checker rebuilds
the statement without quotients from the original (entry `cleared`, rule
20i-g-1 of `checker.c`), so it trusts no claim about signs. A refutation is
still checked by computing the original statement at an exact point.

**Products of hypotheses (18p-28b).** When the cleared statement, or the last
elimination of a statement with several real letters, leaves a case open, a
bounded Positivstellensatz is tried: with the rows `p_i \le 0` (or `< 0`) of
the case, the products `-p_i p_j \le 0` and `p_i p_j p_k \le 0` of total degree
at most four, and the squares `-(u - v)^2, -(u + v)^2, -u^2 \le 0` of the
letters, a combination with nonnegative weights equal to a positive constant,
or to zero with a strict product of positive weight, closes the case. The
weights solve a linear program, one equation per monomial and a
normalization, with the exact simplex of 18p-260a. The products enter the
certificate as `positive-product i j` or `positive-product i j k` (three
original rows; the product of three nonpositive numbers is nonpositive,
20i-f-1 of `checker.c`) and `positive-square T`, the combination as entries
`combine`: the checker multiplies the polynomials again. So

```latex
\forall a, b, c, d, e, f \in \mathbb{R}\ (b > 0 \land d > 0 \land f > 0 \land \frac{a}{b} < \frac{c}{d} \land \frac{c}{d} < \frac{e}{f} \implies \frac{a}{b} < \frac{e}{f}) % PROVED: d (af - be) + b (de - cf) + f (bc - ad) = 0
\forall a, b \in \mathbb{R}\ (a b > 0 \implies \frac{a}{b} + \frac{b}{a} \ge 2)                                                         % PROVED, with (a - b)^2
\forall a, b \in \mathbb{R}\ (a b \ne 0 \implies \frac{a}{b} + \frac{b}{a} \ge 2)                                                       % FALSE at a = -1, b = 1
```

Between integers the same products are taken in the last elimination
(rule 18p-28d): an integer point is a real point, so a case without real
points has no integer points either.

```latex
\forall n, q \in \mathbb{Z}\ (n \ge 2 \land 6 q = n^{3} - n \implies q \ge 1)   % PROVED: (n - 2)(n^{2} + 2n + 3) \ge 0
\forall n, q \in \mathbb{Z}\ (n \ge 2 \land 6 q = n^{3} - n \implies q \ge 2)   % never proved: false at n = 2, q = 1
```

**Numbers beyond 64 bits in `numbers` certificates (20i-l).** A written
number of a statement in a `numbers` certificate, or the divisor of `(div A
k)`, is read with all its digits (up to the 8,192 bits of the checker), as
the expression of its blocks of nine digits: `x \ge 2^{60}`, a coefficient
`1152921504606846976 x` or a denominator `\frac{1}{1152921504606846976}` are
checked, where before 10 December 2026 the checker answered that it could not
check them.

With two or more real (or rational) letters, all under `\forall`, a
comparison between polynomials of degree at most two is decided by
completing the squares (rule 18p-19):

```latex
\forall x, y \in \mathbb{R}\ (x^{2} + y^{2} \ge 2xy)                       % proved: the difference is (x - y)^2
\forall x, y, z \in \mathbb{R}\ (x^{2} + y^{2} + z^{2} \ge xy + xz + yz)    % proved, with three squares
\forall x, y \in \mathbb{R}\ (x^{2} + y^{2} \ge 3xy)                       % false, counterexample x = 3/2, y = 1
```

The proof writes the difference of the two sides as a sum of squares plus
a constant, and the certificate carries the squares: the checker expands
them and compares (rule 20h of `checker.c`). A false statement gets a point
where the comparison fails. Other statements with several letters (degree
three, `\exists`, roots) are not covered by this rule.

A comparison between polynomials of any degree in two or more real (or
rational) letters, all under `\forall`, possibly after a hypothesis that is a
conjunction (`x \ge 0 \land y > 0 \implies \ldots`), is proved by the weighted
means of its terms (rule 18p-260): every term of the difference that can be
negative is bounded, by the inequality between the weighted arithmetic and
geometric means, by terms with even exponents, or with letters that the
hypothesis or the set (`\mathbb{R}^{+}`) declares nonnegative:

```latex
\forall x, y, z \in \mathbb{R}\ (x \ge 0 \land y \ge 0 \land z \ge 0 \implies x^{3} + y^{3} + z^{3} \ge 3xyz)   % proved
\forall x, y \in \mathbb{R}\ (x^{4} y^{2} + x^{2} y^{4} + 1 \ge 3 x^{2} y^{2})                              % proved: Motzkin
\forall x, y, z \in \mathbb{R}\ (x^{3} + y^{3} + z^{3} \ge 3xyz)                                           % false: x = -1, y = z = 0
```

The weights are found by the simplex method; the certificate carries one
`circuit` line per bounded term after the entry `means` (rules 20h-1 and 158
of `checker.c`). Before the weights the engine tries the points of a small
grid where the hypotheses hold, `0, \pm 1, \pm 2, \frac{1}{2}, 3` for each
letter: a point where the comparison fails gives FALSE, with its witnesses.
Hypotheses other than the signs of letters are allowed, and simply not used,
by the proof; a counterexample is searched only when the hypotheses are all
signs. A true inequality that is not a sum of such means (one that needs
`x \ge y` as a hypothesis, or a positive polynomial without a positive
constant, under `>`) stays NOT PROVED.

With three or more real letters, an `\exists` in a positive place (under
`\forall`, `\land`, `\lor` or on the right of `\implies`) is removed before
the weighted means (rule 18p-262): when its body is an equation of the
second degree in its letter with a constant leading coefficient, by the
condition that the discriminant is not negative; otherwise by a term in the
universal letters above it (`0`, `\pm 1`, `\pm v`, `v \pm 1`, `v^{2} + 1`,
the sum of the squares plus `1`), tried in order:

```latex
\forall x \in \mathbb{R}\ \exists y \in \mathbb{R}\ \forall z \in \mathbb{R}\ ((z - x)^{2} + y \ge 0)   % proved: y = 0
\forall x, y \in \mathbb{R}\ \exists z \in \mathbb{R}\ (z^{2} = x^{2} + y^{2})                   % proved: 4(x^2 + y^2) >= 0
```

The certificate carries `term` and `quadratic` entries (rule 20h-2 of
`checker.c`). With two letters the cases on the parameter (rule 18t) decide
first; when they prove without a certificate, this rule is tried after
them, and its certificate goes with their verdict (rule 18p-265). A term
that does not work says nothing.

The body of the `\exists` may also ask the sign of the root, `y > 0 \land
y^{2} = x` (or `y < 0`, `y \ge 0`, `y \le 0`, in either order), when the
equation has no term of the first degree in `y`: its roots are opposite,
so a root with a strict sign exists exactly when the discriminant is
positive, one with a non-strict sign when it is not negative (rule 18p-264,
160 of `checker.c`). The remaining strict comparison, `x > 0 \implies 4x >
0`, goes to Fourier–Motzkin elimination (rule 18p-266):

```latex
\forall x \in \mathbb{R}\ (x > 0 \implies \exists y \in \mathbb{R}\ (y > 0 \land y^{2} = x))   % proved, with a certificate
```

The discriminant condition is not only sufficient but equivalent, so it
also refutes (rule 18p-268): when every `\exists` is removed this way and
a chain of `\forall` is left, a point of a small grid where the condition
is false gives FALSE, with a `numbers` certificate `fails` with the
witnesses and the `quadratic` entries. The same search refutes statements
with integer and real letters all under `\forall` (next paragraph):

```latex
\forall x, y \in \mathbb{R}\ \exists z \in \mathbb{R}\ (z^{2} = x^{2} - y^{2})   % false, counterexample x = 0, y = 1
```

**Integer and real letters together (18p-263).** A statement with letters
over `\mathbb{Z}` and over `\mathbb{R}`, with comparisons of the first
degree, is rewritten into one that implies it, then decided by the
projection or the elimination: a real `x` whose conclusion is
`x \notin \mathbb{Z}` becomes an integer letter without that conclusion
(`integral`); `\exists n \in \mathbb{Z}` bounded by a term `t` becomes a real
letter between `t - 1` and `t` (`floor`) or between `t` and `t + 1`
(`ceiling`), since the integer part of `t` is one of them; a universal
integer letter becomes real (`relax`):

```latex
\forall n \in \mathbb{Z}\ \forall x \in \mathbb{R}\ (n < x < n + 1 \implies x \notin \mathbb{Z})   % proved
\forall n \in \mathbb{Z}\ \exists x \in \mathbb{R}\ (2x = n)                                       % proved
\forall x \in \mathbb{R}\ \exists n \in \mathbb{Z}\ (n \le x \land x < n + 1)                      % proved
```

The certificate writes the integer letters as `(set int)` in a statement
about reals (rule 20h-3 of `checker.c`). The rewritings only prove; a false
statement whose letters are all under `\forall` is refuted at a point of the
grid (rule 18p-268, integers for the integer letters):

```latex
\forall n \in \mathbb{Z}\ \forall x \in \mathbb{R}\ (n \le x < n + 1 \implies x \notin \mathbb{Z})   % false, counterexample n = 0, x = 0
```

A false statement with an `\exists` over the integers, or over the reals with
an inequality in its body, stays UNSUPPORTED.

With several integer, rational or real letters, all under `\forall`, a
condition made of comparisons of degree one (`=`, `\ne`, `<`, `\le`, `>`,
`\ge`) joined by connectives is decided by Fourier–Motzkin elimination (rule
18p-20); among the integers the inequalities are also rounded:

```latex
\forall i, n \in \mathbb{Z}\ ((0 \le i \land i < n) \implies i + 1 \le n)           % proved: rounding among integers
\forall i, n \in \mathbb{Q}\ ((0 \le i \land i < n) \implies i + 1 \le n)           % false, counterexample i = 1/2, n = 1
\forall x, y, m \in \mathbb{Z}\ (((x \ge y \land m = x) \lor (x < y \land m = y)) \implies (m \ge x \land m \ge y))   % proved
```

The certificate carries, for each case of the negation, the combinations of
inequalities that lead to a false one (rule 20i of `checker.c`). Among the
integers a statement can stay NOT PROVED: rounding is sound, not complete.

With real letters, all under `\forall`, odd roots (`\sqrt[3]{\ldots}`,
`\sqrt[5]{\ldots}`) and absolute values are allowed when the statement can
be rewritten into one or two letters (rule 18p-24): letters that enter only
through forms of the first degree such as `x - y`, a letter under an odd
root, absolute values by cases, an odd root isolated. The cube root of a
negative number is the real one, `\sqrt[3]{-8} = -2`.

```latex
\forall x, y, z \in \mathbb{R}\ (\sqrt[3]{|x - y|} \le \sqrt[3]{|x - z|} + \sqrt[3]{|z - y|})   % proved, in eight cases
\forall x \in \mathbb{R}\ (\sqrt[3]{x + 1} \le 2 \iff x < 7)                                     % false, counterexample x = 7
```

The rewriting has no certificate, and the verdict says so; every rewriting
is checked with numbers against the statement as written.

**Mixed elementary comparisons (18p-33–18p-36).** For a single comparison in
one real variable on a rational window, use an interval domain or explicit
rational bounds:

```latex
\{x \in [0, 3] \mid e^{x} > 4x\}                          % solved: 0 \le x < r_{1} \lor r_{2} < x \le 3
\{x \in [1, 4] \mid x^{x} > 10\}                          % solved: r_{1} < x \le 4
\{x \in [-3, 3] \mid \sin x > \frac{x}{2}\}               % solved: -3 \le x < r_{1} \lor 0 < x < r_{3}
```

All six relations `=`, `\neq`, `<`, `\le`, `>` and `\ge` are supported.
Expressions may combine rational arithmetic, constant integer powers,
positive-base variable powers, logarithms, square roots, sine, cosine,
tangent and arctangent. Original domain restrictions remain attached to the
expression, including inside a zero product or a zero power.

Finite decimal literals denote exact rationals, including `.5` and more than
18 fractional digits. Repeating decimals require an explicit digit period,
for example `0.\overline{3}` or `0.1\overline{6}`. An escaped percentage
`12.5\%` means exactly `1/8`. Bare `%` retains its LaTeX comment meaning.
The existing exact-number capacity applies to numerators, denominators and
intermediate values; no decimal literal is rounded or converted through
floating point. See “Exact arithmetic foundations” below for the contracts
of the arithmetic operators and their independent certificates.
Each literal has one decimal point: `0.5.2` is malformed. Two adjacent
numeric literals also require an explicit multiplication sign, so write
`.5\cdot .2` rather than `.5 .2`.

The method for unbounded nonperiodic domains proves the signs on both tails.

```latex
\{x \in \mathbb{R} \mid e^{x} > 4x\}                                    % solved: -\infty < x < r_{1} \lor r_{2} < x < +\infty
\{x \in \mathbb{R} \mid x^{x} > 10\}                                    % solved: r_{1} < x < +\infty
\{x \in \mathbb{R} \mid \sin x > \frac{x}{2}\}                          % solved: -\infty < x < r_{1} \lor 0 < x < r_{3}
\{x \in \mathbb{R} \mid \ln x > \cos\left(x \ln\left(\frac{1}{x}\right)\right)\}   % solved: r_{1} < x < +\infty
```

For a variable real exponent, this analytic path uses the positive-base
real-power definition, so the domain of `x^{x}` is `x > 0`. An integer
exponent written as exact arithmetic, such as `2 + 0`, `4/2` or `2.0`, keeps
the usual integer-power domain.

An endpoint written `r_{i}` is an exact root: the unique zero of the original
difference inside its stated rational isolating bracket, verified with an
independently checked `analytic-partition` certificate (chapter 36 of
`checker.c`). Printed decimal bounds are rounded outward and never replace
the exact root. To reuse such a root in an equivalence, define it in the same
statement with an equation of the original two expressions and rational
bounds:

```latex
\forall a, b \in \mathbb{R}\ ((0 < a \land a < 1 \land 2 < b \land b < 3 \land e^{a} = 4a \land e^{b} = 4b) \implies \forall x \in \mathbb{R}\ (e^{x} > 4x \iff x < a \lor x > b))     % PROVED
\forall a, b \in \mathbb{R}\ ((0 < a \land a < 1 \land 2 < b \land b < 3 \land e^{a} = 4a \land e^{b} = 4b) \implies \forall x \in \mathbb{R}\ (e^{x} > 4x \iff x < a \lor x > 2.16))  % FALSE: r_{2} < x < 54/25
```

Changing `x < a` to `x \le a`, moving a root to a decimal such as `2.16`, or
dropping a component is refuted with an exact root or a certified nonempty
open interval where the two sides disagree. A local root name does not
persist into a later statement.

When subdivision cannot finish within its deterministic budget (2,048 cells,
4,096 subdivision visits and 20 levels), the verdict is explicitly
`NOT PROVED`, reporting unresolved cells separately from cells proved to lie
outside the domain, with a checked certificate for the established pieces.
No complete solution set is claimed. For example,
`\{x \in [\frac{1}{2}, \frac{3}{2}] \mid \tan\left(\frac{1}{x - 1}\right) > 0\}`
has poles accumulating at `x = 1` and returns
`NOT PROVED: analytic subdivision is incomplete: ...; no complete solution set is claimed`.

### 5.4 Trigonometry

```latex
\{x \in \mathbb{R} \mid \sin x = \frac{1}{2}\}                                % solved: x = \frac{\pi}{6} + 2k\pi \lor x = \frac{5}{6}\pi + 2k\pi
\forall x \in \mathbb{R}\ \left(\sin^{2} x + 4\sqrt{3}\sin x \cos x + \cos^{2} x + 2 = 0 \iff
    \exists k \in \mathbb{Z}\ \left(x = \frac{2}{3}\pi + k\pi \lor x = \frac{5}{6}\pi + k\pi\right)\right)   % proved
\{x \in \mathbb{R} \mid 2 \sin x > 1\}                                        % solved: \frac{\pi}{6} + 2k\pi < x < \frac{5}{6}\pi + 2k\pi
\{x \in \mathbb{R} \mid \cos^{2} x > \sin^{3} x\}                             % solved, certified: -\arcsin(r_{2}) + \pi + 2k\pi < x < \arcsin(r_{2}) + 2\pi + 2k\pi
\{x \in \mathbb{R} \mid \sin^{2} x > \cos x\}                                 % solved, certified: \arccos(\frac{-1 + \sqrt{5}}{2}) + 2k\pi < x < -\arccos(\frac{-1 + \sqrt{5}}{2}) + 2\pi + 2k\pi
\{x \in \mathbb{R} \mid \sin x < \frac{3}{4}\}                                % solved, certified: -\arcsin(\frac{3}{4}) + \pi + 2k\pi < x < \arcsin(\frac{3}{4}) + 2\pi + 2k\pi
```

Periodic solutions are written with `\exists k \in \mathbb{Z}` (or with a
domain note on the integer `k`, such as `k integer`, `k nonnegative integer`,
or `k positive integer`; if the real unknown itself is named `k`, the
periodic integer is named `j`).

**Direct substitution and half-angle substitution (18p-30).** When a rational
expression in `\sin u` and `\cos u` (with a common argument `u`) contains
even powers of the complementary function, the engine rewrites them with
`\sin^{2} u + \cos^{2} u = 1` and solves the resulting polynomial sign table
in `s = \sin u` or `c = \cos u` on `[-1, 1]`, pulling back each true piece
through both monotone inverse branches (`\arcsin` or `\arccos`). When both
bases apply, the lower polynomial degree is preferred, with sine breaking
ties; tangent conditions use `\arctan` with period `\pi` and exclude all
poles. These results carry an independently checked `trig-preimage`
certificate (section 12k of `checker.c`). For a single comparison over all
reals using a tangent of phase `ax+b\pi`, rational `a\ne0,b`, and rational
finite endpoints in the tangent sign table, the engine can emit
`trig-preimage-source` version 1. Its checker rereads the full source,
verifies the table and reconstructs the complete displayed intervals or
points. The displayed `k` (or `j` when the unknown is `k`) ranges over Z.
`checker --expect SOURCE RESULT FILE` binds the exact source and displayed
answer for this format. The original `trig-preimage` format remains readable
with its theorem over the recorded expression and table.

- `\{x \in \mathbb{R} \mid \cos^{2} x > \sin^{3} x\}` is solved as
  `-\arcsin\left(r_{2}\right) + \pi + 2k\pi < x < \arcsin\left(r_{2}\right) + 2\pi + 2k\pi`
  (`k` integer), where `r_{2}` is the root of `v^{3} + v^{2} - 1` between
  `0.754877` and `0.754878`;
- `\{x \in \mathbb{R} \mid \sin^{2} x > \cos x\}` is solved as
  `\arccos\left(\frac{-1 + \sqrt{5}}{2}\right) + 2k\pi < x < -\arccos\left(\frac{-1 + \sqrt{5}}{2}\right) + 2\pi + 2k\pi`
  (`k` integer);
- `\{x \in \mathbb{R} \mid \cos^{2} x > \sin x\}` is solved as
  `-\arcsin\left(\frac{-1 + \sqrt{5}}{2}\right) + \pi + 2k\pi < x < \arcsin\left(\frac{-1 + \sqrt{5}}{2}\right) + 2\pi + 2k\pi`
  (`k` integer).

Known angles keep their compact form, and mixed linear forms that need it
retain the Weierstrass substitution `t = \tan\frac{u}{2}`: for example,
`\{x \in \mathbb{R} \mid \sin x + 2\cos x > 1\}` gives
`-\arctan\left(\frac{3}{4}\right) + 2k\pi < x < \frac{\pi}{2} + 2k\pi`
(`k` integer). A root of a polynomial of degree two, of a binomial
`a t^{n} + c`, of a polynomial of degree two in `t^{d}`, or of a cubic with
one real root (Cardano's formula with real cube roots) is written with
radicals, with a minus sign outside any radical whose radicand would be
negative, as in `\{x \in \mathbb{R} \mid x^{4} + 4x^{2} - 1 > 0\}` solved as
`x < -\sqrt{-2 + \sqrt{5}} \lor x > \sqrt{-2 + \sqrt{5}}`,
`\{q \in \mathbb{R} \mid 262q^{4} - 77 > 0 \land q > 0\}` as
`q > \sqrt[4]{\frac{77}{262}}`, and `\{x \in \mathbb{R} \mid x^{3} + x - 1 > 0\}`
as `x > \sqrt[3]{\frac{9 + \sqrt{93}}{18}} - \sqrt[3]{\frac{-9 + \sqrt{93}}{18}}`.
The radicals of a binomial and of Cardano's formula are read back: the number
read must lie in the interval that isolates the root, and must be a root of
the polynomial, checked exactly on its radicands (18p-2c). The certificate of
the sign table writes these endpoints as they are, with `(root n a)` and
`(sqrt a)` of any radicand, and the checker locates each of them among the
points of the table (12g-2 of `checker.c`): a polynomial that vanishes at the
endpoint, computed from its radicals with resultants, and an outward interval
of the endpoint that lies inside the isolating interval of exactly one root
of a factor; the endpoint equals that root when the cofactor of the common
part of the two polynomials is certainly nonzero on the interval. So the same
radicals are written, and certified, in a request over the rationals
(`\{x \in \mathbb{Q} \mid \ldots\}`).

When the engine does not write a root with radicals (a cubic with three real
roots, whose radicals need complex numbers; a quartic; a polynomial of higher
degree), the answer names it, the note says that the root is not written with
radicals by this method (never that no radical expression exists), and gives
its exact defining polynomial, an outward six-decimal enclosure, and an
interior value, for example
`r_{1} is the root of x^{5} - x - 1, between 1.167303 and 1.167304 (about
1.167303)`. The printed interval is computed by bisecting with exact
polynomial signs and rounding outward with integer arithmetic, so it is
identical on every machine and strictly contains the root. No decimal decides
a verdict or a certificate: the root retains its rational isolating interval,
and precision targets are claimed only when actually achieved.

**Large numbers in sign tables (18p-3a, 18p-3c, 18p-7a).** A sign table
whose remainders, greatest common divisors or Sturm chains leave 128 bits
redoes the same computation exactly with large integers, within a declared
work budget per operation; a fraction whose numerator or denominator exceeds
the table's degree is first reduced to lowest terms with an exact gcd (the
second derivative of `\frac{\sin(2x)-\cos(x)}{\tan(x)+1}` has degree above
130 in `t = \tan(x/2)` before reduction, and 10 after). When a budget or a
limit of the sign table is reached the verdict is NOT PROVED and names the
resource (`arithmetic width`, `work budget`, `polynomial degree`); it is
not UNSUPPORTED, which is kept for forms outside the notation. A certificate
of a request whose answer names a root `r_{k}` writes it as an algebraic
endpoint `(algebraic f a b)`, the only root of factor `f` between the
rationals `a` and `b`; the checker accepts it only if it is a root row of its
own table, which it re-counts with Sturm, and then the six decimals of the
note are certified too.

**Written solutions with radicals (18p-2d, 12g-2, 12g-3).** A statement
`\forall x \in \mathbb{R}\ (C \iff W)`, or over `\mathbb{Q}`, where `C` is a
condition of the sign table and `W` compares the variable with closed numbers
written with roots of any index, nested or not (`x > \sqrt[4]{\frac{77}{262}}`,
Cardano's formula, `\sqrt{2} + \sqrt{3}`), is decided by the sign table of `C`:
each endpoint of `W` is located among the points of the table, and `W` is
evaluated in every row. If every endpoint is a point and `W` has the truth of
`C` in every row that counts in the domain, the statement is PROVED, and the
certificate of the table carries `W` as written (`claim solve`). If they
differ in a row, the point of the row is a counterexample (a rational sample,
a rational point, or an irrational root, written with radicals when the method
writes it), and the statement is FALSE with a certificate `claim differs`: there
is a row, counted in the domain, where `C` and `W` have different truth, and
`W` is evaluated directly at the point of the row. An endpoint strictly inside
an interval of the table gives, when `W` changes there, a rational between the
endpoint and the nearest point as the sample of that row. In the certificate a
radical endpoint is written with `(root n a)` and `(sqrt a)`; the checker
computes a polynomial that vanishes at it (resultants, chapter 210 of
`checker.c`) and an outward interval of it (chapter 40), and proves it equal
to a point when the cofactor of the common part of that polynomial and of the
factor of the point is certainly nonzero on the interval, and different when
the intervals separate. The engine only proposes the location: the verdict is
given only when the certificate is accepted.

**Limits of periodic functions at infinity (29o).** A limit at `+\infty` or
`-\infty` of an expression in which every occurrence of the variable is
inside `\sin`, `\cos`, `\tan` or `\cot` of an affine argument (or inside a
function of such expressions) is shown not to exist by two sequences
`a_0 + nT`, `b_0 + nT` with a common period `T` and two points of the domain
with different values. The certificate `oscillation` (chapter 205 of
`checker.c`) carries the period and the two points as rational multiples of
`\pi`; the checker re-derives the periodicity from the expression, computes
both values exactly in `\mathbb{Q}`, `\mathbb{Q}(\sqrt{2})` or
`\mathbb{Q}(\sqrt{3})`, and accepts only distinct values at points of the
domain. A periodic function whose sampled values all coincide, such as
`\sin^{2}(x) + \cos^{2}(x)`, is never declared without a limit.
A periodic function that is a constant `c` at every real `x` has the limit
`c` at every point (29t): `\lim_{x \to +\infty} (\sin^{2}(x) + \cos^{2}(x))`
is answered `= 1`. The identity `\forall x \in \mathbb{R}\ (f = c)` is proved
by the sign table in `t = \tan\frac{x}{2}` with its certificate `half-angle`,
inside the certificate `constant-limit` (214h of `checker.c`). A function
constant only where it is defined, as `\tan x \cot x`, gets no limit.

**The certificate of a periodic table (18p-15b).** A condition decided by
the sign table in `t = \tan\frac{u}{2}`, requests and statements alike,
also with derivative signs (the steps of a function study), has the
certificate `half-angle` (chapter 214 of `checker.c`), which carries the
condition as written and the solutions read back as `\exists k \in
\mathbb{Z}`; the checker repeats the substitution, the derivatives, the
reduction of the fractions in `t` and the point `u = \pi` by itself. A
condition restricted to an interval by windows (18p-14) has the same
certificate, with the windows in the condition and in the written solutions;
the checker reads every turn the windows reach:

```latex
\forall x \in \mathbb{R}\ (0 < x < \pi \implies \sin x > 0)        % PROVED, certificate half-angle
\forall x \in \mathbb{R}\ (3\pi < x < 4\pi \implies \sin x > 0)   % FALSE, only in the turn of (3 pi, 4 pi)
```

Not yet covered: square roots in the coefficients or in the angles, an
absolute value under a derivative sign.

**Monotone preimages and rational windows (18p-31, 18p-32).** The common
argument `u` of a direct trigonometric comparison may be `x^{d}` (positive
integer `d`, even or odd), `e^{ax + b}`, `\ln(ax + b)` or `\sqrt{ax + b}`
with rational `a \neq 0` and `b`. Decreasing branches reverse endpoint order,
tangent poles stay excluded, and the condition on the periodic integer `k` is
part of the certified answer:

```latex
\{x \in \mathbb{R} \mid \tan(x^{2}) > 0\}     % solved: \sqrt{k\pi} < x < \sqrt{\frac{\pi}{2} + k\pi} \lor -\sqrt{\frac{\pi}{2} + k\pi} < x < -\sqrt{k\pi} (k nonnegative integer)
\{x \in \mathbb{R} \mid \sin(e^{x}) > 0\}     % solved: x < \ln(\pi) \lor \ln(2k\pi) < x < \ln(\pi + 2k\pi) (k positive integer)
\{x \in \mathbb{R} \mid \cos(\ln x) \ge 0\}   % solved: e^{\frac{3}{2}\pi + 2k\pi} \le x \le e^{\frac{5}{2}\pi + 2k\pi} (k integer)
\{x \in [0, 1] \mid \cos(\ln x) \ge 0\}       % solved: (0 \le x \land x \le 1) \land (e^{\frac{3}{2}\pi + 2k\pi} \le x \le e^{\frac{5}{2}\pi + 2k\pi}) (k integer)
```

In `\{x \in \mathbb{R} \mid \sin(e^{x}) > 0\}`, the first turn `x < \ln(\pi)`
is separated from the family for `k \ge 1` because `\ln 0` is undefined.
An explicit rational window such as `[0, 1]` or `(0, 2)` is retained as an
exact conjunction with the complete periodic family (`trig-window`
certificate, wrapping `trig-preimage`), without truncating infinitely many
branches near zero or sorting transcendental endpoints numerically.

For a tangent substitution or a logarithmic or square-root phase, the
direct method must establish that the comparison fails wherever the
substituted value is undefined. For example, `\tan(x^3)\ne 0` excludes every
pole, while `\neg(\tan(x^3)=0)` includes them. The latter requires a method
that can check those additional points.

The same method covers a reciprocal phase `u=\frac{c}{ax+b}` for rational
`a,b,c` with `ac\ne0`, when the Boolean condition requires a defined
trigonometric value. For example, `\{x\in\mathbb{R}\mid
\sin(\frac{1}{x})>0\}` gives indexed intervals on both sides of zero.
The phase has one inverse branch for `u>0` and another for `u<0`.
The turn at zero is handled separately because phase zero gives an
infinite limit. Both families can accumulate at `x=-b/a`, which is
undefined and excluded. An explicit rational window that reaches the
pole retains its original open or closed ends as a conjunction with the
whole family. The independent `trig-preimage` certificate checks the
original comparison in the certificate's expression notation and the
entire angular table. It charges work for the substitution, the pieces
and each table row. `checker --expect` currently covers the affine
`trig-preimage-source` format described above. Reciprocal and bounded-window
certificates retain their theorem over the recorded expression and table.

**Several angles.** With more than one letter inside the trigonometric
functions (`\sin(a + b)`, the laws of spherical trigonometry, the courses of a
great circle) the statement is decided by the trigonometric algebra in several
angles: see section 5.29.

### 5.5 Derivatives, limits, integrals

With a right-hand side the program checks the result. Without one it
computes it (`SOLVED`).

```latex
\frac{d}{dx}\left( x^{2} \sin x \right) = 2x \sin x + x^{2} \cos x         % proved
\frac{d}{dx}\left( e^{x} \sin x \right)                                    % solved
\frac{d^{n}}{dx^{n}} e^{2x} = 2^{n} e^{2x}                                 % n-th derivative, by induction
\lim_{x \to 0} \frac{\sin x}{x} = 1
\lim_{x \to +\infty} \left(\sqrt{x^{2} + 2x} - \sqrt[3]{x^{3} + 2x^{2}}\right) = \frac{1}{3}
\lim_{x \to 0} \frac{1 - \cos x}{x^{2}}                                    % solved: 1/2
\int x e^{x} \, dx                                                         % solved, + c
\int x^{3} e^{x} \, dx = e^{x}\left(x^{3} - 3x^{2} + 6x - 6\right) + c
\int_{0}^{1} x \, dx = \frac{1}{2}
\int_{1}^{+\infty} \frac{dx}{x^{2}} = 1                                    % improper
```

An n-th derivative with a symbolic `n` can be written at the start of the
`\item` or inside `\forall n \in \mathbb{N}\ (\ldots)`: both are proved by
induction on `n`.

The inverse hyperbolic functions are written `\operatorname{arsinh} u`,
`\operatorname{arcosh} u` and `\operatorname{artanh} u`, and are read with
their logarithmic form, like `\sinh` and `\cosh` with theirs:
`\ln\left(u + \sqrt{u^{2} + 1}\right)`, `\ln\left(u + \sqrt{u^{2} -
1}\right)` (which has a value exactly for `u \ge 1`) and `\frac{1}{2}
\ln\frac{1 + u}{1 - u}` (exactly for `-1 < u < 1`):

```latex
\int \sqrt{x^{2} - 1} \, dx = \frac{x}{2}\sqrt{x^{2} - 1} - \frac{1}{2}\operatorname{arcosh} x + c
    % proved on every interval where both sides have a value (x > 1)
```

A **sum over the roots of a polynomial** (rule 30z) is how an
antiderivative of a rational function is written when its denominator has an
irreducible factor of degree 3 or more, whose roots have no useful formula:

```latex
\int \frac{1}{x^{3} + x + 1} \, dx                                          % solved:
\sum_{\alpha^{3} + \alpha + 1 = 0} \frac{1}{3\alpha^{2} + 1}\ln\left(x - \alpha\right) + c
\int \frac{1}{x^{3}+x+1}\, dx = \sum_{\alpha^{3}+\alpha+1=0} \frac{\ln(x-\alpha)}{3\alpha^{2}+1} + c   % proved
\int \frac{1}{(x^{3}+x+1)^{2}}\, dx                                          % solved: a rational part plus a sum
\int \ln(x^{3}+x+1)\, dx                                                      % solved, by parts
```

The subscript is an equation `P(\alpha) = Q(\alpha)` in a Greek letter
(`\alpha`, `\beta`, `\rho` or `\theta`), which is bound inside the sum;
the body is the term that follows, `c(\alpha) \ln(u - \alpha)`, with
`c` a fraction of polynomials in the letter with rational coefficients and
`u` an expression in the variable without the letter. The sum runs over
the distinct complex roots of `P - Q`, which must have no repeated root,
and `c` must be defined at each of them. It denotes the real part of
`\sum c(\alpha) \operatorname{Log}(u - \alpha)` with the principal
logarithm: for a real root the term is `c(\alpha) \ln|u - \alpha|`, and
the whole sum is a real function, differentiable where `u` is and `P(u)
\neq 0`, with derivative `u' G(u)/P(u)`, where `G` is the remainder of
`c P'` divided by `P`. A sum can be a term of an antiderivative, possibly
times a number; it is read only in an indefinite integral. A wrong
coefficient or polynomial is refuted at a point, like any wrong
antiderivative. The certificate is `rootsum-antiderivative` (chapter 150
of `checker.c`). A definite integral whose antiderivative needs a sum over
roots is not computed.

When an elementary-antiderivative search establishes nonexistence and no supported special-function primitive is available, the answer is `NOT PROVED` with the mathematical reason. Rules 30z-14 and 30z-40 cover the Liouville–Risch obstruction for rational coefficients in one exponential and Chebyshev's criterion for binomial differentials. Gaussian polynomial integrands can use the normal distribution function `\Phi`.

Write the real sine integral as `\operatorname{Si}(u)`. Its derivative is the continuous extension of `sin(u)/u`, with value 1 at zero. Quaerens looks for a phase `u` and an exact rational constant `c` such that the amplitude multiplying `sin(u)` satisfies `A u = c u'`. Differentiation checks the resulting primitive on the original domain. For a nonconstant rational-coefficient polynomial phase and rational amplitude the definite-integral rule also checks finite rational or signed infinite endpoints, including removable interior holes. It evaluates each infinite tail separately.

```latex
\int e^{x^{2}} \, dx                     % not proved: no elementary antiderivative (Liouville, Risch)
\int \frac{\sin x}{x} \, dx              % solved: Si(x) + c
\int \frac{\sin(x^{2})}{x} \, dx         % solved: Si(x^2)/2 + c
\int_{-1}^{1} \frac{\sin x}{x} \, dx = 2\operatorname{Si}(1)
\int \sqrt{1 + x^{4}} \, dx              % not proved: no elementary antiderivative (Chebyshev)
\int e^{-x^{2}} \, dx                    % solved: \sqrt{\pi} \cdot \Phi\left(\sqrt{2} \cdot x\right) + c
\int (2x^{3} + 2x) e^{x^{2}} \, dx       % solved: x^{2} e^{x^{2}} + c
\int \frac{1}{x(1 + x^{3})^{\frac{1}{3}}} \, dx   % solved, with t = \sqrt[3]{1 + x^{3}}
```

Absolute values of polynomials whose real zeros are rational are integrated
by pieces and joined into one continuous antiderivative written with
`|x - r|` (rule 30z-50), and a stated antiderivative with such absolute
values is checked on each interval between their zeros (30z-51). Rational
functions of `x` and `\sqrt{a x^{2} + b x + c}` are integrated with the
substitutions of Euler when `a` or `c` is the square of a rational number, or
the roots of the polynomial are rational (30z-60); two square roots of affine
polynomials, and nested square roots, are reduced to these (30z-64, 30z-70):

```latex
\int |x^{2} - 1| \, dx                     % solved: \frac{1}{3}x^{3} - x + \frac{4}{3} + ... |x - 1| ... |x + 1| + c
\int |x| \, dx = \frac{x|x|}{2} + c         % proved
\int \frac{1}{(x + 2)\sqrt{x^{2} + 1}} \, dx   % solved, with t = \sqrt{x^{2} + 1} + x
\int \frac{1}{1 + \sqrt{1 + \sqrt{x}}} \, dx    % solved, with t = \sqrt{x}
```

A rational function with the **square root of a prime in its coefficients**
is integrated by the norm (rule 30z-80): the denominator `D_0 + \sqrt{p}
D_1` is multiplied by `D_0 - \sqrt{p} D_1`, and the two rational functions
over the rationals that remain are integrated as usual. The answer can be
undefined where `D_0 - \sqrt{p} D_1` vanishes, and the verdict then says
that the antiderivative is not defined everywhere the function is. An
**exponential times a polynomial in one logarithm** `\ln u` (rule 30z-90)
is solved, or refused as not elementary, by the Risch equation with a
solution that is a polynomial in the logarithm; and a refusal proved after
a substitution with an elementary inverse (`t = \ln(a x + b)`, `t =
\sqrt[n]{x}`, ...) holds for the integral written (rule 30z-100):

```latex
\int \frac{x}{x^{2}+\sqrt{3}x+2}\, dx           % solved, by the norm
\int e^{x}\left(\ln x + \frac{1}{x}\right) dx   % solved: \ln\left(x\right) \cdot e^{x} + c
\int e^{x} \ln x \, dx                          % not proved: no elementary antiderivative
\int \frac{1}{\ln x} \, dx                      % not proved: with t = \ln x it becomes \frac{e^{t}}{t}, which has none
\int x^{\frac{1}{3}} e^{-x} \, dx               % not proved: with t = \sqrt[3]{x}, no elementary antiderivative
```

A **function by cases** and the **integer part** can be written inside an
integrand (rule 9n). The cases are `\begin{cases} value & condition \\
value & condition \end{cases}`, each condition an interval of the variable
of integration with rational endpoints: `x < c`, `x \le c`, `c < x`, `c \le
x`, `c \le x < d` (with `\ge`, `\geq`, `>` in the other direction, and
`\leq`). In every point exactly one condition must hold. The integer part
is `\lfloor u \rfloor` or `\left\lfloor u \right\rfloor`, the greatest
integer not above `u`, with `u` of the first degree in the variable. A
definite integral, with rational endpoints, is the sum of the integrals of
the pieces between the points where the formula changes (chapter 190). An
antiderivative is written by cases, with the constants that make it
continuous, or, for a polynomial in the variable and in `\lfloor u
\rfloor`, with the integer part: it is the integral function, continuous,
with derivative the integrand wherever the formula does not change (where
the integrand jumps, no function has it as derivative around the jump). A
stated antiderivative that jumps is not proved:

```latex
\int \begin{cases} x & x < 0 \\ x^{2} & x \ge 0 \end{cases} dx            % solved: \begin{cases} \frac{x^{2}}{2} & x < 0 \\ \frac{x^{3}}{3} & 0 \le x \end{cases} + c
\int_{0}^{\frac{5}{2}} \lfloor 2x + 1 \rfloor \, dx                    % solved: \frac{15}{2}
\int \lfloor x \rfloor \, dx = x\lfloor x \rfloor - \frac{\lfloor x \rfloor (\lfloor x \rfloor + 1)}{2} + c   % proved
\int \lfloor x \rfloor \, dx = x\lfloor x \rfloor + c                  % not proved: it jumps at the integers
```

Some **improper integrals without an elementary antiderivative** have a
value by a theorem of their family (chapter 191), proved without a
certificate: Frullani's theorem extended to complex exponents for
`\int_{0}^{+\infty} \frac{g(x)}{x} dx` with `g` a sum of `c e^{z x}` (`\sin`,
`\cos`), `\mathrm{Re}\, z \le 0`, `z \neq 0` and `g(0) = 0`; the Gaussian
integral `\int_{-\infty}^{+\infty} P(x) e^{-\alpha x^{2} + \beta x}`, with
sines and cosines; and a series integrated term by term, summed by the rule
of the series of Fourier (chapter 182), for `\int_{0}^{+\infty}
\frac{P(x)}{e^{a x} \pm 1}` and `\int_{0}^{1} x^{m} \ln^{j} x \ln(1 \pm x)`.
A value that needs `\zeta(3)` is not given:

```latex
\int_{0}^{+\infty} \frac{\sin x}{x}\, dx = \frac{\pi}{2}                  % proved, sine-integral certificate
\int_{0}^{+\infty} \frac{e^{-x}-e^{-2x}}{x}\, dx                         % solved: \ln 2
\int_{-\infty}^{+\infty} e^{-x^{2}}\cos x\, dx                           % solved: \sqrt{\pi} e^{-1/4}
\int_{0}^{+\infty} \frac{x^{3}}{e^x-1}\, dx                              % solved: \frac{\pi^{4}}{15}
\int_{0}^{1} \ln x\ln(1-x)\, dx                                          % solved: 2 - \frac{\pi^{2}}{6}
\int_{0}^{+\infty} \frac{x^{2}}{e^{x}-1}\, dx                            % not proved: it needs \zeta(3)
```

A **principal value of Cauchy** is written `\operatorname{PV}` in front of a
definite integral with rational endpoints (rule 9n-1, chapter 192): around
each pole inside the interval an interval of half width `\varepsilon` is
taken out, the same at every pole, and `\varepsilon` tends to `0`. The
integrand is a fraction whose denominator is a polynomial in the variable,
with rational poles; the value is `F(b) - F(a)` plus the limits of
`F(c - t) - F(c + t)` at each pole, proved without a certificate. Without
`\operatorname{PV}` the same integral is an improper one:

```latex
\operatorname{PV}\int_{-1}^{1} \frac{1}{x}\, dx                  % solved: 0
\operatorname{PV}\int_{-1}^{2} \frac{1}{x}\, dx = \ln 2          % proved
\operatorname{PV}\int_{-1}^{1} \frac{1}{x^{2}}\, dx = 0          % not proved: the principal value is not finite
\int_{-1}^{1} \frac{1}{x}\, dx \in \mathbb{R}                     % false: the improper integral does not converge
```

The convergence of an oscillating integral by Dirichlet's test also holds
with a phase that is not linear (rule 30z-110): `h \sin u` is written `g
H'` with `g = h/u'` and `H = -\cos u`, so `\int_{1}^{+\infty} \sin(x^{2})\,
dx \in \mathbb{R}` is proved (`g = \frac{1}{2x}`). Only convergence is decided
this way.

A fixed-order derivative claim can have **quantified real parameters**
(27q, 18n-6). Quantify the variable of differentiation as well as the
parameters. Only the letter in the derivative sign varies during
differentiation; all other quantified letters are constants.

```latex
\forall a \in \mathbb{R}\ \forall x \in \mathbb{R}\ (\frac{d}{dx}(x^2-a x)=2x-a)
\forall a,b,x \in \mathbb{R}\ (\frac{d}{dx}(x^3-a x^2-(b-a)x)=3x^2-2a x-(b-a))
\forall a,x \in \mathbb{R}\ (a \neq 0\implies \frac{d}{dx}(x/a)=1/a)
\forall a \in \mathbb{R}\ \forall x \in \mathbb{R}^{+}\ (\frac{d}{dx}(a\ln x)=a/x)
```

These claims are `PROVED` with a checked `global-derivative` certificate.
Explicit positive and nonzero restrictions (also `\mathbb{R}\setminus\{0\}`)
are supported. The checker verifies the identity and regularity of both
original expressions on the entire declared open domain, without dropping
undefined points by cancellation. Without `a \neq 0`, the claim about
`x/a` above is `NOT PROVED`. An incorrect coefficient can be refuted by
an assignment where symbolic differentiation and an independently evaluated
Taylor series disagree with the claimed formula. These refutations do not
yet carry a standalone certificate. Orders 1 through 4 are supported. Arbitrary domain hypotheses, absolute
values, nested derivatives and symbolic orders with real parameters are
outside this rule. Other derivative methods retain their existing scope.
For derivatives of arbitrary (unspecified) real functions defined by the
limit of the difference quotient, see section 5.20.

An integral can have **real parameters**: letters other than the variable
of integration, written with `\forall` in front, over `\mathbb{R}` or
`\mathbb{R}^{+}`, and with the hypotheses `a \neq 0` or `a > 0` (joined by
`\land`) before `\implies`. A letter left free in an integral is a real
parameter too, with no hypothesis. With an infinite endpoint, see 5.40.

```latex
\forall a \in \mathbb{R}\ \int_{0}^{1} \sin(a x)\,dx                                     % solved by cases
\forall a \in \mathbb{R}\ \int x \cos(a x)\,dx                                          % solved by cases, + c
\forall a \in \mathbb{R}\ \left(a \neq 0 \implies \int_{0}^{1} \sin(a x)\,dx = \frac{1 - \cos(a)}{a}\right)
\forall a \in \mathbb{R}^{+}\ \left(\int_{0}^{1} e^{-a x}\,dx = \frac{1 - e^{-a}}{a}\right)
\forall a \in \mathbb{R}\ \left(\int_{0}^{1} \sin(a x)\,dx = \begin{cases} \frac{1 - \cos(a)}{a} & a \neq 0 \\ 0 & a = 0 \end{cases}\right)
```

When the antiderivative divides by a parameter, the answer is given by
cases, as books do: `\begin{cases} \frac{1 - \cos\left(a\right)}{a} & a \neq 0 \\ 0 & a = 0 \end{cases}`.
An answer by cases can also be stated: each case is an answer, `&`, and
its conditions, `a = 0` or `a \neq 0` joined by `\land`; the cases are
separated by `\\`. For an indefinite integral each case is written
`F + c`, with the same constant. The cases must cover every value of the
parameters that the hypotheses allow, and each is proved on its own.
Without the hypothesis `a \neq 0`, the statement
`\forall a \in \mathbb{R}\ \left(\int_{0}^{1} \sin(a x)\,dx = \frac{1 - \cos(a)}{a}\right)`
is false: at `a = 0` the integral exists and the right side does not.

An **integer parameter** is written with one `\forall` over `\mathbb{N}` or
`\mathbb{Z}` and a hypothesis before `\implies` that excludes `0` (`n \ge
1`); the claim may combine several definite integrals, with numbers in
front (the Fourier coefficients of a book). Each integral is computed for
every real `n \neq 0`, an absolute value `|\alpha x + \beta|` of the
variable splitting the interval at its zero, and the identity that remains
is decided over the integers (`\sin(\pi n) = 0`, `\cos(\pi n) =
(-1)^{n}`). The replacement has no certificate, and the verdict says so.

```latex
\forall n \in \mathbb{N}\ \left(n \ge 1 \implies \int_{-\pi}^{\pi} x^{2} \cos(n x) \, dx = (-1)^{n} \frac{4 \pi}{n^{2}}\right)
\forall n \in \mathbb{N}\ \left(n \ge 1 \implies \int_{-\frac{\pi}{2}}^{\frac{\pi}{2}} \cos(n x) \, dx - 2 \int_{\frac{\pi}{2}}^{\pi} \cos(n x) \, dx = \frac{4}{n} \sin\frac{n \pi}{2}\right)
```

The **limit of a sequence of integrals** is written `\lim_{n \to +\infty}`
followed by a definite integral, with the index `n` in the integrand, in
the endpoints, or in both; the value is a number, `+\infty` or `-\infty`,
and without it the limit is computed. This is how a book's "f_n tends to f
in L^p" is written: the limit of `\int |f_n - f|^p` is `0`. The index
counts from 1, and the variable of integration must be another letter.

```latex
\lim_{n \to +\infty} \int_{\frac{1}{n}}^{2\pi} \sin x \, dx = 0
\lim_{n \to +\infty} \int_{0}^{1} \left(n^{\frac{1}{2}} e^{-nx}\right)^{2} \, dx      % solved: 1/2
\lim_{n \to +\infty} \int_{0}^{1} n x e^{-n x^{2}} \, dx = \frac{1}{2}               % not the integral of the limit, 0
\lim_{n \to +\infty} \int_{0}^{n} \frac{1}{\sqrt{n}} \, dx = +\infty
```

The engine computes the integral in closed form for every real `n > 0`,
as for a real parameter, and then the limit of that closed form as the
limit of a sequence (rule 30p-1). When the integral has no closed form, or
is improper, the limit `0` is proved with a bound whose integral tends to
`0` (rule 30p-2), and any other value stated is refuted; the integral may be
oriented either way, and have infinite endpoints. A limit other than `0`
with no closed form, such as
`\int_{0}^{1} \frac{x}{1 + x^{2n}} \, dx \to \frac{1}{2}`, is not decided
yet (section 8).

```latex
\lim_{n \to +\infty} \int_{1}^{+\infty} \frac{\sin(nx)}{n x^{2}} \, dx = 0            % by a bound: 1/(n x^2)
\lim_{n \to +\infty} \int_{n}^{2n} \frac{e^{-x}}{x} \, dx                              % solved: 0
```

A computed derivative holds where the function and the formula are defined:
where the argument of an absolute value is zero the rules give no value.
When the formula, simplified, is defined everywhere, the mean value theorem
extends it to those points too (rule 27k-4), and the verdict says so:
`\frac{d}{dx}\left( x|x| \right)` gives `2 \cdot \left|x\right|` for every
real `x`, `0` included, with a certificate that covers `0` as well. For `|x|` the formula `\frac{x}{\left|x\right|}`
stays, and the answer says nothing about `x = 0`.

Inside a comparison the same points are decided one by one (rule 27l-1).
At a point `c` where the function is defined on both sides but the rules
give no derivative, the engine asks itself three limits: the limit of the
function at `c` (it must be the value there), and the limits of the formula
from the left and from the right. When the function is continuous at `c`,
each of the last two is the derivative from that side, by the mean value
theorem. If they coincide, their value is the derivative at `c`, and the
comparison is computed with it; otherwise the function has no derivative at
`c`, and the comparison does not hold there. So
`\forall x \in \mathbb{R}\ \left( \frac{d}{dx}\left( x|x| \right) = 2|x| \right)`
is proved, and `\{x \in \mathbb{R} \mid \frac{d}{dx}\left( |x| \right) > 0\}` is
`x > 0`. A set of solutions with a point where the derivative exists but the
rules do not give it is not answered yet.

### 5.6 Functions of several variables

```latex
f(x, y) = x^{2} y + (3x + 5y)^{2} \implies f_{x} = 2xy + 18x + 30y \land f_{y} = x^{2} + 30x + 50y
f(x, y) = x^{3} + y^{3} + xy \implies \nabla f(0, 0) = (0, 0) \land \det H_{f}(0, 0) < 0
f(x, y, z) = x^{2} + y^{2} + z^{2} \implies \{(x, y, z) \mid \nabla f(x, y, z) = (0, 0, 0)\}   % solved: the critical points
\lim_{(x, y) \to (0, 0)} \frac{xy}{x^{2} + y^{2}}                          % solved: the limit does not exist
\lim_{(x, y) \to (1, 2)} (x^{2} + y) = 3
```

The function is defined in the premise. The claims are about partial
derivatives, the gradient (`\nabla`) and the Hessian (`H_{f}`). The
critical points are asked for with the set of the points where the gradient
is zero: with two variables for any function whose gradient is a fraction of
polynomials, with three or four for a polynomial.

A limit in two variables names both variables and both coordinates of the
point, which are numbers: `\lim_{(x, y) \to (a, b)} f`, with `= \ell`,
`= +\infty`, `= -\infty`, with `\nexists` in front, or without anything to
ask for it. The limit is taken within the domain of the function. The
program shows that it does not exist, or that a value is wrong, along lines,
parabolas and cubics through the point, and along the curves `y = m x^{k}`
(or `x = m y^{k}`) with `k` up to 8 where two monomials of the numerator or
of the denominator balance (the Newton polygon, rule 29q-1): so
`\frac{x^{4} y}{x^{8} + y^{2}} = 0` is false along `y = x^{4}`. It gives the
value when the function is continuous at the point. A limit that exists at a
point where a fraction of polynomials is not defined, such as that of
`\frac{x^{2} y}{x^{2} + y^{2}}` at `(0, 0)`, is proved with an estimate
(chapter 195): with `N` the square of the distance from the point and `L`
the value, `(f - L)^{2} \le g N^{e_{1}} + g N^{e_{2}}`, a polynomial
inequality proved by the weighted means of its terms, and the squeeze
theorem gives the limit. The `limit-squeeze` version 2 certificate checks
the original LaTeX, including every divisor before cancellation, and the
written answer or truth value. An exact finite limit along a curve or ray
may supply a candidate. The uniform estimate establishes whether it is the
limit. Within the estimate's two-to-six-variable fragment, this also
answers value requests and refutes incompatible claims, including
`\nexists \lim`. Use `checker --expect SOURCE RESULT FILE` with the original
formula and the written answer, `true` or `false`. Historical certificates
without a version line verify the rational expression written in the
certificate and do not support this source comparison.

To prove nonexistence the engine can supply two nonzero integer directions.
The `limit-rays` checker substitutes the two rays into the original expression
and computes their right-hand limits independently. Distinct limits, including
at least one finite value, settle an explicit nonexistence claim, a proposed
finite value, or a request for the limit. Equal directional limits leave
existence open until an estimate or another proof applies.

### 5.7 Sets

```latex
(S \setminus T) \setminus V = S \setminus (T \cup V)                       % proved for every choice of the sets
(S \cup T) \cap S = S
\exists V \left( S \cup V = S \right)                                      % "there is a set": no certificate
```

Capital letters without a subscript are sets. The operations are `\cup`,
`\cap`, `\setminus`, `\subseteq`, `\mathcal{P}(S)` and `\times`.

**The number of elements.** `|S|` is the number of elements of `S`. Compared
with a written number (`|S| = 3`, `|S| \le 2`) it is read for any set. With a
letter, it is read through the counting laws (rule 28v of `main.c`):
`|\mathcal{P}(A)| = 2^{|A|}`, `|A \times B| = |A| \cdot |B|` and
`|B^{A}| = |B|^{|A|}`, with `0^{0} = 1`.

```latex
n \in \mathbb{N}_{0} \land |S| = n \implies (|\mathcal{P}(S)| = 2^{n})
m, n \in \mathbb{N} \land |S| = m \land |T| = n \implies (|T^{S}| = n^{m})
n \in \mathbb{N}_{0} \land |S_{1}| = n \land |S_{2}| = n + 1 \implies (|S_{1} \times S_{2}| = n^{2} + n)
```

The form:

- the premise is a conjunction, before the only `\implies`, of declarations
  of lowercase letters (`m, n \in \mathbb{N}`) and of conditions on numbers;
- every set of the statement is bounded in the premise by `|S| = e`,
  `|S| \le e` or `|S| < e`, with `e` an expression of numbers: the laws hold
  only for finite sets;
- a set appears only inside `|\ldots|`, built from capital letters (with a
  numeric subscript, `S_{1}`) with `\mathcal{P}`, `\times` and powers
  `B^{A}`: `x \in S`, `S \neq \emptyset`, `\cup`, `\cap`, a set given by a
  rule and `\infty` are not read this way.

The program rewrites the statement into one about numbers, with a new
letter in `\mathbb{N}_{0}` for each `|S|`, and decides that one; when the
rules for numbers cannot decide it (often with a bound `|S| \le e`, which
leaves two letters and an order), the answer says so. Every
expression written by the laws is checked again by listing the parts, pairs
and maps of sets of 0 to 3 elements. The answer is `PROVED with the counting
laws, then ...` or `FALSE`, with the sizes of the sets of the counterexample
(`m = |S|`), and without a certificate: the laws are not in the certificate
notation.

### 5.8 Maps, relations, structures

**Signs and difference quotients (18p-28, 18p-29).** For total real maps,
the existing application abstraction also supports bounded polynomial
positivity and symbolic divisions in the universally quantified claim:

```latex
f\colon\mathbb{R}\to\mathbb{R}\implies\forall c,h\in\mathbb{R}\ (h>0\land f(c+h)\le f(c)\implies \frac{f(c+h)-f(c)}{h}\le0)
```

This is proved with an independently checked certificate. With `h<0`,
the conclusion must instead be nonnegative. At `h=0` the quotient is
undefined, and an unconditional comparison can be false (section 7).


A property is written out with its definition. The program does not know
words such as "injective", "symmetric" or "group".

```latex
(f \colon \mathbb{N}_{0} \to \mathbb{N}_{0} \land \forall n \in \mathbb{N}_{0}\ (f(n) = 3n))
    \implies \forall a, b \in \mathbb{N}_{0}\ (f(a) = f(b) \implies a = b)          % injective
(f \colon \mathbb{Z} \to \mathbb{Z} \land \forall n \in \mathbb{Z}\ (f(n) = n + 5))
    \implies \forall y \in \mathbb{Z}\ \exists x \in \mathbb{Z}\ (f(x) = y)          % surjective
f \colon S \to T \implies (\forall X, Y \subseteq S\ (f(X \cup Y) = f(X) \cup f(Y)))
(\perp \colon S \times S \to S \land u \in S \land v \in S \land \forall x \in S\ (u \perp x = x)
    \land \forall x \in S\ (x \perp v = x)) \implies u = v                           % the identity is unique
```

Both the declaration and the rule go in the premise:

- a map is declared with `f \colon A \to B`, and its rule is written as
  `\forall x \in A\ (f(x) = \ldots)`;
- an operation is written with a symbol such as `\ast`, `\star`, `\circ`,
  `\perp` or `\oplus`;
- a relation given by a rule is written as
  `R = \{(x, y) \in A \times B \mid \ldots\}`.

**Maps without a rule.** A map can also be declared with only some of its
properties: a value at a point, a recursion that names the map itself, a
contract such as `h(x) \ge x` for `x \ge 0`, a relation with another map.
These are the verification conditions of programs with functions:

```latex
(f \colon \mathbb{N}_{0} \to \mathbb{Z} \land f(0) = 0 \land \forall n \in \mathbb{N}\ (f(n) = f(n - 1) + n))
    \implies \forall i, s \in \mathbb{N}_{0}\ (s = f(i) \land i < 10 \implies s + i + 1 = f(i + 1))
g \colon \mathbb{Z} \to \mathbb{Z} \implies \forall x, y \in \mathbb{Z}\ (x = y + 1 \land g(x) > 0 \implies g(y + 1) > 0)
h \colon \mathbb{Z} \to \mathbb{Z} \implies \forall x, r \in \mathbb{Z}\ (x \ge 0 \land r = h(x) \land h(x) \ge x \implies r + 1 > x)
(h \colon \mathbb{Z} \to \mathbb{Z} \land \forall x \in \mathbb{Z}\ (x \ge 0 \implies h(x) \ge x))
    \implies \forall y \in \mathbb{Z}\ (y \ge 5 \implies h(y) \ge 5)
```

The form (rule 18p-22 of `main.c`):

- the premise holds the declarations of maps of one argument and of
  operations, and hypotheses that are either conditions without
  quantifiers (`f(0) = 0`) or a chain of `\forall` followed by a condition
  without quantifiers (`\forall n \in \mathbb{N}\ (f(n) = f(n - 1) + n)`);
- the conclusion is a chain of `\forall` followed by a condition without
  quantifiers;
- the conditions are comparisons (`=`, `\neq`, `<`, `\le`, `>`, `\ge`)
  between polynomials, with applications of the declared maps inside,
  joined by `\land`, `\lor`, `\lnot`, `\implies`, `\iff`; a division only
  by a written number, and not among the integers;
- every set, of the letters and of the maps, is of one kind: integers
  (`\mathbb{Z}`, `\mathbb{N}`, `\mathbb{N}_{0}`), rationals or reals,
  without points taken out.

A map `f \colon A \to B` is read as a function on all the numbers of that
kind whose values at the points of `A` lie in `B`: so the conclusion may
name `f(i + 1)`, and where every argument lies in `A` this reading says the
same as that of a map from `A` to `B`. A rule of a map, `\forall x \in A\
(f(x) = \ldots)`, is a hypothesis like the others, used where the engine
has proved that it defines a map. The engine names each value of a map by a
letter, takes the hypotheses at the points that the statement names (and at
the points these give, up to a depth of four) and decides the statement with
the letters by Fourier–Motzkin elimination. The answer is `PROVED by
instances of the hypotheses and Fourier-Motzkin elimination`, with a
`functions` certificate; `FALSE` with maps built from a point
(`counterexample x = 1, y = 0, g(1) = -1, g(0) = 0`) only when every
hypothesis is without quantifiers and every argument at the point lies in
the domain of its map; otherwise `NOT PROVED`, because with a `\forall`
among the hypotheses the instances taken may not suffice, and outside its
domain a map has no value. Hypotheses
that contradict each other at the points used (`f(0) = 0 \land f(0) = 1`,
or `f(0) = -1` with `f \colon \mathbb{N}_{0} \to \mathbb{N}_{0}`) give
`NOT PROVED`, never a proof. Hypotheses can also stand inside the
conclusion, under the `\forall` whose letters they name, and with
hypotheses in the array property fragment the answer can be `FALSE` even
with a `\forall` among them: section 5.35.

**Compositional bijections (28w).** In addition to the earlier grammar for
`A \sim B`, the engine can compare Cartesian products, power sets and sets
of functions whose domains or ranges are themselves built from sets:

```latex
(A^{B})^{C} \sim A^{B \times C}
(B \cap C = \emptyset) \implies (A^{B \cup C} \sim A^{B} \times A^{C})
(A \times B)^{C} \sim A^{C} \times B^{C}
```

The method normalizes the expressions through actual bijections: currying,
restriction to disjoint domains, pairing of coordinate functions and
permutation and reassociation of Cartesian products. Every step is checked
by the independent `set-isomorphism` certificate. Disjointness must follow
from explicit hypotheses on the named sets (pairwise hypotheses are enough
for nested unions). No choice principle is used, and empty sets are allowed.
The fallback grammar accepts a single equinumerosity, optionally preceded
by a conjunction of nonemptiness and disjointness hypotheses. If no such
bijection is found, the older proof methods remain available. This is not a
general decision procedure for arbitrary cardinalities.

### 5.9 Matrices and linear systems

```latex
\det \begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix} = -2
\begin{pmatrix} 1 & 1 & 2 \\ 1 & 0 & 1 \\ -2 & 4 & 0 \end{pmatrix}^{-1} =
    \begin{pmatrix} -2 & 4 & \frac{1}{2} \\ -1 & 2 & \frac{1}{2} \\ 2 & -3 & -\frac{1}{2} \end{pmatrix}
\{(x, y, z) \in \mathbb{R}^{3} \mid \begin{cases} x + y + z = 1 \\ 3x + 3y - 2z - 2 = 0 \\ z = 1 \end{cases}\} = \emptyset
\{x \in \mathbb{R}^{3} \mid \begin{pmatrix} 1 & 1 & 1 \\ 2 & 0 & 1 \\ 3 & -1 & 1 \\ 2 & 4 & 3 \end{pmatrix} x = 0\}
    = \{t (1, 1, -2) \mid t \in \mathbb{R}\}
```

**Matrices with letters.** The entries of a matrix may carry letters when
the statement places them in a set, as in any statement with quantifiers.
A letter can stand inside a determinant or a trace, and two matrices can be
compared with `=`, `\neq` or, for integer letters, `\equiv` with a modulus:

```latex
\forall a, b, c, d \in \mathbb{Z}\ \exists p, q \in \mathbb{Z}\
    (\begin{pmatrix} a & b \\ -b & a \end{pmatrix} \begin{pmatrix} c & d \\ -d & c \end{pmatrix}
     = \begin{pmatrix} p & q \\ -q & p \end{pmatrix})                     % a set of matrices closed under product
\forall a, b \in \mathbb{Z}\ (\lnot (\begin{pmatrix} a & -b \\ b & a \end{pmatrix} \equiv 0 \pmod{3})
    \implies \exists c, d \in \mathbb{Z}\ (\begin{pmatrix} a & -b \\ b & a \end{pmatrix}
     \begin{pmatrix} c & -d \\ d & c \end{pmatrix} \equiv I \pmod{3}))     % inverses in M_2(Z_3)
\{k \in \mathbb{R} \mid \begin{pmatrix} k & 1 \\ 1 & k \end{pmatrix} = \begin{pmatrix} 0 & 1 \\ 1 & 0 \end{pmatrix}\}   % solved: k = 0
```

The grammar of a comparison:

```
comparison := side ('=' | \neq | \ne) side  |  side \equiv side \pmod{m}
side       := a sum of products of matrices, powers, I, 0, determinants and traces
```

Two matrices are equal when they have the same size and the same entries,
and congruent modulo `m` when their entries are: the comparison is read
entry by entry. A matrix over `\mathbb{Z}_{n}` is written with integer
entries and compared with `\equiv ... \pmod{n}`. Rules of writing:

- a comparison is a whole atom: it begins at the start of the statement,
  after `(`, after a connective (`\land`, `\lor`, `\implies`, `\iff`,
  `\lnot`) or `\mid`, or after the space `\ ` that follows a quantifier, and
  it ends before `)` or a connective. A negation is written
  `\lnot (A \equiv B \pmod{m})`;
- a number times a matrix is written after the matrix, `A (a + d)`, or
  inside its entries; `2 \begin{pmatrix} ... \end{pmatrix} = ...` is refused,
  because the reader could not tell where the comparison begins;
- the two sides must have the same size; a matrix is not compared with a
  number (the `0` alone is the zero matrix of the other side's size), and
  matrices are not ordered with `<` or `\le`;
- at most 24 different lowercase letters in one side, and inside one side
  no inverse, no rank and no division by a letter.

**Fixed-size polynomial identities.** A single equality between matrices,
preceded only by universal quantifiers over all of `\mathbb{R}`,
`\mathbb{Q}` or `\mathbb{Z}` (and optionally the matrix definitions before
those quantifiers), can use sparse exact polynomial expansion (32g-2).
The engine subtracts corresponding entry polynomials. Zero differences
prove the identity; a nonzero polynomial yields an integer point, found
by specializing one coordinate at a time (32g-3), then both original sides
are evaluated exactly there. The independent checker expands the original
identity or recomputes the original sides at the written point. Both
verdicts carry checked certificates when the checker succeeds.

```latex
\forall a,b,c,d,f \in \mathbb{Z}\ (\begin{pmatrix} a+b & c \\ d & f \end{pmatrix}^2
    = \begin{pmatrix} (a+b)^2+cd & (a+b)c+cf \\ d(a+b)+fd & dc+f^2 \end{pmatrix})
\forall a,b,c,d,f \in \mathbb{Z}\ (\begin{pmatrix} a(a-1) & b-b \\ c-c & d-d+f-f \end{pmatrix} = 0)
```

The first is `PROVED`; the second is `FALSE` (for example `a = 2` and
all the other letters zero). The sparse route counts generated monomials
before cancellation, with a work limit of 500,000, a size limit of 256
matrix entries and at most eight rows for its determinant expansion.
The canonical monomials of chapter 4 allow up to eight distinct factors.
If the sparse route cannot finish, the earlier interpolation method can
still decide the statement; when neither can, the result stays undecided.
The rule is about fixed dimensions and polynomial entries; it does not
establish a theorem for every symbolic matrix dimension.

**Greek names (31t, 31t-2, 31t-3, 32g-4, 37f-1, 55a-1, C4.1).**
Use LaTeX commands for Greek letters, for example `\alpha`, `\theta`,
`\lambda`, `\varepsilon`, `\Sigma` and `\Omega`. Mathematical readers
that already support a name keep their native interpretation. Otherwise a
shared lexical adapter translates each distinct Greek name into a fresh
Latin name of the same case, and the ordinary parser checks its binding,
type, and scope. This covers the usual lowercase and variant commands and
uppercase Greek commands. `\pi` remains the constant; `\delta`,
`\epsilon`, `\varepsilon` and `\Gamma` in tensor notation keep their
special meanings. Greek tensor names and indices are handled by the
native tensor reader, including the requirement to declare the origin of
Greek indices. Names inside literal command groups are not rewritten.

```latex
\forall \alpha,\beta\in\mathbb{Z}\ ((\alpha+\beta)^2=\alpha^2+2\alpha\beta+\beta^2)
\forall \alpha\in\mathbb{Z}\ \exists \beta\in\mathbb{Z}\ (\beta=\alpha+1)
\lim_{\theta\to0}\frac{\sin\theta}{\theta}=1
\frac{d}{d\theta}\sin\theta=\cos\theta
\int_0^1\theta^2\,d\theta=\frac13
\{\lambda\in\mathbb{R}\mid \lambda^2=4\}
\forall \nu\in\mathbb{N}\ \forall \Sigma\in\mathbb{R}^{\nu\times\nu}\ (\operatorname{ev}_{t,\Sigma}(\det(tI_\nu-\Sigma))=0)
\sum_{\kappa=0}^{\infty}(\frac12)^\kappa=2
```

The verdict records any alias correspondence. Existing proof, solution
and certificate formats may still contain the Latin aliases; the checker
verifies the renamed statement, not the LaTeX name conversion. For a
point given from outside, always use the names in the original statement:
`--at '\alpha = 2, x = 3'`. In Quaerens CS Greek names may occur in
declarations, assignments, conditions, loop invariants and measures;
`--cs --at '\alpha = 2, x = 2'` uses the original names, as do program
counterexamples. Internal aliases are not accepted as input names.

Renaming adds no proof rule: the original restrictions of each grammar
and the certificate language still apply. The adapter cannot allocate
more names than there are fresh letters in the single-letter reader, and
fixed notation (such as the formal polynomial indeterminate `t`) remains
fixed. Greek letters in the bound index of a function sequence are mapped
to the internal sequence index only when the function-sequence parser
accepts that interpretation. Malformed or out-of-scope names are not
accepted by the adapter. Unicode Greek input is not added.

**Square matrices of symbolic dimension (31u, 32i).** Start with a
universal positive natural dimension, then declare square matrices of that
size over a single ring `\mathbb{Z}`, `\mathbb{Q}` or `\mathbb{R}`. A
matrix over its formal polynomial ring is written, for example,
`\mathbb{R}[t]^{n\times n}`. The indeterminate is `t` and is not a real
variable to be quantified. Use the same dimension letter throughout.
The identity is `I_n` (or `I_{n}`), and `0` as the other member of a matrix
equality denotes the zero matrix. Products are juxtaposed or written with
`\cdot`. Nonnegative integer powers and powers `n` and `n-1` are read.
Write operator arguments in parentheses: `\det(M)`,
`\operatorname{adj}(M)`, `\operatorname{tr}(M)`. The zero polynomial
has degree minus infinity; matrix degree is the maximum of the entry
degrees. The supported degree bounds are a nonnegative integer, `n` or
`n-1`. The supported implication has one matrix equality as premise and
one as conclusion; adjacent chained equalities are also read.

For a formal matrix polynomial `P(t) = \sum_{k=0}^{d} B_k t^k`,
`\operatorname{ev}_{t,A}(P)` means **right evaluation**
`\sum_{k=0}^{d} B_k A^k`. For a scalar polynomial, first embed every
coefficient as a scalar multiple of the identity. In particular,
`\operatorname{ev}_{t,A}(\det(t I_n - A))` means: expand the determinant
as a scalar polynomial `\sum c_k t^k`, then compute `\sum c_k A^k`.
It does **not** substitute a matrix for `t` inside the determinant;
`\det(A I_n-A)=0` is a different statement and cannot establish the
characteristic polynomial identity. Right evaluation is not a ring
homomorphism for matrix coefficients: the factor must be on the right.

```latex
\forall n\in\mathbb{N}\ \forall M\in\mathbb{R}^{n\times n}\
  (\operatorname{adj}(M)M=M\operatorname{adj}(M)=\det(M)I_n)
\forall n\in\mathbb{N}\ \forall A\in\mathbb{R}^{n\times n}\
  (\operatorname{deg}_{t}(\operatorname{adj}(tI_n-A))\le n-1)
\forall n\in\mathbb{N}\ \forall A\in\mathbb{R}^{n\times n}\ \forall P,Q\in\mathbb{R}[t]^{n\times n}\
  (P=Q(tI_n-A)\implies\operatorname{ev}_{t,A}(P)=0)
\forall n\in\mathbb{N}\ \forall A\in\mathbb{R}^{n\times n}\
  (\operatorname{ev}_{t,A}(\det(tI_n-A))=0)
```

The first three are the general cofactor, degree and right-factor rules;
the last is Cayley--Hamilton. All four are `PROVED`, with the algebraic
steps and their dependencies written in the proof and `--graph-json`.
A separate exact check expands generic matrices of dimensions 1, 2, 3
and 4, using degree-one generic polynomial variables when declared, and
right Horner evaluation. This finite check is not the general proof.
The standalone `symbolic-matrix` certificate (checker chapter 34)
reconstructs a typed acyclic expression graph, validates the matrix ring,
polynomial degree bounds, premises and each equality rule. The
right-factor rule checks the order of the factors and the evaluation
matrix; it uses the coefficient identity and the finite telescoping sum,
not commutative scalar multiplication. Its verification budget is
100,000 units. The fixed-size matrix certificates are unchanged.
Symbolic refutations still carry an explicit exact matrix witness rather
than this universal proof certificate. In a false symbolic claim a concrete integer
matrix witness can be found by exact computation. For example, replacing
`- A` with `+ A` in the last formula is `FALSE` at `n = 1, A = [[1]]`.
The reader and rules cover this fragment, not arbitrary linear algebra
or all identities of matrix polynomials; other claims are left undecided.
The work limit of the fixed-size recheck is the sparse budget of 32g-2,
with polynomial degree at most 16 and up to six declared matrices; an
incomplete recheck never produces `PROVED`.

#### Rank with an explicit scalar domain

Chapter 140 reads a rank request whose field is part of the formula:

```latex
\operatorname{rank}_{\mathbb{Q}}(\begin{pmatrix}1&1\\1&-1\end{pmatrix})
\operatorname{rank}_{\mathbb{F}_{2}}(\begin{pmatrix}1&1\\1&-1\end{pmatrix})=1
\operatorname{rank}_{\mathbb{C}}(\begin{pmatrix}1&i\\-i&1\end{pmatrix})\ne 2
\operatorname{rank}_{\mathbb{Q}}(0_{0\times 3})=0
```

Without a comparison the request asks for the exact integer rank. A
comparison may be `= k`, `\ne k` or `\neq k`, where `k` is a nonnegative
integer literal. A false comparison is refuted with the certified actual
rank. The domain matters: the first matrix above has rank 2 over Q and
rank 1 over the field with two elements.

| Domain written | Exact entries this frontend computes |
|---|---|
| `\mathbb{Q}` | rational numbers |
| `\mathbb{R}` | rational numbers, considered as real scalars |
| `\mathbb{C}` | rational real and imaginary coordinates; `i` is the imaginary unit |
| `\mathbb{F}_{p}` | elements of the prime field, for a checked prime `2 <= p <= 2147483647` |

Matrix entries use integers, fractions, sums, differences, products and
integer literal powers, including negative powers of nonzero elements.
No free scalar parameter is accepted. A root or a transcendental constant
requires a scalar representation that this rank frontend does not yet
compute. Over R and C the field is unrestricted mathematically, while the
written entries must belong to the exact subfield represented above.
There is no floating-point tolerance or numerical zero test.

The input is a `pmatrix`, `bmatrix`, `matrix` or `array` literal, or the
zero matrix `0_{m\times n}` with explicit nonnegative dimensions. Zero
rows, zero columns and the `0` by `0` matrix are valid; they have rank
zero. Empty matrix environments are not a notation for these shapes.
Storage and arithmetic budgets still apply when a dimensioned zero
matrix has nonzero size.

Every arithmetic operation over F_p is performed in that field. In
particular, `\frac{1}{5}\cdot 5` is undefined over F_5: a later
cancellation does not excuse a zero divisor. Composite characteristics
are refused. A rank request over Z is also refused by this frontend:
module rank and integer normal forms require their own semantics, and
the program does not silently replace Z by Q.

A decided result requires a `linear-algebra` certificate of family
`rank-v1`. It records the original source bytes, field, input and requested
comparison, followed by four exact matrices C, F, G and H. The checker
independently reads the source and verifies

```text
A = C F,          G A H = I_r.
```

The first identity gives rank at most r, and the second rank at least r.
Zero-size factors retain their dimensions. The checker does not run the
engine's elimination, and a certificate for a different source or field
cannot justify the request. If independent verification does not finish
or does not accept, no `PROVED`, `FALSE` or `SOLVED` verdict is published.

The proof PDF figures show the exact rank and scalar domain in the
title. The input matrix highlights the basis columns when the verified
factors select them directly. The table for F shows how to reconstruct
column j of A from the ordered columns of C. Large matrices are paginated
with their original row and column indices. Ellipses indicate abbreviated
entries whose exact values remain in the proof and certificate.

The backend reuses the existing rational elimination for Q and rational
entries over R. It adds field arithmetic for Q(i) and F_p. Its shared
representations distinguish exact, symbolic, algebraic, approximate,
certified-bound, conditional, partial and unresolved objects; naming a
representation does not mean an algorithm for it is implemented. Dense
working tables have a 128 MiB budget and arithmetic has an operation
budget. The common multiprecision pool has its separate 256 MiB limit,
with the existing per-number exact-integer limit. Exceeding any budget
leaves the request undecided.


#### Compositional spaces and linear maps

Chapter 141 composes exact operations over the same implemented fields.
`kernel(A)`, `image(A)` and `span(A)` return spaces; `basis(S)` returns an
ordered column basis, while `dim(S)`, `rank(A)` and `nullity(A)` return
integers. Space sums, intersections and valid internal direct sums use
`+`, `\cap` and `\oplus`. Matrix expressions admit products, sums,
differences, nonnegative integer powers, inverse `^{-1}`, transpose `^T`
and conjugate transpose `^*`; `dual(A)` is the algebraic transpose.

```latex
\operatorname{basis}_{\mathbb{Q}}(\operatorname{kernel}_{\mathbb{Q}}(\begin{pmatrix}1&2&3\\2&4&6\end{pmatrix}))
\operatorname{dim}_{\mathbb{R}}(\operatorname{span}_{\mathbb{R}}(\begin{pmatrix}1\\0\end{pmatrix})+\operatorname{span}_{\mathbb{R}}(\begin{pmatrix}0\\1\end{pmatrix}))
\operatorname{basis}_{\mathbb{R}}(\mathbb{R}^{3}/\operatorname{span}_{\mathbb{R}}(\begin{pmatrix}1\\1\\0\end{pmatrix}))
```

A quotient retains its numerator and denominator spaces. The returned
columns are representatives of basis classes, displayed as
`[B_Q]_{\operatorname{span}_{D}(B_U)}`. `coordinates(x,basis(S))` checks
membership and returns coordinates in that particular ordered basis. For a
quotient, x must be written `[v]_{U}` with the same denominator space; only
the U coordinates are discarded. Ordinary and quotient coordinates take
one vector at a time. A different ordered basis can give different numbers.

`S^{\circ}` is the algebraic annihilator. `S^{\perp}` is the orthogonal
complement for the standard positive-definite inner product over Q, R or C.
It is not enabled as a positive-definite operation over a prime field.
`rightinverse(A)` returns B only after checking AB=I. Undefined constructions,
such as an inverse of a singular matrix or V/U with U not contained in V,
remain undecided with a reason.

All explicit field annotations in a query must agree. On a closed finite
query with no field annotation, rational entries use R; an occurrence of
the imaginary constant i in the literal syntax selects C, even if it later
cancels. Other free scalar letters are refused by this finite reader. An
explicit R annotation with i is refused and is never retried over C.
A one-by-one matrix can be compared with an integer by embedding that
integer into the field. Larger matrices and spaces cannot be compared to
a scalar integer. These conventions do not rewrite quantified scalar
variables into constants.

`linear-algebra/spaces-v1` certificates bind the exact source, field,
postorder typed AST, every intermediate value, and the written answer.
The independent checker reconstructs the AST and verifies products only:

| Construction | Complete witness |
|---|---|
| Kernel | AV=0, TV=I, GA+VT=I |
| Image/span | A=BF, B=AH, LB=I |
| Sum | Image of the concatenated bases |
| Intersection | Complete kernel of [B1,-B2], followed by a complete image certificate |
| Quotient | P=[BU,BQ] is an independently verified basis of V |

A list of null vectors alone is not a kernel certificate. The identity
GA+VT=I is the completeness argument. Rational kernels reuse the existing
linear-system solver; C and prime fields reuse the typed rank factors.
There is no second rational elimination implementation. Every intermediate
operation respects the existing exact arithmetic and table budgets.

Parameter families, universal coordinate formulas and abstract dimension
theorems use their separate typed readers and certificate extensions.
Unknown extension operators are parsed for cooperating backends and are not
solved merely because their names are recognized.

#### Polynomial and matrix carriers; structurally defined linear maps

A finite object carrier is part of the mathematical type:
`D^n`, `D[x]_{\le N}`, or `D^{r\times c}`. A polynomial of degree at most
N and a coordinate vector of length N+1 remain different objects even
though both have N+1 coordinates. Polynomials use increasing powers of the
written indeterminate; matrices use row-major entries.

Homogeneous linear constraint sets can be used wherever a space is expected:

```latex
\operatorname{basis}_{\mathbb{Q}}(\{p\in\mathbb{Q}[x]_{\le 3}\mid p(0)=0\land p(1)=0\})
\operatorname{dim}_{\mathbb{R}}(\{A\in\mathbb{R}^{3\times3}\mid\operatorname{tr}(A)=0\})
\operatorname{basis}_{\mathbb{R}}(\{A\in\mathbb{R}^{3\times3}\mid A^T=-A\})
```

The reader constructs the coefficient matrix of the equations with generic
bound coefficients. It supports linear sums, differences, scalar products,
constant matrix products, transpose, trace, individual matrix entries
`A_{i,j}`, polynomial evaluation at closed exact scalars, and differentiation
in the declared indeterminate. Products need a constant factor. Inhomogeneous
and nonlinear predicates are refused as subspace constructions. The returned
kernel certificate proves both necessity and sufficiency of all constraints.
`Subspace(S,V)` checks inclusion between the two certified spaces of the same
carrier; it may prove or refute that inclusion.

A linear map is written `(v\in C\mapsto E(v))`. The codomain comes from its
body. A tuple of scalar functionals is a coordinate vector, and a single
scalar functional has one coordinate. The map is accepted only when its
constant coefficient is zero. This is a structural coefficient calculation
for arbitrary objects, not a check on sampled input vectors.

```latex
\operatorname{kernel}_{\mathbb{R}}((p\in\mathbb{R}[x]_{\le3}\mapsto(p(0),p(1),p(2))))
\operatorname{rightinverse}_{\mathbb{R}}((p\in\mathbb{R}[x]_{\le3}\mapsto(p(0),p(1),p(2))))
\operatorname{matrix}_{\mathbb{Q}}((p\in\mathbb{Q}[x]_{\le2}\mapsto\frac{d}{dx}p),(1,x,x^2),(1,1+x,1+x+x^2))
```

`matrix(T,B,C)` first proves that the two written lists are full ordered
bases. With inverse basis matrices BI and CI it checks both inverse
identities and C X=T B for the returned matrix X. Polynomial and matrix
carriers use ordered lists of their objects; coordinate carriers use matrices
of columns. Kernel/image basis answers retain polynomials or matrices in the
original carrier. Map and inverse answers are their coordinate matrices in
the documented canonical orders, with their input/output carriers retained
in the graph and proof. A numerical representation in explicitly supplied
bases returns coordinate vectors in those bases on a subsequent kernel
request; it is not silently read as monomial coefficients.

Differentiation preserves the original degree bound by padding missing high
coefficients with zero, so it is an endomorphism. Its arithmetic respects the
field characteristic. `nilpotencyindex(T)` returns the least positive k with
T^k=0 after verifying all consecutive products and T^(k-1) nonzero. On the
zero-dimensional space k=1. `powers(T)` returns the exact finite prefix and
the zero tail for **every** nonnegative exponent:

```latex
\operatorname{powers}_{\mathbb{Q}}((p\in\mathbb{Q}[x]_{\le4}\mapsto\frac{d}{dx}p))
```

This powers backend requires nilpotence. A nonnilpotent map needs the separate
canonical-form backend; a finite list of powers is not reported as a complete
family. Products of polynomials must remain within the declared degree bound
at every node, and this extension does not infer a larger codomain for x p.
Non-coordinate dual-space answers still require an explicit functional
representation; they are not printed as though covectors were polynomials.
These restrictions and exhausted arithmetic/table/text budgets leave the
request undecided with a reason.

The existing source-bound `spaces-v1` envelope now includes structural
constraint/map/list leaves, verified representations and complete nilpotent
power chains. The checker rebuilds coefficient maps with its own parser and
arithmetic. The graph exposes `linear_algebra_carrier` nodes, canonical
coordinate order, bound object names, structural input maps, exact values and
all powers through the verified zero threshold. Ordinary typed integer,
matrix and space operations retain their existing witness identities.



### 5.10 Indices and tensors

```latex
\varepsilon_{ijk}\varepsilon_{ijk} = 6
g_{ij} = \operatorname{diag}(1, 1) \land A^{i} = (1, 2) \land B_{i} = (3, 5) \implies A^{i} B_{i} = 13
```

The Einstein convention applies in a declared finite dimension. With a metric,
a contracted index appears once above and once below; all free indices keep
the same variance. A written `\sum` makes an existing contraction explicit:
its index must occur exactly twice in **every** product obtained by distributing
its body. Two explicit summation scopes for the same index may not overlap.
Separate summands can reuse a bound name. Thus `\sum_i(\delta_{ii}+1)` and
`\sum_i\sum_i\delta_{ii}` are rejected instead of silently changing their meaning.

A full constant metric uses an explicit operator, so an ordinary tensor table
is never interpreted as an implicit metric:

```latex
g_{ij}=\operatorname{Metric}(\begin{pmatrix}2&1\\1&2\end{pmatrix})\implies g^{12}=-\frac{1}{3}
g_{ij}=\operatorname{Metric}(\begin{pmatrix}0&1\\1&0\end{pmatrix})\land v^i=(1,2)\implies v_i v^i=4
```

`Metric` accepts square symmetric nonsingular matrices with rational constant
entries, including indefinite matrices and matrices requiring a row pivot.
Both indices must be lower or both upper. An upper declaration gives the
inverse metric. Raising and lowering use every matrix entry. Singular,
nonsymmetric, nonconstant and mismatched declarations are rejected.
Rational functions of coordinates remain supported in `diag(...)`.

The `Components` operator gives a tensor of any supported positive rank by a
flat list. Its subscript is the dimension; the written tensor indices specify
its rank and variance. Exactly `dimension^rank` entries are required, with the
last index varying fastest. Entries may be rational polynomials in scalars or
numeric components of arbitrary tensors, but may not reference a given tensor.
The resource limits of the finite expansion still apply.

```latex
T_{ijk}=\operatorname{Components}_{2}(1,2,3,4,5,6,7,8)\implies T_{212}=6
```

Signed permutation hypotheses express symmetry, antisymmetry and their
higher-rank counterparts. Every index on the left must occur exactly once
on the right, and the permutation must preserve the declared variance.
Multiple hypotheses give generators of all the resulting component relations.

```latex
S_{ij}=S_{ji}\implies\varepsilon_{ijk}S_{jk}=0
T_{ijk}=-T_{jik}\land T_{ijk}=-T_{ikj}\implies\varepsilon_{ijk}T_{ijk}=6T_{123}
```

A symmetry must be declared in the tensor's original index positions. A given
tensor cannot also be declared as an arbitrary tensor with symmetry assumptions.
One independent component is retained per consistent signed orbit; a negative
cycle forces that orbit to zero. The checker reconstructs these orbits itself.
A separate index-range premise such as `i\in\{1,2,3\}` declares the dimension
when neither a metric, a component declaration, a quantifier nor epsilon does.

For a Cartesian identity with no hypotheses, `TensorIdentity` supplies the
dimension and enables an independently parsed source certificate:

```latex
\operatorname{TensorIdentity}_{3}(A_i B_i=B_i A_i)
\operatorname{TensorIdentity}_{3}(\delta_{ij}a_j=a_i)
\operatorname{TensorIdentity}_{2}((A_i B_i)^2=A_i B_i A_j B_j)
```

This wrapper supports Latin tensor and index names, integer and rational
coefficients, parentheses, sums, products, positive integer powers of
scalars, delta and epsilon. Write a negative
fraction as `-\frac{1}{2}`: the two fraction arguments are nonnegative integer
literals and the denominator is nonzero. Its indices run
from `1` to `d`; free indices are implicitly universal. Each tensor must keep
its rank and upper/lower positions. Explicit sums, quantifiers, Greek names,
metric/component/symmetry hypotheses and other operators are rejected inside
this wrapper. The legacy tensor syntax remains available with its own
certificate contract.

In the wrapper, a numeric superscript is an exponent. Use braces for
multiple digits. Its base must have no free tensor indices, so
`a_1^2` and `(A_i B_i)^2` are both scalar powers. Evaluate the contraction
inside the base first. Its summed names are local and may also appear
outside the power, as in `(A_i B_i)^2 A_i` with a free outer `i`.

An `indices-source` certificate includes the source with its byte length.
The independent checker parses that source, verifies its dimension, rank,
variance and naming rules, and requires both resulting syntax trees to match
the certified statement before recomputing the finite contractions. Changing
the parsed mathematical content of the source, the normalized statement, or
the dimension is rejected; permitted spacing and presentation commands remain
equivalent. Removing the source leaves this certificate type incomplete. No metric, given
tensor or symmetry assumption can be injected into this certificate type.
The `(pow n base)` node binds the written exponent and the complete base.
With `checker --expect SOURCE RESULT FILE`, both the original source
string and the result `true` or `false` must match.

All indices currently use the same finite domain. Tensor derivatives,
connections, coordinate changes and general linear identities such as the
cyclic Bianchi identity are outside this finite component language. The
legacy independent certificate checks the parsed component statement and its
explicit hypotheses; for that legacy syntax, parsing of the original LaTeX
and expansion of variance remain part of the engine's trusted front end,
with a second component computation and regression tests checking the expansion.
The stronger original-source contract applies to the `TensorIdentity` subset
specified above.

### 5.11 Probability and statistics

Statements in this field use named operators, such as
`\operatorname{Mean}` and `\mathbb{E}[X \mid \mathcal{G}]`. The accepted
forms are those of the `mathematical_statistics` section of
`quaerens/tests/all.tex`. The law of `\operatorname{Mean}_{X\sim L}(g)` is
`\operatorname{Bin}(n,p)`, `\operatorname{Poisson}(m)`,
`\operatorname{Gamma}(a,s)` (shape, scale), `\operatorname{Beta}(a,b)`,
`\operatorname{N}(m,v)` (mean, variance), `\operatorname{Pareto}(c,k)`
(scale, shape), `\operatorname{NegBin}(r,p)`, the number of failures
before success number `r` in trials of success probability `p` (`r>0`,
`0<p\le1`), `\operatorname{Uniform}(a,b)`, uniform on the interval
`(a,b)` with `a<b` (the function may contain `X^{-j}` for `j\ge2`, with the
condition `a>0` in the answer, but not `X^{-1}`, whose mean is a logarithm),
or `\operatorname{Laplace}(m,s)`, with density
`e^{-|x-m|/s}/(2s)` (centre `m`, scale `s>0`; only polynomials in `X`):

```latex
\operatorname{Mean}_{Z\sim\operatorname{Pareto}(a,nk)}(\frac{(nk-1)Z}{nk})
```

Under the Poisson, gamma and normal laws `g` may also contain exponentials
`e^{uX}` of the observation, with `u` free of `X`, times nonnegative integer
powers of `X`; the shape of the gamma law must then be a positive integer,
and the answer states the condition `su<1` when it is not decided by the
numbers:

```latex
\operatorname{Mean}_{X\sim\operatorname{N}(m,\frac{v}{n})}(e^{tX-\frac{vt^2}{2n}})
```

Statements about every probability space with finitely many events and
random variables with finitely many values (independence, conditional
probability, expectations, variances) have their own form: see 5.39.

A monotone likelihood ratio has no operator of its own: it is written with
products of densities, `f_t(y)f_s(x) \ge f_t(x)f_s(y)` for `s<t` and a
statistic smaller at `x` than at `y`, with every hypothesis explicit. The
positivity of the parameters and of every base of a power with a letter in
the exponent is written as a hypothesis `0<s`:

```latex
\forall s,t,x,y,n\in\mathbb{R}\ ((0<s\land 0<t\land s<t\land 0<x\land x<y)\implies t^{-n}e^{-\frac{y}{t}}\cdot s^{-n}e^{-\frac{x}{s}}\ge t^{-n}e^{-\frac{x}{t}}\cdot s^{-n}e^{-\frac{y}{s}})
```

### 5.39 Events and random variables with finitely many values

A statement about **every probability space** (or about **some**) with a
finite number of events and of random variables taking values in declared
finite sets. It starts with its letters, capital letters, each group with
its quantifier; all the quantifiers are `\forall`, or all `\exists`:

```latex
\forall A,B\in\mathcal{F}\ (A\perp B\implies A\perp B^{c})
\forall X,Y\colon\Omega\to\{0,1\}\ (\operatorname{Cov}(X,Y)=0\implies X\perp Y)
\forall A,B\in\mathcal{F}\ ((\Pr(A)>0\land\Pr(B)>0)\implies\Pr(A\mid B)=\frac{\Pr(B\mid A)\Pr(A)}{\Pr(B)})
\forall X\colon\Omega\to\{-1,0,2\}\ (\mathbb{E}[X]^{2}\le\mathbb{E}[X^{2}])
\exists A,B,C\in\mathcal{F}\ (A\perp B\land A\perp C\land B\perp C\land\lnot\operatorname{Indep}(A,B,C))
```

- `A,B\in\mathcal{F}` declares events; `X,Y\colon\Omega\to\{v_1,\ldots,v_k\}`
  declares random variables whose values are the distinct rational numbers
  written (integers, decimals, `\frac{p}{q}`, with a sign). At most 8 letters.
- The body uses `\lnot`, `\land`, `\lor`, `\implies`, `\iff` and parentheses,
  with the precedence of 4.2, and these atoms:
  - `T rel T`, a comparison (`=`, `\ne`, `<`, `>`, `\le`, `\ge`) between terms;
  - `U\perp V`, independence of two events or two random variables (also
    `\perp\!\!\!\perp`), and `\operatorname{Indep}(U_1,\ldots,U_k)`,
    mutual independence;
  - `E\subseteq F` and `E=F` between events.
- A **term** is a polynomial with rational coefficients, with quotients, in
  `\Pr(E)`, `\Pr(E\mid F)`, `\mathbb{E}[g]`, `\mathbb{E}[g\mid F]`,
  `\operatorname{Var}(g)` and `\operatorname{Cov}(g,h)`. Products may be
  written with `\cdot` or side by side.
- An **event** is written with the event letters, `\Omega`, `\emptyset`,
  `\cup`, `\cap` (which binds more than `\cup`), `\setminus`, the complement
  `E^{c}`, parentheses, and conditions on the random variables such as
  `X=1`, `X+Y\le 1`, `\{X\ne Y\}`. Inside `\Pr` a comma is an intersection:
  `\Pr(X=1,Y=0)`.
- A **random variable** `g` is a polynomial in the declared variables and
  in indicators `\mathbf{1}_{E}`, divided at most by written numbers.

What the statement means:

- `\Pr(E\mid F)` is `\Pr(E\cap F)/\Pr(F)` and `\mathbb{E}[g\mid F]` is
  `\mathbb{E}[g\mathbf{1}_{F}]/\Pr(F)`. A statement with quotients is read
  **where every divisor is not zero**: under `\forall`, for the spaces where
  every conditioning event has positive probability and every divisor is
  not zero (`\Pr(A\mid\emptyset)` makes the statement vacuously true); under
  `\exists`, the example has every divisor not zero. Write the hypotheses
  `\Pr(B)>0` when they are part of the exercise.
- `A\perp B` is `\Pr(A\cap B)=\Pr(A)\Pr(B)`; `\operatorname{Indep}` of events
  is that equality for every subfamily of at least two; for random
  variables (or a mix) it is the factorization of the joint probabilities
  for every choice of the values.
- `\operatorname{Var}(g)=\mathbb{E}[g^{2}]-\mathbb{E}[g]^{2}`,
  `\operatorname{Cov}(g,h)=\mathbb{E}[gh]-\mathbb{E}[g]\mathbb{E}[h]`.
- An inclusion or an equality of events is read only as a **hypothesis**
  (to the left of an `\implies` under `\forall`, in the body of an
  `\exists`): elsewhere the statement is refused, because the method sees
  only probabilities, and `\Pr(E\setminus F)=0` does not give
  `E\subseteq F`.

How it is decided (rules 126a-126g of `main.c`). The letters split
`\Omega` into cells, one for each choice of "inside or outside" for every
event and of a value for every variable; every quantity in the statement is
a polynomial in the masses of the cells, and every nonnegative choice of
masses with sum 1 is the law of a finite probability space. The statement
is therefore equivalent to one about real numbers, the masses (and a letter
`w` with `w\cdot D=1` for each divisor `D`). The answer is `PROVED`, with the
proof on the masses, or `FALSE`, with the finite law of a counterexample:

- **linear** statements (no products of probabilities, no quotients) are
  decided completely, by Fourier-Motzkin elimination: this is Boole's
  problem of the linear inequalities between probabilities of combinations
  of events;
- otherwise each case of the negation is closed by the **ideal** of its
  equalities (Gröbner bases), by the product of two of its inequalities, or
  by **Pólya's homogenization** on the simplex with Gauss's sums of squares
  (degree two: `\mathbb{E}[X]^{2}\le\mathbb{E}[X^{2}]`,
  `\operatorname{Var}(X)\le\frac{1}{4}` for `X` with values in `\{0,1\}`);
- a counterexample (or an example, under `\exists`) is the point fixed by
  the equalities of a case, or a point of a grid of masses; not finding one
  proves nothing, and the answer is then `NOT PROVED`.

The certificate (`certificate probability`, chapter 85 of `checker.c`)
holds the written statement; the checker rebuilds the cells, the divisors
and the statement on the masses by itself, and checks the proof lines of a
`numbers` certificate against it. Limits: at most 23 masses and divisors
together (for example two variables with 4 values, or 4 events and 7
conditioning events); nonlinear inequalities of degree above two, such as
`\operatorname{Cov}(X,Y)^{2}\le\operatorname{Var}(X)\operatorname{Var}(Y)`,
are not proved. Random variables with infinitely many values, densities and
named laws are not part of this form: see 5.11 and, for integrals of
densities over half lines, 5.40.

### 5.40 Improper integrals with parameters: densities, tails and moments

To ask whether a proposed parameter condition describes convergence, put
the integral under a real quantifier and use an equivalence.

~~~latex
\forall p\in\mathbb{R}\ (\int_1^{+\infty}x^{-p}\,dx\in\mathbb{R}\iff p>1)
\forall p\in\mathbb{R}\ (\int_0^1\frac{1}{\sqrt{x}(1-x)^p}\,dx\notin\mathbb{R}\iff p\ge1)
\{p\in\mathbb{R}\mid\int_0^{+\infty}\frac{x^p}{(1+x)^2}\,dx\in\mathbb{R}\}
~~~

For products and quotients of powers of affine factors of constant sign
on the open interval, chapter 30z-101 computes the order at each end.
It accepts rational endpoints and signed infinities. Each real power must
have a positive base throughout the open interval, and its exponent can
depend affinely on the parameter. At a finite endpoint the order must
exceed \(-1\). At infinity the order must be less than \(-1\). Equality
gives logarithmic divergence. A false proposed condition yields a rational
parameter at which it fails. The standalone checker re-reads both the
original integral and the proposed condition. These tests concern ordinary
improper integrals, with each endpoint evaluated separately.

The set request in the third example returns
\(p>-1\land p<1\). Asking for nonconvergence returns
\(p\le-1\lor p\ge1\). A set request with every parameter as a solution
returns \(p=p\), and an empty set of parameters returns \(p\ne p\).
The checker verifies the written condition at each boundary and on each
open interval of the parameter line.

For an ordinary integral of a real monomial, chapter 30z-102 also checks
exact rational endpoint values. The last two examples distinguish a
one-sided logarithmic divergence from cancellation under a symmetric cut.

~~~latex
\int_0^1\frac{1}{\sqrt{x}}\,dx=2
\int_{-1}^1\frac{1}{x}\,dx\notin\mathbb{R}
\operatorname{PV}\int_{-1}^1\frac{1}{x}\,dx=0
~~~

For the principal value on a symmetric finite interval, each half must
be a monomial defined away from zero, and reflection must give the
opposite function. The checker verifies both domains and the reflection
identity before accepting cancellation. For an ordinary integral, both
one-sided integrals must converge.

An integral over a half line, or over the whole line, with real parameters
is written like the bounded ones of 5.5, under `\forall` with the
hypotheses `p>0` or `p\neq0` on the parameters, and with `+\infty` or
`-\infty` as an endpoint:

```latex
\forall s\in\mathbb{R}\ (s>0\implies\int_{0}^{+\infty}\frac{x^{2}}{s}e^{-\frac{x}{s}}\,dx=2s^{2})
\forall n,t,a,c\in\mathbb{R}\ ((n>0\land t>0)\implies\int_{c}^{+\infty}\frac{n}{t}e^{-\frac{n(x-a)}{t}}\,dx=e^{-\frac{n(c-a)}{t}})
\forall s,m\in\mathbb{R}\ (s>0\implies\int_{-\infty}^{m}\frac{x}{2s}e^{\frac{x-m}{s}}\,dx)
```

The first two are `PROVED`, the third (a request) is `SOLVED` with
`\frac{1}{2}\,m - \frac{1}{2}\,s`. They normalize densities, give survival
functions `P(X>c)` and moments.

The family decided (chapter 127 of `main.c`): the integrand has an
antiderivative `F` found by the search of chapter 30, regular on the whole
line, such that at the infinite endpoint every term of `F` that depends on
it is a power of it times exponentials `e^{-k B^{m}}`, `m\ge1`, whose
exponents are negative because of the letters declared positive (`s>0`
makes `e^{-x/s}` decay towards `+\infty` and `e^{x/s}` towards `-\infty`;
`x e^{-x^{2}/(2v)}` decays on both sides). The value is the limit of the
terms that do not depend on the endpoint. Anything else is `NOT PROVED`: a
growing exponential (`e^{x/s}` towards `+\infty`), an exponent whose sign the
hypotheses do not fix (`s\neq0`, or `e^{ux-x/s}` for every real `u`), a
rational tail such as `\frac{1}{x^{2}}`, a power with a letter in the
exponent, or a wrong value.

The certificate (`certificate improper-integral`, chapter 86 of
`checker.c`) holds the antiderivative, the integral up to a moving endpoint
(a new letter), and the value: the checker proves the integral up to the
moving endpoint with a `global-integral` certificate of chapter 13 and the
limit with its own rule on the decaying exponentials.

### 5.41 Special functions: the Gamma function, binomial coefficients with letters, the normal distribution function

`\Gamma(u)` is Euler's Gamma function and `\Phi(u)` the distribution
function of the standard normal law, `\Phi(u)=\int_{-\infty}^{u}\varphi`,
with `\varphi(t)=\frac{1}{\sqrt{2\pi}}e^{-\frac{t^{2}}{2}}`. They are
functions of the arithmetic, like `\ln` and `\arctan`, and are written
with their argument in parentheses (`\Gamma(a+1)`, `\Phi\left(\frac{c-m}{s}\right)`,
also `\Gamma^{2}(a)`); `\Gamma` and `\Phi` not followed by a parenthesis
stay Greek letters. The density `\varphi` has no symbol of its own: it is
written out, `\frac{1}{\sqrt{2\pi}}e^{-\frac{u^{2}}{2}}`.

```latex
\Gamma(x+3)=(x+2)(x+1)x\Gamma(x)
\Gamma(\frac{5}{2})=\frac{3}{4}\sqrt{\pi}
\binom{x}{r+1}=\frac{x-r}{r+1}\binom{x}{r}
\binom{n+1}{k+1}=\binom{n}{k}+\binom{n}{k+1}
\Phi(a-b)+\Phi(b-a)=1
\frac{d}{dx}\left(x\Phi(x)+\frac{1}{\sqrt{2\pi}}e^{-\frac{x^{2}}{2}}\right)=\Phi(x)
\forall n\in\mathbb{N}\ (\Gamma(n)=(n-1)!)
```

What the engine knows (chapter 128 of `main.c`, chapter 87 of `checker.c`):

- two arguments of `\Gamma` that differ by an integer are related by
  `\Gamma(a+k)=a(a+1)\cdots(a+k-1)\Gamma(a)`, in both directions; `\Gamma`
  at a positive integer `m` is `(m-1)!`, at a half-integer a rational
  multiple of `\sqrt{\pi}` (`\Gamma(\frac{1}{2})=\sqrt{\pi}`); at `0, -1,
  -2, \ldots` it is not defined;
- a factorial `x!` and a binomial coefficient `\binom{x}{r}` whose
  arguments are not `a n + c` in the induction variable are read as
  `\Gamma(x+1)` and `\frac{\Gamma(x+1)}{\Gamma(r+1)\Gamma(x-r+1)}`, which
  coincide with `x!/(r!(x-r)!)` for the integers `0\le r\le x` and with
  `x(x-1)\cdots(x-r+1)/r!` where the three `\Gamma` are defined;
- `\Phi(-u)=1-\Phi(u)`, `\Phi(0)=\frac{1}{2}`, `0<\Phi(u)<1`, and
  `\Phi'(u)=\varphi(u)` in derivatives; numbers like `\Phi(\frac{196}{100})`
  are enclosed in certified intervals (24b), never decided by a float.

An identity without quantifiers holds where both sides are defined, as in
5.3. The engine follows the domain of affine Gamma arguments in integer
induction and in the real moment bounds below. Other relations between
values of `\Gamma` (the reflection
`\Gamma(x)\Gamma(1-x)=\pi/\sin\pi x`, the duplication formula) are not
used: an identity that needs them is `NOT PROVED`. Identities with `\pi`,
roots or `\Gamma` at half-integers have a `real-identity` certificate
(87e).

For a positive rational shape $s$ and real exponent $r$ with $s+2r>0$,
the ratio $\Gamma(s+2r)\Gamma(s)/\Gamma(s+r)^2$ is at least
$1+r^2/s$. Equality occurs exactly at $r=0$ and $r=1$. The public
method accepts an affine exponent in one real variable under a single
affine inequality. Either compare the ratio with $1+r^2/s$ or subtract
one from the ratio and compare it with $r^2/s$. The factor $\Gamma(s)$
can be omitted for $s=1$ or $s=2$.

```latex
\forall r\in\mathbb{R}\ (r>1\implies \frac{\Gamma(2r+1)}{\Gamma(r+1)^2}-1>r^2)
```

The `gamma-moment` checker reads the quantified source, reconstructs the
shape and exponent and verifies the domain of the second moment and the
equality cases. A refutation supplies a rational parameter at an equality
point satisfying the hypothesis.

The real exponential integral is written `\operatorname{Ei}(u)` for nonzero
$u$. The real logarithmic integral `\operatorname{li}(u)` denotes
$\mathrm{Ei}(\ln u)$ for $u>0$, $u\ne1$. The engine recovers rational
multiples of their differential kernels under substitution. For the Fresnel
integrals it uses the unscaled convention
$\operatorname{FresnelCos}(u)=\int_0^u\cos(t^2)\,dt$ and
$\operatorname{FresnelSin}(u)=\int_0^u\sin(t^2)\,dt$. A real scale in
a quadratic phase acts on both the argument and the differential.
The checker differentiates the complete proposed primitive independently.
The graph export represents an integral with a bound variable, its
integrand, its bounds when present and any proposed result.

A polynomial numerator $P(x)$ over an even root $\sqrt[r]{a+b x^n}$
has a real hypergeometric primitive for rational $a>0$, $b\ne0$ and
positive integer $n$. The fallback expands $P$ and integrates each monomial
$c_k x^k$ on the entire natural domain $a+b x^n>0$. With $h=(k+1)/n$, its
contribution is
\[
\frac{c_k x^{k+1}}{(k+1)\sqrt[r]{a}}\,
{}_2F_1\left(1/r,h;h+1;-b x^n/a\right).
\]
The checker uses Euler's real integral on $-b x^n/a<1$ and verifies every
printed parameter against the original integrand. A computed answer in
its printed notation can also be supplied as an equality.

### 5.42 Gamma and Beta integrals with symbolic exponents

Integrals over `(0,+\infty)` and `(0,1)` with symbolic exponents, written
under `\forall` with the hypotheses `p>0` of 5.40:

```latex
\forall a,s\in\mathbb{R}\ ((a>0\land s>0)\implies\int_{0}^{+\infty}x\frac{x^{a-1}e^{-\frac{x}{s}}}{\Gamma(a)s^{a}}\,dx=as)
\forall k\in\mathbb{R}\ (k>0\implies\int_{0}^{+\infty}r^{k}e^{-\frac{r^{2}}{2}}\,dr=\frac{2^{\frac{k+1}{2}}}{2}\Gamma(\frac{k+1}{2}))
\forall a,b\in\mathbb{R}\ ((a>0\land b>0)\implies\int_{0}^{1}x^{a-1}(1-x)^{b-1}\,dx=\frac{\Gamma(a)\Gamma(b)}{\Gamma(a+b)})
```

The family (rules 128f and 128g): when the antiderivative search of
chapters 30 and 127 finds nothing, an integrand that is a sum of terms
`c\,x^{p}e^{-m x^{d}}` (`d` a positive integer) over `(0,+\infty)`, or of
terms `c\,x^{p}(1-x)^{q}` over `(0,1)`, with `m>0`, `p>-1`, `q>-1` given by
the letters declared positive (a fraction with positive coefficients in
them), is integrated term by term with
`\int_0^\infty x^{p}e^{-mx^{d}}dx=\Gamma(\frac{p+1}{d})/(d\,m^{(p+1)/d})` and
Euler's `\int_0^1x^{p}(1-x)^{q}dx=\Gamma(p+1)\Gamma(q+1)/\Gamma(p+q+2)`. A
request without `=` is `SOLVED` with the value. The certificates
`gamma-integral` and `beta-integral` (chapters 88 and 89 of `checker.c`)
hold the terms; the checker re-proves that the integrand is their sum, that
the signs hold, and that the value is the sum of the Gamma expressions.
Anything else (an exponent whose sign the hypotheses do not give, a factor
`(1+x)^{a}`, more than 8 terms) is `NOT PROVED`. Statements with many
distinct factors may exceed the 8 atoms of a monomial (`MAX_FACTORS`): split
them, as in the block `special_integrals`.

### 5.43 Classical power series with their sums

A series with its sum, under `\forall` with the hypotheses on the letters,
or without quantifiers:

```latex
\forall p\in\mathbb{R}\ ((0<p\land p<1)\implies\sum_{x=1}^{\infty}p(1-p)^{x-1}=1)
\forall m\in\mathbb{R}\ (m>0\implies\sum_{k=0}^{\infty}k\frac{e^{-m}m^{k}}{k!}=m)
\forall j\in\mathbb{N}\ \forall q\in\mathbb{R}\ ((0<q\land q<1)\implies\sum_{x=j}^{\infty}\binom{x-1}{j-1}q^{x}=\frac{q^{j}}{(1-q)^{j}})
\forall q\in\mathbb{R}\ ((0<q\land q<1)\implies\sum_{k=1}^{\infty}\frac{q^{k}}{k}=-\ln(1-q))
```

The family (rule 128h of `main.c`): with `k = x - x_0` (or `k = x` and the
first `x_0` terms subtracted, for `x_0` an integer from `0` to `8`), the term
is `C\,P(k)\,F(k)`, with `C` free of the index, `P` a polynomial of degree at
most 8, and `F` a term of the binomial series
`\sum_{k\ge0}\binom{r+k-1}{k}q^{k}=(1-q)^{-r}` (the geometric series when
`r=1`), of the exponential series `\sum_{k\ge0}\frac{m^{k}}{k!}=e^{m}`, or
of the logarithmic series `\sum_{k\ge0}\frac{q^{k+1}}{k+1}=-\ln(1-q)`. The
ratio `q` of a binomial or logarithmic series must lie in `(0,1)` by the
hypotheses (a letter `q` with `0<q` and `q<1`, `1-p` with `0<p<1`, or a
number), the base `m` and the order `r` must be positive (letters declared
positive, or over `\mathbb{N}`). Writing `P` with falling factorials, the
sum is `C\sum_i c_i(r)_i q^{i}(1-q)^{-r-i}` or `Ce^{m}\sum_i c_i m^{i}`.
The certificate `classical-series` (chapter 90 of `checker.c`) holds the
decomposition; the checker re-proves the identity of the term, that no term
divides by the index, and the sum. Anything else is left to chapters 47 and
66, which decide convergence and sums without a certificate.

### 5.12 Programs and Hoare triples

Quaerens CS (`mathresearcher --cs`) reads Hoare triples about programs written in a
small language of its own, which does not depend on any real programming
language. A triple is one `\item`, in display style like every statement:

```latex
\forall x, n \in \mathbb{Z}\ \{n \ge 0\}\ x := 0;\ \mathbf{while}\ x < n\
  \mathbf{invariant}\ x \le n\ \mathbf{do}\ x := x + 1\ \mathbf{od}\ \{x = n\}
```

- **The prefix** declares every letter of the program and its set:
  `\mathbb{Z}`, `\mathbb{N}_{0}` or `\mathbb{N}` (from 1), or `\mathbb{Z}^{*}`
  for an array (see **Arrays** below). A letter is one
  Latin letter, other than `e` (Euler's number). Several groups may follow:
  `\forall i, s \in \mathbb{Z}\ \forall n \in \mathbb{N}_{0}`.
- **The brackets** say what is asked. `\{P\}\ C\ \{Q\}` is partial
  correctness: if the program `C` starts where `P` holds and ends, it ends
  where `Q` holds. `[P]\ C\ [Q]` is total correctness: moreover, it ends.
- **The commands**:

  | Command | Meaning |
  |---|---|
  | `x := E` | assignment |
  | `x, y := E_1, E_2` | simultaneous assignment: every value is computed before any letter is assigned, so `x, y := y, x` swaps |
  | `\mathbf{var}\ x` | declaration: `x` takes any value of its set (a local variable without initial value); `\mathbf{var}\ x := E` is `\mathbf{var}\ x;\ x := E` |
  | `C_1;\ C_2` | sequence |
  | `\mathbf{skip}` | does nothing |
  | `\mathbf{if}\ B\ \mathbf{then}\ C_1\ \mathbf{else}\ C_2\ \mathbf{fi}` | conditional; `\mathbf{else}` may be left out |
  | `\mathbf{while}\ B\ \mathbf{invariant}\ I\ \mathbf{decreases}\ E\ \mathbf{do}\ C\ \mathbf{od}` | loop with its invariant `I` and its measure `E` |
  | `\mathbf{assert}\ B` | the run fails if `B` is false; once proved, `B` is known to what follows, so assertions written in a row are the steps of a proof, each proved with the ones before it |
  | `\mathbf{assume}\ B` | the run stops, promising nothing, if `B` is false (also between square brackets: see **Assumptions** below) |
  | `r, s := \operatorname{M}(E_1, E_2)` | call of the method `M`, with as many letters on the left as `M` has results; `\operatorname{L}(E)` calls a method without results (a lemma); `\mathbf{var}\ r := \operatorname{M}(E)` is `\mathbf{var}\ r;\ r := \operatorname{M}(E)` |

  A loop needs its invariant to be proved (without one it is taken as
  `\mathbf{true}`, which is rarely enough). The measure is needed only
  between square brackets, where a loop without one is not proved: an
  integer expression that stays `\ge 0` while the loop runs and decreases
  at every turn. Between square brackets, the invariant of a loop inside
  another need not repeat the facts about letters that it never assigns,
  such as the fact that the outer measure has gone down: they are carried
  through the loop by themselves (the loop frame). Between braces every
  invariant says all that is needed.
- **Expressions** are integer polynomials: numbers, letters, `+`, `-`,
  `\cdot` or juxtaposition (`2x`, `i(i - 1)`), powers with a number as
  exponent (`x^{2}`), parentheses; and the quotient
  `\operatorname{div}`, the remainder `\bmod` and the exclusive or
  `\operatorname{xor}` of 4.4. The conditional expression
  `\mathbf{if}\ B\ \mathbf{then}\ E_1\ \mathbf{else}\ E_2\ \mathbf{fi}` is
  `E_1` where `B` holds and `E_2` elsewhere, and only the branch taken is
  evaluated; a function declared in the item is called inside expressions,
  `\operatorname{F}(E_1, E_2)`, and a call is a factor like the others:
  `2 \operatorname{F}(n)`, `x \operatorname{F}(x)`.
- **Conditions** are comparisons (`=`, `\ne`, `<`, `\le`, `>`, `\ge`, also
  chained: `0 \le i \le n`), joined by `\lnot`, `\land`, `\lor`,
  `\implies`, with `\mathbf{true}` and `\mathbf{false}`.
- **Well-definedness.** In a program some operands have no value: a
  quotient or a remainder by zero, a read or an update of an array outside
  it, a slice of an array that leaves it, a call outside the precondition
  of the callee (see **Arrays** and **Functions, methods and calls**
  below). The run that computes one fails, like an assertion, and every
  such operand adds to the verification conditions that it is defined where
  it is evaluated (its *well-definedness*). The connectives are evaluated
  from the left and stop
  as soon as the value is known: in `y \ne 0 \land x \operatorname{div} y > 1`
  the quotient is computed only where `y \ne 0`, and the condition asks
  nothing more. An operand is computed before the one on its right, even
  when the one on its right is a constant that decides the value:
  `(1 \operatorname{div} 0 = 0) \lor \mathbf{true}`,
  `(1 \operatorname{div} 0 = 0) \land \mathbf{false}` and
  `(1 \operatorname{div} 0 = 0) \implies \mathbf{true}` fail, while
  `\mathbf{true} \lor (1 \operatorname{div} 0 = 0)` is true without
  computing the quotient. A loop asks that its condition be defined
  wherever its invariant holds. In the annotations (pre- and
  postconditions, invariants, measures), which are proved and never run,
  every term has a value: the convention of 4.4 holds,
  `a \operatorname{div} 0 = 0`, an element outside an array is a value
  about which nothing is known, and `A \lor \mathbf{true}` is simply true.
- **Assumptions.** `\mathbf{assume}\ B` restricts the runs that the triple
  speaks of: a run where `B` is false stops there and promises nothing, as
  in Dafny and Boogie. Between square brackets too: a run stopped by an
  assumption counts as ended, so `[\mathbf{true}]\ \mathbf{assume}\
  \mathbf{false}\ [x = 0]` is proved, and a turn of a loop that stops at a
  false assumption need not bring back the invariant nor lower the measure.
  The condition of an assumption must still be defined: an assumption whose
  condition cannot be computed fails, it does not stop the run. A program
  without assumptions is not affected.

**Functions, methods and calls.** Before its triple an item may declare
functions, methods and lemmas, separated by `;`, each with its contract:

```latex
\forall x, y, n \in \mathbb{Z}\ \mathbf{function}\ \operatorname{Sum}(n) = \mathbf{if}\ n \le 0\ \mathbf{then}\ 0\
  \mathbf{else}\ \operatorname{Sum}(n - 1) + n\ \mathbf{fi}\ \mathbf{decreases}\ n\ \mathbf{ensures}\ \operatorname{Sum}(n) \ge 0;\
  [x \ge 0]\ y := \operatorname{Sum}(x)\ [y \ge 0]
\forall x, y, z, a, b, q, r \in \mathbb{Z}\ \mathbf{method}\ \operatorname{DivMod}(a, b)\ \mathbf{returns}\ (q, r)\
  \mathbf{requires}\ b > 0\ \mathbf{ensures}\ a = bq + r \land 0 \le r < b\
  \mathbf{do}\ q := a \operatorname{div} b;\ r := a \bmod b\ \mathbf{od};\
  [z > 0]\ x, y := \operatorname{DivMod}(17, z)\ [17 = zx + y \land 0 \le y < z]
```

- **Declarations.** `\mathbf{function}\ \operatorname{F}(x, y) = E` is a
  function whose value is the expression `E`, possibly recursive;
  `\mathbf{method}\ \operatorname{M}(x)\ \mathbf{returns}\ (r, s)\ \ldots\ \mathbf{do}\ C\ \mathbf{od}`
  is a method whose body is the command `C`; `\mathbf{lemma}\ \operatorname{L}(x)\ \ldots`
  is a method without results. The name is written with `\operatorname`,
  with letters, digits and `'`, and is not `div`, `xor`, `Def` or `old`; a
  declaration may call those that follow it, so two functions may call each
  other. Parameters and results are letters of the prefix; the same letter
  in two declarations is a different letter in each, as the `x` of
  `f(x) = x^{2}` and that of `g(x) = x + 1`.
- **Contracts.** After the head, in any order: `\mathbf{requires}\ P`, the
  precondition, which speaks of the parameters; `\mathbf{ensures}\ Q`, the
  postcondition, which speaks also of the results, and in which
  `\operatorname{F}(x, y)` with the function's own parameters is the value
  it computes and, in a method, `\operatorname{old}(x)` is the value of a
  parameter at the start (the same as at the end: parameters are
  read-only); `\mathbf{decreases}\ D_1, \ldots, D_k`, the measure, compared
  lexicographically, each component in the order `d \prec D` if and only if
  `d < D` and `0 \le D`. A recursive declaration (one that calls itself,
  also through others) needs a measure that decreases at every call inside
  its group; the components common to a caller and a callee are compared,
  and a callee with a longer measure whose common components are equal
  also decreases (as in Dafny).
- **What a declaration promises.** A declaration with a body promises that,
  from every input where its precondition holds, the body ends, without
  dividing by zero and without calling outside a precondition, and gives
  the postcondition: Quaerens CS proves it with verification conditions of
  its own, by well-founded induction on the measure. A declaration without
  a body is known by its contract only: it is a hypothesis of the item, an
  axiom, and the verdict holds for every function and method that keep
  that contract. An item made only of declarations, without a triple, says
  that every declaration with a body keeps its contract.
- **Calls are verified by contract** (modular verification). The caller
  proves the precondition of the callee with the arguments in place of
  the parameters, and of the results it knows only the postcondition: the
  body of a method is not looked at by its callers. A function is a map,
  for Quaerens Math, with its body and its postcondition as hypotheses
  wherever it is called; a function whose body is not recursive, without
  precondition and with all parameters in `\mathbb{Z}`, is replaced by its
  body. A run executes the true bodies.

**Requests.** A question mark in place of a condition asks for it, and the
answer is the verdict `SOLVED`:

```latex
\forall x, y \in \mathbb{Z}\ [?]\ \mathbf{if}\ x < 20\ \mathbf{then}\ y := 3\ \mathbf{else}\ y := 2\ \mathbf{fi}\ [x + y = 22]
\forall x \in \mathbb{Z}\ \{0 \le x < 10\}\ x := x + 5\ \{?\}
\forall a, b, d \in \mathbb{Z}\ \operatorname{Def}(a \operatorname{div} b < 10 \lor d \ne 0)
```

- `[?]\ C\ [Q]` asks for the weakest precondition: where it holds, every
  run of `C` ends, without errors, with `Q`. `\{?\}\ C\ \{Q\}` asks for
  the weakest liberal precondition, which does not ask the run to end; in
  a program without loops the two coincide. This is also how the books'
  exercises "fill in the precondition" are written.
- `\{P\}\ C\ \{?\}` asks for the strongest postcondition: it holds
  exactly in the states where a run of `C` from `P` can end ("make the
  condition as precise as possible"). The values that an assignment, a
  declaration or an update of an array overwrites are eliminated: after
  `a[i] := E` the array before it is the one after it with the overwritten
  element in place of the new one, so
  `\{\operatorname{len}(a) = 1\}\ a[0] := 7\ \{?\}` is answered
  `\operatorname{len}(a) = 1 \land a[0] = 7`. An update whose index reads
  its own array, and a call of a method that changes an array, have no
  strongest postcondition here, and the verdict says so. A program with
  loops has the strongest postcondition of its annotated loops (below).
  With a nonzero constant divisor, the old dividend can also be eliminated
  from an integral interval. For example, `x := x \operatorname{div} 2`
  from `x > 0` reaches exactly `x \ge 0`. From `-7 \le x \le 5`,
  division by `3` reaches `-3 \le x \le 1`, while division by `-3`
  reaches `-1 \le x \le 3`. The reachability proof supplies an integer
  input for each attainable result and checks the original quotient in
  the resulting equivalence conditions.
- `\operatorname{Def}(E)` asks where the expression or condition `E` is
  defined, with the left-to-right evaluation above:
  `\operatorname{Def}(a \operatorname{div} b < 10 \lor d \ne 0)` is
  `b \ne 0`: the quotient is computed first, and then `d \ne 0` is always
  defined, whether it is computed or not (until 9 December 2026 this line
  wrote the condition itself after `b \ne 0`, which is not what `D` gives
  nor what the program answers). A call is
  defined where its arguments are, they lie in the sets of the parameters,
  and the precondition of the callee holds.
- A request may call the declarations of its item: their verification
  conditions are proved first, and the answer uses their contracts.

```
   1. SOLVED: $19 \le x \le 20$ (4 conditions of equivalence, 4 with a checked certificate)
   2. SOLVED: $5 \le x \le 14$ (7 conditions of equivalence, 7 with a checked certificate)
```

The answer is computed by the rules of the weakest precondition or the
strongest postcondition and simplified as a book writes it (cases, bounds,
remainders, letters fixed by equations); it is accepted only after Quaerens
Math proves, with certificates accepted by `checker`, that it is
equivalent to the condition computed. Then it is read back. When the
condition does not simplify, or the equivalence is not proved, the verdict
is `NOT PROVED`, with the reason: the raw condition is never given as the
answer.

**Requests about loops.** The weakest precondition of a loop is a fixed
point, which the books ask to find as an invariant. With the invariant
written (and, between square brackets, the measure), `[?]` and `\{?\}` are
answered with the weakest precondition of the annotated loop (Leino,
*Program Proofs*, chapter 11): before the loop its invariant holds and, for
any values of the letters that the body assigns, where the invariant holds
the condition of the loop is defined, a turn brings back the invariant
(with the measure not negative and lower, between square brackets), and
where the condition fails the postcondition holds. It is the weakest
precondition that the annotations justify, and the verdict says so after
the answer; it implies the true one, and an invariant too weak makes it
stronger, at most `\mathbf{false}`:

```latex
\forall x \in \mathbb{Z}\ [?]\ \mathbf{while}\ x > 0\ \mathbf{invariant}\ x \ge 0\ \mathbf{decreases}\ x\ \mathbf{do}\ x := x - 1\ \mathbf{od}\ [x = 0]
\forall x \in \mathbb{Z}\ [?]\ \mathbf{while}\ x > 0\ \mathbf{invariant}\ \mathbf{true}\ \mathbf{decreases}\ x\ \mathbf{do}\ x := x - 1\ \mathbf{od}\ [x = 0]
```

```
   1. SOLVED: $0 \le x$ (7 conditions of equivalence, 7 with a checked certificate) (with loops, the weakest precondition that their invariants and measures justify)
   2. SOLVED: $\mathbf{false}$ (0 conditions of equivalence, 0 with a checked certificate) (with loops, the weakest precondition that their invariants and measures justify)
```

The runs on the small inputs check one direction only: where the answer
holds, every run ends well. Between square brackets a loop without a
measure has no answer. A loop that changes an array has an answer only if
the conditions of the loop (its invariant, its condition, the part of the
body before the invariant comes back, the postcondition) do not read the
elements of the array: then the value of the array at a turn does not
matter. Otherwise the array at a turn would be a new array, which a
condition cannot name, and the request is `UNSUPPORTED`, with the reason.

`\{P\}\ C\ \{?\}` of a program with loops is answered with the strongest
postcondition of the annotated loop: after the loop its invariant `J`
holds, its condition `b` has been computed and is false, and the letters
`w` that the body assigns have lost their values,
`\exists w'\ (P[w'/w]) \land J \land D(b) \land \lnot b`, simplified. It
holds only if `J` is an invariant: the condition with which the loop is
reached must give `J`, and the conditions of the loop must keep it; they
are proved, with their certificates, before the answer is accepted, and
when one is missing the verdict is `NOT PROVED` and says which ("the
annotations of loop 1 do not justify the answer ..."). It is the
strongest postcondition that the annotations justify, implied by the true
one, and the verdict says so; the runs check that every run from `P` that
ends, ends where the answer holds. A loop that changes an array has an
answer if `P` does not read the elements of the array.

```latex
\forall x, y \in \mathbb{Z}\ \{\mathbf{true}\}\ y := 0;\ \mathbf{while}\ x > 0\ \mathbf{invariant}\ y \ge 0\ \mathbf{do}\ x := x - 1;\ y := y + 1\ \mathbf{od}\ \{?\}
```

```
   1. SOLVED: $x \le 0 \le y$ (8 conditions of equivalence, 8 with a checked certificate) (with loops, the strongest postcondition that their invariants justify)
```

**What the precondition says about letters never assigned.** A part of the
precondition (one of its conjuncts) that names only letters the program
never assigns, nor arrays it changes, holds in every state of every run.
When a condition of a loop (the guard defined where the invariant holds, a
turn, the measure, the exit) is not proved as it is, it is proved again
with those parts as hypotheses: the invariant need not repeat them.
`[y \ne 0]\ \mathbf{while}\ (x \operatorname{div} y = 0) \land \mathbf{false}\ \mathbf{invariant}\ \mathbf{true}\ \mathbf{decreases}\ 0\ \mathbf{do}\ \mathbf{skip}\ \mathbf{od}\ [\mathbf{true}]`
is proved; with `y := 0` before the loop it is false.

**Holes: the parts the engine finds.** A question mark in place of a part
of a triple asks the engine to find that part, and then to prove the triple
as if it were written:

```latex
\forall x \in \mathbb{Z}\ \{\mathbf{true}\}\ x := 0;\ \mathbf{while}\ x < 100\ \mathbf{invariant}\ ?\
  \mathbf{do}\ x := x + 3\ \mathbf{od};\ \mathbf{assert}\ x = 102\ \{\mathbf{true}\}
\forall N, i \in \mathbb{Z}\ [0 \le N]\ i := 0;\ \mathbf{while}\ i < N\ \mathbf{invariant}\ ?\ \mathbf{decreases}\ ?\
  \mathbf{do}\ i := i + 1\ \mathbf{od}\ [i = N]
\forall x \in \mathbb{Z}\ \mathbf{function}\ \operatorname{H}(x) = \mathbf{if}\ x < -60\ \mathbf{then}\ x\
  \mathbf{else}\ \operatorname{H}(x - 1)\ \mathbf{fi}\ \mathbf{decreases}\ ?
\forall x, y \in \mathbb{Z}\ \{\mathbf{true}\}\ x, y := 0, 191;\ \mathbf{while}\ 7 \le y\ \mathbf{invariant}\ 0 \le y \land 7x + y = 191\
  \mathbf{do}\ \mathbf{if}\ ?\ \mathbf{then}\ x, y := x + 2, y - 14\ \mathbf{else}\ x, y := x + 1, y - 7\ \mathbf{fi}\ \mathbf{od}\ \{y < 7\}
\forall n, s \in \mathbb{Z}\ \{\mathbf{true}\}\ n, s := ?, ?;\ \mathbf{assert}\ n \ne 0 \lor s \ne 0;\ \mathbf{while}\ n \ne 33\
  \mathbf{invariant}\ s = n(n - 1) \operatorname{div} 2\ \mathbf{do}\ s := s + n;\ n := n + 1\ \mathbf{od}\ \{s = 528\}
```

- `\mathbf{invariant}\ ?` asks for the invariant of a loop;
  `\mathbf{invariant}\ ? \land I` asks for what strengthens the given
  invariant `I` ("strengthen the invariant so that ...").
- `\mathbf{decreases}\ ?` asks for the measure of a loop or of a
  declaration; for a group of declarations that call each other, every
  declaration of the group writes it.
- `\mathbf{ensures}\ ?` asks for the postcondition of a function with a
  body (a function without a body, or a method, has none to find: the item
  is `UNSUPPORTED`, with the reason) (with the
  other `\mathbf{ensures}` clauses, if written, as its given part): the
  one its callers need, or its own nested calls, as in
  `\operatorname{G}(\operatorname{G}(n - 1))`.
- `\mathbf{if}\ ?\ \mathbf{then}` asks for the guard of a conditional.
- `x, y := ?, ?` asks for the values of an assignment (some values may be
  written, `x, y := ?, 0`), and `\mathbf{var}\ x := ?` for an
  initialization.
- A request has no holes. Hole `k` is the `k`-th question mark of the item.

What the engine finds is a candidate until the item is decided: every
verification condition that uses it must be proved with a certificate
accepted by `checker`. The methods are general (chapter C14 of `main.c`):
an invariant is the strongest conjunction kept by the loop (Houdini) of
candidates taken from what must hold after the loop, from the same with the
bound of the guard replaced by the loop letter, from the guard made non-strict,
from the precondition, and from the runs (polynomial equalities of degree at
most 2 between the letters and the values of functions of one parameter,
remainders, bounds written in the item, orders between letters), and from
an abstract interpretation with intervals (the bounds at the head of the
loop that the widening and narrowing of section 5.30 give, chapter C44),
then shortened while the item stays proved; a postcondition of a function is
the strongest conjunction, kept by its body by well-founded induction, of
bounds and equalities between its value and its parameters that its
computed values do not refute; a measure of a loop comes from the
guard, and that of a declaration is built one lexicographic component at a
time on the calls that the runs observe; a guard is the weakest
precondition of the first branch, without what the context already gives;
values are enumerated among small expressions and run on small inputs before
they are proved. The verdict says what was found and how:

```
   1. PROVED: 3 verification conditions, 3 with a checked certificate (synthesized: the invariant of loop 1, $x \le 102 \land x \bmod 3 = 0$, by Houdini on 6 candidates (3 left by the runs), then minimized)
   3. PROVED: 2 verification conditions, 2 with a checked certificate (synthesized: the measure of \operatorname{H}, $x + 60$, the first expression that the observed calls allow and Quaerens Math accepts, from 9 candidates)
```

When a hole is not filled, the verdict is `NOT PROVED` and says what was not
found; `FALSE` comes only from a run, which does not look at invariants and
measures. A program with an empty hole in a command is incomplete: it is
neither proved nor run, and `--at` answers `UNDECIDED`.

The verdicts:

```
   1. PROVED: 3 verification conditions, 3 with a checked certificate
   3. FALSE: from x = -1, y = 0 the run ends with x = 0, y = 0, where the postcondition fails
   4. NOT PROVED: verification condition 1 (loop 1: the invariant and the exit of the loop give what follows) is not proved: ...
```

- `PROVED`: every verification condition, a statement of arithmetic
  without programs computed from the triple, is proved by Quaerens Math
  with a certificate accepted by `checker`. With `--certificates`, the
  certificates are written to the file and `checker` re-checks them.
- `FALSE`: there is an input, written in the verdict, from which the
  program, run with exact integers, ends with the postcondition false,
  fails an assertion, takes a letter out of its set, divides by zero or
  calls a declaration outside its precondition. With declarations, the
  input may be that of a declaration whose body breaks its contract:
  `FALSE: from \operatorname{F}(n = -1) the value of \operatorname{F} is 0, where its postcondition fails`.
- `NOT PROVED`: a verification condition is not proved and no run breaks
  the triple. Usually the invariant or the measure is too weak: the reason
  names the condition and, if Quaerens Math finds it false, the state that
  the invariant lets through, checked by evaluating the condition with
  exact integers:

  ```
     1. NOT PROVED: verification condition 3 (loop 1: the invariant and the exit of the loop give what follows) is not proved: the invariant of loop 1 allows i = 101 where the loop ends: $0 \le i$ and $i \ge 100$ hold, and $i = 100$ is false
  ```

**Arrays.** A letter declared in `\mathbb{Z}^{*}` is an array: a finite
sequence of integers `a[0], ..., a[n - 1]`, with `n = \operatorname{len}(a)`
(stage 3 of Quaerens CS, chapter C3b of `main.c`). An array is a value of the
state, like an integer: two letters are two arrays, and there is no
aliasing.

```latex
\forall a \in \mathbb{Z}^{*}\ \forall i \in \mathbb{Z}\ [\mathbf{true}]\ i := 0;\ \mathbf{while}\ i < \operatorname{len}(a)\
  \mathbf{invariant}\ 0 \le i \le \operatorname{len}(a) \land \forall k \in \mathbb{Z}\ (0 \le k < i \implies a[k] = 0)\
  \mathbf{decreases}\ \operatorname{len}(a) - i\ \mathbf{do}\ a[i] := 0;\ i := i + 1\ \mathbf{od}\
  [\forall k \in \mathbb{Z}\ (0 \le k < \operatorname{len}(a) \implies a[k] = 0)]
```

- **Reading and updating.** `a[E]` is an element, an integer like the
  others; `\operatorname{len}(a)` the length. `a[E_1] := E_2` changes one
  element and keeps the length; `a := T` assigns the array whole, with a
  new length (see **Whole sequences, strings and streams** below, since 9
  December 2026). An array is not declared by `\mathbf{var}`, nor assigned
  together with other letters. An array written alone, without `[E]`,
  stands only as the argument of a method (below), of
  `\operatorname{len}`, and in a sequence term.
- **Bounds.** Every read and every update asks that its index be inside
  the array, `0 \le E < \operatorname{len}(a)`, where it is evaluated: it is
  part of the well-definedness of the expression, like a divisor that is
  not zero, and a run that reads or writes outside fails like an
  assertion. A slice `\operatorname{mset}(a, l, h)` in a command reads the
  elements from `l` to `h - 1`: it is defined where it is empty
  (`h \le l`) or inside the array (`0 \le l` and `h \le
  \operatorname{len}(a)`), and an updated array `a[i \leftarrow v]` in a
  command asks `0 \le i < \operatorname{len}(a)`, like the update
  `a[i] := v`. In the annotations, which are proved and never run, an
  element outside the array is a value about which nothing is known.
- **The rule of the update** is Hoare's axiom of assignment to an array
  element: after `a[i] := e`, the array is the one before except at `i`, so
  an element `a[j]` read after it is `e` where `j = i` and `a[j]` before it
  elsewhere (read over write). The verification conditions say it with the
  two cases, `j = i` and `j \ne i`, and the document of `--proofs` writes
  the rule at each update.
- **Quantifiers.** Conditions may say "for every" and "there is" over the
  integers, with the body in parentheses:
  `\forall k \in \mathbb{Z}\ (0 \le k < i \implies a[k] \ge 0)`,
  `\exists k \in \mathbb{Z}\ (0 \le k < \operatorname{len}(a) \land a[k] = x)`,
  also with several letters, `\forall p, q \in \mathbb{Z}\ (0 \le p \le q < n \implies a[p] \le a[q])`.
  A bound letter is not declared by the prefix and is not bound again
  inside. A run evaluates a quantifier by trying every value between the
  bounds that its guard gives (the premise of `\forall`, the parts of
  `\exists`): comparisons of the letter with an expression without it,
  `k < i`, `0 \le k`, `k = n`, or with another bound letter, `p \le q`; a
  part of the guard that is a disjunction, `0 \le k < l \lor h \le k < n`
  (the frame of a method), gives the bounds of the union. A
  quantifier whose guard gives no bounds, or more than 100000 points, has no
  value in a run, and that run does not count. In a verification condition
  the quantifiers of the hypotheses are kept, in the form that rule 18p-140
  of Quaerens Math decides (section 5.35, the array property fragment); a
  "for every" in what must be proved, and a "there is" among the
  hypotheses (also as a side of `\lor`: `A \lor \exists k\ B` is
  `\exists k\ (A \lor B)`), are replaced by a new letter. A "there is" in
  what must be proved goes to Quaerens Math as it is, and rule 18p-181
  looks for a witness (section 5.38): the minimum of an array is one of its
  elements, `\exists k \in \mathbb{Z}\ (0 \le k < n \land m = a[k])`.
  A "there is" with several letters, `\exists i, j \in \mathbb{Z}\ (B)`
  (the smallest distance between an element of `a` and one of `b`, Leino's
  canyon search), looks for a pair of witnesses (18p-181a), and one that
  changes with the case of a conditional is found case by case (18p-181b).
- **Many cases.** A condition about sorted arrays has many hypotheses of
  the form "guard implies body" (the instances of the sortedness, the cases
  of a conditional), and its negation more cases than the checker takes.
  Quaerens Math then splits on one comparison at a time and closes a branch
  as soon as it is impossible (rule 18p-183, section 5.38): this is how the
  binary search with the key in the array, insertion sort (with a swap in
  the inner loop, or with the shift and the value kept aside) and the
  canyon search are proved.
- **Retries.** A condition that Quaerens Math does not decide is tried
  again without the hypotheses with a quantifier about arrays that the
  rest of the condition does not read (fewer hypotheses say more, so the
  proof still gives the condition); an array counts as read also when a
  kept hypothesis with a quantifier names it together with a read one (the
  frame of a call links the array after the call to the one before), and
  if that is not enough, once more without the hypotheses with several
  bound letters (the order of an array, whose many instances can crowd out
  the frames that a chain of three calls needs); and a condition that reads arrays and
  takes a quotient by a number, such as the binary search with
  `m := (l + h) \operatorname{div} 2`, is split in two: the quotient
  replaced by a new letter `q` with `2q \le l + h < 2q + 2`, and the
  definition of the quotient proved apart. The verdict of each condition
  says when it was proved so.
- **Methods.** A method may take arrays as parameters. It changes only
  those it names after `\mathbf{modifies}`, which comes before its
  postcondition and body, and the caller sees the change in the array it
  passed; the others are read-only. An array that the method changes is
  passed only once in a call. Each method has its own copy of the starting
  value of each array it changes, also when two methods name their
  parameter with the same letter. In the postcondition and in the body,
  `\operatorname{old}(E)` is `E` at the start of the method: the arrays that
  the method changes take their starting value, the other letters keep
  their present one (parameters are never assigned). So
  `\operatorname{old}(a[i])` is the element before the method, and Dafny's
  `old(a)[i]`, where `old(a)` is the same reference, is written `a[i]`.
  To let a method replace a value sequence, list its contents and length
  together, for example `\mathbf{modifies}\ a,\operatorname{len}(a)`.
  Then `a := a \frown \langle v\rangle` grows the caller's sequence.
  In the body and postcondition, `\operatorname{old}(\operatorname{len}(a))`
  recovers the length before the call. A method that forwards this effect
  must allow its own parameter's length to change. Quaerens resolves
  these permissions through forward calls after all declarations are read.
  A method can return integer results or one fresh array reference. A
  function takes at most one array (below).

- **Functions over arrays.** A function may take one array among its
  parameters, and read its elements and its length; a call passes an array
  letter in that place:

  ```latex
  \forall a \in \mathbb{Z}^{*}\ \forall i, j, s, k \in \mathbb{Z}\ \mathbf{function}\ \operatorname{Sum}(a, i, j) = \mathbf{if}\ i < j\
    \mathbf{then}\ \operatorname{Sum}(a, i, j - 1) + a[j - 1]\ \mathbf{else}\ 0\ \mathbf{fi}\ \mathbf{requires}\ 0 \le i \le j \le \operatorname{len}(a)\
    \mathbf{decreases}\ j - i;\ [\mathbf{true}]\ s := 0;\ k := 0;\ \mathbf{while}\ k < \operatorname{len}(a)\
    \mathbf{invariant}\ 0 \le k \le \operatorname{len}(a) \land s = \operatorname{Sum}(a, 0, k)\ \mathbf{decreases}\ \operatorname{len}(a) - k\
    \mathbf{do}\ s := s + a[k];\ k := k + 1\ \mathbf{od}\ [s = \operatorname{Sum}(a, 0, \operatorname{len}(a))]
  ```

  A run computes the function on the whole array. For Quaerens Math the
  function with the array `c` of a call in place of its parameter is a map
  of the integer parameters alone, `(i \ast j)` for `\operatorname{Sum}(c, i, j)`,
  one map for each array (chapter C3c of `main.c`): its rules are those of
  the function with `c` and `\operatorname{len}(c)` in place of the
  parameter, and since they name the length of `c`, a letter of the
  condition, they stand among the hypotheses of the condition, each under
  its `\forall`, and are decided as in section 5.35. Not handled: a
  function with more than two integer parameters (the maps of Quaerens Math
  have one or two arguments); a call on an array that the program has
  changed before the condition, `\operatorname{Sum}(a[k \leftarrow 0], 0, k)`
  after `a[k] := 0` (relating it to the sum of `a` needs an induction, a
  lemma), whose condition is not proved and says so; and a function of an
  array whose postcondition is a hole, `\mathbf{ensures}\ ?`.

  ```latex
  \forall a, b \in \mathbb{Z}^{*}\ \forall i, j \in \mathbb{Z}\ \mathbf{method}\ \operatorname{Increment}(a, i)\
    \mathbf{requires}\ 0 \le i < \operatorname{len}(a)\ \mathbf{modifies}\ a\ \mathbf{ensures}\ a[i] = \operatorname{old}(a[i]) + 1\
    \mathbf{do}\ a[i] := a[i] + 1\ \mathbf{od};\ [0 \le j < \operatorname{len}(b) \land b[j] = 5]\ \operatorname{Increment}(b, j)\ [b[j] = 6]
  ```
- **Inputs.** An input writes an array whole: `a = [3, -1, 0]`, at most 12
  elements. The small inputs that the runs try give each array the
  sequences of length 0 to 6 of small values, in order: `[]`, `[0]`, `[1]`,
  `[-1]`, `[2]`, `[-2]`, `[0, 0]`, `[1, 0]`, ...
- **For Quaerens Math** an array `a` is a map `a \colon \mathbb{Z} \to
  \mathbb{Z}` without a rule, `a[i]` is written `a(i)`, and
  `\operatorname{len}(a)` is a letter of `\mathbb{N}_{0}` of its own; a
  condition that names a whole array is not written for Quaerens Math. The
  explanation of a false condition writes the state with the names of the
  program: `\operatorname{len}(a) = 1`, `a[0] = -1`.
- **Finite integer sets.** Write `x \in S` or `x \notin S` in a
  contract, frame or executable condition. A set can be an enumeration
  such as `\{p,q\}`, `\emptyset`, or the support of an integer array.
  The support `\operatorname{support}(a)` contains an integer `i` when
  `0 \le i < \operatorname{len}(a)` and `a[i] \ne 0`. Use `\cup`,
  `\cap`, and `\setminus` for union, intersection and difference.
  Intersection binds first. Union and difference associate to the left.
  For example, `z \in (\{p\} \cup \operatorname{support}(a)) \setminus \{q\}`
  includes a named object and the additional addresses in the array,
  then excludes `q`. In commands, each enumerated value must be
  defined. The scalar `program` checker reads the enumerations and
  operations directly. Arrays use independently checked verification
  conditions. A quantified guard with an affine index such as
  `2z+1 \in \operatorname{support}(a)` enumerates the integer bounds
  with exact floor and ceiling division.
- **Multisets: permutations.** `\operatorname{mset}(a)` is the multiset of
  the elements of `a`, every value as many times as it occurs, and
  `\operatorname{mset}(a, l, h)` that of the elements `a[k]` with
  `l \le k < h`. The array may be `\operatorname{old}(a)` in a method, or
  an updated array `a[i \leftarrow v]`, equal to `a` except at `i`, where it
  holds `v` (Dafny's `a[..][i := v]`). Sums such as `\operatorname{mset}(a) + \operatorname{mset}(b)`
  add the multiplicities of each element and can be nested. A multiset stands only as a side of
  a comparison `=` or `\ne` with another multiset: `\operatorname{mset}(a) =
  \operatorname{mset}(b)` says that `a` is a permutation of `b`, the
  specification of a sorting program (Leino, *Program Proofs*, chapter 15),
  and `\operatorname{mset}(a) \ne \operatorname{mset}(b)` that it is not:
  some value occurs a different number of times. Quaerens CS writes the
  second itself in the `\mathbf{else}` branch of a guard with a multiset and
  in the definedness of `A \implies B`.
  The rule of the update is the same as for the elements: after
  `a[i] := e` a multiset of `a` is that of `a[i \leftarrow e]`. Quaerens
  Math proves the conditions by counting the occurrences of a value
  (section 5.38); a run computes the two multisets and compares them. In a
  command a multiset over points outside the array makes the run fail (see
  **Bounds** above); in an annotation it has no value in a run, which does
  not count, and in the verification conditions it is the multiset of the
  values of the map.

  ```latex
  \forall a, b \in \mathbb{Z}^{*}\ \forall i, j, t \in \mathbb{Z}\ [\operatorname{mset}(a) = \operatorname{mset}(b)]\ i := 0;\ j := \operatorname{len}(a) - 1;\
    \mathbf{while}\ i < j\ \mathbf{invariant}\ 0 \le i \land j < \operatorname{len}(a) \land \operatorname{mset}(a) = \operatorname{mset}(b)\
    \mathbf{decreases}\ j - i\ \mathbf{do}\ t := a[i];\ a[i] := a[j];\ a[j] := t;\ i := i + 1;\ j := j - 1\ \mathbf{od}\ [\operatorname{mset}(a) = \operatorname{mset}(b)]
  ```

  ```latex
  \forall a, b \in \mathbb{Z}^{*}\ \forall i \in \mathbb{Z}\ [0 \le i < \operatorname{len}(a) \land \operatorname{mset}(a) = \operatorname{mset}(b)]\ a[i] := a[i] + 1\ [\operatorname{mset}(a) \ne \operatorname{mset}(b)]
  ```

  A condition with a multiset to prove is tried again without the
  hypotheses with a quantifier about arrays, which do not enter the counts;
  a condition without one, without the hypotheses with a multiset. A
  condition with both kinds of hypotheses is given to Quaerens Math as
  `Q \implies (H \implies G)`, the hypotheses with a quantifier `Q` first
  and the others `H` in the condition to prove: it is the same statement,
  and rule 18p-140 chooses its instances among fewer hypotheses.
- **Not yet.** Two-dimensional arrays, arrays of other types, and requests (`?`) about a loop that
  changes an array whose elements its conditions read, or about a call that
  changes an array. Arrays shared by two names, and new arrays, are the
  array references below (**Arrays as objects**).

**Whole sequences, strings and streams.** An array letter may also be
assigned whole, `a := T`, with `T` a *sequence term*:

| Term | Meaning |
|---|---|
| `b` | the array `b` |
| `\texttt{abc}` | a text: the sequence of the codes of its characters, `\langle 97, 98, 99 \rangle` |
| `\langle E_1, \ldots, E_n \rangle`, `\langle \rangle` | the sequence of the values, the empty sequence |
| `T_1 \frown T_2` | the concatenation |
| `\operatorname{sub}(T, l, h)` | the slice: the elements of `T` from `l` to `h - 1` |

```latex
\forall s, t \in \mathbb{Z}^{*}\ [\operatorname{len}(s) \ge 1]\ t := \operatorname{sub}(s, 1, \operatorname{len}(s)) \frown \operatorname{sub}(s, 0, 1)\
  [\operatorname{len}(t) = \operatorname{len}(s) \land t[\operatorname{len}(t) - 1] = s[0]]
\forall s \in \mathbb{Z}^{*}\ \forall x \in \mathbb{Z}\ [\mathbf{true}]\ \mathbf{if}\ s = \texttt{ab}\ \mathbf{then}\ x := 1\ \mathbf{else}\ x := 0\ \mathbf{fi}\
  [x = 1 \implies s[0] = 97]
```

- **Strings** are sequences of character codes: a string letter is an
  array letter, and a text is written `\texttt{...}` with letters, digits,
  spaces and signs (not `\ { } $ % # & ~ ^ _`), at most 64, each the
  integer of its ASCII code. Elements, lengths, quantifiers and multisets
  are those of the arrays.
- **Comparisons.** `T_1 = T_2` and `T_1 \ne T_2` compare two sequence
  terms. Like a comparison of integers, it first computes both sides,
  from the left: every element of a list `\langle E_1, \ldots \rangle` is
  computed, and fails the run if it has no value. Then it compares the
  same length and the same elements,
  `\operatorname{len}(T_1) = \operatorname{len}(T_2) \land \forall k\ (0
  \le k < \operatorname{len}(T_1) \implies T_1[k] = T_2[k])`, the length
  first, so in a command the elements are read only where they are. A
  slice is compared after it is assigned (inside a comparison its bounds
  would have no definedness of their own). The relations `<`, `\le`, `>` and
  `\ge` use lexicographic order on integer elements. The first different
  element determines the order. A proper prefix precedes the longer sequence,
  including when the prefix is empty. Operand evaluation in a command follows
  the same rule as for equality.
- **Definedness.** `\operatorname{sub}(T, l, h)` is defined where `0 \le l
  \le h \le \operatorname{len}(T)`, and every element where it is defined;
  a run that computes a slice outside its sequence fails.
- **The rule** (the row *assign a sequence* of the table of the core):
  after `a := T` the array has a new value `a'`, a new map with a new
  length, of which the conditions know that it is `T`, its length and its
  elements: `pre(a := T, Q) = D(T) \land (a' = T \implies Q[a'/a])`, for
  every `a'`. Outside its elements nothing is known of `a'`, as of any
  array. A loop that assigns an array whole assigns its length too, so
  the facts about the length do not pass through the loop by themselves.
- **Limits.** In a run a sequence has at most 12 elements: a longer one
  leaves the run without a verdict. An array that a method changes is not
  assigned whole in its body (its starting value shares its length). The
  strongest postcondition of a whole assignment `a := T` (since 10
  December 2026) is `P \land D(T) \land a = T` when neither `P` nor `T`
  reads `a`, with a constant length written element by element
  (`\{x = 3\}\ t := \langle x, 2 \rangle\ \{?\}` answers `x = 3 \land
  \operatorname{len}(t) = 2 \land t[0] = 3 \land t[1] = 2`); with a length
  that is not a constant the answer would keep a quantifier, and is not
  given. When `P` or `T` reads only the length of the previous array,
  the engine introduces a nonnegative integer for that length and
  eliminates it. For example, `t := \langle \operatorname{len}(t) \rangle`
  from `\mathbf{true}` reaches exactly the arrays of length one whose first
  element is nonnegative. A right-hand side of constant output length
  may read previous elements at integer indices affine in unchanged
  scalar variables. Each index expression supplies an existential integer
  cell value. When two index expressions evaluate to the same integer,
  their cell values must agree. Distinct indices can vary independently.
  The access bounds and other definedness conditions are computed before
  substitution. They keep the previous length and the guard of each
  evaluated branch. For example, from \(\mathbf{true}\) the assignment
  \(t := \langle t[i], t[j]\rangle\) reaches exactly the states with
  \(0 \le i\), \(0 \le j\), length two, and
  \(i = j \implies t[0] = t[1]\). The old whole sequence, an index that
  depends on old cells or the previous length, a nonlinear index, and
  previous cells read in the precondition remain outside this rule.
  Projection also requires the integer simplifier to eliminate all
  introduced values. The reported equivalence conditions have Math
  certificates. The independent program certificate still covers only
  the core specified under **The end-to-end certificate**.
  Every whole assignment adds a map to the verification conditions, and a
  condition with more maps than Quaerens Math takes in one statement
  (sixteen, since 10 December 2026; four before) is not proved (the
  reason says so).

**Streams.** Input and output are sequences in the state, named by array
letters of the prefix; nothing touches a file or a console.
`\mathbf{read}\ x\ \mathbf{from}\ i` takes the first value of the stream
`i` into the integer letter `x`, and `\mathbf{write}\ E\ \mathbf{to}\ o`
appends the value of `E` to the stream `o`. They are translated into the
core: `x := i[0];\ i := \operatorname{sub}(i, 1, \operatorname{len}(i))`
and `o := o \frown \langle E \rangle`, so reading from an empty stream is
reading outside an array, and a specification speaks of the streams as of
any sequence:

```latex
\forall i, o \in \mathbb{Z}^{*}\ \forall s, x \in \mathbb{Z}\ [o = \langle \rangle]\ s := 0;\ \mathbf{while}\ \operatorname{len}(i) > 0\
  \mathbf{invariant}\ \operatorname{len}(o) = 0\ \mathbf{decreases}\ \operatorname{len}(i)\ \mathbf{do}\ \mathbf{read}\ x\ \mathbf{from}\ i;\
  s := s + x\ \mathbf{od};\ \mathbf{write}\ s\ \mathbf{to}\ o\ [\operatorname{len}(o) = 1 \land \operatorname{len}(i) = 0]
```

**Objects and references: the heap.** The prefix may declare reference
letters, with the type of the objects they point to: integer fields and
reference fields.

```latex
\forall p, q \in \mathbf{ref}\ \langle v \colon \mathbb{Z}, n \colon \mathbf{ref} \rangle\ [\mathbf{true}]\
  p := \mathbf{new}\ \langle v = 1, n = \mathbf{null} \rangle;\ q := \mathbf{new}\ \langle v = 2, n = p \rangle\ [q.n.v = 1 \land q.n = p]
\forall p, q \in \mathbf{ref}\ \langle v \colon \mathbb{Z} \rangle\ [\operatorname{alloc}(p) = 1 \land \operatorname{alloc}(q) = 1 \land p \ne q]\
  p.v := 1;\ q.v := 2\ [p.v = 1]
```

- **Values.** A reference is an integer, an address; `\mathbf{null}` is `0`.
  References are compared with `=` and `\ne`, assigned (`q := p` makes an
  alias) and stored in reference fields. An item has one type of objects,
  with at most 6 fields.
- **Commands and expressions.** `p.v` is the field `v` of the object at
  `p`, also along references, `q.n.v`; `p.v := E` writes it.
  `p := \mathbf{new}\ \langle v = E, n = F \rangle` allocates an object at a
  new address and writes every field (the values are computed after the
  allocation, so they do not read `p`); `p := \mathbf{new}` allocates an
  object whose fields have any values. `\mathbf{free}\ e` frees the object
  at `e`. `\operatorname{alloc}(e)` is `1` where `e` is allocated and `0`
  elsewhere, and is read only in the annotations.
- **Semantics.** The heap is a finite partial map from positive addresses
  to objects: a map of allocation `A` and, for each field `f`, a map `H_f`.
  `p.v` is `H_v(p)` and is defined where `p` is allocated, `0 < p \land A(p)
  = 1`: a field of `\mathbf{null}` or of a freed object (dangling) is an
  error, like a read outside an array, and so is a write to it and the
  free of it (a double free). `\mathbf{new}` chooses any positive address
  that is not allocated and allocates it; `\mathbf{free}` sets `A` to `0`.
- **The rules** are those of the core: a field read and written is a map
  read and updated, decided by the read over write of the arrays (two
  references that may be the same object, aliasing, give two cases); the
  allocation is the row *allocate* of the table of the core, with the
  guard `0 < p' \land A(p') = 0` on the new address and the effect `p :=
  p';\ A(p') := 1`. Every verification condition of an item with objects
  has the hypothesis that the heap is well formed, `\forall k\ (A(k) = 1
  \implies 0 < k)`: it holds in every state a run reaches, since
  allocation chooses positive addresses.
- **Runs** start from an empty heap and allocate the objects of the
  program at the first address from `1` never allocated in the run, and
  only when none is left (at most 11 objects) at the first freed one. So a
  triple whose precondition asks for allocated objects is never refuted by
  a run, and its verdict is at most `NOT PROVED`. An address never used is
  one of the choices `\mathbf{new}` may make, and with it a reference left
  dangling by `\mathbf{free}` stays dangling: its use fails the run, which
  refutes the triple (until December 9, 2026 the run took the first free
  address, and a dangling reference reused by a new object was not
  refuted).
- **Methods over the heap.** In an item with objects every method sees
  the heap: it reads and writes fields, allocates and frees, and its
  contract speaks of fields, `\operatorname{alloc}`, and of their values
  at the call with `\operatorname{old}(p.v)` and
  `\operatorname{old}(\operatorname{alloc}(r))`. `\mathbf{modifies}\ p, q`
  names the reference parameters whose objects the method may change:

```latex
\forall p, q \in \mathbf{ref}\ \langle v \colon \mathbb{Z} \rangle\ \mathbf{method}\ \operatorname{Inc}(p)\
  \mathbf{requires}\ \operatorname{alloc}(p) = 1\ \mathbf{modifies}\ p\ \mathbf{ensures}\ p.v = \operatorname{old}(p.v) + 1\
  \mathbf{do}\ p.v := p.v + 1\ \mathbf{od};\ [\operatorname{alloc}(p) = 1 \land \operatorname{alloc}(q) = 1 \land p \ne q \land q.v = 5]\
  \operatorname{Inc}(p)\ [q.v = 5]
```

  Every method promises, besides its postcondition, its **frame** (Leino,
  *Program Proofs*, 16.1, in the Burstall-Bornat model): every object
  allocated at the call is still allocated at the return, every such
  object not named by `\mathbf{modifies}` keeps all its fields, and the
  heap stays well formed:
  `\forall k\ (A_0(k) = 1 \implies A(k) = 1)`,
  `\forall k\ (A_0(k) = 1 \land k \ne p \land k \ne q \implies H_f(k) = H_{f,0}(k))`
  for every field `f`, and `\forall k\ (A(k) = 1 \implies 0 < k)`, with
  `A_0`, `H_{f,0}` the heap at the call. So `\mathbf{modifies}\ p` lets the
  method change the fields of `p`, not free it (as in Dafny, where objects
  are never freed, a caller knows its objects stay allocated); a method
  frees only objects it allocated itself, and the objects it allocates
  are outside the frame. The body proves the frame like the
  postcondition, and a call gives it: the heap after the call is a new
  map of allocation and a new map per field, related to those before by
  the frame and the postcondition. Two references in a call may be the
  same object (aliasing): `\operatorname{Inc}(p)` with `q = p` changes
  `q.v` too, and the frame says nothing about `q` then.
- **Dynamic frame predicates.** A method over the heap can specify
  `\mathbf{modifies}\ \{z \in \mathbb{Z} \mid z=p \lor z=p.n\}`.
  The bound letter ranges over addresses. The condition may read the
  parameters and fields of the entry heap. Every previously allocated
  address outside the selected set must keep all its fields. Reassigning
  `p.n` inside the method leaves its entry permission fixed. The verifier
  checks that the condition is defined on the previously allocated
  addresses under the method's precondition.
- **Runs of methods.** A call copies the heap in and out like the arrays a
  method changes, and checks the postcondition and the frame at the
  return: a body that writes a field of an object outside `\mathbf{modifies}`,
  or frees an object it did not allocate, makes the run of the triple
  that calls it fail (`the postcondition of M fails at its return`),
  which is a `FALSE` verdict. The heap is not an input of a method's own
  runs: they start from the empty heap, so a method that needs allocated
  objects is tried through the calls of the triple.
- **Implementation.** The heap maps are parameters of every method that
  the text does not write (written back without them); the frame is
  added to the postcondition and not written back.
  Each invocation keeps its own entry heap. A nested call can read and
  write the same objects as its caller. After it returns,
  `\operatorname{old}(p.v)` in the enclosing postcondition still refers
  to the value before the enclosing call.
- **Requests.** The strongest postcondition of `p := \mathbf{new}` (since
  10 December 2026) reads `P`, with the value of `p` before it, in the map
  of allocation where the new address is not yet allocated, and adds `0 <
  p \land \operatorname{alloc}(p) = 1`; the fields are written after it, as
  updates: `\{\operatorname{alloc}(q) = 1 \land q.v = 5\}\ p :=
  \mathbf{new}\ \langle v = 1 \rangle\ \{?\}` answers `p \ne q \land 0 < p
  \land \operatorname{alloc}(q) = 1 \land q.v = 5 \land
  \operatorname{alloc}(p) = 1 \land p.v = 1`. When `P` speaks of an
  object that the request reaches only through the old value of a
  reassigned reference, the answer would need an existential and is not
  given.
- **Not yet.** Functions over the heap (a function does not read fields),
  inductive predicates (lists, trees) and the separation logic fragment
  (`emp`, `x \mapsto v`, `\ast`, list segments, the frame rule), and
  class-level ghost fields storing representation sets. Arrays as objects
  are the array references below, not yet in an item with the heap.
- **Many maps.** Each call of a heap method inside a method body adds a
  new map of allocation and a new map per field, so the conditions of a
  body with several calls name many maps: six after two calls of a method
  over objects with one field, ten after four. Quaerens Math takes up to
  sixteen maps in a statement (until 10 December 2026, four), as many as
  the checker takes in one certificate; a condition with more is
  `NOT PROVED`, and the reason says so. The instances of the frames
  multiply the cases of the elimination: when the cases are too many and
  the comparisons alone close every branch (the frames of allocation are
  chains of flags, `A(v) = 1 \implies A'(v) = 1`), the certificate has
  the tree without case entries, and the checker accepts it when every
  leaf closes by the values taken (rule 18p-183e of `main.c`, rule 83e
  of `checker.c`, since 10 December 2026). Until then such a tree was not
  written, and a chain of seven or more links, every one needed (its
  negation has 3^{7} \cdot 2 = 4374 cases, more than 4096), stayed
  `NOT PROVED`.

**Arrays as objects.** In Dafny, and in Leino's *Program Proofs*
(chapter 14), an array is an object and a letter holds a reference to it:
two letters may name the same array, and a change through one is seen
through the other (aliasing). The prefix declares array references with
`\mathbf{ref}\ \mathbb{Z}^{*}` (since 10 December 2026, chapter C3e of
`main.c`):

```latex
\forall a, b \in \mathbf{ref}\ \mathbb{Z}^{*}\ [\operatorname{len}(a) \ge 1]\ b := a;\ b[0] := 7\ [a[0] = 7 \land a = b]
\forall a, b \in \mathbf{ref}\ \mathbb{Z}^{*}\ [\operatorname{len}(a) \ge 1 \land a[0] = 1]\ b := \mathbf{new}\ \mathbb{Z}[3];\ b[0] := 7\
  [a[0] = 1 \land b \ne a \land \operatorname{len}(b) = 3]
```

- **Values.** An array reference is never null. `a[E]`,
  `\operatorname{len}(a)`, `\operatorname{mset}(a)` and the quantifiers
  are those of the arrays above. `a = b` and `a \ne b` between two array
  references compare the references (the same object, not the same
  elements); a reference compared with a sequence term (`a = \langle 1, 2
  \rangle`) compares the elements, as for the arrays.
- **Commands.** `a[E_1] := E_2` writes the element of the object, and every
  reference to the same object sees it; `b := a` makes `b` another name of
  the object of `a`; `a := \mathbf{new}\ \mathbb{Z}[E]` gives `a` a new
  array of length `E`, whose elements are any values (a negative `E` is an
  error, like a read outside an array). An array reference takes no
  sequence term, is not declared by `\mathbf{var}` and is not a stream.
- **Methods.** A parameter in `\mathbf{ref}\ \mathbb{Z}^{*}` takes an
  array reference; `\mathbf{modifies}\ d` lets the method change the
  object of `d`, and the same object may be passed in several places, as in
  `\operatorname{CopyArray}(a, a)`. Every other array reference parameter
  of such a method may then change with `d`, and has its starting value
  for `\operatorname{old}`. The contract may compare the references,
  `\mathbf{requires}\ s \ne d`. Leino's `CopyArray` (14.1.3):

```latex
\forall s, d, a, b \in \mathbf{ref}\ \mathbb{Z}^{*}\ \forall n \in \mathbb{Z}\ \mathbf{method}\ \operatorname{CopyArray}(s, d)\
  \mathbf{requires}\ \operatorname{len}(s) = \operatorname{len}(d)\ \mathbf{modifies}\ d\
  \mathbf{ensures}\ \forall i \in \mathbb{Z}\ (0 \le i < \operatorname{len}(s) \implies d[i] = \operatorname{old}(s[i]))\
  \mathbf{do}\ n := 0;\ \mathbf{while}\ n \ne \operatorname{len}(s)\ \mathbf{invariant}\ 0 \le n \le \operatorname{len}(s) = \operatorname{len}(d)\
  \land \forall i \in \mathbb{Z}\ (0 \le i < n \implies d[i] = \operatorname{old}(s[i]))\
  \land \forall i \in \mathbb{Z}\ (0 \le i < \operatorname{len}(s) \implies s[i] = \operatorname{old}(s[i]))\
  \mathbf{decreases}\ \operatorname{len}(s) - n\ \mathbf{do}\ d[n] := s[n];\ n := n + 1\ \mathbf{od}\ \mathbf{od};\
  [\operatorname{len}(a) \ge 2 \land a[0] = 4 \land a[1] = 5]\ \operatorname{CopyArray}(a, a)\ [a[0] = 4 \land a[1] = 5]
```

- **Semantics, in the core.** Each array reference `a` is an array of the
  core (its elements and its length) and a hidden letter `\alpha_a` of `N`,
  the address of its object. `a = b` is `\alpha_a = \alpha_b`; the update
  writes the element in `a` and in every `b` with `\alpha_b = \alpha_a`;
  `b := a` assigns `b` the elements and the address of `a`; `\mathbf{new}`
  gives `a` new elements of length `E` and an address `x' > 0` different
  from the address of every other array reference (an object that no letter
  names cannot be seen again, so no map of allocation is needed); a call of
  a method that changes the object of `y` gives `y` its new value, and every
  other array reference `z` of the caller the new value where `\alpha_z =
  \alpha_y` and its old one elsewhere. Every verification condition has the
  hypothesis that two references to the same object have the same elements:
  `W = (\alpha_a = \alpha_b \implies \operatorname{len}(a) =
  \operatorname{len}(b)) \land \forall k\ (\alpha_a = \alpha_b \implies
  a(k) = b(k))` for every pair it names. It holds in every state a run
  reaches (the translation of a true state, with the value `0` outside the
  length, satisfies it, and every command keeps it), and is never proved:
  it is used only where a condition starts. The rows are in the tables
  below.
- **Runs** execute the translation: an update writes every alias, a call
  copies the changed object back to every alias of the caller, `\mathbf{new}`
  takes the address after the largest one in use and the elements `0`. The
  small inputs try every way the first four array references can share
  objects, written `a = [1, 0], b = a`.
- **Fresh array results.** A method with read-only inputs can declare a
  single result of type `\mathbf{ref}\ \mathbb{Z}^{*}`, as in
  `\mathbf{method}\ \operatorname{Make}(n)\ \mathbf{returns}\ (c)`.
  Every return path must allocate the result or obtain it from another
  fresh-array method before use. A conditional can allocate on both
  branches. The caller can bind the result to an existing reference, even
  one passed as an argument. Other names for the old object continue to
  denote its previous length and elements. A call transfers the new
  array's length and contents and gives it an address distinct from every
  live reference of its caller.
- **Limits.** A method body can name its array reference parameters and
  its result. A method with a `\mathbf{modifies}` clause changes at most one
  array reference. The triple names its own references. Not yet: array references in an item
  with the heap, requests (`?`), holes, functions over arrays, costs and
  improvements; array references in fields; the general `fresh` predicate;
  class-level ghost representation fields (Leino's `Repr`, chapter 16).

**Records.** A record is a value with named integer fields. The prefix
declares record letters with their type, the fields between `\langle` and
`\rangle`, each `name \colon set`:

```latex
\forall p, q \in \langle x \colon \mathbb{Z}, y \colon \mathbb{Z} \rangle\ [p = \langle x = 1, y = 2 \rangle]\ q := p;\ q.y := q.y + 1\
  [q.x = p.x \land q.y = 3]
\forall r \in \langle \mathit{num} \colon \mathbb{Z}, \mathit{den} \colon \mathbb{N} \rangle\ [\mathbf{true}]\
  r := \langle \mathit{num} = 2 r.\mathit{num}, \mathit{den} = 2 r.\mathit{den} \rangle\ [r.\mathit{den} \ge 2]
```

- **Fields.** A field is named by one Latin letter or by `\mathit{word}`,
  at most 6 per type, each in `\mathbb{Z}`, `\mathbb{N}_{0}` or
  `\mathbb{N}`. `p.x` (or `p.\mathit{num}`) is the field: an integer, read
  in any expression and assigned by `p.x := E`.
- **Whole records.** A record letter stands alone only where a whole
  record is meant: assigned, `p := R` (also in a simultaneous assignment,
  `p, q := q, p`, and as the result of a method), declared,
  `\mathbf{var}\ p` or `\mathbf{var}\ p := R`, compared, `R_1 = R_2` or
  `R_1 \ne R_2`, and as an argument, a parameter or a result of a
  declaration. A comparison first computes every field of a record value,
  from the left, then compares the fields. `R` is a record letter or a record value
  `\langle x = E_1, y = E_2 \rangle`, which gives every field of the type
  once, in any order; a record value takes its type from the record letter
  on the other side, so two values are not compared. Two records are
  assigned or compared only if they have the same type: the same fields,
  names and sets, in the same order. Records are not ordered, and a record
  alone is not an integer: `p + 1` and `p < q` are not read.
- **Semantics.** Records are values, like integers: assigning copies, and
  two letters are two records. In the core each field of each record
  letter is an integer letter, and an operation on whole records is the
  same operation on every field: `p := R` is the simultaneous assignment
  of every field, `R_1 = R_2` the conjunction of the equalities of the
  fields, `R_1 \ne R_2` the disjunction of their differences, a record
  argument its fields in order. So a record adds no rule: the
  definedness, the steps and the verification conditions are those of the
  core, and a field outside its set (`p.y := -1` with `y \colon
  \mathbb{N}_{0}`) is an error like any letter outside its set.
- **Inputs and answers** name the fields: `p.x = 1, p.y = 0`, and so do the
  verdicts, the explanations and the document; a triple is written back as
  its translation, with every field (`p.x, p.y := q.x, q.y`), and reads
  back to the same conditions.
- **Not yet.** Fields that are arrays or records, arrays of records, and
  functions whose value is a record.

**Binary64 numbers.** A letter declared in `\mathbb{F}` holds a finite
IEEE 754 binary64 number (a "double"), and the rounded operations
`\oplus`, `\ominus`, `\otimes`, `\oslash` compute the exact sum,
difference, product or quotient of their operands and round it once to
the nearest binary64, ties to the even significand:

```latex
\forall x, y, s \in \mathbb{F}\ \{0 \le x \le 1 \land 0 \le y \le 1\}\ s := x \oplus y\ \{-2^{-51} \le s - (x + y) \le 2^{-51}\}
\forall s \in \mathbb{F}\ \{\mathbf{true}\}\ s := 0.1 \oplus 0.2\ \{s = 0.3\}
\forall n, i \in \mathbb{Z}\ \forall s \in \mathbb{F}\ [0 \le n \le 1000]\ s := 0;\ i := 0;\ \mathbf{while}\ i < n\
  \mathbf{invariant}\ 0 \le i \le n \land 0 \le s \le i\ \mathbf{decreases}\ n - i\ \mathbf{do}\ s := s \oplus 0.5;\ i := i + 1\ \mathbf{od}\ [0 \le s \le n]
```

The first is `PROVED` (an error bound), the second `FALSE` (the run ends
with `s = 1351079888211149/4503599627370496`, the binary64 nearest to
`0.30000000000000004`, while the postcondition speaks of the exact
`3/10`), the third `PROVED` (no overflow, and a monotone bound in a loop).

- **Values.** A binary64 is a rational number: an integer `m` with
  `|m| < 2^{53}` times `2^{e}`, `-1074 \le e \le 971`. Values are written
  as fractions, `x = 3602879701896397/36028797018963968`, in inputs, in
  verdicts and in the document. The run computes with these exact
  rationals and rounds with the exact rounding of chapter 142a; the
  `double` of the machine never decides anything.
- **Zero, infinities, NaN.** `-0` is the same value as `0`: no operation
  of the language observes the sign of zero (comparisons say `-0 = 0`, and
  dividing by zero is an error whatever its sign). Infinities and NaN are
  not values: an operation whose rounded result would overflow (its exact
  value has `|e| \ge 2^{1024} - 2^{970}`) and a division by zero are
  errors of the run, like an integer division by zero; NaN can then never
  arise. Underflow is not an error: subnormal results are values.
- **In a command.** A value assigned to a letter of `\mathbb{F}` uses only
  the rounded operations, the sign `-` (exact), letters of `\mathbb{F}`
  and constants. A constant there, `0.1`, `\frac{1}{3}`, `2^{-52}` or
  `10^{300}`, is the binary64 nearest to it, computed when the item is
  read; one beyond the largest binary64 is refused. The conditions of
  `\mathbf{if}`, `\mathbf{while}`, `\mathbf{assert}` and `\mathbf{assume}`
  compare letters of `\mathbb{F}` and constants (rounded the same way);
  a rounded operation in a condition goes into an assignment before it.
  An integer and a binary64 are not mixed in a command: `s := i` and
  `i := s` are not read.
- **In an annotation.** A letter of `\mathbb{F}` is the real number it
  holds, and the operations are exact: `+`, `-`, `\cdot`, constants
  written `0.1`, `\frac{p}{q}` or `2^{-52}` (exact rationals), next to
  integer letters. Rounded operations are not read there, and a measure is
  an integer.
- **Verification conditions.** Each rounded operation has a new letter
  `r` for its result, and a condition says "for every `r` with the facts
  of rounding", the facts of the standard model of chapter 142a:
  `(e \ge 0 \land r \ge 0 \land |r - e| \le u e + t) \lor (e < 0 \land
  r \le 0 \land |r - e| \le -u e + t)`, with `e` the exact operation on the
  operands, `u = 2^{-53}` and `t = 2^{-58}`, and the monotonicity of
  rounding against the binary64 terms the operation is compared with
  (`e \le a \implies r \le a`, `a \le e \implies a \le r`). The lemma has
  `t = 2^{-1075}`; the larger `t` is weaker, hence still true, and keeps the
  numbers within those that Quaerens Math and `checker` compare exactly.
  An error bound must therefore leave a margin of `2^{-58}` per rounding:
  `|s - (x + y)| \le 2^{-52}` is true but `NOT PROVED`, `2^{-51}` is
  `PROVED`. The absence of overflow is asked as `|e| \le 2^{53}`, a
  stronger condition: a program whose values go beyond `2^{53}` is
  `NOT PROVED`, never wrongly `PROVED`, and a run that really overflows
  makes it `FALSE`. With two constant operands the rounded result is
  computed exactly instead.
- **Runs.** The small inputs of a letter of `\mathbb{F}` are `0`, `1`,
  `-1`, the largest binary64 `\Omega` and `-\Omega`, `1/2`, the binary64
  of `0.1` and of `1/3`, `2`, the smallest subnormal `2^{-1074}`,
  `1 + 2^{-52}`, `2^{53}`, then integers. A counterexample of Quaerens
  Math that gives a letter of `\mathbb{F}` a real that is not a binary64
  is tried at the nearest binary64.
- **Not yet.** Arrays, records and objects of binary64 numbers;
  declarations with binary64 parameters; requests, holes and costs with
  binary64 letters; the conversion of an integer to a binary64; the
  square root; exactness facts (Sterbenz's lemma, multiplication by a
  power of two), so that `x \otimes 2 \ominus x = x` is true but
  `NOT PROVED`.

**The document with the steps.** As for Quaerens Math, `--proofs OUT.pdf`
after `--cs` writes a document (`OUT.tex`, compiled to `OUT.pdf` if a
LaTeX compiler is installed; without one the `.tex` remains):

```sh
mathresearcher --cs --proofs programs.pdf programs.tex
```

Each item of the input becomes an item of the document, with:

- **As read**: what the item asks (partial or total correctness, a
  request, declarations), its letters and their sets, the declarations with
  their contracts and bodies, the precondition, the program one command
  per line, with its invariants, measures and numbered loops, and the
  postcondition, written back from what was read;
- **The conditions, one rule at a time**: going backwards from the
  postcondition, the rule applied to each command, with the condition after
  it and the one before it: an assignment writes its value in place of its
  letter (and asks that the value be defined and stay in the set of the
  letter), a sequence passes the condition of its second command to its
  first, a conditional joins its two branches, a loop asks its invariant
  (between square brackets with the loop frame), an assertion must hold and
  is then known, an assumption is needed only where it holds, a declaration
  asks the condition for every value, a call asks the precondition of the
  callee and knows its postcondition. After the steps it uses comes each
  condition that a rule asks: the precondition gives what the program
  needs; for each loop, its condition is defined, a turn keeps the
  invariant (and, with a measure, lowers it, the value at the start of the
  turn named by a new letter), the measure is not negative, the exit gives
  what follows; for each declaration, its body keeps its contract. Each is
  split into the numbered verification conditions. A request shows its
  computed condition and the answer proposed;
- **The verification conditions**: for each one, what it says, whether the
  text given to Quaerens Math was read back as the condition computed, the
  proof of Quaerens Math as its own document writes it for that statement,
  and the certificate accepted by `checker`, or why it is missing;
- **The runs**: the inputs run and how they ended; for a false triple, the
  input of the verdict and the run from it, one step at a time, with the
  state after each command and each test of a loop, up to the broken
  promise. The same input given to `--cs --at` answers `FALSE AT`;
- **The verdict**: the line printed on the terminal, the same character for
  character, and what it certifies. A triple is not called proved while a
  condition it needs has no accepted certificate.

`--plain-proofs` writes the same document without the worked steps (the
rules one at a time and the run step by step); `--full-proofs` writes also
the steps of the sequences, every step of a long run, and the text of each
certificate. The document can be asked together with `--certificates` and
`--graph-json`, which stay the same, but not with `--at`. The same input
gives the same document, byte for byte.

The section `programs` of `quaerens/tests/all.tex` has valid triples
(`hoare_triples`, `division_triples`), false ones (`false_hoare_triples`,
`false_division_triples`), wrong annotations (`wrong_annotations`,
`weak_invariants`), requests with their answers (`requests`, and as
statements `request_answers` and the wrong `false_request_answers`),
functions, methods and calls (`routine_triples`, the false
`false_routine_triples`, the wrong contracts and measures of
`wrong_routine_annotations`, the requests `routine_requests`), holes
(`synthesis_triples`, the false `false_synthesis_triples`, those that no
method fills in `wrong_synthesis`), one item per construct for the
document with the steps (`program_documents`), the operands computed before
a constant (`defined_operand_triples`, the false
`false_defined_operand_triples`, the requests `defined_operand_requests`,
and the loops that do not end, `nonterminating_loops`), the requests about
annotated loops (`loop_requests`, with their answers as preconditions in
`loop_request_preconditions` and the wrong ones in
`false_loop_request_preconditions`) and after updates of arrays
(`update_requests`, `update_postconditions`, `false_update_postconditions`),
the strongest postconditions of annotated loops (`loop_postcondition_requests`,
`loop_postconditions`, the wrong `false_loop_postconditions`, the
annotations that justify nothing in `wrong_loop_postcondition_annotations`),
the parts of the precondition about letters never assigned
(`precondition_frame_triples`, `false_precondition_frame_triples`,
`wrong_precondition_frame_annotations`), the new letters with several bounds
on one side (`split_elimination_requests`, `split_elimination_answers`,
`false_split_elimination_answers`), multisets that differ
(`multiset_inequality_triples`, `false_multiset_inequality_triples`,
`wrong_multiset_inequality_annotations`),
and the exercises of three program-verification books (Leino, *Program
Proofs*; Zhang and Zhang, *Logic in Computer Science*, chapter 9; Nipkow
and Klein, *Concrete Semantics*, chapter 12) in the blocks whose names
begin with `book_`.

#### Costs and improvements

An item may carry a **cost model** and ask for the cost of a program, or for
a cheaper program that does the same thing. The cost model is data, written
in the item after the prefix: a price, a number `\ge 0`, for each operation
of the language, and a cost formula for each **primitive**, a method or a
function declared in the item:

```latex
\forall n, k, b \in \mathbb{Z}\ \mathbf{cost}(:=) = 1,\ \mathbf{cost}(\ge) = 1;\
  \mathbf{cost}(\operatorname{ReadAll}(n, k)) = 50k + 3n,\ \mathbf{cost}(\operatorname{MapAll}(n, k)) = 2000 + n;\
  \mathbf{method}\ \operatorname{ReadAll}(n, k)\ \mathbf{returns}\ (b)\ \mathbf{requires}\ n \ge 0 \land k \ge 1\
  \mathbf{ensures}\ b = n\ \mathbf{do}\ b := n\ \mathbf{od};\ \ldots;\
  \mathbf{improve}\ [n \ge 0]\ b := \operatorname{ReadAll}(n, 8)\ [b = n]
```

- **The entries** are `\mathbf{cost}(X) = v`, separated by commas (or by `;`
  followed by another entry), the last one closed by `;`. `X` is one of `+`,
  `-`, `\cdot`, `\operatorname{div}`, `\bmod`, `\operatorname{xor}`, the
  relations `=`, `\ne`, `<`, `\le`, `>`, `\ge`, the connectives `\land`,
  `\lor`, `\implies`, and `:=`, `\mathbf{if}`, `\mathbf{while}`; or a
  primitive with its parameters, `\operatorname{M}(n, k)`, the same letters
  as its declaration, in the same order, and then `v` is an integer
  expression in them. An operation the model does not name costs `0`.
  A cost is a resource: the formula of a primitive must be defined and
  `\ge 0` wherever the precondition of the primitive holds. A constant is
  checked by computing it; a formula with letters is proved by Quaerens
  Math, `\forall \ldots\ (\mathit{requires} \implies \operatorname{Def}(v)
  \land v \ge 0)`, with a certificate added to those of the answer. A model
  whose formula is negative, undefined or not proved is refused, with the
  reason; a precondition with calls or arrays is not supported yet.
- **What a run pays**, in the order the run computes: each operation of an
  expression or condition computed by a command (not the annotations, which
  are never run): `-x` the price of `-` (a negative number is free), `x^{k}`
  `k - 1` multiplications, a comparison the price of its relation, and only
  the operands that left-to-right evaluation computes (in `A \land B`, `B`
  only where `A` holds); `:=` once per assigned letter; `\mathbf{if}` once per
  test, also in a conditional expression; `\mathbf{while}` once per test of
  its condition, the last one too; a call of a primitive its formula with the
  values of the arguments, and its body nothing (the body is the reference
  semantics used by the runs). `\mathbf{assert}` and `\mathbf{assume}` are
  free. A call of a declaration that is not a primitive has no cost formula,
  and the request says so.
- **`\mathbf{cost}\ ?\ [P]\ C\ [Q]`** asks for the exact cost of every run of
  `C` from `P`, as a formula in the inputs, and is answered `SOLVED` with
  it. The engine adds a counter letter `T` to the program (`T := T + \kappa`
  before every step that pays), checks on the runs that `T` equals what the
  run pays, guesses the invariants of the counter and the formula from exact
  runs, and proves `[P \land T = 0]\ C^{\kappa}\ [d T = N]` like any triple.
- **`\mathbf{improve}\ [P]\ C\ [Q]`** asks for a program `C'` with the same
  specification, the same results as `C` wherever `P` holds (the results are
  the letters that `Q` names and `C` assigns), and a lower cost in the model.
  The answer is `SOLVED` with `C'`, the two costs, and where `C'` is cheaper:
  for every input, or in a region proved by Quaerens Math (`n \ge 3`); a
  lower order of growth is said only when the limit of the ratio of the
  costs is proved to be `0`. The rules: the closed form of results that are
  polynomials in the inputs (sums, counts of pairs), the cheapest written form
  of a polynomial (Horner), and the exchange of a primitive for another with
  the same parameters and contract, also only where it pays and where its
  precondition holds (an `\mathbf{if}` whose guard comes from the costs);
  the reuse of a value just computed (`u := E;\ v := E` becomes
  `u := E;\ v := u`, where `E` does not read `u`, also with
  `\operatorname{div}`, `\bmod` and `\operatorname{xor}`); and the
  assignment that a loop repeats with the same value, executed once before
  the loop when its condition holds
  (`\mathbf{while}\ B\ \mathbf{do}\ y := E;\ C\ \mathbf{od}` becomes
  `\mathbf{if}\ B\ \mathbf{then}\ y := E;\ \mathbf{while}\ B\ \mathbf{do}\ C\ \mathbf{od}\ \mathbf{fi}`,
  where the loop assigns nothing that `E` reads, `C` does not assign `y`, and
  `y` is not in `B`, the invariant or the measure; the last two rules take
  only scalar letters, without calls, arrays or conditional expressions).
  Candidates that give another result or do not cost less on exact runs are
  dropped before any proof. The threshold of an exchange can lie anywhere:
  for a cost difference of degree one it is exact, `\lfloor -a_{0}/a_{1}
  \rfloor + 1`, the probes of a guarded exchange run beyond it, and the runs
  that guess the cost of the new program in the region `n \ge k` start from
  the lower bound `k` that the region gives to the letter
  (`n \ge 2000000000001` is found as `n \ge 801` is). A primitive that
  always costs less but may be called only where its precondition holds is
  used there: `\mathbf{if}\ p \ge 6\ \mathbf{then}\ \ldots`, when the
  difference of the two costs is a constant. An exchange may also pay only
  below a threshold, when the other primitive costs less for small `n` and
  more for large `n` (since 10 December 2026): the guard is then
  `n \le k`, with `k` the largest integer up to which the difference of
  the costs stays positive from the lower bound `f` that the preconditions
  give to `n` (exact for a line, `\lceil -a_{0}/a_{1} \rceil - 1`; counted
  one integer at a time for a higher degree, and not proposed if the
  difference stays positive as far as the count goes). The probes run
  between `f` and `k`; the cost of the new program is proved in three
  regions, the guard, `n \ge k + 1` (where the runs start from `k + 1`)
  and `n \le k` where the precondition of the other primitive fails (left
  out when Quaerens Math proves it empty); and the comparison states the
  part of the guard where the saving also pays for the guard,
  `n \le 9997` inside `n \le 9999 \land n \ge 1`.
- **An equivalent candidate whose cost is unknown.** When the cost of `C`
  is not a polynomial that the engine proves, no improvement can be claimed;
  the last two rules are still tried, and the first candidate whose
  equivalence with `C` and whose specification `[P]\ C'\ [Q]` are both
  proved, with certificates, is given in a verdict of its own, which keeps
  the outcome of the request (not proved) and says why:

  ```
     1. EQUIVALENT CANDIDATE (COST UNKNOWN): $u := x \operatorname{div} 3;\ v := u$ (consecutive common expression: equivalence and candidate specification proved under the declared observable contract; cost is unknown (...); no improvement is claimed)
  ```

  A request with more than 15 results is refused rather than checked on
  some of them only, and a statement or program longer than the fixed
  limits of these chapters is refused rather than cut.
- Both requests are written between square brackets, with a measure for
  every loop: a cost speaks of runs that end. Arrays, quantifiers and holes
  are not supported in cost requests yet. The verdict says "cheaper in the
  cost model, proved": a cost model is a choice of the author of the item,
  not a measurement of time.

```
   1. SOLVED: $9n + 4$ (the exact cost in the cost model, proved with the triple: 10 verification conditions, 10 with a checked certificate)
   2. SOLVED: $s := (((2n - 3)n + 1)n) \operatorname{div} 6$ (closed form: the cost in the cost model goes from $9n + 4$ to $22$; cheaper in the cost model, proved by Quaerens Math, for every input with $n \ge 3$; ...)
```

**A claimed cost, beyond polynomials.** `\mathbf{cost}\ ?` guesses a
polynomial; a cost that is not one (a loop that halves or doubles, `2^{n}`
turns, two formulas on two regions) is written by the author and proved:

```latex
\forall n, m, r \in \mathbb{Z}\ \mathbf{function}\ \operatorname{R}(m, n) = \mathbf{if}\ m \ge n\ \mathbf{then}\ 0\
  \mathbf{else}\ 1 + \operatorname{R}(2m, n)\ \mathbf{fi}\ \mathbf{requires}\ m \ge 1\ \mathbf{decreases}\ n - m;\
  \mathbf{cost}(\cdot) = 1,\ \mathbf{cost}(+) = 1,\ \mathbf{cost}(:=) = 1,\ \mathbf{cost}(<) = 1,\ \mathbf{cost}(\mathbf{while}) = 1;\
  \mathbf{cost} = 6\operatorname{R}(1, n) + 4\ [n \ge 1]\ r := 0;\ m := 1;\ \mathbf{while}\ m < n\
  \mathbf{invariant}\ m \ge 1 \land \mathbf{cost} + 6\operatorname{R}(m, n) = 6\operatorname{R}(1, n) + 4\
  \mathbf{decreases}\ n - m\ \mathbf{do}\ m := 2m;\ r := r + 1\ \mathbf{od}\ [\mathbf{true}]
```

- `\mathbf{cost} = E` claims the exact cost, `\mathbf{cost} \le E` an upper
  bound. `E` is an expression in the inputs (their values at the start);
  it may call the functions of the item, defined by their recurrence (the
  remaining cost of a loop, `\operatorname{R}(m, n)` above: a logarithmic
  cost; `\operatorname{P}(n) = 2\operatorname{P}(n - 1)`: an exponential
  one), and have conditional expressions (a piecewise cost:
  `\mathbf{if}\ n > 10\ \mathbf{then}\ 4n + 5\ \mathbf{else}\ 2\ \mathbf{fi}`).
- In a loop invariant `\mathbf{cost}` is the cost paid so far; at the head
  of a loop it includes the test about to be computed, as the counter of
  `\mathbf{cost}\ ?` does. The engine adds the invariants that the runs
  suggest where they are polynomials, and if the triple is not proved
  with them (a guess can be false) tries again with the written ones only.
- The proof is that of `\mathbf{cost}\ ?` with the claimed formula: the
  counter `T` before every step that pays, the triple
  `[P \land T = 0]\ C^{\kappa}\ [T = E]` (or `T \le E`), its verification
  conditions with certificates. `FALSE` only from a run of the program with
  the counter that ends with another cost.
- `\mathbf{cost} \le E\ \mathbf{amortized}` says that the bound comes from a
  potential `\Phi \ge 0` written in the invariant of a loop
  (`\mathbf{cost} + 4c \le 16i + 4`): summing the turns, the total is at most
  the charges plus the initial potential (the potential method). The
  invariant must name `\mathbf{cost}`; the verdict says "amortized upper
  bound".
- `\mathbf{cost} = E\ \mathbf{average}\ x \in \{l, \ldots, h\} = A` asks also
  for the expected cost when `x` is uniform between `l` and `h`, the other
  inputs fixed. The precondition must give `l \le x \land x \le h` and say
  nothing else of `x`; with `E` proved for every input, Quaerens Math must
  prove `\sum_{x=l}^{h} E = (h - l + 1)A` with a certificate (only for `E`
  without calls). The distribution is an assumption of the request, and
  the verdict says so.

```
   1. PROVED: exact cost in the cost model, proved with the triple of the counter: 9 verification conditions, each with a checked certificate; the cost is written with the declared functions
   4. PROVED: amortized upper bound (a potential in the cost invariant written in the loop) in the cost model, proved with the triple of the counter: 37 verification conditions, each with a checked certificate
   5. PROVED: exact cost in the cost model, ...; expected cost 2n + 1 when x is uniform on \{0, \ldots, n - 1\} (an assumption of the request), the average proved by Quaerens Math with a certificate
```

A function whose rule divides its parameter, as the bit length
`\operatorname{L}(n) = 1 + \operatorname{L}(n \operatorname{div} 2)`, is not
proved yet: Quaerens Math does not take instances of a hypothesis with a
quotient of its bound letter. Writing the remaining cost of the loop
itself, as `\operatorname{R}(m, n)` above, avoids it.

**A candidate proposed from outside: `--cs --verify`.** A program proposed by
someone else (a person, or a language model) for an `\mathbf{improve}`
request is checked with

```sh
mathresearcher --cs --verify source.tex candidate.tex
```

`source.tex` holds the whole request (the formula alone, or a list with
exactly one `\item`); `candidate.tex` holds only the body `C'`, in the
notation of the triples (alone, or as the only `\item`). `C'` is always read
under the prefix, `P` and `Q` of the source: it cannot add declarations or a
stronger precondition, and the contract read back must be that of the
source. The steps are the specification of `C'`, that of `C`, the
equivalence of the two (the product program above) and, only when the first
and the third are proved, the two costs and their comparison. The program
may be scalar only, without `\mathbf{assume}`, `\mathbf{var}` or holes, in
its methods too. The answer is one JSON object on standard output, with
`"schema":"quaerens-cs-verify"` and `"version":1`, deterministic: the exact
texts of the request and of the candidate, the observed letters, the outcome
of each step (`proved`, `refuted` with the input, `unknown`, `unsupported`,
`not_attempted`), the two cost formulas, the region where `C'` costs less,
the claims, and all the certificates, which `checker` checks on its own. The
`"status"` is one of

| Status | Meaning | Exit |
|---|---|---:|
| `verified_improvement` | specification of `C'` and equivalence proved; a lower cost proved in the region given | 0 |
| `equivalent_no_improvement_proved` | both proved, both costs known, the saving not proved | 0 |
| `equivalent_cost_unknown` | both proved, a cost unknown | 0 |
| `rejected` | the specification of `C'` or the equivalence is refuted by a run | 1 |
| `source_specification_refuted` | the source itself breaks its specification | 1 |
| `unknown` | a proof that is needed is missing | 1 |
| `unsupported` | outside the fragment, or a fixed text limit exceeded | 1 |

Exit `0` means that the functional check is complete; whether `C'` is also
cheaper is in `"status"`, `"cost"` and `"region"`. The certificates are those
of the verification conditions (`"certificate_scope"`): the translation of
the programs into conditions stays, as for every triple, inside Quaerens CS.
The equivalence is tried first with the product above (`C` then `C'`); when
it does not decide, with the lockstep product described next, and the field
`"equivalence_strategy"` says which one decided (`"sequential_product"` or
`"lockstep_product"`).

**Equivalence of two programs: `\mathbf{equivalent}`.** A request

```latex
\forall n, i, r, y \in \mathbb{Z}\ \mathbf{equivalent}\ i := 0;\ r := 0;\ y := 2;\
  \mathbf{while}\ i < n\ \mathbf{do}\ r := r + y;\ i := i + 1;\ y := y + 3\ \mathbf{od}\
  \mathbf{observing}\ r, i\ \{\mathbf{true}\}\ i := 0;\ r := 0;\
  \mathbf{while}\ i < n\ \mathbf{do}\ y := 3i + 2;\ r := r + y;\ i := i + 1\ \mathbf{od}\ \{\mathbf{true}\}
```

asks whether the program after `\mathbf{equivalent}` (`C_2`) and the program
of the triple (`C_1`) do the same thing where the precondition holds, on the
letters after `\mathbf{observing}`. `C_2` is read under the same prefix,
precondition and postcondition (read back and compared); the
postcondition is not part of the question. Each program must have one
loop, at the top level. The two are run in step, in the **lockstep
product**: `C_2` on copies of the letters, both prefixes, then one loop
whose turn is a turn of each, with `\mathbf{assert}` that the two guards
agree before the loop and after every turn, then both suffixes, from the
precondition with every copy equal to its letter, to the equality of the
observed letters. The invariant of the product is the coupling invariant:
the invariants written in the two loops, the agreement of the guards, the
equalities that the runs of the product suggest (chapter C17, as for costs:
`y' = 3i + 2`, `r' = r`), all proved with the verification conditions of
the product. The answers:

```
   1. PROVED: 18 verification conditions, 18 with a checked certificate, ... (equivalence formally proved with the lockstep product (partial correctness): ...; coupling invariant: the guards agree \land ... (copies: A for i, T for n, B for r, C for y))
   5. FALSE: from n = 2, i = 0, r = 0, y = 0 the two programs end with different observed values
   6. NOT PROVED: the lockstep product is not proved (an assertion fails): the loops may not run in step, or the coupling invariant found is not enough
```

`PROVED` ("equivalence formally proved") only when every condition of the
product has a certificate accepted by `checker`: from every state where the
precondition holds, neither program fails, and when they end the observed
letters are equal (with square brackets, using the measure of the first
loop, both end). `FALSE` only with a run of the two real programs, from
the same input, that ends with different observed values or fails on one
side only. A failed assertion of the product, or a wrong invariant, says
only that the proof does not go through: `NOT PROVED`, never `FALSE`.

**Kernel families.** The algorithms that an optimizer swaps for one
another (a linear power for a power by squaring, a scan for a table of
prefix sums, a shifted array for a ring buffer) are written as triples
with their contracts, one per implementation, and proved like any triple:
nothing in the engine knows them. The specifications use the functions of
the item and quantified conditions; a step that needs an induction is a
lemma, called as a command:

```latex
\forall a, b \in \mathbb{Z}^{*}\ \forall s, k, w, l, h \in \mathbb{Z}\ \mathbf{function}\ \operatorname{Sum}(a, l, h) = \ldots;\
  \mathbf{lemma}\ \operatorname{Peel}(a, l, h)\ \mathbf{requires}\ 0 \le l < h \le \operatorname{len}(a)\
  \mathbf{ensures}\ \operatorname{Sum}(a, l, h) = a[l] + \operatorname{Sum}(a, l + 1, h)\ \mathbf{decreases}\ h - l\
  \mathbf{do}\ \mathbf{if}\ l + 1 < h\ \mathbf{then}\ \operatorname{Peel}(a, l, h - 1)\ \mathbf{fi}\ \mathbf{od};\ [\ldots]\ \ldots\
  \mathbf{do}\ \operatorname{Peel}(a, k - w, k + 1);\ s := s - a[k - w] + a[k];\ b[k - w + 1] := s;\ k := k + 1\ \mathbf{od}\ [\ldots]
```

The block `kernel_families` of the tests has the thirteen families of the
optimizer of the package: reduce (left fold, pairs), power (linear,
squaring), range sums (scan, prefix table, query), window sums (rescan,
sliding), lower bound (linear, binary), greatest common divisor (Euclid,
subtraction), Fibonacci (recursive, table, rolling), edit distance
(recursive, rolling rows), queue (pop and push on a shifted array and a
ring buffer together), finite set (bits, list), lookup (linear, sorted),
priority queue (list minimum, heap top) and records (a field set and read
in an array of records and in the array of the field). Twenty-five are
proved with every condition certified: since 10 December 2026 also the
power by squaring, Euclid's algorithm and the ring buffer (rules 18p-182a,
18p-22g and 18p-22h). Three true ones wait for general rules of Quaerens
Math, and are never `FALSE`: the
greatest common divisor by subtractions (an unfolding at points that only a
chain of other unfoldings names), the rolling edit distance (its
verification conditions are longer than the 4,096 characters a statement of
Quaerens Math may have, and its inner step, a minimum of three terms with a
case, is not decided even with longer statements), and the top of a heap
(the program reads `g[0]` without calling the lemma, whose conclusion it
needs at every index). Expected costs under a hashing assumption are not
stated here.

#### Transformations of programs, and their analysis

A request may ask to **transform** a program with named rules, keeping what
it computes, or to **analyse** it. The program is written as in a triple;
the letters after `\mathbf{observing}` are its results, the letters and
arrays whose final values must stay the same:

```latex
\forall n, i, j \in \mathbb{Z}\ \forall a, b \in \mathbb{Z}^{*}\ \mathbf{transform}\ \operatorname{fusion}\
  \mathbf{observing}\ a, b\ \{\mathbf{true}\}\ i := 0;\ \mathbf{while}\ i < n\ \mathbf{do}\ a[i] := a[i] + 1;\
  i := i + 1\ \mathbf{od};\ j := 0;\ \mathbf{while}\ j < n\ \mathbf{do}\ b[j] := a[j] \cdot 2;\ j := j + 1\ \mathbf{od}\ \{\mathbf{true}\}
\forall x, y, r \in \mathbb{Z}\ \mathbf{analyze}\ \mathbf{observing}\ r\ \{\mathbf{true}\}\ y := x \operatorname{div} 2;\ r := y + 1\ \{\mathbf{true}\}
```

```
   1. SOLVED: $i := 0;\ \mathbf{while}\ i < n\ \mathbf{do}\ a[i] := a[i] + 1;\ b[i] := (a[i]) \cdot 2;\ i := i + 1\ \mathbf{od};\ j := i$ (1 rule (fusion); certified by the checker (program-transform): from every initial state the two programs fail together, run forever together, or end together with the same values of a, b; 2187 runs from small inputs agree)
   2. SOLVED: $\mathrm{reads} = \{x, y\},\ \mathrm{writes} = \{r, y\},\ \mathrm{live} = \{x\}$ (the program can never fail and always ends; 0 loops; ...)
```

- **The rules** are written after `\mathbf{transform}`, separated by commas,
  and applied in that order (at most 16): `\operatorname{fold}` (constants),
  `\operatorname{copies}` (copy propagation), `\operatorname{cse}` (common
  subexpressions), `\operatorname{dce}` (dead assignments),
  `\operatorname{licm}` (an assignment out of its loop),
  `\operatorname{unroll}(f)` (`f` from 2 to 16, default 2),
  `\operatorname{peel}`, `\operatorname{unswitch}` (a test out of its loop),
  `\operatorname{fusion}`, `\operatorname{fission}`,
  `\operatorname{interchange}`, `\operatorname{tile}(s)` (blocks of side `s`
  from 1 to 1024, default 4, with two new letters) and
  `\operatorname{strength}` (strength reduction); and the rules that come
  from APT, the library of verified program transformations of ACL2:
  `\operatorname{casesplit}(G)` (the program `C` becomes
  `\mathbf{if}\ G\ \mathbf{then}\ C\ \mathbf{else}\ C\ \mathbf{fi}`),
  `\operatorname{parteval}` (partial evaluation: in the first
  `\mathbf{if}\ x = n\ \mathbf{then}\ C_1` whose branch does not assign
  `x`, `x` becomes `n` in `C_1`), `\operatorname{restrict}(R)` (the program
  `C` becomes `\mathbf{if}\ R\ \mathbf{then}\ C\ \mathbf{fi}`, equal to
  `C` where `R` holds, which the precondition must imply) and
  `\operatorname{difference}` (finite differencing: in a loop with a counter
  whose first assignment is `y := P` with `P` a polynomial of degree `k`
  from 1 to 4 in the counter, `y` and `k - 1` new letters keep the forward
  differences of `P`, updated with additions only) and
  `\operatorname{tailrec}` (a recursive function into a loop with an
  accumulator, below). The first four rules
  and `casesplit` and `restrict` act on the whole program; the others at the
  first place where they apply, a command before the commands inside it. A
  rule without a place leaves the program as it is, and the verdict says so.
- **Functions in a transformation request, and `\operatorname{tailrec}`.**
  A `\mathbf{transform}` request may declare functions before the word,
  as an item does, and call them in the program:

  ```latex
  \forall n, x, y \in \mathbb{Z}\ \mathbf{function}\ \operatorname{F}(n) = \mathbf{if}\ n \le 0\ \mathbf{then}\ 1\
    \mathbf{else}\ n \cdot \operatorname{F}(n - 1)\ \mathbf{fi}\ \mathbf{decreases}\ n;\
    \mathbf{transform}\ \operatorname{tailrec}\ \mathbf{observing}\ y\ [\mathbf{true}]\ y := \operatorname{F}(x)\ [\mathbf{true}]
  ```

  ```
     1. SOLVED: $b := x;\ c := 1;\ \mathbf{while}\ b > 0\ \mathbf{do}\ c := cb;\ b := b - 1\ \mathbf{od};\ y := c \cdot 1$ (1 rule (tailrec: ...); certified by the checker (program-transform): ...)
  ```

  Every declaration must be a function with a body, without
  `\mathbf{requires}`, with its parameters in `\mathbb{Z}`, and a body that
  reads only its parameters; methods are refused, and an
  `\mathbf{analyze}` request declares nothing. A function is then the
  partial function its equation defines: a call computes its arguments
  from the left, then the body; a failure in the body is a failure of the
  call, and a recursion that never ends is a run that never ends. For the
  other rules a call is a pure operation that may fail or run forever: it
  is never removed as dead, never moved with a test out of a loop, and
  never pointwise. `\operatorname{tailrec}` (the transformation of APT)
  takes the first `y := \operatorname{F}(e)` with
  `\operatorname{F}(x) = \mathbf{if}\ B\ \mathbf{then}\ A\ \mathbf{else}\ P\ \mathbf{fi}`
  (or with the call in the `\mathbf{then}` branch), where the body has one
  call of `\operatorname{F}`, inside `P`, and no other call. `P` is read as
  `c(N, \operatorname{F}(U))`: the nodes above the call are `+`, `-`,
  `\cdot`, the opposite or powers, every largest part without the call
  that is not a number is the same expression `N` (or, without such parts,
  the same number), and `c(u, v)` is `P` with `u` for `N` and `v` for the
  call. If `c` is associative and has a left identity `\alpha`
  (`c(\alpha, v) = v`), and `B`, `A`, `N` and `U` cannot fail, the
  assignment becomes
  `w := e;\ a := \alpha;\ \mathbf{while}\ \lnot B[w]\ \mathbf{do}\ a := c(a, N[w]);\ w := U[w]\ \mathbf{od};\ y := c(a, A[w])`
  with two new letters `w` and `a`: at the start of every turn
  `c(a, \operatorname{F}(w)) = \operatorname{F}(e)`, and the turns are the
  steps of the recursion. The identity is found among the divisors of
  `c(0, v_0) - v_0` (rational roots); associativity and identity are
  polynomial identities, proved by Quaerens Math with a certificate and
  expanded again by `checker`. A non-associative combination
  (`n \operatorname{K}(n - 1) + n`), two calls (Fibonacci) or a function
  with a precondition leave no place, or are refused.
  Several rules compose: `\operatorname{casesplit}(x = 3),
  \operatorname{parteval}, \operatorname{fold}` specializes a program to
  `x = 3` in one branch, keeping it whole in the other.
- **Named applicability conditions.** Every rule declares the conditions
  under which it applies, each with a name; the verdict lists them, the
  certificate lists them at every step, and `checker` requires exactly
  those of the rule and checks each one itself. The syntactic ones are:

  | Name | Meaning |
  |---|---|
  | `defined-constants` | an operation on numbers is folded only where it is defined and its value stays within `2^{62}` |
  | `unchanged-copies`, `unchanged-operands` | between the copy (or the computation) and its use, no letter involved is assigned, and no branch, loop or update of an array stands in between |
  | `operands-without-arrays`, `operand-without-arrays` | the expression reads no array element |
  | `dead-letters`, `total-values`, `integer-letters` | the removed assignment writes letters not live afterwards, with values that cannot fail, of letters in `\mathbb{Z}` |
  | `operand-unchanged`, `target-not-reassigned`, `target-not-in-guard` | the loop assigns nothing the moved expression reads; the rest of the body does not assign its letter; the guard does not read it |
  | `factor-in-range`, `size-in-range` | the parameter is in its range |
  | `test-total`, `test-stable` | the test cannot fail, and reads nothing the loop assigns |
  | `counted-loop(s)`, `counted-nest` | the loops have a counter (`i := s;\ \mathbf{while}\ i < t\ \mathbf{do}\ C;\ i := i + k\ \mathbf{od}`) |
  | `same-start`, `same-bound`, `stable-start` | the fused loops run over the same range, whose start does not depend on the first loop |
  | `pointwise-bodies`, `pointwise-body`, `pointwise-cells` | an iteration updates only the cells `a[i]` (or `a[iC + j]`) and reads arrays only there |
  | `integer-counters`, `integer-target`, `separate-counters`, `local-counters`, `fresh-letters` | the counters and targets are in `\mathbb{Z}`; each fused loop does not mention the other counter; the counters of a nest appear nowhere else and are not observed; new letters are unused and not observed |
  | `affine-value`, `stable-bias`, `polynomial-value`, `stable-coefficients` | the value is `k i + b` (or a polynomial in `i`) whose other letters the loop does not assign |
  | `literal-test`, `static-letter` | the test is `x = n` with `n` a number, and the branch does not assign `x` |
  | `restriction-total` | the restriction cannot fail |
  | `recursion-shape`, `closed-function`, `integer-parameter`, `total-parts`, `combine-polynomial` | the function of `\operatorname{tailrec}` has one parameter in `\mathbb{Z}`, a body that reads only it, one call of itself in a branch and no other call; the test, the base, the part `N` and the argument cannot fail; the combination is a polynomial in `u` and `v` |

  The arithmetic ones are proved: `restriction-implied` is the triple
  `[P]\ \mathbf{skip}\ [R]`, proved by Quaerens CS with certificates;
  `difference-identities` are the polynomial identities
  `D_{j + 1} = D_j(i + d) - D_j`, proved by Quaerens Math with a
  certificate and checked again by `checker`, which expands the polynomials
  with its own arithmetic; so are `combine-associativity` and
  `combine-left-identity` of `\operatorname{tailrec}`,
  `c(c(u, v), w) = c(u, c(v, w))` and `c(\alpha, v) = v`. Each rule is justified once, by a general
  theorem written in chapter C51 of `main.c` and chapter 204 of
  `checker.c`; the checker embodies it as a rule.
- **Two classes of rules, and what they save.** A compiler that optimizes
  at its usual level (`-O2`) normally folds constants, propagates copies,
  removes common subexpressions and dead assignments, moves invariant code
  out of loops, reduces strength and unrolls; it normally does not peel,
  unswitch, fuse, distribute, interchange or tile loops, compute general
  finite differences, or specialize as `casesplit`, `parteval` and
  `restrict` do. `tailrec` is in the first class: compilers remove tail
  recursion and add an accumulator for sums and products. For every
  transformation the verdict also gives a
  **measured** cost: both programs run in the interpreter of Quaerens CS,
  with exact integers, at the sizes 0, 1, 2, 4 and 8 (every integer input
  letter equal to the size, every array of that length), counting the
  operations, the comparisons, the reads and the updates of array cells,
  the assigned letters, the tests of branches and of loops, the
  allocations and the calls of functions (each a new frame on the stack).
  It is work counted in the model, deterministic and
  repeatable, never a time and never a proof: a proved cost is that of
  `\mathbf{cost}` and `\mathbf{improve}`; the time of a real machine is
  measured outside Quaerens.
- **`--optimizer-json FILE`** writes, for every `\mathbf{transform}` and
  `\mathbf{analyze}` request, one JSON line with
  `"schema":"quaerens.optimizer"` and `"version":1`: the rules with their
  class (`usual_at_O2` or `beyond_O2`) and their named conditions, the
  status, the answer, the equivalence (`certified` by the checker, with its
  scope: every initial state, or those where the restrictions hold), the
  agreeing runs, the measurement (`"kind":"instrumented_operation_counts_in_the_interpreter"`,
  `"time_measured":false`, the sizes and, for each resource, the counts of
  the program before and after) and the certificates. It is an output only,
  deterministic like the graph of `--graph-json`: the requests are always
  written in the formal notation.
- **A loop with a counter** is the loop of the language:
  `i := s;\ \mathbf{while}\ i < t\ \mathbf{do}\ C;\ i := i + k\ \mathbf{od}`
  with `k` a positive number, `C` not assigning `i`, and `t` reading nothing
  that the loop assigns and unable to fail. Fusion, fission, interchange
  and tiling need loops with counters whose bodies only update cells `a[i]`
  (or `a[iC + j]` in a nest) and read arrays only at the same cell: then two
  iterations touch different cells, and their order does not matter. The
  counters of an interchanged or tiled nest must appear nowhere else in the
  program and not be observed.
- **The fragment.** Assignments (also simultaneous), updates of array
  elements, sequences, `\mathbf{if}`, `\mathbf{while}`; expressions with
  numbers, letters, `\operatorname{len}`, the arithmetic operations,
  `\operatorname{div}`, `\bmod`, `\operatorname{xor}`, reads `a[e]` and
  conditional expressions; conditions without quantifiers. Calls,
  `\mathbf{var}`, `\mathbf{assert}`, `\mathbf{assume}`, assignments of whole
  arrays, records and references are refused, with the reason. Arrays are
  values (`a := b` copies): two array letters never share storage, so there
  are no aliases to analyse; the references of the heap, where aliases
  exist, stay outside the fragment.
- **What the verdict means.** `SOLVED` gives the transformed program after
  the certificate `program-transform` has been accepted by `checker`, which
  reads the two programs with its own reader and redoes every rule by
  itself (chapter 204 of `checker.c`): from every initial state, the two
  programs fail together, run forever together, or end together with the
  same values of the observed letters. Runs from small inputs are an
  independent check, never the proof: if one disagreed, the verdict would
  be `NOT PROVED`. The certificate says nothing about costs and about the
  annotations of the loops (rules that change a loop keep its invariant
  only where it stays true, and write the loops they build without one).
- **A search over the rules: `\mathbf{optimize}`.** A request written
  `\mathbf{optimize}\ \mathbf{observing}\ r\ [P]\ C\ [Q]`, with no rules,
  asks Quaerens to find a sequence of rules by itself: a beam search
  (3 sequences kept at each length, at most 4 rules) over `fold`, `copies`,
  `cse`, `dce`, `licm`, `unswitch`, `fusion`, `strength`, `difference` and
  `tailrec`, in that order, with a budget of 600 rule applications (units
  of work, never time: the same request gives the same answer on every
  machine). A sequence counts if its last rule has a place and its program
  was not seen before; sequences are ranked by the work measured in the
  interpreter at the largest size where the program ends, then by the
  length of the program. The best one is then asked as a
  `\mathbf{transform}` request with those rules, so its certificate is the
  sequence of steps, each redone by `checker`:

  ```
     1. SOLVED: $u := x \operatorname{div} d;\ r := u + u$ (found by a search over the rules (100 rule applications of a budget of 600, beam 3, depth at most 4, 3 programs measured, compared at size 8): \operatorname{cse}, \operatorname{copies}, \operatorname{dce}; 3 rules (...); certified by the checker (program-transform): ...; measured at size 8 (instrumented operation counts, not time): 6 steps of work before, 4 after; the lower work is measured, never proved)
  ```

  The equivalence is certified; the lower work is measured, never proved.
  When no sequence lowers the work the answer is `NOT PROVED`, with the
  reason.
- **`\mathbf{analyze}`** answers with the letters the program reads and
  writes and those live at its start (from the observed ones), whether it
  can fail (`can never fail` is guaranteed: no quotient by a letter, no
  array, no letter outside `\mathbb{Z}`), whether it may run forever (it has
  a loop), and, for each loop, whether it has a counter and a body that
  touches one cell per iteration (no dependence between iterations). The
  answer follows a certificate `program-analysis`, which `checker`
  recomputes.

**Machine profiles.** Two expressions equal on the integers may differ on
a machine whose numbers have `n` bits. A request

```latex
\forall x, y \in \mathbb{Z}\ \mathbf{machine}\ \operatorname{unsigned}(8)\ \mathbf{equal}\ (x + y) - y,\ x
\forall x, y \in \mathbb{Z}\ \mathbf{machine}\ \operatorname{signed}(8)\ \mathbf{equal}\ (x + y) - y,\ x
```

decides it on a declared profile: `\operatorname{unsigned}(n)` (`n` from 1 to
16: values `0, \ldots, 2^{n} - 1`, every result taken modulo `2^{n}`),
`\operatorname{signed}(n)` (`n` from 2 to 16: values from `-2^{n-1}` to
`2^{n-1} - 1`; a result outside, `-2^{n-1}` divided by `-1` included, is the
error `signed_overflow`; the quotient truncates toward zero and the
remainder has the sign of the dividend, as the signed division of machines)
or `\operatorname{binary64}`. The operations are `+`, `-`, `\cdot`, powers,
`\operatorname{div}`, `\bmod`, `\operatorname{xor}` and the opposite; a
divisor zero is the error `division_by_zero`; the first error met, from the
left, is the value. With at most 4 letters and `2^{20}` points the whole
domain is enumerated: `PROVED` when every point gives the same value or the
same error, `FALSE` with the first point where they differ; the certificate
`machine-equivalence` makes `checker` enumerate the domain again, or compute
again the point. Beyond `2^{20}` points the answer is `NOT PROVED` (the
points tried prove nothing). On `binary64` only the same expression is
equal: signed zeros and NaN break the identities of the integers, and two
different expressions are `NOT PROVED`. This replaces, inside Quaerens, the
translation validation that external tools such as Alive2 give: the
structural certificate of the transformations, the product programs of
`--cs --verify`, and the complete enumeration of a finite profile, each
with its own verdict.

**Binary64 values with signed zeros, infinities and NaN.** A request

```latex
\mathbf{machine}\ \operatorname{binary64}\ \mathbf{evaluate}\ \frac{1}{-0.0}
\mathbf{machine}\ \operatorname{binary64}\ \mathbf{evaluate}\ 0.1 + 0.2 = 0.3
```

asks for the value of a closed expression (no letters) with the
arithmetic of IEEE 754 binary64, round to nearest with ties to even and the
default handling of the exceptions, or for the truth of one comparison
(`=`, `\ne`, `<`, `\le`, `>`, `\ge`) between two. The expression has
numbers (`3`, `0.125`, and exact powers of a number, `2^{1024}`,
`10^{-400}`, each rounded once to the nearest binary64), `\infty`,
`\operatorname{NaN}`, `+`, `-`, `\cdot`, `/` and `\frac{a}{b}`, and
parentheses. The rules of the standard: `-0.0` is the opposite of `+0`, so
`-0`; a finite result is the exact value rounded once, and beyond
`2^{1024} - 2^{970}` it overflows to `\pm\infty`; an exact zero sum is `+0`
except `(-0) + (-0) = -0`; a zero or an infinite product or quotient has
the sign of the product of the signs, also when a tiny value rounds to
zero; `\infty - \infty`, `0 \cdot \infty`, `0 / 0` and `\infty / \infty` are
NaN, and NaN propagates; `x / \pm 0` with `x \ne 0` is `\pm\infty`
(`1 / -0.0 = -\infty`); a comparison with NaN is false except `\ne`, and
`-0 = +0`. The answer is `SOLVED` with the value, `-\infty`, `-0`,
`\operatorname{NaN}` or the exact rational, and its sixteen hexadecimal
digits (a NaN is written as the quiet NaN `7ff8000000000000`: the standard
does not fix the bits of a NaN). The engine computes with exact rationals
and never with the `double` of the machine; the certificate
`binary64-evaluation` lists every node with its bits, and `checker`
computes each again with its own rules and its own check of the rounding.

```
   1. SOLVED: $-\infty$ (IEEE 754 binary64, round to nearest ties to even, default exceptions: bits fff0000000000000; 4 steps computed with exact rationals and checked again by the checker (binary64-evaluation))
   2. SOLVED: $\mathbf{false}$ (IEEE 754 binary64, round to nearest ties to even: the two sides are \frac{1351079888211149}{4503599627370496} (bits 3fd3333333333334) and \frac{5404319552844595}{18014398509481984} (bits 3fd3333333333333), and = is false; ...)
```

Two binary64 expressions with letters are still compared only when they
are the same tree (`\mathbf{equal}` above): no enumeration covers `2^{64}`
values per letter.

#### The core language: syntax and semantics

This part is the reference of the language of the triples. The runs of
Quaerens CS (chapter C6 of `main.c`), the definedness `D` and the
verification conditions (chapters C7 and C7a) are written from it: where
the code and this text disagree, the code is wrong. The constructs that
are not in the core (records, strings, the streams of input and output,
and the other surface forms listed at the end) are translated into the
core when they are read, and have no rules of their own.

**Syntax.** `n` is a number, `x` an integer letter, `a` an array letter,
`k` a letter bound by a quantifier, `F` a function and `M` a method
declared in the item.

```
e ::= n | x | k | -e | e + e | e - e | e · e | e^{n} | e div e | e mod e | e xor e
    | if b then e else e fi | F(e, ..., e) | a[e] | len(a)
t ::= a | old(a) | t[e ← e]                                    (array terms)
T ::= a | ⟨e⟩ | ⟨⟩ | T ⌢ T | sub(T, e, e)                       (sequence terms)
m ::= mset(t) | mset(t, e, e)                                   (multisets)
b ::= true | false | e ρ e | T ρ T | m = m | m ≠ m | ¬b | b ∧ b | b ∨ b | b ⟹ b
    | ∀k, ..., k ∈ Z (b) | ∃k, ..., k ∈ Z (b)                  (ρ ∈ {=, ≠, <, ≤, >, ≥})
c ::= skip | x, ..., x := e, ..., e | a[e] := e | a := T | p := new | var x | c; c
    | if b then c else c fi | while b invariant b decreases e do c od
    | assert b | assume b | x, ..., x := M(e, ..., e)
```

A declaration is `function F(x̄) = e` or `method M(x̄) returns (ȳ) do c od`,
each with `requires`, `ensures`, `decreases` and, for a method, `modifies`;
the body may be missing.

**Values and states.** The sets of the letters are `Z`, `N_0 = {0, 1, ...}`
and `N = {1, 2, ...}`; an array is a finite sequence of integers
`(v_0, ..., v_{n-1})`; a multiset is a map from integers to counts, and
stands only as a side of `=` or `≠`. A state `σ` gives each integer letter
a value of its set and each array letter a sequence; no command changes the
length of an array. `σ[x ↦ v]` is `σ` with `v` in place of the value of
`x`, and `σ(a)[i ↦ v]` the sequence with `v` at `i`.

**Evaluation in a command.** In a command an expression has a value or the
error `↯`: `⟦e⟧σ ∈ Z ∪ {↯}`. The operands are computed from the left, and
the first that gives `↯` gives `↯` to the whole expression: nothing on its
right is computed.

- `⟦e_1 op e_2⟧σ = ⟦e_1⟧σ op ⟦e_2⟧σ` for `+, -, ·, xor`; `⟦e^{n}⟧σ = ⟦e⟧σ^{n}`;
- `⟦e_1 div e_2⟧σ` and `⟦e_1 mod e_2⟧σ` are the Euclidean quotient and remainder
  (`0 ≤ r < |d|`), and `↯` when `⟦e_2⟧σ = 0`;
- `⟦a[e]⟧σ = σ(a)_i` with `i = ⟦e⟧σ`, and `↯` unless `0 ≤ i < len(σ(a))`;
- `⟦if b then e_1 else e_2 fi⟧σ` computes `b`, then only the branch it chooses;
- `⟦F(e_1, ..., e_n)⟧σ` computes the arguments from the left; it is `↯` if an
  argument leaves the set of its parameter or the precondition of `F` is
  false there; otherwise it is the value of the body in the state of the
  parameters (for `F` without a body: any value that makes its
  postcondition true);
- `⟦t[e_1 ← e_2]⟧σ` asks `0 ≤ ⟦e_1⟧σ < len`; `⟦mset(t, l, h)⟧σ` the multiset of
  the elements from `l` to `h - 1`, and `↯` if the slice is not empty and
  leaves the array;
- a condition: a comparison computes its left side, then its right side;
  `A ∧ B`, `A ∨ B` and `A ⟹ B` compute `A`, and `B` only if `A` does not
  decide the value (false, true and false respectively): a constant on the
  right does not save an operand on the left that fails;
- `∀k (B)` and `∃k (B)` are `↯` if `B` is `↯` at some integer `k`, and
  otherwise have their usual value.

**Evaluation in an annotation.** Preconditions, postconditions,
invariants, measures and contracts are proved, never run, and there every
term has a value (the convention of 4.4): `a div 0 = 0`, `a mod 0 = a`, an
element outside an array and a call outside the precondition of its
function are values about which nothing is known, so an annotation that
depends on them holds only if it holds for every such value.

**Definedness.** `D(e)` is the condition, written in the language of the
annotations, that says where `⟦e⟧σ ≠ ↯`:

| Expression | `D` |
|---|---|
| `n`, `x`, `k`, `len(a)`, `true`, `false` | `true` |
| `-e`, `e^{n}` | `D(e)` |
| `e_1 op e_2` (`+, -, ·, xor`), `e_1 ρ e_2` | `D(e_1) ∧ D(e_2)` |
| `e_1 div e_2`, `e_1 mod e_2` | `D(e_1) ∧ D(e_2) ∧ e_2 ≠ 0` |
| `a[e]` | `D(e) ∧ 0 ≤ e < len(a)` |
| `t[i ← v]` | `D(t) ∧ D(i) ∧ D(v) ∧ 0 ≤ i < len(t)` |
| `mset(t, l, h)` | `D(t) ∧ D(l) ∧ D(h) ∧ (l < h ⟹ 0 ≤ l ∧ h ≤ len(t))` |
| `⟨e⟩`, `⟨⟩`, `T_1 ⌢ T_2` | `D(e)`, `true`, `D(T_1) ∧ D(T_2)` |
| `sub(T, l, h)` | `D(T) ∧ D(l) ∧ D(h) ∧ 0 ≤ l ≤ h ≤ len(T)` |
| `if b then e_1 else e_2 fi` | `D(b) ∧ (b ⟹ D(e_1)) ∧ (¬b ⟹ D(e_2))` |
| `F(ē)` | `D(ē) ∧ (Facts(ē) ⟹ Needs(F, ē) ∧ Term(F, ē))` |
| `A ∧ B`, `A ⟹ B` | `D(A) ∧ (A ⟹ D(B))` |
| `A ∨ B` | `D(A) ∧ (A ∨ D(B))` |
| `∀k (B)`, `∃k (B)` | `∀k (D(B))` |
| `e_1 ⊕ e_2`, `e_1 ⊖ e_2`, `e_1 ⊗ e_2` | `D(e_1) ∧ D(e_2) ∧ |e_1 ∘ e_2| < 2^{1024} - 2^{970}` |
| `e_1 ⊘ e_2` | `D(e_1) ∧ D(e_2) ∧ e_2 ≠ 0 ∧ |e_1 / e_2| < 2^{1024} - 2^{970}` |

`Needs(F, ē)` says that each argument lies in the set of its parameter and
that the precondition of `F` holds with the arguments in place of the
parameters; `Term(F, ē)` that the measure goes down, only for a call inside
a declaration that `F` calls back (chapter C7 of `main.c`); `Facts(ē)` is
the postcondition of the calls of the same group that `ē` surely computes.
The lemma that connects the two: for every `σ`, `⟦e⟧σ ≠ ↯` exactly when
`D(e)` holds at `σ`, for the declarations that keep their contracts. It is
proved by induction on `e`, one line of the table per case; the
left-to-right order is the reason of the implications in the last three
lines.

**Small-step semantics.** A configuration is `⟨c, σ⟩`, or a final one: a
state `σ` (the run has ended), `↯` (it has failed) or `⊘` (an assumption
has stopped it). `→` is one step:

```
⟨skip, σ⟩                    → σ
⟨x̄ := ē, σ⟩                  → σ[x̄ ↦ v̄]   if v_j = ⟦e_j⟧σ, from the left, and every v_j lies in the set of x_j;  ↯ otherwise
⟨a[e_1] := e_2, σ⟩           → σ[a ↦ σ(a)[i ↦ v]]   if i = ⟦e_1⟧σ, v = ⟦e_2⟧σ and 0 ≤ i < len(σ(a));  ↯ otherwise
⟨a := T, σ⟩                  → σ[a ↦ ⟦T⟧σ]   if ⟦T⟧σ is defined (a sequence: lengths may change);  ↯ otherwise
⟨a[e_1] := e_2, σ⟩, a reference → as above, in a and in every b with σ(α_b) = σ(α_a)
⟨b := a, σ⟩, references       → σ[b ↦ σ(a), α_b ↦ σ(α_a)]
⟨a := new Z[e], σ⟩            → σ[a ↦ s, α_a ↦ x]   if n = ⟦e⟧σ ≥ 0, for any s of length n and any x > 0 that no reference has;  ↯ otherwise
⟨var x, σ⟩                   → σ[x ↦ v]   for any v in the set of x
⟨c_1; c_2, σ⟩                → ⟨c_1'; c_2, σ'⟩ if ⟨c_1, σ⟩ → ⟨c_1', σ'⟩;  ⟨c_2, σ'⟩ if ⟨c_1, σ⟩ → σ';  ↯ or ⊘ as c_1
⟨if b then c_1 else c_2 fi, σ⟩ → ⟨c_1, σ⟩ if ⟦b⟧σ is true, ⟨c_2, σ⟩ if false, ↯ if ↯
⟨while b ... do c od, σ⟩     → ⟨c; while b ... do c od, σ⟩ if ⟦b⟧σ is true, σ if false, ↯ if ↯
⟨assert b, σ⟩                → σ if ⟦b⟧σ is true;  ↯ otherwise
⟨assume b, σ⟩                → σ if ⟦b⟧σ is true;  ⊘ if false;  ↯ if ↯
⟨x̄ := M(ē), σ⟩               → σ[x̄ ↦ τ(ȳ), ā ↦ τ(p̄)]   see below
```

A call computes the arguments from the left; if one is `↯`, leaves the set
of its parameter, or the precondition of `M` is false, the step gives `↯`.
Otherwise the body runs, `⟨c_M, ρ⟩ →* τ`, from the state `ρ` with the
parameters equal to the arguments, the starting copy of each array in
`modifies` equal to it, and the other letters at any value of their sets.
If it ends in `τ` and the postcondition of `M` holds there, the step gives
the state of the caller with the results `τ(ȳ)` in the letters on the left
and each array in `modifies` equal to its parameter in `τ`; if the body
fails, or the postcondition is false at the return, `↯`; if it is stopped,
`⊘`; if it does not end, the call does not end. A method without a body
gives any results that make its postcondition true.

**What a triple says.** `{P} c {Q}` holds when, from every state `σ` with
the letters in their sets where `P` holds (as an annotation), no execution
reaches `↯`, and every execution that ends in a state `τ` has `Q` true at
`τ`. `[P] c [Q]` holds when, moreover, no execution is infinite: an
execution stopped at `⊘` counts as ended, and promises nothing. A
declaration with a body promises, from every input where its precondition
holds, that its body ends, without `↯`, with its postcondition true.

For a conclusion involving functions, the program follows calls in their
definitions and equalities in the premises that connect different functions.
It can use just the hypotheses connected to the conclusion. For example, an
identity between two recursive definitions can transport a computed value
while a separate function counting the recursion depth is irrelevant to that
identity. The reduced condition must pass the same independent verification.

A numerical obligation may share an invariant with a recursive function.
When the conclusion contains no calls, Quaerens CS can submit it to Quaerens
Math using just the hypotheses without calls. If the declared domains suffice,
it can prove the unconditional numerical comparison directly. A checked proof
under these assumptions establishes the obligation at every original program state.

An array obligation can also follow directly from a matching premise.
For a comparison about one array, the verifier can retry with the premises
that read only that array and the scalar premises. A further retry uses
the quantifier-free premises, for example when earlier assertions have
already established bounds at the current indices. Each retry submits
its stronger statement to Quaerens Math for independent checking.

**The verification conditions.** `pre(c, Q)` is computed backwards, one
rule per command (chapter C7 of `main.c`):

| Command | `pre(c, Q)` |
|---|---|
| `skip` | `Q` |
| `x̄ := ē` | `D(ē) ∧ T(x̄, ē) ∧ Q[ē/x̄]` |
| `a[e_1] := e_2` | `D(a[e_1]) ∧ D(e_2) ∧ Q[a[e_1 ← e_2]/a]` |
| `a := T` | `D(T) ∧ (a' = T ⟹ Q[a'/a])`, with `a'` a new array (map and length) |
| `p := new` | `0 < p' ∧ A(p') = 0 ⟹ Q[p'/p][A[p' ← 1]/A]`, with `p'` a new letter |
| `a[e_1] := e_2`, `a` an array reference | `D(a[e_1]) ∧ D(e_2) ∧ ⋀_S (α_b = α_a for b ∈ S, α_b ≠ α_a for b ∉ S ⟹ Q[a, S written])`, one case per set `S` of the other references in `Q` |
| `b := a`, references | `b' = a ⟹ Q[b'/b, α_a/α_b]`, with `b'` a new array |
| `a := new Z[e]` | `D(e) ∧ 0 ≤ e ∧ (len(a') = e ∧ 0 < x' ∧ x' ≠ α_b for every other b ⟹ Q[a'/a, x'/α_a])` |
| `var x` | `Q[x'/x]`, with `x'` a new letter in the set of `x` |
| `c_1; c_2` | `pre(c_1, pre(c_2, Q))` |
| `if b then c_1 else c_2 fi` | `D(b) ∧ (b ⟹ pre(c_1, Q)) ∧ (¬b ⟹ pre(c_2, Q))` |
| `while b invariant I ... od` | `J` |
| `assert b` | `D(b) ∧ b ∧ (b ⟹ Q)` |
| `assume b` | `D(b) ∧ (b ⟹ Q)` |
| `x̄ := M(ē)` | `D(ē) ∧ (Facts(ē) ⟹ Needs(M, ē) ∧ Term(M, ē)) ∧ (Gives(M, ē, ȳ') ⟹ T(x̄, ȳ') ∧ Q[ȳ'/x̄])` |

`T(x, e)` is `e ≥ 0` for a letter of `N_0`, `e ≥ 1` for one of `N`, and
`true` for `Z`; `Q[a[i ← v]/a]` reads every element of `a` in `Q` over the
write, `i = j` or `i ≠ j`; `Gives` is the postcondition of `M` with the
arguments and the new letters `ȳ'` (one per result and per array in
`modifies`). Between braces `J` is the invariant `I`; between square
brackets `J = I ∧ F(Q)`, where the frame `F(Q)` is the conjunction of the
parts of `Q` that name no letter the body assigns. `vc(c, Q)` collects the
conditions of the loops:

```
vc(c_1; c_2, Q) = vc(c_1, pre(c_2, Q)), vc(c_2, Q)        vc(if ..., Q) = vc(c_1, Q), vc(c_2, Q)
vc(while b invariant I decreases t do c od, Q) =
    J ⟹ D(b)
    J ∧ b ⟹ pre(c, J)                                  between braces
    J ∧ b ⟹ t ≥ 0  and  J ∧ b ⟹ pre(c, J ∧ t < V)[t/V]  between square brackets (V the ghost letter of the loop)
    J ∧ ¬b ⟹ Q
    vc(c, J), between square brackets vc(c, J ∧ t < V)
```

and nothing for the other commands. A declaration with a body adds
`P_M ⟹ pre(c_M, Q_M)` and `vc(c_M, Q_M)` for a method, and for a function
`P_F ⟹ D(e_F)` and, for each branch `π_i` of its body with value `e_i`,
`P_F ∧ π_i ∧ Facts(e_i) ⟹ Q_F[e_i/F]`; a recursive declaration needs a
measure. A triple `{P} c {Q}` (or `[P] c [Q]`) is proved when
`P ⟹ pre(c, Q)` and every condition of `vc(c, Q)` and of the declarations
are proved, each by Quaerens Math with a certificate accepted by
`checker`.

**Soundness.** *If `P ⟹ pre(c, Q)` and every condition of `vc(c, Q)` hold
for every state with the letters in their sets, and every declaration
keeps its contract, then the triple holds; between square brackets the
total one.* The proof is the one of Nipkow and Klein, *Concrete
Semantics*, section 12.4 (the verification conditions are sound with
respect to Hoare logic) and section 12.2 (Hoare logic is sound with respect
to the semantics), by induction on `c`, with two additions. The first is
definedness: every rule asks `D` of the expressions its command computes,
so by the lemma above no step from a state where `pre(c, Q)` holds gives
`↯` (Leino, *Program Proofs*, section 2.8). The second is the sets: every
assignment asks `T`, so every reached state has the letters in their sets,
which is what makes the conditions, written "for every letter in its set",
apply to it. The total case adds the measure: at each turn `t` is a
non-negative integer smaller than at the turn before, so the turns are
finite; the declarations end by well-founded induction on their measures
(chapter C7a). The argument is written, case by case, in the design
comments of chapters C7 and C7a of `main.c`.

**The end-to-end certificate.** Each verification condition has its own
certificate, but those certificates say only that the conditions written by
the engine are true, not that they are all the conditions the triple needs.
For a triple in the core (letters of `Z`, `N_0`, `N`; assignments, `var`,
sequences, `if`, `while` with invariant and measure, `assert`, `assume`;
`+`, `-`, `·`, powers, `div`, `mod`, `xor`, conditional expressions; calls of
methods and lemmas declared in the item, not recursive, without `modifies`,
called from the triple; comparisons of finite lists of integer expressions,
text literals and their concatenations up to 64 elements per side; an invariant
or a measure written `?`), the engine
also writes a certificate `program` (chapter 206 of `checker.c`): the item
as written, the new letters it chose for `var`, for the results of the calls
and for the ghost letters of the loops, the invariants and measures it found
for the holes, and the certificates of the conditions. The checker reads the item with its own
reader, computes the verification conditions with its own rules (the tables
above), and accepts only if every condition it computed is proved by one of
the certificates. Accepted, it proves the triple as written, with the
semantics of this part, and that every method with a body keeps its
contract; a method without a body is a hypothesis of the item, and the
triple holds for every implementation that keeps its contract. `PROVED`
then requires it: the verdict line ends with `end-to-end certificate
checked`, and `--certificates` writes that one certificate, which contains
the others. With a single such certificate, `checker --expect SOURCE true FILE`
also checks that the original item matches the caller’s triple byte for byte.
A rejected one makes the triple `NOT PROVED`, as an error of
the engine. Outside the core (arrays, functions, recursive declarations,
requests, holes in commands or in part of an invariant, records, the heap,
binary64) the checker does not
recompute the conditions: the verdict says `no end-to-end certificate`,
with the reason, and the link between the program and its conditions rests
on the engine, checked again by reading the conditions back and by the
runs.

```
   1. PROVED: 1 verification condition, 1 with a checked certificate, end-to-end certificate checked
```

**The end-to-end certificates of costs and improvements.** The exact cost
of `\mathbf{cost}\ ?\ [P]\ C\ [Q]` is proved with the triple with the
counter, `[P \land T = 0]\ C^{\kappa}\ [d T = N]`, written by the engine. A
certificate `cost` (chapter 220 of `checker.c`) carries instead the request
as written, with its cost model, and only what the search found: the
counter, the copies of the inputs, the conjuncts added to the invariants of
the loops, `d` and `N`. The checker reads the model, adds the counter to
`C` with its own rules (what a run pays, above), builds the triple with the
counter and checks it like a `program` certificate. Accepted, it proves
that every run of `C` from `P` ends without errors and pays `N/d`; the
verdict ends with `end-to-end cost certificate checked`. A certificate
`improve` (chapter 221) carries the request and the candidate `C'` as
written: the specification of `C'`, the product program (built by the
checker from `C`, `C'` and the copies), the cost of `C`, the costs of `C'`
in their regions, and each comparison, the statement
`\forall \ldots\ (P \land R \land S \implies d c' < d' c)` that the checker writes
itself and that a child must prove. Accepted, the verdict ends with
`end-to-end improvement certificate checked`; the limit of the ratio of
the costs, when it is claimed, keeps its own certificate. The programs that
the engine folds when it reads them (an operation on constants only, a
negation in a computed condition, a constant beside a connective, `-(-x)`,
`x + (-y)`) have no end-to-end cost certificate: their cost is that of the
folded program, which the checker does not rebuild.

```
   1. SOLVED: $6n + 4$ (the exact cost in the cost model, proved with the triple: 10 verification conditions, 10 with a checked certificate, end-to-end cost certificate checked)
```

**The statement as written.** A statement about integers proved with a
`numbers` or `composed` certificate is wrapped in a `statement` certificate
(chapter 207 of `checker.c`) with the statement as written: universals, then
existentials (`\forall x \in \mathbb{Z}\ \exists y \in \mathbb{Z}\ (\ldots)`),
and in the body the core conditions with `a \mid b`, `a \nmid b`,
`a \equiv b \pmod{m}` and `\iff`. The checker reads it with its own reader
and accepts only if the theorem of the child is that statement. Several
lemmas can be joined in a `dag` certificate (chapter 222): each lemma is a
statement as written, proved by its children or by the lemmas before it,
checked once and usable many times.

**Binary64 numbers in the core.** A letter of `F` (the finite binary64
numbers, as rationals) is a letter like the others, whose set is `F`. The
rounded operations are expressions: `⟦e_1 ⊕ e_2⟧σ = fl(⟦e_1⟧σ +
⟦e_2⟧σ)`, and so on, where `fl(v)` is the binary64 nearest to `v`, ties to
the even significand, and `↯` if that would overflow (`|v| \ge 2^{1024} -
2^{970}`); a divisor `0` gives `↯`. The rows of `D` are in the table above:
in the conditions `e_1 ∘ e_2` stands for the exact operation on the
(rounded) values of the operands. An assignment with rounded operations
is the instruction "assign rounded" of the table: its definedness is
`Round(ē) ⟹ D(ē) ∧ T(x̄, ē)`, its guard `Round(ē)`, its effect `x̄ := ê`,
where `ê` are the values with each rounded operation replaced by its new
letter `r` (or by its exact binary64 if both operands are constants), and
`Round(ē)` the facts of rounding of each rounded operation, from the
innermost: the standard model and the monotonicity listed under "Binary64
numbers" above. So `pre(x̄ := ē, Q) = (Round(ē) ⟹ D(ē) ∧ T(x̄, ē)) ∧
(Round(ē) ⟹ Q[ê/x̄])`. The guard never stops a run: the true rounded
values satisfy it (the lemma of chapter 142a: `|fl(e) - e| \le 2^{-53}|e| +
2^{-1075}`, `fl` monotone and the identity on binary64 numbers), so the run
is one of the executions the rule allows, as for "allocate". In the
conditions given to Quaerens Math, `|e| < 2^{1024} - 2^{970}` is asked as
the stronger `|e| \le 2^{53}` and `2^{-1075}` is replaced by the larger
`2^{-58}`: stronger conditions, so the soundness theorem below still
applies. Since 10 December 2026 Quaerens Math decides linear statements
with the exact constants (`2^{-1075}`, `2^{1024} - 2^{970}`, rule 18p-20m,
which writes them for the checker as powers of powers and in base `10^9`),
but the conditions of programs with two or more rounded operations are not
yet decided with them (the elimination passes its limits of numbers), so
the stronger forms remain. A division by a letter has a second new letter `q`, the exact
quotient, with the fact `e_2 ≠ 0 ⟹ q e_2 = e_1`, true also where the
divisor is `0` (so no condition holds vacuously there). The runs check the
lemma on every rounding they make.

**Simplification and definedness.** The constructions of the trees
(chapter C3 of `main.c`) take constants out of the connectives (`P \land
\mathbf{false}` is `\mathbf{false}`, `P \lor \mathbf{true}` is
`\mathbf{true}`), and that would lose an operand that a run computes. So
`D` is always computed from the tree as read, in the order of the
evaluation, before any simplification: in what a run computes the reader
keeps a constant on the right of a connective (`A \lor \mathbf{true}` stays
as written), no constant is folded through an operation without value (`1
\operatorname{div} 0` stays), `0 \cdot E` is not folded, and the
simplifications of the verification conditions, of the answers of
requests and of the synthesis come after `D` has been asked. A constant on
the left does decide before the operand on its right is computed
(`\mathbf{false} \land A`, `\mathbf{true} \lor A`, `\mathbf{false}
\implies A`), as in a run. The blocks `hidden_definedness_triples`,
`hidden_definedness_beyond_window`, `hidden_definedness_skipped` and
`hidden_definedness_requests` of `quaerens/tests/all.tex` pin this down.

**Runs.** The runs of chapter C6 are one execution of this semantics each,
with two choices fixed: `var x` keeps the value `x` has, which is one of
the values of its set, and a declaration without a body is not run (the
run does not count). So a run that ends at `↯`, or in a state where `Q` is
false, is an execution that breaks the triple: that is why the verdict
`FALSE` needs one, and why it can be run again. A run that stops because a
number grows past the limits, because of its step budget, or because a
condition has no value in it (a quantifier whose guard gives no bounds)
proves nothing. A run evaluates a quantifier only at the points between
the bounds of its guard; outside them, where the guard is false, it takes
the body as defined, so a run may miss a failure there that `D` sees: it
then breaks the triple later or not at all, and its verdict is still a
real execution. The verdict `PROVED` never depends on runs.

**The rules as data.** The tables of this part are the rows of one table
of the program, `cs_core_rules[]` (chapter C20 of `main.c`): one
declaration per construct, from which both the verification conditions
and the steps of a run follow:

- each **atomic instruction** (`skip`, the assignment, the update of an
  array, `var`, `assert`, `assume`) is one row with its definedness `D`,
  its guard `G` (where it goes on: where `D` holds and `G` does not, the
  run stops at `⊘`; no guard is `true`), its effect on the state and its
  cost. Its rule and its steps follow from the row:
  `pre(c, Q) = D ∧ (G ⟹ Q[effect])`, and a step gives the effect where `D`
  and `G` hold, `⊘` where `D` holds and `G` does not, `↯` where `D` does not
  hold. For `assert b`, `D = D(b) ∧ b` and `G = b`, so after an assertion
  `b` is known;
- the **control** comes from a fixed catalogue of forms, each with its
  steps and its rule: `seq` (the sequence), `branch` (the conditional),
  `loop` (the loop with its invariant and measure), `call` (the call by
  contract);
- each **expression** and **condition** has its `D` and its cost.

The cost is, for now, what a run counts: one step per command and one per
test of the condition of a loop, one call per call of a function. Each
rule is a term of a small language: a word followed by its arguments in
parentheses, `and(D(es), T(xs, es))` for the definedness of the
assignment and `assign(xs, es)` for its effect. The verification
conditions and `D` are computed by interpreting those terms (chapter C7),
so the table is the rule and not a description of it; the runs (chapter
C6) stay code, and a test compares them with the table on every
instruction and form without loops, state by state (a run fails exactly
where `pre(c, true)` is false, stops exactly where `pre(c, false)` is true,
and ends where `pre(c, Q)` says). `and` takes any number of arguments,
folded from the left starting from `true`; `D(es)`, `T(xs, es)` and
`facts(es)` give one part per value. The words without arguments are the
parts of the construct (`Q` the condition after a command, `b` its
condition, `c1`, `c2` the commands it contains, `xs` the letters it
assigns, `es` its values or arguments, `ys` the new letters of the results
of a call, `e1`, `e2` the operands of an expression, `B1`, `B2` those of a
connective, `ks` the letters of a quantifier). The table is written, in
JSON Lines with each term as a tree and in LaTeX, by

```sh
mathresearcher --cs --core-rules core.jsonl
```

one header line `{"record":"header","schema":"quaerens-core","version":1}`
and one line per construct with `construct`, `category` (`instruction`,
`control`, `expression`, `condition`), `form` for a control form,
`syntax`, and `definedness`, `guard`, `effect`, `cost`, `steps` and `wp`
(each `null` or `{"term":..., "latex":...}`). The same table, line by line,
at every run.

**Surface constructs.** Translated when read, and written back as their
translation:

| Written | Core |
|---|---|
| `var x := e` | `var x; x := e` |
| `if b then c fi` | `if b then c else skip fi` |
| `0 ≤ i ≤ n` (a chain) | `0 ≤ i ∧ i ≤ n` |
| `var r := M(ē)` | `var r; r := M(ē)` |
| `L(ē)` (a lemma) | `:= L(ē)` with no results |
| `p.x` (a field of a record) | the integer letter of the field |
| `p := R`, `\mathbf{var}\ p` | the assignment, or the declarations, of every field |
| `R_1 = R_2`, `R_1 \ne R_2` | `⋀ (R_1.f = R_2.f)`, `⋁ (R_1.f \ne R_2.f)` |
| `M(p)`, a record parameter or result | its fields, in order |
| `\texttt{abc}` | `\langle 97, 98, 99 \rangle` |
| `\mathbf{read}\ x\ \mathbf{from}\ i` | `x := i[0];\ i := \operatorname{sub}(i, 1, \operatorname{len}(i))` |
| `\mathbf{write}\ E\ \mathbf{to}\ o` | `o := o \frown \langle E \rangle` |
| `p.v`, `p.v := E` (objects) | `H_v(p)`, `H_v[p] := E` |
| `p := \mathbf{new}\ \langle v = E \rangle` | `p := \mathbf{new};\ p.v := E` |
| `\mathbf{free}\ e` | `A[e] := 0` |
| `\mathbf{null}` | `0` |
| a method of an item with objects, `\mathbf{modifies}\ p` | the maps `A`, `H_f` as array parameters it modifies, and the frame in its postcondition |
| `0.1`, `\frac{1}{3}` in a command of `F` | the nearest binary64, a constant `\frac{p}{2^{k}}` |
| `T_1 = T_2`, `T_1 \ne T_2` (sequences) | `\operatorname{len}(T_1) = \operatorname{len}(T_2) \land \forall k\ (0 \le k < \operatorname{len}(T_1) \implies T_1[k] = T_2[k])`, or its negation |

#### Program analyses (Nielson, Nielson and Hankin)

An item may ask for an analysis of a **labelled program** of the While
language of *Principles of Program Analysis* (section 1.2), instead of a
triple. Every elementary block carries its label: assignments
`[x := a]^{\ell}`, `[\mathbf{skip}]^{\ell}`, and the tests of conditionals
and loops, `\mathbf{if}\ [b]^{\ell}\ \mathbf{then}\ S_1\ \mathbf{else}\ S_2\ \mathbf{fi}`
and `\mathbf{while}\ [b]^{\ell}\ \mathbf{do}\ S\ \mathbf{od}`. The labels are
positive integers, all different; the `\mathbf{else}` branch is always
written, as in the book's abstract syntax; parentheses group statements as
in the book. Expressions and conditions are those of this section, and the
prefix declares the letters as for a triple:

```latex
\forall x, y, z \in \mathbb{Z}\ \operatorname{RD}\left([y := x]^{1};\ [z := 1]^{2};\ \mathbf{while}\ [y > 1]^{3}\ \mathbf{do}\
  ([z := z \cdot y]^{4};\ [y := y - 1]^{5})\ \mathbf{od};\ [y := 0]^{6}\right)
\forall x, y, z \in \mathbb{Z}\ \operatorname{RD}\left(\ldots\right) \models \operatorname{RD}_{exit}(6) \subseteq \{(x, ?), (y, 6), (z, 4)\}
```

The analyses:

| Name | Analysis | Elements |
|---|---|---|
| `\operatorname{RD}` | Reaching Definitions (sections 1.3 and 2.1) | `(x, \ell)`: the last assignment to `x` was at `\ell`; `(x, ?)`: `x` was not assigned |
| `\operatorname{RL}` | Reaching Labels, the variant of Exercise 1.1 | `\ell`, and `?_{x}` for `(x, ?)` |
| `\operatorname{AE}` | Available Expressions (Table 2.1): forward, must | the non-trivial arithmetic subexpressions, products written with `\cdot` |
| `\operatorname{VB}` | Very Busy Expressions (Table 2.3): backward, must | the same expressions |
| `\operatorname{LV}` | Live Variables (Table 2.4): backward, may | letters |
| `\operatorname{CP}` | Constant Propagation (Table 2.7): forward, over the abstract states of 5.30 | states `\{x \mapsto 1, y \mapsto \top\}` or `\bot` |
| `\operatorname{MOP}` | the MOP solution of Constant Propagation (section 2.4.2): the join over all paths | the same states |
| `\operatorname{IA}` | the interval analysis (sections 4.2 and 4.5): forward, one interval per letter, with widening | bounds `\operatorname{IA}_{exit}(\ell)(x) \sqsubseteq [a, b]` |
| `\operatorname{DS}` | Detection of Signs, relational (Exercise 2.15, Examples 2.36-2.41), with procedures and contexts (section 2.5) | facts `(\delta, [x \to +, y \to 0])`: a context and a state of signs |
| `\operatorname{IAV}` | the variables a procedure may assign (section 2.5.6), flow-insensitive | letters |
| `\operatorname{Shape}` | Shape Analysis (section 2.6), of programs with pointers | shape graphs `(S, H, is)` of section 5.30 |
| `\operatorname{CFA}` | the 0-CFA Control Flow Analysis (sections 3.1-3.4), of an expression of FUN | the functions `\mathbf{fn}\ x \Rightarrow e` and `\mathbf{fun}\ f\ x \Rightarrow e` written in it |
| `\operatorname{CFA}_{d}`, `\operatorname{CFA}_{D}`, `\operatorname{CFA}_{D'}` | the 0-CFA with Detection of Signs (section 3.5: Tables 3.8, 3.9 and 3.9 staged) | the functions, and the data `\mathsf{tt}`, `\mathsf{ff}`, `-`, `0`, `+` |
| `\operatorname{uCFA}_{k}` | uniform k-CFA (section 3.6.1, Table 3.10), with contexts | pairs `(\mathbf{fn}\ x \Rightarrow e, [y \to 5])` of a function and the contexts of its free variables |
| `\operatorname{CPA}` | the Cartesian Product Algorithm (section 3.6.2), with contexts | the functions, and `\mathsf{data}` for the integers and booleans |
| `\operatorname{RDT}` | the annotated type constructors of Table 1.3 | the judgment `S : \Sigma \xrightarrow[RD]{X} \Sigma`: letters in `\operatorname{X}`, pairs in `\operatorname{RD}` |
| `\operatorname{CF}` | constant folding with the rules of Table 1.6 | the folded program |

For each block `\ell` the analysis has two sets, `\operatorname{RD}_{entry}(\ell)`
and `\operatorname{RD}_{exit}(\ell)`, and two equations, in the form of the
monotone frameworks (section 2.3): the entry is the union of the exits of
the blocks that can precede it in `flow(S_\star)`, together with the
extremal value `\{(x, ?) \mid x \in FV(S_\star)\}` at `init(S_\star)`; the
exit is `(\operatorname{RD}_{entry}(\ell) \setminus kill) \cup gen`, with
`kill([x := a]^{\ell}) = \{(x, ?)\} \cup \{(x, \ell') \mid B^{\ell'} \text{ assigns } x\}`
and `gen = \{(x, \ell)\}`. When `init(S_\star)` has no edges coming in (as in
every program of the book's chapter 1) these are the book's equations. A
backward analysis (VB, LV) has the joining equation at the exit, over the
successors (`flow^{R}`), with the extremal value at the labels of
`final(S_\star)`; a must analysis (AE, VB) intersects instead of uniting,
its extremal value is empty, and its answer is the greatest solution
(`\operatorname{gfp}`, section 5.30), as Tables 2.1 and 2.3 ask. The
elements of AE and VB are written as the program writes the expressions,
with `\cdot` for every product: a claim writes `a \cdot b \in
\operatorname{AE}_{exit}(2)`.

The runs check each analysis against its definition along the executed
blocks, not against its kill and gen: the last assignment of each letter
(RD, RL), the expressions computed since their letters last changed (AE),
the expressions that the rest of the run computes before changing one of
their letters (VB, on the runs that end), the letters that the rest of the
run reads before assigning them (LV). For a may analysis what a run sees
must be in the solution; for a must analysis what the solution says must
be seen. For LV the correctness theorem of section 2.2 (Corollary 2.22) is
checked too: two runs from inputs that agree on the letters live at the
start execute the same blocks in the same order. For CP, where the table
says that a letter is a number, every run that reaches the point has that
number, and no run reaches a point whose state is `\bot`.

**Constant Propagation.** `\operatorname{CP}(S)` answers with the least
(MFP) solution: for each label the abstract state at its entry and exit,
`\operatorname{CP}_{exit}(4) = \{w \mapsto \top, x \mapsto \top, y \mapsto \top\}`;
claims are written `\operatorname{CP}_{exit}(4)(y) = \top` or with a whole
state. The abstract arithmetic follows `+`, `-`, `\cdot`, the minus sign and
small powers; a quotient, a remainder, a xor or a conditional expression
give `\top`. The analysis is not distributive (Lemma 2.27, Exercise 2.10):
the least solution may say `\top` where every path gives the same number,
and a claim of that number is then `FALSE` for the least solution, although
every run agrees with it.

**The MOP solution.** `\operatorname{MOP}(S)` answers with the MOP solution
of Constant Propagation: for each label, the join of the abstract states
`f_{\vec{\ell}}(\iota)` over all the paths of the flow graph that reach its
entry and its exit, `\operatorname{MOP}_{exit}(6) = \{\ldots, z \mapsto 0\}`;
claims are written as for CP, `\operatorname{MOP}_{exit}(6)(z) = 0`. The
equations are those of CP, written with `\operatorname{mop}` (section 5.30);
the MOP solution lies below the least solution, and may be strictly below
it (Exercise 2.10). When the states along the paths are infinitely many (a
letter that counts the turns of a loop) the verdict is `NOT PROVED`, with
the reason: the MOP solution of Constant Propagation is not computable in
general (Lemma 2.31). For the distributive analyses RD, RL, AE, VB and LV
the MOP solution is the least (or greatest) solution (Lemma 2.32), and is
not asked separately.

**The interval analysis (chapter 4).** `\operatorname{IA}(S)` answers, for
each label and each letter of the program, an interval that contains every
value the letter has when a run reaches the entry or the exit of the block:
`\operatorname{IA}_{exit}(4)(x) \sqsubseteq [10, 10]`. It is a generalised
monotone framework (section 4.5.2) over the intervals of the systems of
5.30, one letter at a time: the extremal value is the set of each letter in
the prefix (`\mathbb{Z}` is `[-\infty, +\infty]`, `\mathbb{N}` is `[1,
+\infty]`); an assignment computes with interval arithmetic; the tests are
filters on the edges, `x \sqcap [-\infty, \sup(e) - 1]` towards the branch
where `x < e` holds and the negation towards the other (a disjunction or `\ne`
does not filter). The lattice has infinite ascending chains, so the answer
is the upper approximation of `\operatorname{lfp}_{\nabla}` (widening and
narrowing, section 4.2): bounds of the least solution, not always the least
solution itself. Claims, `\operatorname{IA}_{exit}(4)(x) = [10, 10]` or `\sqsubseteq`,
`\sqsupseteq`, `\in`, `\notin` as in 5.30, speak of the least solution of
the equations, and are decided as there. One interval per letter does not
relate letters: a bound that every run respects can be `FALSE` for the
analysis (a counter in an inner loop whose turns depend on another letter).

**Procedures (section 2.5).** A program may declare procedures, with
call-by-value and call-by-result parameters, and call them:

```latex
\forall x, y \in \mathbb{N}\ \forall z, u, v \in \mathbb{Z}\ \operatorname{DS}_{1}\left(\mathbf{begin}\ \mathbf{proc}\ \operatorname{fib}(\mathbf{val}\ z, u, \mathbf{res}\ v)\ \mathbf{is}^{1}\
  \mathbf{if}\ [z < 3]^{2}\ \mathbf{then}\ [v := u + 1]^{3}\ \mathbf{else}\ ([\mathbf{call}\ \operatorname{fib}(z - 1, u, v)]^{4}_{5};\
  [\mathbf{call}\ \operatorname{fib}(z - 2, v, v)]^{6}_{7})\ \mathbf{fi}\ \mathbf{end}^{8};\ [\mathbf{call}\ \operatorname{fib}(x, 0, y)]^{9}_{10}\ \mathbf{end}\right)
```

- The program is `\mathbf{begin}`, the declarations, the main statement,
  `\mathbf{end}`. A declaration is `\mathbf{proc}\ \operatorname{p}(\mathbf{val}\ x, \ldots, \mathbf{res}\ y, \ldots)\ \mathbf{is}^{\ell_n}\ S\ \mathbf{end}^{\ell_x}`,
  optionally followed by `;`; either list of parameters may be missing.
- A call `[\mathbf{call}\ \operatorname{p}(a, \ldots, z, \ldots)]^{\ell_c}_{\ell_r}`
  has a label for the call and one for the return; the value arguments are
  expressions, the result arguments letters. Procedures may call each other
  and themselves.
- Scope is static: in the body of `p` a letter is a parameter of `p` or a
  global letter; in the main statement it is global. Each letter is global
  or the parameter of one procedure only, and a block names only letters of
  its scope. The prefix declares every letter, parameters included.
- `flow_{\star}` has the edges `(\ell_c; \ell_n)` and `(\ell_x; \ell_r)` of
  each call, and `inter\text{-}flow_{\star}` the quadruples `(\ell_c, \ell_n,
  \ell_x, \ell_r)` (Example 2.34); the document shows them.
- Only DS and IAV read programs with procedures; the other analyses are
  intraprocedural and refuse them.
- The runs follow the semantics of section 2.5.1: a new place for the
  parameters at each call, the value parameters receive the arguments, a
  result parameter starts from the first value of its set (the book leaves
  it free), and at the return the parameters get their previous values back
  and the result letters receive the results.

**Detection of Signs.** `\operatorname{DS}(P)` is the relational analysis:
each label has the set of facts `(\delta, \sigma)` that may hold at its entry
and exit, with `\sigma` a state of signs `[x \to +, y \to 0]` of the letters
in scope and `\delta` a context. The subscript chooses the contexts:

| Item | Contexts |
|---|---|
| `\operatorname{DS}` | none: one context `\Lambda` (call strings of length 0) |
| `\operatorname{DS}_{k}` | call strings of length at most `k`: `\Lambda`, `[9]`, `[9, 4]` (the latest call last) |
| `\operatorname{DS}_{\infty}` | call strings of any length (not computed for a recursive program, Example 2.37) |
| `\operatorname{DS}_{A}` | small assumption sets: the signs of the caller at the call |

The extremal value gives each global letter every sign of its set
(`\mathbb{Z}`: `-`, `0`, `+`; `\mathbb{N}_{0}`: `0`, `+`; `\mathbb{N}`: `+`).
Sums, products, opposites and powers follow the rule of signs (`+` plus `-`
may be anything); a quotient, a remainder, a xor or a conditional value may
be anything; tests do not filter. The answer gives, for each label, the
signs of each letter in scope, `\operatorname{DS}_{exit}(10)(y) = \{+\}`, and
then the contexts that occur, `\Delta_{\star} = \{\Lambda, [9], [4], [6]\}`.
Claims are written the same way (`X(y) = S`, `X(y) \subseteq S`,
`\Delta_{\star} = C`), or about facts, in the notation of section 5.30:
`([9], [x \to +, y \to +, z \to +, u \to 0, v \to +]) \in \operatorname{DS}_{entry}(1)`.

How it is decided: Quaerens CS computes the reachable facts, and writes one
conditional constraint of section 5.30 for each transfer it applied
(`\{f\} \subseteq \operatorname{DS}_{entry}(\ell) \implies \{g\} \subseteq
\operatorname{DS}_{exit}(\ell)`, two premises for a return), with the flow
edges as inclusions. Quaerens Math solves the system with a certificate,
and the solution must be the set of facts found; the table of facts is
certified a second time, and the signs and contexts of the answer are read
from it. A claim about signs becomes an inclusion of the set in its facts
with those signs, with one fact for each sign claimed. That the clauses
written are all those that can fire is checked by the runs: each run, in
its own context (the pending calls, or the signs of the caller), must find
its signs among the facts of every point it passes. Past 3000 facts or 6000
clauses the verdict is `NOT PROVED`.

**IAV.** `\operatorname{IAV}(P)` asks, for each procedure, the global letters
that a call may assign, directly or through the procedures it calls: the
least solution of `IAV(p) = (AV(S) \setminus \{\text{parameters}\}) \cup
\bigcup \{IAV(p') \mid p' \in CP(S)\}` (section 2.5.6). The book removes only
the value parameter, as its examples have no result parameters; here the
result parameters, local copies too, are removed as well. The answer is
`\operatorname{IAV}(\operatorname{fib}) = \{y\} \land \ldots`; the runs check
that every global letter that changes during a call of `p` is in `IAV(p)`.

**Shape Analysis (section 2.6).** `\operatorname{Shape}` reads programs of
the book's pointer language, and only it does: cells created by
`\mathbf{malloc}`, with fields named by selectors.

```latex
\operatorname{Shape}\left(\{(\{(x, n_{\{x\}})\}, \{(n_{\emptyset}, \mathtt{cdr}, n_{\emptyset}), (n_{\{x\}}, \mathtt{cdr}, n_{\emptyset})\}, \emptyset)\},\
  [y := \mathbf{nil}]^{1};\ \mathbf{while}\ [\neg \operatorname{is-nil}(x)]^{2}\ \mathbf{do}\ ([z := y]^{3};\ [y := x]^{4};\
  [x := x.\mathtt{cdr}]^{5};\ [y.\mathtt{cdr} := z]^{6})\ \mathbf{od};\ [z := \mathbf{nil}]^{7}\right)
\forall n \in \mathbb{N}\ \operatorname{Shape}\left([y := \mathbf{nil}]^{1};\ \mathbf{while}\ [n > 0]^{2}\ \mathbf{do}\ ([\mathbf{malloc}\ x]^{3};\
  [x.\mathtt{cdr} := y]^{4};\ [y := x]^{5};\ [n := n - 1]^{6})\ \mathbf{od}\right) \models \operatorname{Shape}_{\bullet}(6) = \{\ldots\}
```

- The class: every program of the pointer language of section 2.6, without
  procedures, with any extremal value written as a set of compatible
  shape graphs (5.30).
- The first argument, before a comma, is the extremal value `\iota`, a set
  of shape graphs; without it `\iota = \{(\emptyset, \emptyset,
  \emptyset)\}` (no cell, every letter `\mathbf{nil}`).
- Blocks: `[p := a]^{\ell}` and `[\mathbf{malloc}\ p]^{\ell}`, with `p` a
  letter or `x.\mathtt{sel}` and `a` a pointer, an integer, `\mathbf{nil}`
  or an arithmetic of them; `[\mathbf{skip}]^{\ell}`; `\mathbf{if}` and
  `\mathbf{while}` with conditions of `\mathbf{true}`, `\mathbf{false}`,
  `\neg`, `\land`, `\lor`, comparisons of integers, `=` and `\ne` between
  pointers, `\operatorname{is-nil}(p)` and `\operatorname{has-cdr}(p)` (for
  any selector).
- Letters are lowercase; the prefix is optional and declares only the
  letters that start as integers (a loop counter), with their sets.
- The sets are `\operatorname{Shape}_{\circ}(\ell)` at the entry and
  `\operatorname{Shape}_{\bullet}(\ell)` at the exit, as in the book; claims
  are those of 5.30 about them.

How it is decided. The equations of section 2.6.3 (the entry is `\iota` at
`init(S_\star)` and the union of the exits before it; the exit applies
`f^{SA}` of the block, or nothing for a test or a `\mathbf{skip}`) are
written as a system of 5.30 and read back; Quaerens Math solves them with
the certificate `fixpoint-shapes`, and the table (or the claims) is
certified a second time. The program is then run with a real heap: from
every small heap that `\iota` describes (one cell for each location of `S`
and up to three cells in the summary location), and with every small value
of the integer letters; at the entry and exit of every block some graph of
the table must describe the state. A graph describes a state when it has
the same `S`, the same edges from locations that are not `n_{\emptyset}` (one
cell: the edge is its field), at least the edges from `n_{\emptyset}` (the
book says only that a field gives an edge), and at least its shared
locations (the book's `is` lists the locations that *might* be shared).
If a run is not described the verdict is `NOT PROVED`. What is certified
is that the table is the least solution of the equations written, which
are those computed; that it describes every run (the correctness of the
analysis) is checked on the runs tried, not proved for every heap. The
transfer functions are those of section 5.30, with its correction of case
3.

**Control Flow Analysis (chapter 3).** `\operatorname{CFA}(e)` reads a closed
expression `e` of the functional language FUN of chapter 3, labelled as in
the book: every subexpression carries its label in superscript, atoms
directly (`x^{1}`, `3^{6}`, `\mathbf{true}^{2}`) and composite terms after a
parenthesis (`(\ldots)^{5}`).

```latex
\operatorname{CFA}\left(((\mathbf{fn}\ x \Rightarrow x^{1})^{2}\ (\mathbf{fn}\ y \Rightarrow y^{3})^{4})^{5}\right)
    % SOLVED: \widehat{C}(1) = \{\mathbf{fn}\ y \Rightarrow y^{3}\} \land \widehat{C}(2) = \{\mathbf{fn}\ x \Rightarrow x^{1}\} \land ... \land \widehat{\rho}(y) = \emptyset
\operatorname{CFA}\left((\mathbf{let}\ g = (\mathbf{fun}\ f\ x \Rightarrow (f^{1}\ (\mathbf{fn}\ y \Rightarrow y^{2})^{3})^{4})^{5}\
  \mathbf{in}\ (g^{6}\ (\mathbf{fn}\ z \Rightarrow z^{7})^{8})^{9})^{10}\right) \models \widehat{C}(10) = \emptyset   % PROVED
```

- The class: every closed expression of FUN, with any labelling (the book
  does not ask labels or bound variables to be distinct; repeating them
  only makes the analysis less precise).
- Terms: `\mathbf{fn}\ x \Rightarrow e`, `\mathbf{fun}\ f\ x \Rightarrow e`
  (recursive, `f` and `x` distinct), applications `e_1\ e_2`,
  `\mathbf{if}\ e_0\ \mathbf{then}\ e_1\ \mathbf{else}\ e_2`, `\mathbf{let}\ x =
  e_1\ \mathbf{in}\ e_2`, `e_1\ op\ e_2` with `op` among `+`, `-`, `\cdot`, `<`,
  `\le`, `>`, `\ge`, `=`, `\ne`, `\land`, `\lor`; constants are natural numbers,
  `\mathbf{true}` and `\mathbf{false}`; variables are lowercase letters. No
  prefix.
- The answer gives `\widehat{C}(\ell)` for every label, in increasing
  order, and `\widehat{\rho}(x)` for every variable, in alphabetical order:
  the functions the subexpression may evaluate to, and those the variable
  may be bound to, each written as in the book without its own label
  (`\mathbf{fn}\ x \Rightarrow x^{1}`). Claims are those of 5.30 about these
  sets (`\mathbf{fn}\ y \Rightarrow y^{3} \in \widehat{\rho}(x)`).

How it is decided. The constraints of Table 3.6 (with a conditional
constraint for each function of the expression at each application) are
written as a system of 5.30, preceded by `\emptyset \subseteq` each set so
that the answer lists them all, and read back; Quaerens Math solves them
with the certificate `fixpoint`, and the table or the claims are certified
a second time. By the book (Proposition 3.21, Corollary 3.25) this least
solution is the least acceptable 0-CFA. The expression is then evaluated
with the call-by-value semantics with closures of Tables 3.2 and 3.3, up
to 20000 evaluations (an expression that does not end, as loop of Example
3.2, is watched as far as it goes): every closure computed at a label, or
bound to a variable, must have its function in the table. That check is the
correctness theorem of the book (Theorem 3.10) on one evaluation, not a
proof of it.

**Control flow with data flow (section 3.5).** A subscript adds the
Detection of Signs of Example 3.26: the abstract values contain the
properties `\mathsf{tt}`, `\mathsf{ff}` (the truth values) and `-`, `0`, `+`
(the sign of an integer), and an `\mathbf{if}` branch is analysed only if
the condition may have the truth value that selects it.

- `\operatorname{CFA}_{d}(e)`: Table 3.8, abstract values
  `\mathcal{P}(\mathrm{Term} \cup \mathrm{Data})`: functions and data in the
  same sets `\widehat{C}(\ell)`, `\widehat{\rho}(x)`.
- `\operatorname{CFA}_{D}(e)`: Table 3.9 with the lattice
  `L = \mathcal{P}(\mathrm{Data})` (Example 3.28): the data in their own sets
  `\widehat{D}(\ell)` and `\widehat{\delta}(x)`, listed after the functions
  (`\widehat{C}` for every label, then `\widehat{D}`, then `\widehat{\rho}`,
  then `\widehat{\delta}`).
- `\operatorname{CFA}_{D'}(e)`: Table 3.9 with the staged clause for
  `\mathbf{if}` of page 189: both branches are always analysed, and the
  functions found are those of the pure 0-CFA.

```latex
\operatorname{CFA}_{d}\left((\mathbf{let}\ f = (\mathbf{fn}\ x \Rightarrow (\mathbf{if}\ (x^{1} > 0^{2})^{3}\ \mathbf{then}\ (\mathbf{fn}\ y \Rightarrow y^{4})^{5}\
  \mathbf{else}\ (\mathbf{fn}\ z \Rightarrow 25^{6})^{7})^{8})^{9}\ \mathbf{in}\ ((f^{10}\ 3^{11})^{12}\ 0^{13})^{14})^{15}\right)
  \models \widehat{C}(12) = \{\mathbf{fn}\ y \Rightarrow y^{4}\} \land \widehat{C}(15) = \{0\}   % PROVED (Example 3.27)
```

The functions `d_{op}` are the best ones for the signs: `d_{op}(d_1, d_2)`
is the set of properties of `v_1\ op\ v_2` for `v_1`, `v_2` described by
`d_1`, `d_2`, computed from the intervals of the signs (the table of `+` of
Example 3.26 comes out of it); a mistyped operand (`\mathsf{tt} + 1`) gives
nothing. The constraints are those of the 0-CFA with, for a constant,
`\{d_c\} \subseteq`; for an operator, one conditional constraint for each
pair of properties of its operands; and, for an `\mathbf{if}` (except with
`_{D'}`), the constraints of each branch under the condition
`\{\mathsf{tt}\} \subseteq` (or `\{\mathsf{ff}\} \subseteq`) the data of
the test, nested branches adding their conditions. They are decided as the
0-CFA, and the evaluation also checks the property of every integer and
boolean computed or bound. The only instance is Detection of Signs: the
Constant Propagation structure of Example 3.29, a lattice that is not a
powerset, is not available.

**Control flow with contexts (section 3.6).** `\operatorname{uCFA}_{k}(e)`
asks for the least uniform k-CFA of Table 3.10 and `\operatorname{CPA}(e)`
for the Cartesian Product Algorithm. Every set has a context:
`\widehat{C}(\ell, \delta)` and `\widehat{\rho}(x, \delta)`.

- uniform k-CFA: a context is the string of the last k application labels,
  written `\Lambda` (empty), `5`, or `[5, 8]` (oldest first); an element is
  a pair of a function and the contexts in which its free variables were
  bound, `(\mathbf{fn}\ y \Rightarrow x^{4}, [x \to 10])`, `[]` when it
  has none. With `k = 0` there is one context: the 0-CFA of the abstract
  specification (Table 3.1), which analyses a body only if the function
  may be called.
- CPA: functions of several arguments are written
  `\mathbf{fn}\ (x, y) \Rightarrow e` and applied to a tuple without a
  label, `(h^{5}\ ((\mathbf{fn}\ a \Rightarrow a^{6})^{7}, b^{8}))^{10}`; the
  context of a call is the tuple of the abstract values of its arguments,
  `(\mathbf{fn}\ a \Rightarrow a^{6}, \mathsf{data})`, and the body is
  analysed once per tuple of the product. Functions must be closed and not
  recursive (`\mathbf{fun}` is refused), as in the book. The book's CPA, with
  values `\mathcal{P}(\mathrm{Term})`, is not correct when an argument is an
  integer (the product is empty and the body is never analysed, while the
  call happens): here the values also contain `\mathsf{data}`, given by
  constants and by operators on data.

```latex
\operatorname{uCFA}_{1}\left((\mathbf{let}\ f = (\mathbf{fn}\ x \Rightarrow x^{1})^{2}\ \mathbf{in}\
  ((f^{3}\ f^{4})^{5}\ (\mathbf{fn}\ y \Rightarrow y^{6})^{7})^{8})^{9}\right)
  \models \widehat{C}(9, \Lambda) = \{(\mathbf{fn}\ y \Rightarrow y^{6}, [])\}   % PROVED (Example 3.34)
```

Both analyses read closed expressions whose labels are all distinct, and
the answer lists only the sets the analysis reaches. How it is decided:
the analysis is computed in rounds over the reachable tasks (a
subexpression, a context environment, a context), each body task created
by a trigger (the function, and for CPA the tuple, in the sets of the
application); the clauses of every task under each of its triggers are
written as a system of 5.30, which Quaerens Math solves with the
certificate `fixpoint`; the certified solution must be the one computed.
That it is the least analysis acceptable by Table 3.10, and not only the
least solution of the clauses written, follows because every clause not
written has a trigger false in the solution, and because, with distinct
labels, a trigger can only be derived from a reachable application (the
argument is in the design comment of chapter C43). The expression is then
evaluated with the context of every evaluation and binding beside it, and
every abstract value it computes or binds must be in the set of its
context. The book does not prove these analyses correct (page 194): the
evaluation checks one run, it is not a proof. Polynomial k-CFA and the
non-uniform k-CFA are not available.

- **The request** `\operatorname{RD}(S)` asks for the least solution, written
  as a table, one set after the other in the order of the labels:
  `SOLVED: $\operatorname{RD}_{entry}(1) = \{(x, ?), (y, ?), (z, ?)\} \land \ldots$`.
- **Claims** after `\models`, in the notation of section 5.30
  (`\operatorname{RD}_{entry}(6) = \{\ldots\}`, `\subseteq`, `\supseteq`,
  `(z, 2) \in \ldots`, `\notin`, joined by `\land`), are claims about the
  least solution: `PROVED` or `FALSE`. "A set is a safe answer" is written
  as the inclusion of the least solution in it.

How it is decided. Quaerens CS computes the equations, writes them as a
system of section 5.30 and reads the text back (it must come back the
same, character for character); Quaerens Math solves the system, with a
certificate that `checker` accepts; the table as written is then proved, as
claims, with a second certificate. The program is run with exact integers
from every small input (every letter among the values nearest to 0), and
at the entry and exit of every block the definitions that really reach it
must be in the table: if one is not, the verdict is `NOT PROVED`. For a
false claim, a run that shows an element the claim excludes is searched
too, and written in the verdict:

```
   1. SOLVED: $\operatorname{RD}_{entry}(1) = \{(x, ?), (y, ?), (z, ?)\} \land ...$ (the least solution of the 12 equations of Reaching Definitions, certificate checked; 729 runs from small inputs agree with it)
   2. FALSE: a claim fails: (z, 2) \in \operatorname{RD}_{exit}(6) in the least solution (certificate checked); the run from x = 0, y = 0, z = 0 reaches the exit of label 6 with (z, 2)
```

What is certified: that the table is the least solution of the equations
written, and that the equations written are those computed (the read-back).
That the least solution contains what every run can see (the correctness
of the analysis) is the theorem of the book (section 2.2): it is checked
on the runs tried, not proved for every input. A claim can be `FALSE`
without a run: the least solution may contain a definition that no run
shows, because the analysis does not look at the values of the tests (the
safe approximation of Figure 1.1).

**Table 1.3.** `\operatorname{RDT}(S)` asks for the best judgment of the
type system of Table 1.3 (without the rule [sub]): `\operatorname{X}(1, 6)`
is the set of letters that the whole program surely assigns and
`\operatorname{RD}(1, 6)` the definitions it may produce; a statement is
named by the labels of its first and last block (`\operatorname{X}(4, 5)`
for the body of the factorial loop, `\operatorname{X}(6)` for the block 6),
and claims may speak of any of them. With [sub], a judgment
`S : \Sigma \xrightarrow[B]{A} \Sigma` is derivable exactly when
`\operatorname{X}(\ldots) \supseteq A \land \operatorname{RD}(\ldots) \subseteq B`.
The equations follow the rules, with a third set per statement, the pairs
of the letters that it may leave unassigned, so that the rule [seq] stays
monotone; the runs that end must assign the letters of `X` and finish with
their last definitions in `RD`.

**Constant folding.** `\operatorname{CF}(S)` applies the rules [ass_1] and
[ass_2] of Table 1.6 with the least solution of Reaching Definitions for
`S`, until no rule applies, and answers with the folded program, the number
of steps and the number of ways (maximal sequences of steps) of obtaining
it:

```
   1. SOLVED: $[x := 10]^{1};\ [y := 20]^{2};\ [z := 30]^{3}$ (constant folding with the rules of Table 1.6: 4 steps, 1 way (counted by exploring every sequence of steps, not certified); ...)
```

Every fact about Reaching Definitions that a condition of [ass_1] consults
is proved as a claim, and every evaluation of [ass_2] (`10 + 10 = 20`) as a
statement of Quaerens Math, with their certificates; the two programs are
run from the small inputs and must end in the same states. The number of
ways comes from the exploration and is not certified. A constant
expression written in the program is already computed by the reader
(`[x := 10 + 10]^{1}` is read as `[x := 20]^{1}`); the rules for boolean
expressions of Exercise 1.10 are not available.

The blocks of the section `programs` of `quaerens/tests/all.tex` whose names contain
`ppa` hold the examples and exercises of the book's chapters 1, 2 and 3
and unseen programs; `wrong_analysis_items`, `wrong_procedure_items`,
`wrong_shape_items`, `wrong_cfa_items`, `wrong_dfa_items` and
`wrong_context_items` hold items that are not read.

### 5.13 Groups of permutations

A permutation of `\{1, \ldots, n\}` is written by its disjoint cycles, with
the points separated by `\,`, or on two lines in a `pmatrix`. The symmetric
group is `\mathrm{Sym}(n)` and the alternating group `\mathrm{Alt}(n)`:

```latex
(1\,2)(2\,3) = (1\,3\,2)                                                  % f acts first, then g
(f = \begin{pmatrix} 1 & 2 & 3 & 4 & 5 & 6 & 7 & 8 & 9 \\ 4 & 5 & 6 & 1 & 8 & 7 & 2 & 3 & 9 \end{pmatrix}
    \land f \in \mathrm{Sym}(9)) \implies f = (1\,4)(2\,5\,8\,3\,6\,7) \land |f| = 6
\langle (1\,2)(3\,4), (1\,2\,3) \rangle = \mathrm{Alt}(4)
f = (1\,6\,3)(2\,5\,7) \implies |\{g^{-1} f g \mid g \in \mathrm{Sym}(7)\}| = 280      % a conjugacy class
\forall x, g \in \mathrm{Sym}(4)\ (\{y \in \mathrm{Sym}(4) \mid g^{-1} x g y = y g^{-1} x g\}
    = \{g^{-1} c g \mid c \in \{y \in \mathrm{Sym}(4) \mid x y = y x\}\})          % centralizers
f = (1\,2\,3)(4\,5) \implies \forall k \in \mathbb{Z}\ (f^{k} = \mathrm{id} \iff (f^{2})^{k} = \mathrm{id} \land (f^{3})^{k} = \mathrm{id})
```

**The product.** In a product `f g` the permutation `f` acts first, then
`g`: `(f g)(i) = g(f(i))`, as in the books that write the image of a point
on the right. With the other convention `(1\,2)(2\,3)` would be `(1\,2\,3)`:
a book that composes from right to left is transcribed by exchanging the
factors. The product is written by juxtaposition or with `\cdot`.

The grammar:

```
permutation := factor { [\cdot] factor }
factor      := primary [ '^' exponent ]
primary     := cycle | two lines | \mathrm{id} | 1 | a letter | '(' permutation ')'
cycle       := '(' point \, point { \, point } ')'
exponent    := [-] (integer | a letter over the integers | a letter over points)
set         := \mathrm{Sym}(n) | \mathrm{Alt}(n) | \langle permutation { , permutation } \rangle
             | \{ permutation { , permutation } \} | \{x \in set \mid formula\}
             | \{permutation \mid x \in set\} | set \cap set | a letter
points      := \{1, \ldots, n\} | \{1, 2, \ldots, n\} | \{i \in points \mid formula\}
number      := integer | |permutation| | |set| | |points| | permutation(point)
formula     := permutation (= | \neq) permutation | permutation (\in | \notin) set
             | set (= | \neq | \subseteq | \subsetneq | \supseteq | \supsetneq) set
             | number (= | \neq | < | \le | > | \ge | \mid | \nmid) number
             | connectives and quantifiers, as in section 4.2
```

- `|f|` is the period of `f`, `|H|` the number of elements of `H`, and
  `f(i)` the image of the point `i`. A product before a point goes in
  parentheses: `((1\,2\,3)(4\,5))(5) = 4`.
- `\mathrm{id}` and `1` are the identity. A permutation fixes every point
  larger than the ones written: `(1\,2)` is the same permutation in
  `\mathrm{Sym}(2)` and in `\mathrm{Sym}(5)`. A cycle has at least two
  points; `(3)` after a permutation is the image of the point `3`.
- A letter is quantified over a set of permutations, over a set of points
  (`\forall i \in \{1, \ldots, 5\}`), or over `\mathbb{Z}`, `\mathbb{N}`,
  `\mathbb{N}_{0}`. A letter over the integers stands in an exponent:
  `f^{k}` depends only on the remainder of `k` modulo a multiple of every
  period, so its values are finitely many. It stands also where a number
  stands when its quantifier bounds it with a guard (rule 45e): `d \mid E`,
  or over `\mathbb{N}`, `\mathbb{N}_{0}` also `d \le E`, `d < E`, with `E`
  free of `d`, as the hypothesis of the implication under `\forall` or a
  factor of the conjunction under `\exists`:
  `\forall d \in \mathbb{N}\ (d \mid |G| \implies \exists H \le G\ (|H| = d))`,
  `\exists d \in \mathbb{N}\ (d \mid |G : H| \land d \neq 1 \land d \neq |G : H|)`.
  Only the values the guard allows are tried: for the others the guard
  fails. A letter in a number without a guard (`\forall d \in \mathbb{N}\
  (|G| \neq 7 d)`) is refused, and `d \mid 0` bounds nothing: the
  statement is not decided. Primes and coprime numbers are written with
  such letters: "`N` is a prime" is `N \neq 1 \land \forall d \in
  \mathbb{N}\ (d \mid N \implies (d = 1 \lor d = N))`, "`N` and `M` are
  coprime" is `\forall d \in \mathbb{N}\ ((d \mid N \land d \mid M)
  \implies d = 1)`.
- A permutation or a set given by the exercise is a definition at the head
  of the statement, `(f = \ldots \land H = \langle f \rangle \land f \in \mathrm{Sym}(9)) \implies \ldots`;
  the other hypotheses stand beside the definitions. A statement with a
  permutation on two lines and no cycle says where it lives with
  `f \in \mathrm{Sym}(n)`.
- At most 32 points. A statement is decided by computing on every
  permutation involved, within the work budget (`--model-steps`): a
  quantifier over `\mathrm{Sym}(9)` tries up to 362880 elements, while
  the 479001600 elements of `\mathrm{Sym}(12)` are beyond the default
  budget, and a computation that needs them gives `NOT PROVED`.

**Subgroups, quotients, isomorphisms.** Between two sets of permutations
`H \le G` says that `H` is a subgroup of `G` (not empty, contained in `G`
and closed under products: in a finite set of permutations the inverse of
an element is one of its powers), and `H \trianglelefteq G` (or `\unlhd`)
that it is a normal subgroup: moreover `g^{-1} h g \in H` for every `g` in
`G` and `h` in `H`. A letter can run over the subgroups or over the normal
subgroups of a group, and is then a set: `\forall H \le G`,
`\exists N \trianglelefteq G`. `A \cong B` (or `\simeq`) says that two
groups are isomorphic, `A \not\cong B` (or `\ncong`) that they are not;
a side can be a quotient `G / N`, which stands only beside `\cong` and in
`|G / N|`, the number of its cosets. `|G : H|` is the index of `H` in `G`.
`\langle \ldots \rangle` also takes sets among its generators:
`\langle H, K \rangle` is the join of two subgroups.

```latex
\forall H \le \mathrm{Alt}(5)\ (H \neq \mathrm{Alt}(5) \implies |H| \le 12)
V = \{\mathrm{id}, (1\,2)(3\,4), (1\,3)(2\,4), (1\,4)(2\,3)\} \implies \mathrm{Sym}(4) / V \cong \mathrm{Sym}(3)
\exists N \trianglelefteq \mathrm{Sym}(4)\ (|\mathrm{Sym}(4) : N| = 2)
\exists H \le \mathrm{Alt}(4)\ \exists K \le \mathrm{Alt}(4)\ \exists L \le \mathrm{Alt}(4)\ (H \subseteq L \land \langle H, K \cap L \rangle \neq \langle H, K \rangle \cap L)
```

**Prime-order elements in arbitrary finite groups.** In a universally
quantified group, the hypotheses `|G|<\infty` and `d\mid |G|`, or a
specified positive order `|G|=d`, supply prime divisors. For each such
prime p the cyclic rotation action on product-one tuples provides an
element of order p. An existential conclusion can compare words in this
element and its integer powers, or compare the order of such a word.
The checker verifies the group and variable scopes, primality, divisibility
and the entire conclusion. When the exact group order equals p, the powers
give the isomorphism with the additive residues modulo p.

The symbolic form binds a prime with `\forall p\in\mathbb{P}`. Under
`|G|<\infty\land p\mid |G|` it proves `\exists x\in G\ (|x|=p)`.
Under `|G|=p` it also proves `G\cong (\mathbb{Z}_{p},+)`. Bind
`a\in\mathbb{N}_{0}` and `m\in\mathbb{N}` separately. Under
`|G|=p^{a}\cdot m\land p\nmid m`, the following conclusions or their
conjunctions have source-bound certificates. The exponent may be zero.

```tex
\exists H\le G\ (|H|=p^{a})
\forall H,K\in\operatorname{SylowSubgroups}(G,p)\ (\exists g\in G\ (gHg^{-1}=K))
|\operatorname{SylowSubgroups}(G,p)|\mid m
|\operatorname{SylowSubgroups}(G,p)|\equiv 1\pmod{p}
```

**Groups of prime-product order.** Two letters bound over `\mathbb{P}`, separately or together, can express the cyclicity theorem for an ordered prime pair.

```tex
\forall p,q\in\mathbb{P}\forall G\in\mathbf{Grp}\ ((|G|=p\cdot q\land p<q\land p\nmid(q-1))\implies G\cong(\mathbb{Z}_{p\cdot q},+))
\forall G\in\mathbf{Grp}\ (|G|=15\implies G\cong(\mathbb{Z}_{15},+))
\forall G\in\mathbf{Grp}\ (|G|=21\implies G\cong(\mathbb{Z}_{21},+))
```

In the first two requests the two Sylow counts must equal one. The Sylow subgroups are therefore normal and have trivial intersection. Their generators commute, and their product has the entire group order. An additive residue maps isomorphically to the corresponding power.

For an exact numerical order in the existing signed 32-bit group-order fragment, the checker reads the two distinct prime factors from a `prime-group` version 2 certificate and verifies their product. When the smaller prime \(p\) divides \(q-1\), the method can refute the claim using a nonabelian group of the same order, as in the third request. Its group law on residues modulo \(q\) and \(p\) is \((a,i)(b,j)=(a+r^i b,i+j)\). The checker verifies \(1<r<q\), \(r^p\equiv1\pmod q\) and that the exact order \(pq\) satisfies every source premise. Numerical isomorphisms may be written in either direction.

**Regular group actions.** For integer exponents a and b,
`\operatorname{Translation}_{a,b}(G)` sends g to the permutation
x ↦ gᵃxgᵇ of the underlying set of G. Here multiplication of functions
means composition, with the rightmost function applied first. Test
membership in `\operatorname{Hom}(G,\mathrm{Sym}(G))` or in its subset
`\operatorname{Emb}(G,\mathrm{Sym}(G))` of injective homomorphisms.

```tex
\forall G\in\mathbf{Grp}\ (\operatorname{Translation}_{1,0}(G)\in\operatorname{Emb}(G,\mathrm{Sym}(G)))
\forall H\in\mathbf{Grp}\ (|H|<\infty\implies\operatorname{Translation}_{0,-1}(H)\in\operatorname{Emb}(H,\mathrm{Sym}(H)))
```

The first constructs Cayley's embedding by left multiplication. The inverse
permutation and the expanded composition are certified. An embedding also
recovers its parameter by evaluating at the identity. Wrong product
orders have finite permutation counterexamples. Trivial and conjugation
actions can fail faithfulness already on the cyclic group of order two.

**Groups specified by generating permutations.** A matrix G with n columns
contains one generating permutation per row. Entry i in a row is the image
of point i, using labels from 1 to n. Zero rows generate the identity group.
Products act from left to right. The following requests use the full
Schreier stabilizer chain under deterministic work and storage budgets.

| Request | Result |
| --- | --- |
| `\operatorname{PermutationGroupOrder}(G)` | Exact order |
| `\operatorname{PermutationMembership}(G,P)` | 1 if the single permutation row P belongs to the group, 0 otherwise |
| `\operatorname{PermutationOrbit}(i,G)` | Increasing row of the points in the orbit of i |
| `\operatorname{PermutationStabilizerOrder}(i,G)` | Order of the subgroup fixing i |
| `\operatorname{PermutationStabilizer}(i,G)` | Generating rows for the subgroup fixing i in the original labeling |

For a certified `PermutationOrbit` request, the proof document includes
the action of the input generators on the orbit. Each column names a point,
each row names an input generator, and each cell gives the image of its
column point under that generator. The highlighted column is the starting
point. Large tables span several figures while retaining the original
point and generator labels. Use `--svg` for the same figures in SVG.

Each orbit certificate supplies a rooted transversal and its generating
edges. The checker verifies reachability, closure under every generator,
and both inclusions for the generating list of the next stabilizer. Sifting
a candidate through these transversals gives its membership decision. The
group order is the product of the orbit sizes. The cost depends on the
size of the successive generating sets.

**Groups with a name.** `\mathrm{Q}_{8}` is the quaternion group,
`(\mathbb{Z}_{n}, +)` the residues modulo `n` under addition,
`(\mathcal{U}(\mathbb{Z}_{n}), \cdot)` the invertible residues under
multiplication, for `n` from 1 to 32, and `A \times B` the direct product
of two of these groups, of `\mathrm{Sym}(n)` or `\mathrm{Alt}(n)`, on at
most 32 points in all and of at most six factors. Their elements have no names: they are reached
through quantified letters, `\mathrm{id}`, products, powers and periods.

```latex
\mathrm{Q}_{8} / \{x \in \mathrm{Q}_{8} \mid \forall y \in \mathrm{Q}_{8}\ (x y = y x)\} \cong (\mathcal{U}(\mathbb{Z}_{8}), \cdot)
(\mathbb{Z}_{8}, +) \not\cong (\mathcal{U}(\mathbb{Z}_{15}), \cdot)
\forall x \in \mathrm{Q}_{8}\ (\{g^{-1} x g \mid g \in \mathrm{Q}_{8}\} = \{x, x^{-1}\})
|\mathrm{Sym}(3) \times (\mathbb{Z}_{3}, +)| = 18 \land \mathrm{Sym}(3) \times (\mathbb{Z}_{3}, +) \not\cong (\mathbb{Z}_{18}, +)
```

Each group with a name is a group of its own: its elements are not
permutations written by their points, and they are not compared,
multiplied or put in one set with the elements of another group (that is
refused); `\cong`, orders and periods compare any two groups. `f(i)` is read
only for permutations written by their points.

The grammar grows by:

```
set         := ... | \mathrm{Q}_{8} | (\mathbb{Z}_{n}, +) | (\mathcal{U}(\mathbb{Z}_{n}), \cdot)
             | set \times set | \langle (permutation | set) { , (permutation | set) } \rangle
group       := set | set / set
number      := ... | |set / set| | |set : set|
formula     := ... | set (\le | \trianglelefteq | \unlhd) set
             | group (\cong | \simeq | \not\cong | \ncong) group
quantifier  := ... | \forall H (\le | \trianglelefteq) set | \exists H (\le | \trianglelefteq) set
```

`\cong` is decided by comparing the orders and the number of elements of
each period, and otherwise by trying every choice of images of a set of
generators; the subgroups of a group are found by adding one element at a
time to those already found. A group put in a table, for `\cong`, a
quotient, an index or a quantifier over its subgroups, has at most 1024
elements. `\cong` with a side that is not a group, a quotient by a
subgroup that is not normal, and an index of a set that is not a subgroup
give `NOT PROVED`, with the reason.

Every verdict has a certificate, which `checker` computes again by itself.
The blocks `permutation_groups`, `finite_groups`, `book_permutation_groups`
and `book_finite_groups` of `quaerens/tests/all.tex`, with their false companions,
use every construct.

**Homomorphisms, automorphisms, images, numbers (rule 45c).** The family
decided here is: every first-order statement about given finite groups
(of permutations, with a name, and their direct products) whose letters
run over elements, subgroups, normal subgroups, the homomorphisms between
two of these groups and the automorphisms of one, with images, kernels,
the group of the automorphisms as a group, products of subgroups and
commutators, and integer arithmetic on orders, indices and periods.

```latex
\lnot \exists \varphi \in \mathrm{Hom}(\mathrm{Sym}(3), (\mathbb{Z}_{3}, +))\ \exists x \in \mathrm{Sym}(3)\ (\varphi(x) \neq \mathrm{id})
\forall \varphi \in \mathrm{Hom}(\mathrm{Alt}(4), (\mathbb{Z}_{3}, +))\ (|\ker \varphi| \cdot |\varphi(\mathrm{Alt}(4))| = 12)
\mathrm{Aut}((\mathbb{Z}_{2}, +) \times (\mathbb{Z}_{2}, +)) \cong \mathrm{Sym}(3)
\forall H \le \mathrm{Q}_{8}\ (\forall \alpha \in \mathrm{Aut}(\mathrm{Q}_{8})\ (\alpha(H) = H) \iff (|H| = 1 \lor |H| = 2 \lor |H| = 8))   % characteristic subgroups
\langle \{x^{-1} y^{-1} x y \mid x, y \in \mathrm{Sym}(4)\} \rangle = \mathrm{Alt}(4)                                  % the derived subgroup
|\{x y \mid x \in \langle (1\,2\,3) \rangle, y \in \langle x \rangle\}| = 3
\exists \varphi \in \mathrm{Hom}((\mathbb{Z}_{2}, +), \mathrm{Aut}((\mathbb{Z}_{5}, +)))\ \exists t \in (\mathbb{Z}_{2}, +)\ (t \neq \mathrm{id} \land \forall y \in (\mathbb{Z}_{5}, +)\ (\varphi(t)(y) = y^{-1}))
|\mathrm{D}_{10}| = 10 \land \mathrm{D}_{12} \cong \mathrm{Sym}(3) \times (\mathbb{Z}_{2}, +)
```

- `\mathrm{Hom}(A, B)` is the domain of a letter that runs over the
  homomorphisms of the group `A` into the group `B`; it stands only after
  `\forall` or `\exists`. Such a letter is applied to an element of `A`,
  `\varphi(x)`, giving an element of `B`, or to a set, `\varphi(H) =
  \{\varphi(x) \mid x \in H\}`; `\ker \varphi` (or `\ker(\varphi)`) is
  `\{x \in A \mid \varphi(x) = \mathrm{id}\}`. A homomorphism alone, or
  raised to a power, is refused.
- `\mathrm{Aut}(A)` is the group of the automorphisms of `A`, a group with
  a name of its own: its elements are reached by letters, `\mathrm{id}`,
  products and powers, it is counted, compared by `\cong` and has
  subgroups. The product is read from left to right, as for permutations:
  `(\alpha \beta)(x) = \beta(\alpha(x))`. An element of `\mathrm{Aut}(A)`
  is applied like a homomorphism, `\alpha(x)`, `\alpha(H)`; a letter of an
  automorphism followed by a parenthesis is always an application, so the
  product of two automorphisms is written `\alpha \beta`. `A` has at most
  32 elements and does not depend on a quantified letter. A subgroup `H`
  is characteristic when `\forall \alpha \in \mathrm{Aut}(G)\ (\alpha(H) =
  H)`; the inner automorphisms are those with `\exists g \in G\ \forall x
  \in G\ (\alpha(x) = g^{-1} x g)`.
- `\{E \mid x \in A, y \in B\}` and `\{E \mid x, y \in A\}`: an image with
  several letters, over sets of permutations; the set of a letter may name
  the letters before it. The product of two subgroups is `\{h k \mid h \in
  H, k \in K\}`, the derived subgroup `\langle \{x^{-1} y^{-1} x y \mid x,
  y \in G\} \rangle`.
- Numbers are added, subtracted, multiplied with `\cdot` and raised to a
  written exponent: `|G : K| \cdot |K : H|`, `|H|^{2}`, `|A| - 1`.
- `\mathrm{D}_{2n}`, for `n` from 3 to 32, is the dihedral group of order
  `2n`, the symmetries of a regular polygon with `n` sides, as in the book
  (`\mathrm{D}_{8}` has 8 elements); it can be a factor of `\times`.

How it is decided (chapter 46j-46l of `main.c`): the homomorphisms of `A`
into `B` are all found from the images of a set of generators of `A`,
each image with a period dividing that of its generator, extended from the
identity along every edge of the Cayley graph and kept when the extension
is consistent; the automorphisms are the injective ones of `A` into itself.
Every verdict has a certificate (words `hom`, `app`, `aut`, `act`,
`union`, `dihedral`, `num+`, `num-`, `num*`, `num^`), and the checker
(chapter 69 of `checker.c`) finds the homomorphisms again by itself. The
blocks `group_homomorphisms` and `book_group_homomorphisms` of
`quaerens/tests/all.tex`, with their false companions, use every construct;
`tools/fuzz/fuzz_group_homomorphisms.py` generates unseen statements of the
family and decides them with a brute-force oracle.

### 5.14 Numerical series

A series is written `\sum_{n=n_{0}}^{\infty} a_{n}`: the index under the
sum, an integer lower limit, `\infty` (or `+\infty`) above, and the term.
A statement says one fact about it, and the program decides it:

```latex
\sum_{n=1}^{\infty} \frac{1}{n(n+3)} = \frac{11}{18}                  % converges, and its sum is 11/18
\sum_{n=1}^{\infty} \frac{(-1)^{n}}{n} \in \mathbb{R}                % converges
\sum_{n=1}^{\infty} \frac{1}{n} = +\infty                             % diverges to +infinity
\sum_{n=1}^{\infty} \ln \frac{1}{n} = -\infty                         % diverges to -infinity
\nexists \sum_{n=0}^{\infty} (-1)^{n}                                 % indeterminate: the partial sums have no limit
\sum_{n=1}^{\infty} (-1)^{n} \frac{n}{n+1} \notin \mathbb{R}         % does not converge
\sum_{n=1}^{\infty} \frac{1}{n(n+1)}                                  % solved: = 1
\sum_{n=1}^{\infty} \frac{1}{n^{2}} \in \mathbb{R} \land \sum_{n=1}^{\infty} \frac{1}{n} = +\infty
```

The sum of a series is the limit of its partial sums
`S_{N} = a_{n_{0}} + \ldots + a_{N}`: `= s` says that they tend to the
number `s`, `= +\infty` and `= -\infty` that they diverge, `\nexists` that
they have no limit, `\in \mathbb{R}` that the series converges and
`\notin \mathbb{R}` that it does not. The words of the books become:

| Written in words | In the formal notation |
|---|---|
| converges, and its sum is `s` | `\sum_{n=1}^{\infty} a_{n} = s` |
| converges absolutely | `\sum_{n=1}^{\infty} \left|a_{n}\right| \in \mathbb{R}` |
| converges absolutely, hence converges | `\sum_{n=1}^{\infty} \left|a_{n}\right| \in \mathbb{R} \land \sum_{n=1}^{\infty} a_{n} \in \mathbb{R}` |
| converges, but not absolutely | `\sum_{n=1}^{\infty} \left|a_{n}\right| = +\infty \land \sum_{n=1}^{\infty} a_{n} \in \mathbb{R}` |
| does not converge (whether it diverges or not) | `\sum_{n=1}^{\infty} a_{n} \notin \mathbb{R}` |
| is indeterminate (oscillates) | `\nexists \sum_{n=1}^{\infty} a_{n}` |

The grammar:

```
series    := \sum_{letter=integer}^{\infty | +\infty} term
fact      := series = (number | +\infty | -\infty) | series (\in | \notin) \mathbb{R} | \nexists series
statement := fact { \land fact } | series
```

- The index is any letter; the term is an expression in it (section 4.4),
  with `e` and `\pi`. `(-1)^{n}` and `\cos(n\pi)` are the alternating sign.
  A term that is a sum or a difference goes in parentheses,
  `\sum_{n=1}^{\infty} \left(\frac{1}{n} - \frac{1}{n+2}\right)`, as does a
  sum of series. With a letter above (`\sum_{k=1}^{n}`) it is a finite sum,
  proved by induction (section 5.1).
- The term must be defined for every index from the lower limit on: a
  series is the sequence of all its partial sums, so
  `\sum_{n=0}^{\infty} \frac{1}{n^{2}} \in \mathbb{R}` is `NOT PROVED`,
  with the index where the term has no value.
- A series is not compared with `<` or `\le`, and facts about series are
  joined only by `\land`.

How the program decides (chapter 47 of `main.c`). A **geometric series**,
`a_{n+1} = r a_{n}` with `r` constant, converges to `\frac{a_{n_{0}}}{1 - r}`
if and only if `|r| < 1`. A **telescoping series**, whose term is a
combination of `f(n + s)` for powers and logarithms of `n + c` (fractions
are split into partial fractions) or for products such as `(n + 1)!`, has
its partial sums written in closed form; the closed form is proved by
induction and its limit computed by the limits chapter, both with their
certificates: that is the sum. Otherwise the **convergence tests** decide
the character: the necessary condition (the term must tend to `0`), the
asymptotic comparison with the series of Bertrand `\sum n^{-p} (\ln n)^{q}`,
the ratio test, the test of Leibniz, each with the limits it uses computed
and certified by the limits chapter; the term is split into
`A_{n} + (-1)^{n} B_{n}` first. A sum is proved only when it is computed:
`\sum_{n=1}^{\infty} \frac{1}{n^{3}} = \frac{6}{5}` is `NOT PROVED`
(the series converges, but its sum is not computed); the sums that the
books obtain from a Fourier series, such as
`\sum_{n=1}^{\infty} \frac{1}{n^{2}} = \frac{\pi^{2}}{6}`, are computed by
rule 182 (section 5.48). The verdict reports the method. The checker
handles partial sums and the supported convergence criteria, including
the logarithmic comparisons below.

**With a parameter.** A geometric series in a real parameter is written
under `\forall`, and its set of convergence asked as a set:

```latex
\forall x \in \mathbb{R}\ (\sum_{n=0}^{\infty} x^{n} \in \mathbb{R} \iff -1 < x < 1)
\forall x \in \mathbb{R}\ (-1 < x < 1 \implies \sum_{n=0}^{\infty} x^{n} = \frac{1}{1 - x})
\{x \in \mathbb{R} \mid \sum_{n=1}^{\infty} \frac{x^{n}}{(1-x)^{n}} \in \mathbb{R}\}                % solved: x < 1/2
\forall a \in \mathbb{R}\ (\sum_{n=0}^{\infty} (-1)^{n} (\tan a)^{2n} \in \mathbb{R} \iff \exists k \in \mathbb{Z}\ (-\frac{\pi}{4} + k\pi < a < \frac{\pi}{4} + k\pi))
```

The index must appear only in exponents `n g(x)` of powers whose base does
not contain it, combined by products, quotients, signs and absolute values:
then the series is geometric, of ratio `\frac{a_{2}}{a_{1}}`, and the
program rewrites each fact as a condition on the parameter, which the sign
table (section 5.3) or the rules of trigonometry (section 5.4) decide
(rule 47i). The lower limit is `0` or more; `x^{0} = 1` also at `x = 0`, as
in the books; where the term is not defined the series does not converge.
A power series in the parameter, `\sum \frac{n}{n + 1} a^{n}`, is decided
by its radius and its endpoints (section 5.22). The shared Greek-name
adapter (section 5.9) also applies to the bound index and scalar
parameters of supported series, without changing their scope.

**Affine exponents and iterated logarithms (chapters 47i and 245c).** A
product or quotient can combine finite nonzero rational constants,
positive affine functions of the index, positive iterated logarithms of
the index, and checked arctangent tail factors. Its real powers may have
affine exponents in declared real parameters. Each factor must be defined
throughout the original index range. In particular, a logarithmic base
must be strictly positive at the written starting index and is then
positive at every later index. An undefined factor blocks this method
even if its occurrence would cancel.

```latex
\forall a\in\mathbb{R}(\sum_{n=0}^{\infty}\frac{\pi/2-\arctan(n)}{(n+1)^a}\in\mathbb{R}\iff a>0)
\forall p,q\in\mathbb{R}(\sum_{n=3}^{\infty}\frac{1}{n(\ln n)^p(\ln(\ln n))^q}\in\mathbb{R}\iff(p>1\lor(p=1\land q>1)))
\{a\in\mathbb{R}\mid \sum_{n=2}^{\infty}\frac{1}{n(\ln n)^a}\in\mathbb{R}\}
```

For every fixed parameter tuple, the product has constant sign and its
magnitude is asymptotic to a positive constant times a product of the
powers of the index and its iterated logarithms. Repeated integral
comparison uses the first exponent that differs from \(-1\). If it is
less than \(-1\), the series converges. An all-critical comparison
diverges. The parser supports conjunctions, disjunctions and negations of
affine comparisons on the parameter side of an equivalence or as a
solution condition for one real parameter.

The version 1 `logarithmic-series-order` certificate contains the exact
source and the result. A set contains its written condition. A refutation
contains a rational value for every parameter. The checker recomputes the
orders and identifies proportional affine comparisons, then verifies
all sign assignments for a proof or a set result. This finite check can
leave an equivalence open when it depends on additional relations between
nonproportional forms. It verifies a refutation at the explicit parameter
tuple. The checker supports `--expect SOURCE RESULT FILE` for all three
result forms.

The blocks `book_series`, `series_engine` and `series_requests` of
`quaerens/tests/all.tex`, with their false companions, use every construct.

A parameter set such as `\{a\in\mathbb{R}\mid\sum_{n=2}^{\infty}1/n^a\in\mathbb{R}\}`
has the solution `a > 1`. Its certificate checks the original factors from the
written first index, computes the affine exponent of the comparison p-series
and checks the resulting half-line. The input may use products, quotients,
positive affine bases and inverse tangent tails such as `\pi/2-\arctan(2n-7)`.
At the harmonic boundary the series diverges. A nonconvergence request
with `\notin` includes the boundary in the complementary half-line.

### 5.15 Sequences of functions

A sequence of functions `f_n(x)` has the index `n`, which runs over the
integers from 1 to `+\infty`, and a real variable, a letter other than `n`.
The pointwise limit is a limit for every `x`; uniform convergence on an
interval `I` is written with its definition, the limit of the supremum of
`|f_n(x) - f(x)|`:

```latex
\forall x \in \mathbb{R}\ \lim_{n \to +\infty} \frac{x^{2 n}}{1 + x^{2 n}}                     % solved, by cases on x
\forall x \in \mathbb{R}\ \left(0 \le x \le 1 \implies \lim_{n \to +\infty} x^{n}\right)       % solved
\forall x \in \mathbb{R}\ \left(0 \le x \le 1 \implies \lim_{n \to +\infty} x^{n} = \begin{cases} 0 & 0 \le x < 1 \\ 1 & x = 1 \end{cases}\right)
\forall x \in \mathbb{R}\ \left(x \le -1 \implies \nexists \lim_{n \to +\infty} x^{n}\right)
\lim_{n \to +\infty} \sup_{x \in [-1, 1]} \left|\frac{1}{n^{2}} \sqrt{1 - x^{2 n}}\right| = 0   % uniform on [-1, 1]
\lnot \left(\lim_{n \to +\infty} \sup_{x \in [0, 1]} \left|n x e^{-n x}\right| = 0\right)     % not uniform
```

The grammar:

```
statement  := [ definitions \implies ] body
body       := \forall x \in \mathbb{R}\ limit
            | \forall x \in \mathbb{R}\ \left( condition \implies limit \right)
            | uniform | \lnot \left( uniform \right)
limit      := \lim_{n \to +\infty} F [ = G ] | \nexists \lim_{n \to +\infty} F
uniform    := \lim_{n \to +\infty} \sup_{x \in I} \left| F - G \right| = 0
            | \lim_{n \to +\infty} \sup_{x \in I} \left| F \right| = 0
definitions:= definition { \land definition }
definition := f_{n}(x) = E | f(x) = E
```

- `condition` is made of comparisons in `x`, also chained
  (`0 \le x \le 1`), joined by `\land`. `G` is an expression in `x`,
  `+\infty`, `-\infty`, or an answer by cases,
  `\begin{cases} G_1 & C_1 \\ G_2 & C_2 \end{cases}`, whose cases must
  cover every `x` of the condition. `I` is an interval, `[a, b]`,
  `(a, b]`, `[a, +\infty)` and the like, or `\mathbb{R}`.
- A sequence defined by pieces, whose conditions may contain `n`, is a
  definition at the head of the statement, and `f_{n}(x)` and `f(x)` stand
  for it in the body:
  `f_{n}(x) = \begin{cases} 1 & 0 < x < \frac{1}{n} \\ 0 & \frac{1}{n} \le x \le 1 \end{cases} \implies \lnot \left(\lim_{n \to +\infty} \sup_{x \in (0, 1]} \left|f_{n}(x) - 0\right| = 0\right)`.
- `\nexists \lim` means that `f_n(x)` has neither a finite limit nor
  `+\infty` nor `-\infty`.

**How it is decided.** The pointwise limit is computed with `x` as a
letter (rule 29s of `main.c`); where the computation needs the sign of a
quantity in `x` (`x`, then `\ln|x|` for `x^{n}`), the values of `x` are
split by the sign table, and each case is computed again (rule 48a). For
`n` even and `n` odd the limits are computed apart, and when they differ
there is no limit (`x^{n}` with `x \le -1`). Each case is checked again
at a point of each of its pieces, with the ordinary limits of chapter 29
(48c), after the powers of a zero or negative base are rewritten with
equalities true for every integer `n` large (`0^{2n} = 0`,
`(-\frac{9}{10})^{n} = \cos(\pi n) \left(\frac{9}{10}\right)^{n}`);
a request is answered by cases and the answer is read back. A false
statement is refuted at a point where the ordinary limit says otherwise,
with its certificate or, on the rewritten powers, by the rules of
chapter 29; a limit confirmed only by the values at a few `n` never
refutes. Uniform convergence is refuted by a sequence
of points `x_n` along which `|f_n(x_n) - f(x_n)|` does not tend to `0`
(48e), and proved by a bound `|f_n(x) - f(x)| \le M a(n)` with
`a(n) \to 0`, found with interval arithmetic on exact endpoints (48f).

For a directly written expression `P(x) B(x)^{kn+j}` on a nonempty
bounded interval with rational endpoints, rule 48g decides uniform
convergence to zero. Here `P` is a rational polynomial, `B` is affine
with rational coefficients, and `k,j` are integers with `k>0` and
`k+j\ge1`. The interval may have either endpoint open, since the functions
are continuous on its closure for each index. A closed singleton is
checked at its only point.

For a nonzero polynomial factor on an interval of positive length,
`|B|` must be at most one. A constant unit base prevents uniform
convergence, and a nonconstant base requires `P` to vanish at each
endpoint where `|B|=1`. At such an endpoint the mean value theorem gives
`|P(x)|\le C(1-|B(x)|)` on that side. With `t=|B(x)|` and `m=kn+j`,
`(1-t)t^m\le 1/(m+1)`, by the finite geometric sum. Consequently
`(1-x)x^n` on `[0,1]` converges uniformly to zero. The same
`uniform-geometric` certificate verifies the source interval, original
definedness, and both truth values for positive and negated claims.
Use `checker --expect SOURCE true FILE` or `checker --expect SOURCE false FILE`.

Rule 48h also checks `C n^p x^r e^{-a n^k x^s}` on an interval of
positive length in `[0,+\infty)`. Here `C` and the exponents are
rational, `a,k,s>0` and `r\ge0`. Monomials in `n,x` may use positive
rational powers of `x` and rational powers of the positive index `n`.
Radicals of individual variables are allowed. A monomial divisor must
stay nonzero on the full nonnegative half-line. The expression can
also include products of sine and cosine, optionally in absolute
value, with rational polynomial arguments in `n,x`.

Set `t=a n^k x^s` and `\gamma=r/s`. The factor `t^\gamma e^{-t}`
is bounded by `m!` for `m=\lceil\gamma\rceil`. For `t\le1` the bound
follows from `e^{-t}\le1`. For `t\ge1` it follows from the exponential
series. Thus the convergence is uniform when `p-k\gamma<0`. For
example, `n x e^{-n\sqrt{x}}|\sin(nx)|` is bounded by `2/n` on
`[0,+\infty)`. When the trigonometric factors are absent, `C\ne0`,
and the interval contains all sufficiently small positive `x`, the
level `t=1` gives nonuniform convergence for `p-k\gamma\ge0`.
The `uniform-exponential` certificate ties the result to the original
interval, all operand domains and the sign of the rescaled order.

The interval bound of rule 48f checks definedness before simplification,
including a divisor inside a factor with exponent zero. It can leave a
statement undecided when its intervals cannot verify definedness on the
given domain. The pointwise limit with the letter and the reductions of
rules 48e and 48f report their certificate coverage in the verdict. The value of
`\lim \sup` when it is different from zero remains open. See section 5.22
for series of functions.

### 5.16 Finite rings and polynomials over Z_p

The rings of residues, their quotients by a polynomial and their direct
products are written as in the books; so are the polynomials over a field
with a prime number of elements:

```latex
\forall a \in \mathbb{Z}_{6}\ (a^{3} = a)
[2]_{6} \cdot [3]_{6} = [0]_{6}
\{a \in \mathbb{Z}_{12} \mid \exists b \in \mathbb{Z}_{12}\ (a b = 1)\} = \{1, 5, 7, 11\}        % the units
F = \mathbb{Z}_{3}[x]/(x^{2} + 1) \implies \forall a \in F\ (a \neq 0 \implies \exists b \in F\ (a b = 1))
\forall I \trianglelefteq \mathbb{Z}_{3} \times \mathbb{Z}_{5}\ (I = \{0\} \times \{0\} \lor I = \mathbb{Z}_{3} \times \{0\}
    \lor I = \{0\} \times \mathbb{Z}_{5} \lor I = \mathbb{Z}_{3} \times \mathbb{Z}_{5})
f = x^{4} + 2x^{3} + x + 1 \in \mathbb{Z}_{3}[x] \implies \deg f \ge 1
    \land \forall g, h \in \mathbb{Z}_{3}[x]\ (f = g h \implies \deg g = 0 \lor \deg h = 0)   % irreducible
A = \mathbb{Z}_{2} \times \mathbb{Z}_{4} \land e = 1 \in A \implies \forall n \in \mathbb{N}\ (n e = 0 \iff 4 \mid n)
```

**The rings.** Four constructions, all commutative with unity:

- `\mathbb{Z}_{n}`, the residues modulo `n`, for `n` from 2 to `10^{9}`;
- `\mathbb{Z}_{n}[x]/(f)`, the quotient by the ideal generated by `f`, a
  polynomial written with numbers and `x`, of degree at least 1 modulo `n`
  and at most 24, whose leading coefficient is invertible modulo `n`
  (`\mathbb{Z}_{4}[x]/(2x + 1)` is refused). Its elements are the
  remainders of the division by `f`;
- `A \times B \times \ldots`, the direct product of at most six finite
  rings, whose elements are the pairs `(a, b, \ldots)`;
- `\mathbb{Z}_{p}[x]`, with `p` prime, the polynomials over `\mathbb{Z}_{p}`:
  an infinite ring, over which a letter runs only with a guard (below).

A finite ring has at most `10^{15}` elements; a quantifier or a set
runs through at most `2^{22}` of them.

**The terms.** One grammar serves for elements, numbers and sets; what a
term is, and in which ring it lives, follows from where it stands:

```
term     := cross { (\cap | \cup) cross }
cross    := sum { \times sum }
sum      := product { (+ | -) product }
product  := [-] power { [\cdot] power }
power    := primary [ '^' exponent ]           a natural number or a letter over N or N_0
primary  := number | x | a letter | [a]_{n} | ( term {, term} ) | \{ term {, term} \}
          | \{ a \in term \mid formula \} | ring | |term| | \deg power
```

- A number and `x` take their ring from the other side of a comparison,
  from the set of `\in`, or from a letter: `x^{2} = x + 1` alone has no
  ring and is refused. A comparison of numbers alone (`2 = 0`, `3 \mid 6`)
  is between integers; in `\mathbb{Z}_{2}` it is written `[2]_{2} = [0]_{2}`.
- A number beside an element is a multiple of the unity (`2x`, `3(1, 1)`);
  an element beside a set is the set of the products, `aA`: `2\mathbb{Z}_{6}`
  and `f\mathbb{Z}_{3}[x]` are the ideals generated by `2` and by `f`. The
  sum of two sets is the set of the sums, so `aA + bA` is the ideal
  generated by `a` and `b`. Before a parenthesis the product is written
  with `\cdot`: `f(a)` is refused, since the notation has no values of a
  polynomial.
- `|S|` is the number of elements of a finite set (or ring), `\deg g` the
  degree of a nonzero polynomial of `\mathbb{Z}_{p}[x]`; they are numbers,
  compared with `=`, `\neq`, `<`, `\le`, `>`, `\ge`, `\mid`, `\nmid`.

**The formulas.** The atoms are `=` and `\neq` (between elements, sets or
numbers), `\in` and `\notin`, `\subseteq` and `\subsetneq`,
`I \trianglelefteq A` (`I` is an ideal of the ring `A`), `a \mid b` and
`a \nmid b` (between elements: `b = ac` for some `c`; between polynomials
of `\mathbb{Z}_{p}[x]` the usual divisibility), and the comparisons of
numbers; connectives and quantifiers are those of section 4.2. A letter
runs over a finite set (`\forall a, b \in A`), over the ideals of a finite
ring (`\forall I \trianglelefteq A`, `\exists I \trianglelefteq A`), or over
`\mathbb{N}` and `\mathbb{N}_{0}`. A letter over `\mathbb{N}` or
`\mathbb{N}_{0}` stands only in an exponent, as a multiple (`n \cdot a`,
`n e`), or alone compared with a number written out (`k \ge 3`, `4 \mid n`):
then the truth depends on the letter periodically from some point on, and
finitely many values decide it.

Over `\mathbb{Z}_{p}[x]` a quantifier needs a guard that makes its range
finite: the first premise of a `\forall`, the first conjunct of an
`\exists`.

```latex
\forall g \in \mathbb{Z}_{p}[x]\ (g \mid P \implies \ldots)                    % the divisors of P
\forall g, h \in \mathbb{Z}_{p}[x]\ (P = g h \implies \ldots)                  % the factorizations of P
\forall J \trianglelefteq \mathbb{Z}_{p}[x]\ (X \subseteq J \implies \ldots)   % the ideals containing X
```

`P` and `X` do not name the letters of the quantifier, and must be
nonzero when computed: the divisors of `0` are infinitely many, and the
answer is `NOT PROVED`. Over `\mathbb{Z}_{p}[x]` the sets are ideals: the
ring, `aA`, sums and intersections (the gcd and the lcm of the
generators); written lists, sets given by a condition and `\cup` are
refused there.

```latex
f = x^{3} + 1 \in \mathbb{Z}_{5}[x] \land g = x^{2} - 1 \in \mathbb{Z}_{5}[x]
    \implies \forall h \in \mathbb{Z}_{5}[x]\ (h \mid f \implies (h \mid g \iff h \mid x + 1))   % the gcd
f = x^{4} + x^{2} + 1 \in \mathbb{Z}_{2}[x] \implies \forall J \trianglelefteq \mathbb{Z}_{2}[x]\ (f\mathbb{Z}_{2}[x] \subseteq J
    \implies (J \neq \mathbb{Z}_{2}[x] \land \forall K \trianglelefteq \mathbb{Z}_{2}[x]\ (J \subseteq K \implies K = J \lor K = \mathbb{Z}_{2}[x])
    \iff J = (x^{2} + x + 1)\mathbb{Z}_{2}[x]))                                                   % the maximal ideals over (f)
```

**Definitions at the head.** `R = \mathbb{Z}_{7}[x]/(x^{3} + 2) \land a = x^{2} + x + 1 \in R \implies \ldots`
names a ring, an element or a set; the term of a definition is copied
wherever its letter stands. A definition may say its ring, `a = \ldots \in R`
for an element, `K = \{0, 1\} \subseteq \mathbb{Z}_{4}` for a set: then the
letter lives in that ring, and using it in another one is refused. Without
a ring, `f = x^{4} + 5` takes the ring of each place where it stands, and
can be both a polynomial and the modulus of a quotient.

Every statement is decided by a complete computation: each quantifier
goes through all the values of its range, within the work budget
(`--model-steps`); a computation beyond it gives `NOT PROVED`. Every
verdict has a certificate, which `checker` computes again by itself. The
blocks `finite_rings` and `book_finite_rings` of `quaerens/tests/all.tex`, with
their false companions, use every construct.

**Polynomials over Q** (chapter 73 of `main.c`). The same writing serves
for `\mathbb{Q}[x]`, whose divisors and factorizations are found by
factoring:

```latex
f = x^{4} - 5 \in \mathbb{Q}[x] \implies (\deg f \ge 1 \land \forall g, h \in \mathbb{Q}[x]\ (f = g h \implies \deg g = 0 \lor \deg h = 0))   % irreducible
f = x^{4} + x^{2} + 1 \in \mathbb{Q}[x] \implies \exists g, h \in \mathbb{Q}[x]\ (f = g h \land \deg g = 2 \land \deg h = 2)
(f = x^{3} - 1 \in \mathbb{Q}[x] \land g = x^{2} - 1 \in \mathbb{Q}[x]) \implies \forall d \in \mathbb{Q}[x]\ (d \mid f \implies (d \mid g \iff d \mid x - 1))
```

- Polynomials are defined at the head, `f = P \in \mathbb{Q}[x]`, with `P`
  written in `x` with rational numbers, `+`, `-`, products, powers with a
  numerical exponent and fractions with a number in the denominator; at
  most degree 16.
- A letter runs over `\mathbb{Q}[x]` only with a guard, as over
  `\mathbb{Z}_{p}[x]`: `\forall g \in \mathbb{Q}[x]\ (g \mid P \implies
  \ldots)`, `\forall g, h \in \mathbb{Q}[x]\ (P = g h \implies \ldots)`,
  and with `\exists` and `\land`; `P` is a nonzero polynomial written
  without the letters of the quantifier.
- The atoms are `=`, `\neq`, `\mid`, `\nmid` between polynomials and
  `\deg` compared with a number. A quantified letter stands alone, and
  with `=` or `\neq` only beside `0`: a statement about `g` must not
  change when `g` is multiplied by a nonzero constant, because the
  invertible polynomials are the nonzero constants (`\forall g\ (g \mid x + 1
  \implies g = x + 1 \lor \ldots)` is refused, since `2x + 2` divides
  `x + 1`).

How it is decided: each guard polynomial is factored into irreducible
polynomials of `\mathbb{Z}[x]` (the lemma of Gauss), trying every factor
of degree up to half the degree whose coefficients are within the bound of
Mignotte, `|b_j| \le \binom{k}{j} \|f\|_2`; then each quantifier runs
over the monic divisors, the products of the factors. The answer is
`PROVED by the factorization over Q, each irreducible factor checked
within the bound of Mignotte`, or `FALSE` with the divisors that make a
"for every" false; both carry a `rational-polynomials` certificate with
the factorizations, which `checker.c` multiplies back, checks for
irreducibility and uses to compute the statement again (its chapter 48).
A polynomial whose factors would need too many candidates within the bound
(degree 8 or more with large coefficients) gives `NOT PROVED`. The blocks
`rational_polynomials` and `false_rational_polynomials` use every
construct.

### 5.17 Inductive datatypes

Lists, trees, unary numbers and the lemmas proved about them by structural
induction, as in the books on program proofs (Leino, *Program Proofs*,
chapters 4–10). An item declares one or more datatypes, then a prefix of
quantifiers, then functions and lemmas, then the statement, all separated
by `;`:

```latex
\mathbf{datatype}\ \operatorname{Tree} = \operatorname{Leaf} \mid \operatorname{Node}(\operatorname{Tree}, \operatorname{Tree});\
  \forall t \in \operatorname{Tree}\
  \mathbf{function}\ \operatorname{Mirror}(t) = \mathbf{match}\ t\ \mathbf{case}\ \operatorname{Leaf} \mapsto \operatorname{Leaf}\
    \mathbf{case}\ \operatorname{Node}(l, r) \mapsto \operatorname{Node}(\operatorname{Mirror}(r), \operatorname{Mirror}(l))\ \mathbf{end};\
  \operatorname{Mirror}(\operatorname{Mirror}(t)) = t
\mathbf{datatype}\ \operatorname{List} = \operatorname{Nil} \mid \operatorname{Cons}(\mathbb{Z}, \operatorname{List});\
  \forall a, b \in \operatorname{List}\
  \mathbf{function}\ \operatorname{Append}(a, b) = \mathbf{match}\ a\ \mathbf{case}\ \operatorname{Nil} \mapsto b\
    \mathbf{case}\ \operatorname{Cons}(x, r) \mapsto \operatorname{Cons}(x, \operatorname{Append}(r, b))\ \mathbf{end};\
  \mathbf{function}\ \operatorname{Reverse}(a) = \mathbf{match}\ a\ \mathbf{case}\ \operatorname{Nil} \mapsto \operatorname{Nil}\
    \mathbf{case}\ \operatorname{Cons}(x, r) \mapsto \operatorname{Append}(\operatorname{Reverse}(r), \operatorname{Cons}(x, \operatorname{Nil}))\ \mathbf{end};\
  \mathbf{lemma}\ \operatorname{AppendNil}(a)\ \mathbf{ensures}\ \operatorname{Append}(a, \operatorname{Nil}) = a;\
  \mathbf{lemma}\ \operatorname{RevAppend}(a, b)\ \mathbf{ensures}\ \operatorname{Reverse}(\operatorname{Append}(a, b)) = \operatorname{Append}(\operatorname{Reverse}(b), \operatorname{Reverse}(a));\
  \operatorname{Reverse}(\operatorname{Reverse}(a)) = a
```

The grammar:

```
item         := datatype { ';' datatype } ';' prefix [ declaration { ';' declaration } ] [ ';' statement ]
datatype     := \mathbf{datatype}\ name '=' constructor { \mid constructor }
constructor  := name [ '(' field { ',' field } ')' ]
field        := \mathbb{Z} | \mathbb{N}_{0} | the name of this datatype or of an earlier one
prefix       := ( \forall letter { ',' letter } \in set )+
set          := \mathbb{Z} | \mathbb{N}_{0} | \mathbb{N} | the name of a datatype
declaration  := \mathbf{function}\ name '(' letters ')' '=' expression [ \mathbf{decreases}\ letter ]
              | \mathbf{lemma}\ name '(' letters ')' { \mathbf{requires}\ condition | \mathbf{ensures}\ condition }
expression   := numbers, letters, + - \cdot, parentheses, \mathbf{true}, \mathbf{false},
                connectives and comparisons (section 4.2), a constructor with its fields,
                a call \operatorname{F}(E_1, \ldots, E_k),
                \mathbf{if}\ C\ \mathbf{then}\ E_1\ \mathbf{else}\ E_2\ \mathbf{fi},
                \mathbf{match}\ E\ \mathbf{case}\ \operatorname{C}(x, y) \mapsto E_1\ \mathbf{case}\ \ldots\ \mathbf{end}
name         := \operatorname{ letters, digits and ' }
```

- **Letters.** A letter is one Latin letter other than `e`. Every letter
  of the declarations and of the statement is in the prefix, which gives
  its set; the parameters of a function or of a lemma are letters of the
  prefix, and the same letter in two declarations is a different letter in
  each, as in section 5.12. The letters of a case, `\operatorname{Node}(l, r)`,
  are new letters bound by the case, with the sets of the constructor's
  fields; they are not in the prefix and do not repeat a letter that
  already has a meaning there.
- **Values.** Two values of a datatype are equal when they have the same
  constructor and equal fields; two different constructors are never equal.
  Between truth values `\iff` is written, not `=`. A field or a parameter
  in `\mathbb{N}_{0}` (or `\mathbb{N}`) receives only an expression that is
  visibly not negative (positive): numbers, letters of those sets, sums
  and products of them. `\operatorname{At}(r, j - 1)` therefore needs `j`
  in `\mathbb{Z}`, and the function says what it gives below zero.
- **Functions.** `\mathbf{function}\ \operatorname{F}(x, y) = E` defines a
  total function by its body. A function calls itself and the functions
  declared before it. Every `\mathbf{match}` lists each constructor of its
  datatype exactly once (the cases are exhaustive and do not overlap), and
  a recursive function calls itself, always at the same position, on a
  proper part of what it received there: a letter of a case of a
  `\mathbf{match}` on that parameter, or on such a part (structural
  recursion). `\mathbf{decreases}\ x` names that parameter; without it the
  program looks for one. A definition that fails these checks would prove
  anything (`\operatorname{F}(t) = \operatorname{F}(t) + 1` gives `0 = 1`):
  the item is refused, `UNSUPPORTED`, with the reason, and the definition
  is never used. A datatype must have a finite value.
- **Lemmas.** `\mathbf{lemma}\ \operatorname{L}(x, y)\ \mathbf{requires}\ P\ \mathbf{ensures}\ Q`
  states `\forall x, y\ (P \implies Q)`. The lemmas are proved in order,
  each may use the ones before it (and itself, as induction hypothesis),
  and the statement may use them all. An item without a statement asserts
  its lemmas.
- **How it is decided.** First every lemma and the statement are evaluated
  on all small values of their letters (values of the datatypes up to size
  nine, where a constructor counts one and an integer field one to three by
  its distance from zero; integer letters in a small window): a value where
  one is false gives `FALSE`, with the witness. Otherwise each is proved by
  structural induction on a letter chosen as Boyer and Moore do (the
  argument the definitions recurse on), with one case per constructor and
  one induction hypothesis per recursive field; the definitions are
  unfolded, the conditions of the `\mathbf{if}` are split into cases, the
  calls that remain become integer letters, and each case is proved by the
  arithmetic of the rest of the program. The verdict `PROVED` requires
  that `checker` accepts the certificate, which carries the tree of the
  proof and recomputes by itself the checks of the definitions, the
  unfolding and the arithmetic of every case; for `FALSE` it evaluates the
  statement at the witness.

**Agreement with section 5.12.** The declarations are those of the
programs of Quaerens CS: the same prefix, the same `;`, the same
`\mathbf{function}`, `\mathbf{lemma}`, `\mathbf{requires}`,
`\mathbf{ensures}`, `\mathbf{decreases}` and
`\mathbf{if}\ \ldots\ \mathbf{fi}`. `\mathbf{datatype}` and
`\mathbf{match}` are new. Here the item is a statement of Quaerens Math,
not a triple, so:

- a lemma has no body and is never an axiom: it is proved, and used only
  after its proof;
- a function has no contract, only its body;
- a function calls itself and the earlier ones only, so there is no mutual
  recursion;
- `\mathbf{decreases}` names one parameter of a datatype, ordered by "is a
  proper part of", where section 5.12 compares integer measures.

```
   1. PROVED by structural induction, with the definitions checked to be well founded; certificate checked
   3. FALSE: counterexample $t = \operatorname{Node}(\operatorname{Leaf}, \operatorname{Node}(\operatorname{Leaf}, \operatorname{Node}(\operatorname{Leaf}, \operatorname{Leaf})))$ (the statement is false there); certificate checked
   4. UNSUPPORTED: refused definition: the recursion of F does not call it on a part of an argument: it is not structural
```

The blocks `datatypes`, `false_datatypes`, `refused_datatypes`,
`book_datatypes`, `book_false_datatypes` and `beyond_datatypes` of
`quaerens/tests/all.tex` use every construct.

### 5.18 Cardinality, counting and constructions of maps and orders

The new certified calculi are tried on their own typed fragments before the
older general rules. The names of sets, maps, relations, bound letters and
numeric coefficients are input data; no rule depends on an exercise number
or a file name. Examples:

```latex
(|A| = \infty \land |B| < \infty \land B \ne \emptyset) \implies A \times B \sim A
|\mathcal{P}(A)| < \infty \iff |A| < \infty
|A| = \infty \implies \{Y \subseteq A \mid |Y| < \infty\} \sim A
\forall a,b,c,d \in \mathbb{N}\ (ad=bc \implies \frac{3a-7b}{\gcd(a,b)}=\frac{3c-7d}{\gcd(c,d)})
```

- **Cardinality (28x, checker 27).** Here `|A| = \infty` means that `A`
  is not finite, not that all infinite sets have the same size. `\sim`
  denotes a bijection. The supported terms are named sets, the empty set,
  unions, intersections, differences, Cartesian products, power sets,
  function spaces, finite and cofinite subsets, images and fibers of a
  declared map, and `\mathbb{N}` in cardinal comparisons. The abstraction
  distinguishes empty, singleton, larger finite and infinite Boolean
  regions, including every possible relative order of the infinite sizes.
  Unknown comparisons are not assumed false. Quantification over subsets is
  supported when the body depends on their size relative to their parent,
  the small finite sizes and the countable size. It also recognizes the
  construction of partitions into nonempty, disjoint, equinumerous blocks
  with explicit coverage and a finite or infinite number of blocks.
  All map declarations used by this calculus occur in the positive outer
  hypotheses. Finite/cofinite comprehension binders use fresh uppercase
  names. A bounded abstraction can be inconclusive; it is not a model finder
  for arbitrary cardinal expressions.
- **Foundations.** The cardinality calculus first tries ZF. Where a statement
  using `\infty` needs choice, it may instead return a proof explicitly
  labeled *in ZFC (axiom of choice)*, with `theory zfc` in the certificate
  and the additional axiom stated in the written proof. This is a theorem
  in ZFC, not a proof from ZF alone. In particular, equipotence of an arbitrary
  infinite set with its finite subsets, removal of finite subsets, and
  multiplication of infinite cardinals are not used silently in ZF. Other
  proof rules retain their previous foundational assumptions.
- **Finite indexed counts (28y, checker 28).** For a family `A_i`, `i=1,...,n`,
  give the natural bound, the finiteness of every member, and (for the sum of
  individual sizes) the pairwise disjointness. The calculus normalizes union
  cardinalities, sums of sizes and the alternating sum over nonempty index
  subsets. For maps `A -> B` give both sizes `m,n` in `\mathbb{N}`; the number
  of surjections is the alternating binomial sum, in either missing-value
  or retained-value form. Integer linear combinations of these counts are
  allowed. The checker uses membership multiplicity and the binomial theorem,
  not enumeration at selected parameter values.
- **Universal relations (28z, checker 29).** Universally quantified
  propositions with up to three element variables, equality and membership
  in a declared binary relation can be combined by the logical connectives.
  Types may be inferred for the untyped quantifiers on that relation. The
  checker verifies all equality patterns and restrictions of the relation
  to those elements; every counterexample to such a universal conclusion
  would restrict to one of these patterns. The constructors recognize finite
  disagreement, bounded disagreement, eventual equality of sequences, and
  conjugacy of endomaps by a bijection. They supply the corresponding
  universal laws, not an assumed equivalence for every relation. A quotient
  map or the injection from equivalence relations to the double power set
  is constructed after reflexivity, symmetry and transitivity are established.
  Least and greatest elements of a nonempty finite subset follow from a
  total preorder, by finite induction.
- **Arithmetic maps (28aa, checker 30).** Definitions on positive integers
  or positive rationals support divisor sets and their sizes, sets of
  distinct prime divisors and their sizes, homogeneous linear forms of a
  primitive numerator/denominator pair, and maps on pairs of positive
  integers of the form `b^{u-1}(bv-r)` for integer `b>=2`, `0<r<b`. The
  requested propositions may combine injectivity and surjectivity by
  logical connectives. In the last family injectivity follows from unique
  extraction of the maximal power of `b`; surjectivity onto all positive
  integers is obtained only if the single nonzero residue covers them all.
  The linear forms use explicit integer coefficients and the normalization
  by `\gcd`. This is not a general symbolic GCD or prime-number solver.
- **Induced orders (28ab, checker 31).** Relations on positive integers
  obtained by reachability under positive powers, or equality plus strict
  inclusion of prime supports, and relations on complex numbers obtained by
  equality plus strict comparison of a positive diagonal quadratic form,
  have certified universal laws. Negations of universal laws need exact
  witness values. Global least/greatest-element claims use separate proofs
  about prime factorization and positivity, not finite search alone.
- **Lexicographic products (28ac, checker 32).** Given binary relations on
  two arbitrary sets, the relation on their product must be the
  lexicographic combination: first strict comparison, or equality of the
  first coordinate followed by comparison of the second. Both factors must
  have the stated least-element property for every nonempty subset. A least
  element of any nonempty subset of the product is constructed by taking
  the least first-coordinate projection, then the least element of its
  nonempty fiber. The two factors may be distinct, or the same set and
  relation. There is no assumption of a well-order merely from a relation's
  name.

The certificates of these calculi describe normalized mathematical terms,
logical propositions and construction hypotheses; the standalone checker
checks the mathematical rules on that representation. As for the other
certificate formats, translation of the original LaTeX into the normalized
representation is an engine responsibility. The new rules prove statements
in these fragments, and may leave false or unsupported statements undecided.
They do not make arbitrary cardinal arithmetic, unrestricted quantification
on functions, arbitrary symbolic factorization or general well-order
proofs decidable.

### 5.19 Arbitrary real sequences and epsilon-N statements

Declare an arbitrary sequence by `\forall a \in \mathbb{R}^{\mathbb{N}}`,
or equivalently `\forall a\colon\mathbb{N}\to\mathbb{R}`. Its values are
not specified by a formula: the quantifier ranges over all functions from
the natural numbers to the reals. `\mathbb{N}_0` can be used instead of
`\mathbb{N}`; all sequences in this fragment must use the same domain.
Several sequence letters and real parameters can be declared together
using commas. A compound body must be enclosed in parentheses.

For example, the uniqueness of a finite real limit is the statement:

```latex
\forall a\in\mathbb{R}^{\mathbb{N}}\ \forall L,M\in\mathbb{R}\
\left(
  \left(\forall\varepsilon\in\mathbb{R}^{+}\ \exists N\in\mathbb{N}\
  \forall n\in\mathbb{N}\ (n\ge N\implies |a_n-L|<\varepsilon)\right)
  \land
  \left(\forall\delta\in\mathbb{R}^{+}\ \exists K\in\mathbb{N}\
  \forall j\in\mathbb{N}\ (j\ge K\implies |a_j-M|<\delta)\right)
  \implies L=M
\right)
```

The epsilon, threshold and index are locally bound. They must be distinct
and must not shadow the declared sequence or scalar names. The index must
range over the declared sequence domain, and the threshold may range over
`\mathbb{N}` or `\mathbb{N}_0`. The equivalent forms `n>N`, `N\le n`,
`|E|\le\varepsilon`, and `\forall\varepsilon\in\mathbb{R}\
(\varepsilon>0\implies\ldots)` are accepted. `a(n)` and `a_n` both denote
the value at the bound index. The abbreviated predicate
`\lim_{n\to\infty} a_n=L` is also accepted; `+\infty` is equivalent.
Here infinity is the direction of the index, not a permitted limit value.

The general fragment is a conjunction of limit predicates and real scalar
equalities, optionally implied by a conjunction of such hypotheses, all
under universal declarations. The expression in a limit predicate must
be affine in the sequence values at the same index and the real parameters,
with exact rational coefficients. For instance:

```latex
\forall a,b\in\mathbb{R}^{\mathbb{N}}\ \forall A,B\in\mathbb{R}\
(\lim_{n\to\infty}a_n=A\land\lim_{n\to\infty}b_n=B
\implies\lim_{n\to\infty}(3a_n-\frac{2}{5}b_n+7)=3A-\frac{2}{5}B+7)
```

The engine (chapter 56) uses exact elimination to express the conclusion
as a linear combination of the hypotheses' zero-limit errors. A proof
chooses a common tolerance and the maximum of the corresponding thresholds,
then applies the triangle inequality. If the combination is a scalar,
its convergence to zero implies that it is zero. Inconsistent premises
are detected by a combination equal to 1. For a conclusion outside the
span of consistent premises the engine can construct a counterexample
using rational parameters and constant sequences. The independent
`sequence-limits` certificate (checker chapter 33) verifies these
combinations or witnesses on the normalized, typed statement; translation
from the input LaTeX remains the engine's responsibility.

The method decides this affine fragment within the explicit limits of 16
universally declared letters and 16 premises/conclusions each, and reduced
rational coefficients bounded in absolute numerator and denominator by
2^50. This is not a general quantifier-elimination procedure for analysis.
The affine rule remains available; chapter 56a extends it as follows.

**Finite-limit algebra and comparison (56a).** A limit conclusion can
contain sums, differences, products, quotients and positive integer powers
of order at most 8, composed from affine forms. Real parameters can occur
as factors. The proposed limit is a scalar rational expression. Hypotheses
of convergence and scalar equality remain affine. For example:

```latex
\forall a,b\in\mathbb{R}^{\mathbb{N}}\ \forall A,B\in\mathbb{R}\
(\lim_{n\to\infty}a_n=A\land\lim_{n\to\infty}b_n=B
\implies\lim_{n\to\infty}(a_nb_n)=AB)
```

```latex
\forall a,b\in\mathbb{R}^{\mathbb{N}}\ \forall A,B\in\mathbb{R}\
(\lim_{n\to\infty}a_n=A\land\lim_{n\to\infty}b_n=B\land B\ne0
\implies\lim_{n\to\infty}\frac{a_n}{b_n}=\frac{A}{B})
```

For division, every divisor must have a finite, provably nonzero limit.
The rule uses exact scalar conditions such as `B\ne0`, `B>0`, `B<0`,
and combinations implying a nonzero constant or product. It proves that
the quotient is defined eventually, not that it is defined at every
initial index. A missing nonzero condition is never silently supplied;
even a factor that would cancel is checked before cancellation. A divisor
converging to zero is outside this quotient rule.

The squeeze theorem allows affine order hypotheses, either for every
index or eventually. For example:

```latex
\forall a,b,c\in\mathbb{R}^{\mathbb{N}}\ \forall L\in\mathbb{R}\
(\lim_{n\to\infty}a_n=L\land\lim_{n\to\infty}c_n=L
\land(\exists N\in\mathbb{N}\ \forall n\in\mathbb{N}\
(n\ge N\implies a_n\le b_n\le c_n))
\implies\lim_{n\to\infty}b_n=L)
```

The two inequalities can have separate thresholds, can be strict, and
can use rational affine forms. Bounds of the form `|a_n-L|\le b_n`
are split into two inequalities; if `b_n` tends to zero, `a_n` tends to
`L`. More generally, if two eventually nonnegative affine forms have a
positive rational weighted sum tending to zero, each tends to zero.
The resulting zero-limit forms are added to the linear system and may
be used in further comparisons and algebraic conclusions. The proof
uses the maximum of the thresholds and explicit epsilon-N bounds for
products, reciprocals and comparisons. The normalized problem and the
dependencies between deduction steps are available in `--graph-json`.

The independent `sequence-algebra` certificate (checker chapter 33a)
verifies the weighted comparisons, exact affine combinations, nonzero
conditions and scalar polynomial identities; its counterexamples are
exact rational constant sequences and parameters satisfying all the
hypotheses and violating a defined conclusion. As for `sequence-limits`,
translation from the input LaTeX into the normalized statement is the
engine's responsibility. The new method is bounded by 192 expression
nodes, 16 variables, 16 hypotheses or conclusions, the affine rational
bounds and a budget of 200,000 units for symbolic algebra. It is not a
complete decision procedure: nonlinear convergence hypotheses, arbitrary
proofs of nonvanishing, monotone convergence, the completeness of the real
numbers and unrestricted nested formulas remain outside this fragment
(shifted indices and Cauchy conditions in a conclusion are read by 56c,
below).
The following extension treats a class of nonlinear hypotheses and infinite
limits. Unsupported syntax or exhausted exact arithmetic must not yield a proof.

**Extended limits and nonlinear hypotheses (56a-1a, 56b).** For scalar
parameters, `B^2>0` and `AB\ne0` normalize to equivalent nonzero
conditions. The new rules of 56b use exact rational finite limit values
and `+\infty` or `-\infty`. They support arithmetic expressions,
positive integer powers up to eight, direct and inverse limit laws,
nonlinear limit hypotheses such as `\lim_{n\to\infty}a_n^2=0`,
and strict or non-strict eventual comparisons. Examples:

```latex
\forall a,b\in\mathbb{R}^{\mathbb{N}}\ (\lim_{n\to\infty}a_n=2\land\lim_{n\to\infty}(a_nb_n)=6\implies\lim_{n\to\infty}b_n=3)
\forall a\in\mathbb{R}^{\mathbb{N}}\ (\lim_{n\to\infty}a_n=+\infty\implies\lim_{n\to\infty}\frac{a_n^2+1}{2a_n^2-3}=\frac{1}{2})
\forall a\in\mathbb{R}^{\mathbb{N}}\ (\lim_{n\to\infty}a_n=0\land(\forall n\in\mathbb{N}\ (a_n\ne0))\implies\lim_{n\to\infty}\frac{a_n+a_n^2}{a_n}=1)
```

All three are proved. The rational expression rule expands in one sequence
or its difference from its finite limit, checking every original divisor.
It compares degrees at infinity or orders at the finite limit. If a divisor
vanishes at the finite center, the original expression must be defined on a
punctured tail. A denominator tending to zero needs a strict eventual sign
for signed divergence. Arbitrary `0/0`, `infinity/infinity`, `0*infinity`
and `infinity-infinity` are not limit laws. Without enough information the
verdict stays `NOT PROVED`. The independent `sequence-extended` certificate
(checker chapter 35) recomputes the exact closure of limit, sign and domain
facts, with a work budget of 300,000 units, at most 192 expression nodes
and polynomial degree at most sixteen. This is not a decision procedure
for arbitrary nonlinear constraints, transcendental forms or relative
rates of independent sequences. Arbitrary symbolic nonlinear limit values
are not all supported. The input translation remains the engine's responsibility.

**Composite indices, bounds, limits that exist, periodic models (56c).**
In a conclusion, a sequence can be read at a composite index `c n + d`,
with integers `c \ge 1` and `d \ge 0`, written inside braces or
parentheses: `a_{2n}`, `a_{2n+1}`, `a_{n+1}`, `a_{3k+2}`, `f(2n)`. The
hypotheses keep the common index (`a_{2n}` in a hypothesis is outside the
language), and so does a composite index that could be smaller than its
letter, such as `a_{n-1}`. The epsilon form of a conclusion may bind two
index letters, with a threshold guard on both of them in either order
(the product filter: `m, n \ge N` together). This is the Cauchy condition:

```latex
\forall a\in\mathbb{R}^{\mathbb{N}}\ \forall L\in\mathbb{R}\
(\lim_{n\to\infty}a_n=L\implies(\forall e\in\mathbb{R}^{+}\
\exists N\in\mathbb{N}\ \forall m,n\in\mathbb{N}\
((m\ge N\land n\ge N)\implies |a_m-a_n|<e)))
```

```latex
\forall a\in\mathbb{R}^{\mathbb{N}}\ \forall L\in\mathbb{R}\
(\lim_{n\to\infty}a_n=L\implies\lim_{n\to\infty}a_{2n}=L)
```

Both are proved: a form that tends to zero at the index `k` tends to zero
at `c k + d`, with the same thresholds, because `c k + d \ge k`. Two more
conclusions are read. `\exists M\in\mathbb{R}\ \forall n\in\mathbb{N}\
(|E|\le M)` says that `E` is bounded; also `E\le M` (bounded above),
`E\ge M` or `M\le E` (bounded below), `M\ge|E|`, `-M<E<M`, strict or
not, with `M\in\mathbb{R}` or `\mathbb{R}^{+}`. It is proved when `E`
converges and has no division (it is then a real number at every index:
the tail stays near the limit, and the terms before the threshold are
finitely many). `\exists L\in\mathbb{R}\ (\lim_{n\to\infty}E=L)` says
that the limit exists, and is proved by computing it. For example:

```latex
\forall a\in\mathbb{R}^{\mathbb{N}}\ \forall L\in\mathbb{R}\
(\lim_{n\to\infty}a_n=L\implies \exists M\in\mathbb{R}\
\forall n\in\mathbb{N}\ (|a_n|\le M))
```

A false statement of this language that constant sequences do not refute
is refuted, when possible, by a periodic model: every sequence is, on the
even and on the odd indices, a polynomial of degree at most one in the
index (`1` and `-1` alternating, `k`, `-k`), every real letter a small
rational. The hypotheses must hold at every index, in their strongest
reading; the conclusion fails along a path `m = \alpha t + \beta`,
`n = \gamma t + \delta`. So "a bounded sequence converges" is false:

```latex
\forall a\in\mathbb{R}^{\mathbb{N}}\ \forall M\in\mathbb{R}\
((\forall n\in\mathbb{N}\ (|a_n|\le M))\implies
\exists L\in\mathbb{R}\ (\lim_{n\to\infty}a_n=L))
```

`FALSE: counterexample a(k) = 1 for even k and -1 for odd k, M = 1`. The
`sequence-algebra` certificate declares the composite-index columns
(`terms`), the new conclusions (`converges`, `bounded abs|upper|lower`) and
the model (`model`, `piece`, `scalars`, `refutes`); checker 33b recomputes
the copies of the known forms, the bound lemma and the model. The converse
of the Cauchy condition and the convergence of a bounded monotone sequence
are available through the explicitly typed fact language of section 5.19a.
The older epsilon parser does not automatically translate all such hypotheses.

### 5.19a Certified real-analysis facts and their composition

The formal predicates below are abbreviations for mathematical definitions,
not unproved assertions. They can occur as hypotheses or conclusions of a
universally quantified implication. Chapter 250 composes the applicable
inference rules and emits a `real-analysis` certificate. The independent
checker reads the original LaTeX, validates every declaration and checks the
referenced proof steps. It does not trust a list of predicate names supplied
by the engine.

For standalone verification of a particular request, pass the exact
embedded LaTeX as `checker --expect SOURCE true CERTIFICATE`. A certificate
for a different statement or a different result is rejected.

Declare real scalars with `\forall a,b\in\mathbb{R}`, real sequences with
`\forall s\in\mathbb{R}^{\mathbb{N}}` (also `\mathbb{N}_0`), real functions
with `\forall f,g\colon\mathbb{R}\to\mathbb{R}`, families with
`\forall F\colon\mathbb{N}\times\mathbb{R}\to\mathbb{R}`, and subsets with
`\forall S\subseteq\mathbb{R}`. Names are single Latin letters. Every
object must be declared once. The body is a conjunction, or an implication
between conjunctions, with optional parentheses. There are no implicit
function or sequence declarations.

| Predicate | Exact meaning |
|---|---|
| `Bounded(s)` | There is a real `M` with `|s_n| <= M` at every index in the sequence's declared domain. |
| `BoundedAbove(s)`, `BoundedBelow(s)` | A finite real upper or lower bound exists. For a real set `S`, all its elements have that bound. |
| `Nondecreasing(s)`, `Nonincreasing(s)` | `s_n <= s_{n+1}`, or the reverse, at every index. |
| `Cauchy(s)` | For every positive real epsilon a natural threshold exists after which every two terms differ by less than epsilon. |
| `Convergent(s)` | There exists a finite real limit of the sequence. |
| `ConvergentSubsequence(s)` | A strictly increasing sequence of indices selects a subsequence with a finite real limit. It does not assert convergence of the original sequence. |
| `Nonempty(S)` | The real set has an element. |
| `SupremumExists(S)`, `InfimumExists(S)` | A finite real least upper bound or greatest lower bound exists. |
| `Continuous(f,I)` | `f` is continuous at every point of `I` relative to `I`, including any endpoints in `I`. |
| `Bounded(f,I)` | The absolute values of `f` on `I` have a finite common real bound. |
| `AttainsMinimum(f,I)`, `AttainsMaximum(f,I)` | A point of `I` attains the stated extremum over all of `I`. |
| `UniformlyContinuous(f,I)` | The epsilon-delta condition holds with one delta for every pair of points in `I`. |
| `RiemannIntegrable(f,I)` | `I` is a nonempty finite closed interval and the proper Riemann integral of `f` on it exists and is finite. |
| `Nondecreasing(f,I)`, `Nonincreasing(f,I)` | The usual order comparison holds for every ordered pair of points of `I`. |
| `Differentiable(f,(a,b))` | An ordinary finite real derivative exists at every point of the open interval. |
| `IntermediateValues(f,[a,b])` | Every value between `f(a)` and `f(b)` is attained on `[a,b]`. |
| `BracketsZero(f,[a,b])` | `f(a) f(b) <= 0`. |
| `HasZero(f,I)` | Some point of `I` has function value zero. |
| `MeanValueProperty(f,[a,b])` | There is `c` strictly between `a` and `b` at which the derivative exists and `f'(c)(b-a)=f(b)-f(a)`. |
| `EqualEndpoints(f,[a,b])` | `f(a)=f(b)`. |
| `StationaryPoint(f,[a,b])` | There is `c` strictly between `a` and `b` at which `f'(c)=0`. |
| `PointwiseLimit(F,f,I)` | For every `x` in `I`, the finite limit of `F(n,x)` as `n` tends to infinity equals `f(x)`. |
| `Dominated(F,g,I)` | `|F(n,x)| <= g(x)` for every declared natural index and every `x` in `I`. |
| `TermwiseRiemannIntegrable(F,I)` | Every function `x -> F(n,x)` is properly Riemann-integrable on the nonempty finite closed interval `I`. |
| `Nonnegative(F,I)` | `F(n,x) >= 0` for every index and every point of `I`. |
| `Nondecreasing(F,I)` | `F(n,x) <= F(n+1,x)` for every index and every point of `I`. This is monotonicity in the sequence index. |
| `IntegralLimit(F,f,[a,b])` | The finite limit of the proper integrals of `F(n,x)` over `[a,b]` equals the proper integral of `f(x)` over the same interval. |

Write each predicate as `\operatorname{Predicate}(...)`. Finite interval
endpoints are declared real scalar letters or signed integers of arbitrary
written length. Opening and closing brackets are preserved. For symbolic
endpoints, the needed `a\le b` or `a<b` must be a hypothesis; known literal
integer endpoints are compared exactly. There is no finite sampling argument
for any of these results.

Examples:

```latex
\forall s\in\mathbb{R}^{\mathbb{N}}\
(\operatorname{BoundedAbove}(s)\land\operatorname{Nondecreasing}(s)
\implies\operatorname{Convergent}(s)\land\operatorname{Cauchy}(s))

\forall f\colon\mathbb{R}\to\mathbb{R}\ \forall a,b\in\mathbb{R}\
(a<b\land\operatorname{Continuous}(f,[a,b])
\land\operatorname{Differentiable}(f,(a,b))
\land\operatorname{EqualEndpoints}(f,[a,b])
\implies\operatorname{StationaryPoint}(f,[a,b]))
```

The inference rules cover the supremum property and its dual, Cauchy
completeness, bounded monotone convergence, Bolzano-Weierstrass,
Weierstrass extrema, Heine-Cantor, intermediate values and zeros, mean value
and Rolle, integrability of continuous and monotone functions, and two
sufficient criteria for passing a limit through a proper integral. A
bounded sequence alone is never inferred to converge. Differentiability
inside an interval never supplies endpoint continuity. An open interval
never silently becomes compact.

For dominated convergence, the family must be termwise Riemann-integrable,
its limit and its dominating function must also be Riemann-integrable, and
the pointwise and domination facts must concern the same interval. The
monotone alternative additionally requires nonnegative terms increasing in
`n` and a Riemann-integrable finite limit. These assumptions allow the
Lebesgue convergence theorems to conclude an identity between the existing
Riemann integrals. Pointwise convergence alone supplies no interchange.

This fragment is a theorem-composition interface. It does not automatically
recognize every equivalent epsilon formula, infer `Continuous` from an
arbitrary expression, compute the numerical value of an unknown limit, or
claim a decision procedure for all of real analysis. The earlier explicit
sequence and function languages retain their existing methods. Unsupported
facts and missing hypotheses produce `NOT PROVED` or `UNSUPPORTED`.
Proof storage and saturation grow with the input and are charged to the
shared search work budget; a stopped derivation yields no conclusion.


**Convergence and finite tails of arbitrary real series (chapter 250b).**
Declare the real sequences on \(\mathbb N\) or \(\mathbb N_0\) using the
same prefix. Enclose the entire body of the theorem in parentheses.
Write convergence as \(\sum_{j=b}^{\infty}a_j\in\mathbb R\) and absolute
convergence as \(\sum_{j=b}^{\infty}|a_j|\in\mathbb R\). The signed or
absolute term is read with the same bound index \(j\). The literal
natural number \(b\) must belong to the sequence's declared domain.

The Cauchy condition can also be written explicitly. This example
transfers it to the partial sums from index zero.

```latex
\forall a\in\mathbb{R}^{\mathbb{N}_0}(
(\forall\varepsilon\in\mathbb{R}^{+}\ \exists N\in\mathbb{N}\
 \forall m,n\in\mathbb{N}_0(N\le m\land m\le n\implies
 \left|\sum_{k=m}^{n}a_k\right|<\varepsilon))
 \implies\sum_{j=0}^{\infty}a_j\in\mathbb{R})
```

The two comparison guards may be written in either order. The
universal indices \(m,n\) range over a declared natural set in the
sequence's domain. The finite sum uses inclusive endpoints \(m,n\).
The tolerance precedes the threshold, which precedes both endpoints.
The reader also accepts an absolute summand, with the corresponding
inner bars in the finite sum.

A pointwise hypothesis is \(\forall j\in\mathbb N\
(|a_j|\le b_j)\) or \(\forall j\in\mathbb N\ (|a_j|\le |b_j|)\).
An explicit guard \(j\ge B\implies\) may introduce a literal natural
starting threshold. The proof takes the maximum of this threshold and
the Cauchy threshold of the majorant. The comparison supplies the
nonnegativity needed for the finite majorant sum. The following
theorem also derives ordinary convergence through the finite
triangle inequality.

```latex
\forall a,b\in\mathbb{R}^{\mathbb{N}}(
(\forall j\in\mathbb{N}(j\ge3\implies |a_j|\le|b_j|))
\land(\sum_{k=1}^{\infty}|b_k|\in\mathbb{R})
\implies\sum_{j=2}^{\infty}a_j\in\mathbb{R})
```

The `real-analysis` certificate checks separate steps for passage
between convergence and Cauchy tails, absolute and ordinary tails,
and bounded comparison. For partial sums \(S_n\), \(S_n-S_m\) is
the tail from \(m+1\) through \(n\). This identity and completeness
of \(\mathbb R\) justify the Cauchy criterion. The checker reads the
original LaTeX with the sequence domains, prefix and tail scopes.

### 5.20 Arbitrary real functions, limits and derivatives (epsilon-delta)

Declare an arbitrary real function by `\forall f \colon \mathbb{R} \to \mathbb{R}`,
`\forall f \in \mathbb{R}^{\mathbb{R}}`, or as a premise
`f \colon \mathbb{R} \to \mathbb{R} \implies \ldots`. Several functions may
be declared together (`\forall f, g \colon \mathbb{R} \to \mathbb{R}`).
Functions in a local proof (chapter 57) may also share an explicit real
interval domain — open, closed, half-open, half-line, singleton or empty
(`[0, 1]`, `(0, 1)`, `[a, b]`, `[0, +\infty)`, `(-\infty, 0]`, `[0, 0]`,
`\emptyset`). Parametric endpoints may depend on earlier real parameters and
require scalar hypotheses that certify center membership and available sides;
function values are not allowed inside domain endpoints.

**Limits, one-sided limits, continuity and derivatives at a point.** A finite
limit at a point can be written in explicit `\varepsilon`-`\delta` form or
with the abbreviations `\lim_{x \to c} f(x) = L`, `\lim_{x \to c^{+}} f(x) = L`,
and `\lim_{x \to c^{-}} f(x) = L`:

```latex
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c, L, M \in \mathbb{R}\ ((\forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (0 < |x - c| \land |x - c| < \delta \implies |f(x) - L| < \varepsilon)) \land (\forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (0 < |x - c| \land |x - c| < \delta \implies |f(x) - M| < \varepsilon)) \implies L = M)
\forall f, g \colon \mathbb{R} \to \mathbb{R}\ \forall c, L, M \in \mathbb{R}\ ((\lim_{x \to c} f(x) = L) \land (\lim_{x \to c} g(x) = M) \implies \lim_{x \to c} (f(x) + g(x)) = L + M)
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c, L \in \mathbb{R}\ ((\lim_{x \to c} f(x) = L) \land (L > 0) \implies \exists r \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (0 < |x - c| \land |x - c| < r \implies f(x) > 0))
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c \in \mathbb{R}\ ((\lim_{x \to c} f(x) = f(c)) \implies \forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (|x - c| < \delta \implies |f(x) - f(c)| < \varepsilon))
\forall f \colon [0, 1] \to \mathbb{R}\ \forall L, M \in \mathbb{R}\ ((\lim_{x \to 0^{+}} f(x) = L) \land (\lim_{x \to 0^{+}} f(x) = M) \implies L = M)
```

All five are `PROVED` with a checked `function-germs` certificate (checker
chapter 37). Omitting `0 < |x - c|` includes the center `c`; the reader
preserves this distinction. The limit notation requires `c` to be an
accumulation point on the relevant side, whereas an explicit `\varepsilon`-`\delta`
formula over an empty punctured neighborhood (such as `[0, 0]` or `\emptyset`)
holds vacuously and does not imply uniqueness of the limit. The engine keeps
the point value `f(c)`, the nearby value `f(c + h)` and the difference
quotient `\frac{f(c + h) - f(c)}{h}` (`h \neq 0`) distinct: a limit never
determines `f(c)`, and cancelling `0/h` or `f(c) - f(c)` never makes an
undefined value defined.

The derivative `D` of `f` at `c` is written as the `\varepsilon`-`\delta`
limit of the difference quotient:

```latex
\forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ \left(0 < |h| \land |h| < \delta \implies \left|\frac{f(c + h) - f(c)}{h} - D\right| < \varepsilon\right)
```

A derivative function `d` on an open interval `(a, b)` is given by
quantifying `\forall x \in (a, b)` in front of that condition with `d(x)` in
place of `D`.

The local rules prove uniqueness of limits, linear combinations, affine
shifts, one-sided limits, continuity, preservation of non-strict local order
at the limit, and permanence of strict sign on a punctured neighborhood (and
including the center when `f(c) > 0` is also given). The calculus is bounded
by 16 primitive objects, 16 monomial columns of total degree at most 4, 96
facts and 16 conclusions.

**Products and eventual bounds (chapters 57 and 59r).** For functions
declared on `\mathbb{R}`, the same calculus can combine finite limits
through products, nonnegative integer powers and polynomial combinations.
It also derives local comparisons when the difference between the two
sides has a strictly positive limit. For example,

```latex
\forall f,g\colon\mathbb{R}\to\mathbb{R}\ \forall c,L,M\in\mathbb{R}\
((\lim_{x\to c}f(x)=L)\land(\lim_{x\to c}g(x)=M)\implies
\exists r\in\mathbb{R}^{+}\ \forall x\in\mathbb{R}\
(0<|x-c|\land |x-c|<r\implies f(x)g(x)<LM+1))
```

In a product step the two previous errors have the form `A-a` and `B-b`.
A radius for tolerance `1` on `A-a` bounds `|A|` by `|a|+1`. The product
step uses the minimum of that radius and the radii for tolerances
`epsilon/(2(|b|+1))` and `epsilon/(2(|a|+1))` on the two errors. The
checker verifies the exact polynomial identity for `AB-ab` and both
premises on each used side. Local order uses half the positive limit of
the difference as its tolerance. A bound that includes the center also
requires the point comparison there. Only division by nonzero rational
constants is covered by this polynomial fragment.

New proofs in this fragment use `certificate normal-form` with family
`function-germs-latex-v1`. The byte-counted `source-bytes` field holds the
original LaTeX. The checker independently reads its universal prefix,
hypotheses and goals and binds each clause to the verified germ proof.
`checker --expect SOURCE true CERTIFICATE` requests that exact embedded
source and result. If the certificate came from a display item, its source
can include the `\displaystyle` command in the item. The older typed
radius-witness format remains available for its existing fragment.

**Counterexamples with piecewise affine functions (57c).** When a statement
in this fragment fails, the engine searches for exact rational models where
each function has separate affine formulas on `t < 0` and `t > 0` and an
independent value at `t = 0`, restricted to the declared interval. Every
limit and sign is verified with exact Laurent polynomials, never by point
sampling, and certified by `function-model` in chapter 37 of `checker.c`:

```latex
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c, L \in \mathbb{R}\ ((\lim_{x \to c} f(x) = L) \implies L = f(c))   % FALSE: f(t) = 0 for t \neq 0, f(0) = 1
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c, D \in \mathbb{R}\ ((\exists r \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (0 < x - c \land x - c < r \implies f(x) \le f(c))) \land (\forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ (0 < |h| \land |h| < \delta \implies |\frac{f(c + h) - f(c)}{h} - D| < \varepsilon)) \implies D = 0)   % FALSE: f(t) = -t, c = 0, D = -1
```

**Fermat, Rolle and Lagrange by composition (chapter 58, checker chapter 38).**
Chapter 58 composes local `\varepsilon`-`\delta` proofs with universal
function definitions on `\mathbb{R}`, derivative definitions on `(a, b)`,
polynomial identities and exhaustive case splitting over attained extrema on
`[a, b]`. Every statement below is copied from `arbitrary_function_cases` in
`quaerens/tests/all.tex` and is `PROVED` with a checked certificate (`function-germs`
for Fermat, `function-cases` for Rolle and Lagrange):

- **Fermat** (interior local maximum and differentiability at `c`):

```latex
\forall f \colon \mathbb{R} \to \mathbb{R}\ \forall c, D \in \mathbb{R}\ ((\exists r \in \mathbb{R}^{+}\ \forall x \in \mathbb{R}\ (|x - c| < r \implies f(x) \le f(c))) \land (\forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ (0 < |h| \land |h| < \delta \implies |\frac{f(c + h) - f(c)}{h} - D| < \varepsilon)) \implies D = 0)
```

- **Rolle** (`a < b`, equal endpoints, derivative `e` on `(a, b)`, and
  attained minimum and maximum on `[a, b]`):

```latex
\forall g, e \colon \mathbb{R} \to \mathbb{R}\ \forall a, b \in \mathbb{R}\ (a < b \land g(a) = g(b) \land (\forall x \in (a, b)\ \forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ (0 < |h| \land |h| < \delta \implies |\frac{g(x + h) - g(x)}{h} - e(x)| < \varepsilon)) \land (\exists p, q \in [a, b]\ \forall x \in [a, b]\ (g(q) \le g(x) \land g(x) \le g(p))) \implies \exists c \in (a, b)\ (e(c) = 0))
```

- **Lagrange (mean value theorem)**, with the auxiliary function `g(x) = f(x) - f(a) - l(x - a)`, `l(b - a) = f(b) - f(a)`, and attained extrema of `g` on `[a, b]`:

```latex
\forall f, d, g \colon \mathbb{R} \to \mathbb{R}\ \forall a, b, l \in \mathbb{R}\ (a < b \land l(b - a) = f(b) - f(a) \land (\forall x \in \mathbb{R}\ (g(x) = f(x) - f(a) - l(x - a))) \land (\forall x \in (a, b)\ \forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ (0 < |h| \land |h| < \delta \implies |\frac{f(x + h) - f(x)}{h} - d(x)| < \varepsilon)) \land (\exists p, q \in [a, b]\ \forall x \in [a, b]\ (g(q) \le g(x) \land g(x) \le g(p))) \implies \exists c \in (a, b)\ (d(c)(b - a) = f(b) - f(a)))
```

The existence of attained extrema (Weierstrass's theorem / completeness of
`\mathbb{R}`) is **always a hypothesis written in the premise**: the engine
never supplies it implicitly in this older function-cases fragment. Section
5.19a supplies the compactness theorems with explicit continuity hypotheses.
Certified lemmas from an earlier item can now be reused by the compositional
search in the same input file, with all their original hypotheses retained. Without the attained-extrema hypothesis, Rolle is
not even true on `\mathbb{R}` without continuity at the endpoints: on
`[0, 1]`, the function `g(x) = x` on `(0, 1)` with `g(0) = g(1) = 0` has
equal endpoint values and interior derivative `e(x) = 1` everywhere on
`(0, 1)`. Accordingly, omitting that hypothesis gives `UNSUPPORTED`:

```latex
\forall g, e \colon \mathbb{R} \to \mathbb{R}\ \forall a, b \in \mathbb{R}\ (a < b \land g(a) = g(b) \land (\forall x \in (a, b)\ \forall \varepsilon \in \mathbb{R}^{+}\ \exists \delta \in \mathbb{R}^{+}\ \forall h \in \mathbb{R}\ (0 < |h| \land |h| < \delta \implies |\frac{g(x + h) - g(x)}{h} - e(x)| < \varepsilon)) \implies \exists c \in (a, b)\ (e(c) = 0))   % UNSUPPORTED
```

The composition layer currently requires functions declared on `\mathbb{R}`,
finite intervals with matching endpoints, and single Latin function names.

### 5.21 Nested transcendental conditions: rewriting, partitions, infinite families

A request `\{x \in W \mid C\}` whose condition mixes exponentials,
logarithms, roots, real powers `u^{v}`, `\sin`, `\cos`, `\tan`,
`\arctan`, `\log_{b}` and quotients, nested at any depth, is first given to the
methods of section 5.3. When they do not decide it, three more methods
work on it together (chapters 60–64 of `main.c`). `W` is `\mathbb{R}` or an
interval with rational or infinite ends, open or closed; `x > a` and
`x < b` in the condition become ends of the window. An end like `2\pi` is a
condition `x \le 2\pi` like any other. `\log_{b} u` is read as `\frac{\ln
u}{\ln b}` (60a-2): its conditions of existence, `u > 0`, `b > 0` and `\ln b
\ne 0`, are those of the logarithm in base `b`.

**Conditional rewriting (chapter 60).** The condition is rewritten into an
equivalent one by steps that keep its domain: `\frac{x - 1}{x - 1}`
becomes `1` only together with the condition that `\frac{x - 1}{x - 1}` is
defined, `p a - p b` with `p > 0` becomes `a - b`, `e^{a} > e^{b}`
becomes `a > b`, `\ln u < 0` becomes `u < 1` with `u > 0`. So

```latex
\{x \in [1, 4] \mid \frac{x - 1}{x - 1} > 0\}        % solved: 1 < x \le 4
\{x \in [0, 2] \mid 0 \cdot \ln(x) + 1 > 0\}         % solved: 0 < x \le 2
```

never lose the point where a cancelled term does not exist. Every step is
written in the certificate and checked again by `checker.c` (chapter 41).

**Lifting a complete periodic window (18p-33a).** A single comparison on
the whole real line can have an exact common period even when it combines
different trigonometric phases and outer elementary functions.

```latex
\{x\in\mathbb{R}\mid \ln(2+\sin x)>\cos x\}
\{x\in\mathbb{R}\mid \ln(3+\sin(\frac{3}{2}x))>\frac{1}{2}+\cos(\frac{1}{2}x)\}
```

The method computes a rational multiple `T=q\pi` from the exact affine
phase slopes. It checks that both operand values and their domains
repeat, then solves a closed rational window of width at least `T`.
The result has the form `\exists k\in\mathbb{Z}\ \exists
u\in\mathbb{R}\ (x=u+kT\land S(u))`, where `S` is the complete union
of intervals and points computed on that window. Implicit endpoints in
`S` retain their certified isolating brackets. The
`periodic-partition` verifier rereads the LaTeX source, independently
checks the period and window coverage, binds the compact partition to
the original comparison, and reconstructs the stated union of translates.
It supports `--expect` with that exact source and written answer. A
partial window, a window too short to cover a period or incommensurable
phases cannot supply a complete result by this method.

**Certified asymptotics: Taylor remainders and dominant terms (60c-1,
60c-2, 61i).** When a condition subtracts from a function its own Taylor
polynomial at a tiny argument, as in `\frac{\sin(2^{-220} t) - 2^{-220}
t}{2^{-660}}`, the difference is rewritten as `z^{m} R_{F,m}(z)`, where
`R_{F,m}(z) = (F(z) - T_{m-1}(z))/z^{m}` is the Taylor remainder, computed
from its series with a rigorous bound on the tail (for `e^{z}`, `\sin`,
`\cos`, `\tan`, `\arctan`, `\ln(1 + z)`, `\sqrt{1 + z}`). Then a positive
factor common to the two sides (a power of `x^{\sin x}`, `e^{x \sin x}` read
also inside `e^{2 x \sin x} = (e^{x \sin x})^{2}`, a positive constant) is
cancelled, with the condition that it is defined, and the comparison that
remains has no cancellation left:

```latex
\{x \in [1, 4] \mid x > 0 \land \frac{\sqrt{1 + 2^{-200} x^{\sin(x)}} - 1}{2^{-200}} > \frac{x^{\sin(x)}}{2 + 2^{-201} \ln(1 + x^{\cos(x)})}\}
    % solved: \nexists x \in \mathbb{R}  (the sides differ by 2^{-203} x^{\sin x} (L - x^{\sin x}))
\{x \in [1, 4] \mid \frac{1 - \cos\left(2^{-180} e^{x \sin(x)}\right)}{2^{-360}} > \frac{e^{2 x \sin(x)}}{2 + 2^{-150} \arctan^{2}(x)}\}
    % solved: 1 \le x \le 4
```

A factor that cancels with itself (`\frac{x e^{x}}{x}`) is never removed this
way, because it would forget `x \ne 0`. Both rules, and the remainder with
its bound, are checked again by `checker.c` with its own arithmetic.

The cancellation can also sit inside a composition, between two logarithms
whose arguments are close (60c-3): `\ln(1 + e^{\delta})` against `\ln 2 +
\frac{\delta}{2}`. The difference is opened with identities, one per step:
the two logarithms are brought next to each other, `\ln a - \ln b` becomes
`\ln\frac{a}{b}` (with the condition that the difference is defined, since
the new form exists on a larger set), `\ln\frac{a}{b}` becomes `\ln(1 +
\frac{a - b}{b})`, the constants are gathered, and the Taylor remainders and
the cancellation of the common factor do the rest:

```latex
\{x \in [1, 4] \mid x > 0 \land \left(\ln\left(1 + e^{2^{-200} x^{\cos(x)}}\right)\right)^{x^{\arctan(x)}} > \left(\ln(2) + \frac{2^{-200} x^{\cos(x)}}{2 + 2^{-200} \ln(1 + x^{\sin(x)})}\right)^{x^{\arctan(x)}}\}
    % solved: 1 \le x \le 4
```

These steps are tried only where the two arguments differ by less than
`2^{-30}` in ratio at a point of the window; the value only chooses the
step, which `checker.c` checks again as an identity.

**Two-phase trigonometric identities (chapter 64g).** An equation between
two sines, cosines or tangents on the real line can have different phases.
A sum of two sines or two cosines set equal to zero is also supported.
Sum and difference identities reduce the equation to one or two integer
lattices in the sum or difference of the phases. For example,
$\sin u=\sin v$ holds exactly when $u-v=2k\pi$ or
$u+v=(2k+1)\pi$ for some integer $k$.

The inverse step accepts polynomials of degree at most two with rational
or compatible real quadratic coefficients, plus a constant rational
multiple of $\pi$. Original phase expressions must be defined everywhere
on the real line. Divisors that depend on the unknown and roots with
nonconstant radicands are outside this method. Each nonconstant affine
fiber gives one value. A quadratic fiber includes both signs of the
square root and the nonnegative discriminant guard. The guard can become
an integer lower or upper bound when a rational enclosure proves it.
Constant fibers are decided by exact equality and integer divisibility.
For tangent equations both original cosine guards remain in the answer.

```latex
\{x \in \mathbb{R} \mid \sin(x^2) = \sin(x)\}
\{x \in \mathbb{R} \mid \sin(x)+\sin(\sqrt{2}x)=0\}
\{x \in \mathbb{R} \mid \tan(x)=\tan(x+\pi)\}
```

The answer is an explicit existential formula with a fresh integer
index. The `trig-phase-identity` certificate contains the exact LaTeX
request and the whole rendered solution. The standalone checker
independently reads the source, derives all lattice classes and verifies
every affine, quadratic or constant fiber and each tangent guard.
`checker --expect SOURCE RESULT FILE` binds both fields.

**Transcendental partitions (chapter 62).** The window is cut into cells;
on each the sign of every condition is proved with outward-rounded
intervals of variable precision (64 to 2048 bits), with a strict derivative
sign, or with a Taylor expansion at an exact zero (a multiple root such as
the zero of order six of `(\sin x - x)^{2}`, or a value that only the exact
computation of the roots, below, shows to be zero, as `x^{x} - 4` at `2`). A cell can also hold one
simple root, isolated by a sign change and a strict derivative. Poles of
`\tan` and the zeros of denominators are cut out. Roots that have no
closed form are written `r_{i}`; the note of the verdict gives, for each,
the condition it is a zero of and a rational interval containing it:

```latex
\{x \in \mathbb{R} \mid x^{x} > 10\}                % solved: x > r_{1}
\{x \in \mathbb{R} \mid e^{x} > 4x\}                 % solved: x < r_{1} \lor x > r_{2}
\{x \in [1, 4] \mid \tan(x) > x\}                    % solved: 1 \le x < r_{1}
\{x \in [-1, 1] \mid (\sin(x) - x)^{2} = 0\}         % solved: x = 0
```

**Exact roots (62n).** A root isolated in a cell is tried against simple
numbers: the rational of smallest denominator in its box, rational multiples
of `\pi` (when the condition has `\pi` or a trigonometric function), quadratic
irrationals `\frac{a + b\sqrt{d}}{c}` from small quadratics, `\log_{B} q` for a
base `B` of the condition (a constant under a real power or a logarithm, `e`
for `e^{u}`, their squares and cubes, the ratio or product of two bases),
`e^{q}` when the condition has a logarithm, and first of all the endpoints
another method already wrote for the same request. A candidate inside the
cell is kept only when an exact computation shows that it annuls the
condition: values are sums of monomials `q \pi^{a} e^{s} \prod (\ln
p)^{b_p} \prod p^{r_p}` with rational exponents, with the rules of the real
powers, of `\ln` and `e^{u}` on such monomials, and the values of `\sin`,
`\cos`, `\tan` at multiples of `\frac{\pi}{12}`; no decimal decides. The
condition is strictly monotone in the cell, so the number found is the only
root there. The answer writes it instead of `r_{i}`:

```latex
\{x \in [1, 4] \mid x^{x} = 4\}                       % solved: x = 2
\{x \in \mathbb{R} \mid 3^{x} = 2^{x+1}\}             % solved: x = \log_{\frac{3}{2}} 2
\{x \in [0, 2\pi] \mid \sin x = \frac{1}{2}\}          % solved: x = \frac{\pi}{6} \lor x = \frac{5\pi}{6}
\{x \in \mathbb{R} \mid \ln(x^{2} - 2x) = 0\}          % solved: x = 1 - \sqrt{2} \lor x = 1 + \sqrt{2}
\{x \in [1, 5] \mid x \ln x = e\}                      % solved: x = e
\{x \in [-1, 5] \mid 2^{x} = x^{2}\}                    % solved: x = r_{1} \lor x = 2 \lor x = 4
\{x \in \mathbb{R} \mid \cos x = x\}                    % solved: x = r_{1} (no closed form)
```

The certificate writes the root after its cell (`= \frac{\pi}{6}`), and
`checker.c` reads the text with its own reader, puts the number in the cell
and repeats the exact computation (42h). An answer with exact roots is read
back like any other; at each exact root the written answer is also computed
exactly, so a root forgotten in the text is seen.

**Polynomials in one exponential or logarithm (60c-4).** `4^{x} - 3 \cdot
2^{x} + 2`, `e^{2x} - 3e^{x} + 2` or `\ln^{2} x - \ln x - 2` have no sign on
the tail `[c, +\infty)` with intervals: the two large terms grow together.
The rewriting reads such a sum as a polynomial in `t = 2^{x}` (with `4^{x} =
(2^{x})^{2}`, `e^{2x} = (e^{x})^{2}`), `t = e^{x}` or `t = \ln x`, and writes
it in Horner form, `(t - 3) t + 2`, where each factor stays far from zero on
the tail. `checker.c` expands both sides as polynomials in `t` and compares
the coefficients (41c-1).

**The sign table certified by the partition (64c).** The sign table of
section 5.3 solves `2^{x+1} = 8`, `\ln x + \ln(x - 1) = \ln 6` or `\sin x =
\frac{1}{2}` on `[0, 2\pi]`, but its certificate `signs` has fractions of
polynomials only. The same request is then given to the composition above,
with the endpoints the table wrote as the first exact candidates; when the
certified answer is the same text, character by character, the table's
answer carries that certificate. An answer with a root isolated without a
certificate (monotonicity), or isolated as `r_{i}` when it has a closed form,
is replaced by the certified answer with fewer isolated roots. The answers
written with an integer `k` (`\sin x = \frac{1}{2}` on the whole line) and the
equations with a double root at an irrational point (`2\cos^{2} x - \cos x - 1
= 0` on `[0, 2\pi]`, where `\cos x = 1` at `0` and `2\pi`) stay without a
certificate.

**Statements with a written solution set (64d).** `\forall x \in
\mathbb{R}\ (C \iff S)`, with `S` a written answer, is decided against the
certified solution set `T` of `\{x \mid C\}` (the endpoints of `S` are the
first candidates of its exact roots): proved, with that certificate, when `T`
is `S` written the same way; false when an exact endpoint of `S` or of `T`
lies in one and not in the other, and then that endpoint is the
counterexample (the certificate proves `T`, not the point, so the verdict
says it has none). A window is part of `C`:

```latex
\forall x \in \mathbb{R}\ \left( 1 \le x \land x \le 4 \land x^{x} = 4 \iff \left( x = 2 \right) \right)
    % proved by the certified solution set of the condition
\forall x \in \mathbb{R}\ \left( 1 \le x \land x \le 4 \land x^{x} = 4 \iff \left( x = \sqrt{2} \right) \right)
    % false: counterexample x = \sqrt{2}
```

**Statements with a hypothesis (64e).** `\forall x \in \mathbb{R}\ (A
\implies B)` is proved when the certified answers of `\{x \mid A\}` and of
`\{x \mid A \land B\}` are written the same way (the second set lies in the
first, so they are equal and every `x` with `A` has `B`), with the two
certificates one after the other; an exact endpoint in the first answer and
not in the second is a counterexample. A hypothesis made only of ends of the
window (`0 < x \land x < 1`) has the window as its answer:

```latex
\forall x \in \mathbb{R}\ \left( 1 < x \land x < 2 \implies x^{x} < 4 \right)      % proved
\forall x \in \mathbb{R}\ \left( 1 < x \land x < 3 \implies x^{x} < 4 \right)      % false: counterexample x = 2
```

**Sums of logarithms (60c-5).** `\ln a + \ln b` becomes `\ln(a b)`, with the
condition that the sum is defined (the product has a value also when `a`
and `b` are both negative): `\ln x + \ln(x + 2) = \ln 4` becomes `x(x + 2) =
4`, whose roots `-1 \pm \sqrt{5}` the exact computation knows, while
`\ln(-1 + \sqrt{5})` is not a monomial. When a representation gives an
answer with isolated roots `r_{i}`, the others are still tried, and the
answer with fewer isolated roots wins.

When some cells stay undecided, and no other method of the program decides
the request, the answer is `NOT PROVED` with a certified partial result: how
many cells were decided, the first region that was not, and why (for
example "an unbounded tail has no certified sign"). The certificate then
checks the decided cells only. With no decided cell at all the answer stays
the one of the other methods.

**Infinite families (chapter 63).** When every remaining condition is
`a \sin(u) + b`, `a \cos(u) + b` or `a \tan(u) + b` compared with `0`, for
the same argument `u = g(x)` built from monotone pieces with explicit
inverses (`a u + b`, `\frac{a}{u}`, `u^{k}`, `e^{u}`, `\ln u`, `\sqrt{u}`),
the solutions are written with an integer `k`:

```latex
\{x \in \mathbb{R} \mid x > 0 \land \sin(x^{2}) > 0\}
    % solved: 0 < x < \sqrt{\pi} \lor \left(\sqrt{2k\pi} < x < \sqrt{\pi + 2k\pi} \land k \ge 1\right)
\{x \in \mathbb{R} \mid x > 0 \land \sin\left(\frac{1}{x}\right) > 0\}
    % solved: x > \frac{1}{\pi} \lor \left(\frac{1}{\pi + 2k\pi} < x < \frac{1}{2k\pi} \land k \ge 1\right)
\{x \in \mathbb{R} \mid x > 0 \land \sin(\ln(x)) = \frac{1}{2}\}
    % solved: x = e^{\frac{\pi}{6} + 2k\pi} \lor x = e^{\frac{5\pi}{6} + 2k\pi}
\{x \in [0, 4] \mid \sin(x^{2}) \ge 0\}
    % solved: 0 \le x \le \sqrt{\pi} \lor \left(\sqrt{2k\pi} \le x \le \sqrt{\pi + 2k\pi} \land 1 \le k \le 2\right)
```

The answer is read as "there is an integer `k`" in front of each piece. A
piece with a single `k` is written with that `k`; a piece that reaches an
end of the window is written with that end, included when the window is
closed there and the conditions hold at it. The zeros of `\sin u = c`,
`\cos u = c` and `\tan u = c` in one period are `\arcsin c`, `\pi - \arcsin c`,
`\pm\arccos c`, `\arctan c` and `\arctan c + \pi`, written with `\pi` for the
known values (`\frac{\pi}{6}`, `\frac{\pi}{4}`, ...).

**What is read back.** Every answer that contains no `r_{i}` is read again
by the program's reader and compared with the condition of the statement,
computed with the intervals of chapter 24, at 60 points of the window and
at every written endpoint (a rational endpoint is substituted exactly).
A family is read with the integers `k` near the one of each point. An answer
with `r_{i}` cannot be read back: the note says so, and the written set is
the one the certificate reconstructs from its cells.

**Certificates.** The certificate `transcendental` carries the graph of
the terms, the window, the original conditions, the rewriting steps, the
solved conditions with the conditions of existence of every term, then
either the cells and cut points of the partition (a root cell may end with
`= ` and the exact root) or a section `family` with the states of the closed
ends of the window. `checker.c` checks it with its own interval arithmetic
(chapter 40), its own rewriting rules (chapter 41), its own exact arithmetic
for the roots (42h) and its own construction of the family (chapter 42g),
and compares the written answer character by character.

**A counterexample at a rational point (196).** A statement `\forall x \in
\mathbb{R}\ (C)` with roots or logarithms that the sign table refutes at a
rational point `x_{0}` (`\sqrt{x^{2}} = x` at `x = -2`) gets a partial
certificate `transcendental`: the window `[x_{0}, x_{0} + 1)`, one unresolved
cell, and the point `x_{0}` outside the solutions. The checker computes
there the conditions of existence and the comparison: the root of a perfect
square has its exact value, and a logarithm without value makes its
condition of existence false, so the comparison is false (section 4.5).

```latex
\forall x \in \mathbb{R}\ (\ln(x^{2}) = 2 \ln x)   % false, counterexample x = -2, with a certificate
```

**The worked solution (40m).** With `--proofs`, a request `\{x \in
\mathbb{R} \mid F \mathrel{rel} 0\}` whose `F` is a product or a quotient of
factors with logarithms, exponentials, real powers or roots, solved with
exact answers, gets a sign table with one row per factor: the sign of each
factor comes from three requests of its own, `F_{i} > 0`, `F_{i} = 0`,
`F_{i} < 0`, solved with certificates; the points are their endpoints, a
factor with no value in a column shows `\nexists`, and the row of the
comparison must agree in every column with the certified answer, or the
table is not shown.

**Not handled yet.** A cancellation that is still there after the common
factor is removed (the remaining sides agree at second order again), a
cancellation between functions other than two close logarithms or a
function and its written Taylor polynomial, and a power with a tiny base
raised to a huge exponent (`(1 + 2^{-250} L)^{2^{250} y}`, decided only where
the intervals already separate the sides); an argument that is not monotone on the window
(`\sin(x \ln x) > \frac{1}{2}` on `x > 0`), conditions on two different
arguments (`\sin x > \cos(x^{2})`), families whose ends have no explicit
inverse (`x \ln x = \frac{\pi}{6} + 2k\pi`), and cancellations so deep that
the work budget of the partition runs out: these give `NOT PROVED` or
`UNSUPPORTED`. The script `tools/fuzz/fuzz_transcendental.py` checks the
solved answers against an independent oracle (random families, the
sixty inequalities of the block `transcendental_benchmark` of
`quaerens/tests/all.tex` with seven windows each, and with the mode `equations`
random equations of the textbook families with their roots computed by the
oracle, the right and slightly wrong solution sets included). The block
`transcendental_equations` of `quaerens/tests/all.tex` is the benchmark of the
equations: 46 requests of the families above.

### 5.22 Series of functions and power series

A series of functions `\sum_{n=n_{0}}^{\infty} f_{n}(x)` has its index and
one real letter. Where it converges is written with the notation of series
(section 5.14) under a `\forall`, or asked as a set; total and uniform
convergence on an interval `I` are written with their definitions:

```latex
\{x \in \mathbb{R} \mid \sum_{n=1}^{\infty} \frac{x^{n}}{\ln(n+1)} \in \mathbb{R}\}                       % solved: -1 \le x < 1
\forall x \in \mathbb{R}\ \left(\sum_{n=1}^{\infty} \frac{x^{n}}{n^{2}} \in \mathbb{R} \iff -1 \le x \le 1\right)
\forall x \in \mathbb{R}\ \left(\sum_{n=1}^{\infty} \left|\frac{x^{n}}{n}\right| \in \mathbb{R} \iff -1 < x < 1\right)      % absolute convergence
\sum_{n=1}^{\infty} \sup_{x \in [-1, 1]} \left|\frac{x^{n}}{n^{2}}\right| \in \mathbb{R}                % total convergence on [-1, 1]
\lim_{N \to +\infty} \sup_{x \in [-1, 1]} \left|\sum_{n=N}^{\infty} \frac{x^{n}}{n^{2}}\right| = 0     % uniform convergence on [-1, 1]
\lnot \left(\lim_{N \to +\infty} \sup_{x \in (-1, 1)} \left|\sum_{n=N}^{\infty} x^{n}\right| = 0\right)  % not uniform on (-1, 1)
\forall k \in \mathbb{R}\ \left(0 < k < 1 \implies \lim_{N \to +\infty} \sup_{x \in [-k, k]} \left|\sum_{n=N}^{\infty} \frac{x^{n}}{\ln(n+1)}\right| = 0\right)
```

The words of the books become:

| Written in words | In the formal notation |
|---|---|
| converges (pointwise) at `x` | `\sum_{n=1}^{\infty} f_{n}(x) \in \mathbb{R}` |
| converges absolutely at `x` | `\sum_{n=1}^{\infty} \left|f_{n}(x)\right| \in \mathbb{R}` |
| the set of pointwise convergence is `C` | `\forall x \in \mathbb{R}\ \left(\sum f_{n}(x) \in \mathbb{R} \iff C\right)`, or the request `\{x \in \mathbb{R} \mid \sum f_{n}(x) \in \mathbb{R}\}` |
| converges totally on `I` (`\sum_{n} \|f_{n}\|_{\infty} < \infty`) | `\sum_{n=n_{0}}^{\infty} \sup_{x \in I} \left|f_{n}(x)\right| \in \mathbb{R}` |
| converges uniformly on `I` | `\lim_{N \to +\infty} \sup_{x \in I} \left|\sum_{n=N}^{\infty} f_{n}(x)\right| = 0` |
| converges uniformly on `[-k, k]` for every `0 < k < 1` | `\forall k \in \mathbb{R}\ \left(0 < k < 1 \implies \lim_{N \to +\infty} \sup_{x \in [-k, k]} \ldots = 0\right)` |
| the radius of convergence is `R` (centre `x_{0}`) | `\forall x \in \mathbb{R}\ \left(\left(\left|x - x_{0}\right| < R \implies \sum \left|f_{n}(x)\right| \in \mathbb{R}\right) \land \left(\left|x - x_{0}\right| > R \implies \sum f_{n}(x) \notin \mathbb{R}\right)\right)` |
| the radius is `+\infty` | `\forall x \in \mathbb{R}\ \sum \left|f_{n}(x)\right| \in \mathbb{R}` |
| converges only at `x_{0}` (radius `0`) | `\forall x \in \mathbb{R}\ \left(\sum f_{n}(x) \in \mathbb{R} \iff x = x_{0}\right)` |
| the sum is `f` on `C` | `\forall x \in \mathbb{R}\ \left(C \implies \sum f_{n}(x) = f(x)\right)` |

The radius is written with the property that defines it (absolute
convergence inside, no convergence outside): there is no symbol for it.
Uniform convergence is the uniform convergence of the remainder: the
series converges at every `x` of `I` and its tail from `N` on tends to `0`
uniformly; it is the uniform convergence of the partial sums, written
without naming the sum. The index of the limit is a letter other than the
index of the series and the letter of `\sup`, and the series of the
remainder starts from it (`\sum_{n=N}^{\infty}`). The grammar:

```
total     := \sum_{n=n_0}^{\infty} \sup_{x \in I} \left| T \right| (\in | \notin) \mathbb{R}
uniform   := \lim_{N \to +\infty} \sup_{x \in I} \left| \sum_{n=N}^{\infty} T \right| = 0
           | \lnot \left( \lim_{N \to +\infty} \sup_{x \in I} \left| \sum_{n=N}^{\infty} T \right| = 0 \right)
I         := [a, b] | (a, b] | [a, b) | (a, b) | [a, +\infty) | (-\infty, b] | \mathbb{R} | ...
```

- `T` is an expression in `n` and `x`. The ends of `I` are expressions
  without `x`; they may contain a letter declared outside the fact, as `k`
  above. A fact stands inside any formula: under `\forall`, in `\iff`, in
  `\{x \in \mathbb{R} \mid ...\}`.
- A fact on a series with a letter (`\in \mathbb{R}`, `\notin
  \mathbb{R}`) has one letter besides the index. Where a term has no
  value the series does not converge (`\notin \mathbb{R}` is true there).

**How it is decided** (chapter 66 of `main.c`). Each fact is rewritten as
an equivalent condition on the letters that remain, and the rewritten
statement is decided by the sign table, as for geometric series (section
5.14). The term must be a *power series*: `c(n) \prod g_{i}(x)^{p_{i} n + q_{i}}`,
with `c(n)` without `x`, the `g_{i}` without `n` and integer exponents
(`\frac{x^{n}}{n^{2}}`, `(-1)^{n} \frac{x^{2n}}{2n(2n-1)}`,
`\frac{(x - 5) x^{n}}{n}`, `\frac{1}{n} \left(\frac{x - 1}{x + 1}\right)^{n}`).

- The radius comes from the ratio test, `\lim |c(n + 1)/c(n)|`, or the root
  test, `\lim |c(n)|^{1/n}` (on `n` even and odd if `c(n)` has `(-1)^{n}`),
  a limit of numbers computed by the limits chapter with its certificate.
  Inside the disc the series converges absolutely; outside its terms do not
  tend to `0`. Where a factor with `n` in the exponent vanishes the terms
  are `0`.
- The boundary is a finite set of points, each decided as a numerical
  series by the methods of section 5.14 (Leibniz, comparison, the ratio
  that tends to `1` from above). The set found is checked again at a point
  of every piece, where the numerical series must agree.
- Total convergence on `I` of `c(n) t^{p n + q}`, `t` of first degree in
  `x`, is the convergence of `\sum |c(n)| m^{p n + q}` with `m` the
  largest `|t|` at the ends of `I`; uniform convergence holds if and only
  if the image of `I` lies in `(-R, R)`, or reaches `R` (or `-R`) where the
  series converges (Abel's theorem), and fails on an unbounded interval.
- The sum of a power series, `\forall x \in \mathbb{R}\ \left(-1 \le x < 1
  \implies \sum_{n=1}^{\infty} \frac{x^{n}}{n} = -\ln(1 - x)\right)`, is
  checked when `\frac{c(n + 1)}{c(n)}` is a rational function of `n`: the
  coefficient gives a linear differential equation for the sum; the stated
  function must satisfy it (its derivatives reduce exactly to the right
  side), have the Taylor coefficients of the series at the centre up to the
  order the equation leaves free, and be analytic inside the disc (its
  denominators, logarithms and roots checked by the sign table). Then it is
  the sum inside the disc (identity theorem), and at an end where the series
  converges and the function has a value (Abel's theorem). A sum that fails
  a check is `NOT PROVED`; a sum stated at an end where the series diverges,
  or where the function has no value, is refuted there.
- For other terms a fact standing alone, with numbers as the ends of `I`,
  is decided by the test of Weierstrass, `|f_{n}(x)| \le M |a(n)|` by
  interval arithmetic with `\sum |a(n)|` convergent, which proves total and
  uniform convergence; or refuted along a sequence of points `x_{n}` of `I`
  (`\sum |f_{n}(x_{n})| = +\infty` against total convergence,
  `|f_{n}(x_{n})|` not tending to `0` against uniform convergence).

The rewriting has no certificate, and the verdict says so; the limits that
give the radius have one, and so does the rewritten condition. Not yet
decided (section 8): sums whose coefficient ratio is not a rational function
of `n` (`\left(1 - \frac{1}{2^{n+1}}\right) x^{n}`, `\binom{-\frac{1}{2}}{n}`), a second
letter in the term (`a^{\sqrt{n}} (x - 1)^{n}`), coefficients whose radius
needs more than the ratio and the root test (`\sin n`), telescoping series
with a letter, total or uniform convergence with a parameter outside power
series, and Fourier series.

The blocks `book_function_series`, `function_series` and their requests and
false companions in `quaerens/tests/all.tex` use every construct.
### 5.23 Free and constrained extrema: neighbourhoods, unbounded functions, bounds on a set

An exercise "find the local and absolute maximum and minimum points" is
written as several statements, without words: the critical points (a
request, section 5.6), the nature of each point, and what is absolute.

```latex
f(x, y) = x^{3} + y^{3} - 3xy \implies \{(x, y) \mid \nabla f(x, y) = (0, 0)\}   % solved: the critical points
f(x, y) = x^{3} + y^{3} - 3xy \implies \nabla f(1, 1) = (0, 0) \land \det H_{f}(1, 1) > 0 \land f_{xx}(1, 1) > 0   % a minimum (second order)
\forall r \in \mathbb{R}^{+}\ \exists x, y \in \mathbb{R}\ (x^{2} + y^{2} < r^{2} \land x^{2} y - y^{2} > 0)   % in every neighbourhood of (0, 0), f > f(0, 0)
\exists r \in \mathbb{R}^{+}\ \forall x, y \in \mathbb{R}\ ((x - 1)^{2} + (y - 1)^{2} < r^{2} \implies x^{3} + y^{3} - 3xy \ge -1)   % (1, 1) is a local minimum point
\forall M \in \mathbb{R}\ \exists x, y \in \mathbb{R}\ (6 + x^{3} y^{4} > M)   % f is not bounded above
\forall x, y \in \mathbb{R}\ (x^{4} + y^{4} - 4xy \ge -2)   % with f(1, 1) = -2: an absolute minimum
\forall x, y \in \mathbb{R}\ (x^{2} - 1 \le y \land y \le 3 \implies e^{xy} \le e^{6})   % a bound on a set M
\exists x, y \in \mathbb{R}\ (x^{3} + y^{3} - 3xy < -1)   % (1, 1) is not an absolute minimum point
```

- **The nature of a point.** Where the Hessian decides, the second-order
  conditions of section 5.6 (`\det H_{f} < 0` for a saddle point; with
  three variables `H_{f} \succ 0`, `\prec 0`, or a principal minor of order
  two written as a determinant and negative). Where it does not, the sign
  of `f - f(P)` near `P`, with the neighbourhood written as a ball
  `(x - a)^{2} + (y - b)^{2} < r^{2}` (or `< r`) around a point with
  rational coordinates: `\exists r \in \mathbb{R}^{+}\ \forall ...`
  for a local extremum (`0 < S \land S < r^{2}` in front for a strict one),
  `\forall r \in \mathbb{R}^{+}\ \exists ...` for "points arbitrarily close
  where ...", twice for a saddle point. The comparisons are between
  polynomials. The engine (chapter 67) proves the first form with a radius
  that it writes, from the second-order terms bounded against the others,
  and the second with a curve `x_i = a_i + u_i t^{k_i}` along which the
  comparison holds for every small `t > 0`; each refutes the other. A
  certificate `extrema` (checker chapter 43) is checked for every verdict.
- **Unbounded.** `\forall M \in \mathbb{R}\ \exists x, y \in \mathbb{R}\ (E > M)`
  (or `E < M`), with other comparisons allowed (`x > 0`): a curve to
  infinity along which `E` goes past every `M`. "No absolute maximum",
  when the book shows it by unboundedness, is written this way.
- **Absolute extrema and bounds on a set.** `P` is an absolute maximum
  point of `f` on `M` with value `m` exactly when `P \in M`, `f(P) = m`, and
  `\forall x \in \mathbb{R}^{n}\ (x \in M \implies f(x) \le m)`, with
  `x \in M` written as the conditions that define `M`. Membership and value
  are written with declared functions,
  `f(x, y) = x + y, g(x, y) = x^{2} + y^{2} \implies g(P) = 1 \land f(P) = \sqrt{2}`.
  No existence theorem enters: the bound holds at every point, and the
  value is attained. A comparison between two exponentials, two
  logarithms or two square roots (or a square root and a number) is
  replaced by the comparison of the arguments, with the domain
  (chapter 68, 68a); a square root alone on one side is squared with the
  signs (68a-1); an equality of the hypotheses `L = c` puts `c` in place of
  `L` in the conclusion (68c). The rewritten statement is decided again,
  and the verdict says that the rewriting has no certificate.
- **Witnesses.** `\exists x, y, z \in \mathbb{R}\ (C)`, and the
  counterexamples of `\forall x, y, z \in \mathbb{R}\ (C)`, with `C`
  without quantifiers, are found on a grid of small rational numbers
  (68b), and checked exactly (with a `numbers` certificate where the
  notation writes the statement) or with intervals (logarithms, roots).
- **Critical points with a factor that never vanishes** (36g): the
  exponential of `(x^{2} + 2y^{2}) e^{-x^{2} - y^{2}}`, the root of
  `\sqrt{4 - x^{2} - 2y^{2}}`, the logarithm of
  `\ln(9 - 2x^{2} - 3y^{2} - 4z^{2})` are removed from the gradient before
  the system is solved, and the argument of the root or of the logarithm
  stays positive.

Not handled yet: a parameter in the centre of a neighbourhood (a line of
critical points, as for `6 + x^{3} y^{4}` at `(a, 0)`), functions that are
not polynomials in a neighbourhood statement (absolute values, exponentials),
a degenerate extremum such as `x^{2} + y^{4}` at `(0, 0)` (neither the bound
nor a curve decides it), local extrema on the boundary of a set (a
neighbourhood with the conditions of `M` as hypotheses), bounds of degree
more than two on a set in three letters (Lagrange's method is not a rule),
and maximum points defined by a transcendental equation. They give
`UNSUPPORTED` or `NOT PROVED`.

The blocks `book_free_extrema`, `book_constrained_extrema`, their requests,
beyond blocks and false companions in `quaerens/tests/all.tex` (chapters 1 and 2 of
S. Lancelotti, *Esercizi di Analisi Matematica II*) use every construct.

### 5.24 Powers of an element in a group given by its axioms

A group is declared in the premise with its axioms written out, as in
section 5.8; then its elements can be raised to integer powers whose
exponents are written with integer letters:

```latex
(\ast \colon G \times G \to G \land \forall x, y, z \in G\ ((x \ast y) \ast z = x \ast (y \ast z)) \land e \in G
    \land \forall x \in G\ (e \ast x = x \land x \ast e = x) \land \forall x \in G\ \exists y \in G\ (x \ast y = e \land y \ast x = e))
    \implies \forall m, n \in \mathbb{Z}\ \forall x \in G\ (x^{m + n} = x^{m} \ast x^{n})                    % PROVED
(... \land \forall x, y \in G\ (x \ast y = y \ast x)) \implies \forall n \in \mathbb{Z}\ \forall x, y \in G\ ((x \ast y)^{n} = x^{n} \ast y^{n})   % PROVED
(...) \implies \forall n \in \mathbb{Z}\ \forall x, y \in G\ ((x \ast y)^{n} = x^{n} \ast y^{n})            % FALSE, in S_3
(... \land H \subseteq G \land e \in H \land \forall x, y \in H\ (x \ast y \in H) \land \forall x \in H\ \exists y \in H\ (x \ast y = e))
    \implies \forall x \in G\ \forall m, n \in \mathbb{N}\ ((x^{m} = e \land \forall j \in \mathbb{N}\ (j < m \implies x^{j} \neq e)
        \land x^{n} \in H \land \gcd(n, m) = 1) \implies x \in H)                                             % PROVED
```

where `...` stands for the operation and the axioms of the first line.

**The premise.** A conjunction of:

- the operation, `\ast \colon G \times G \to G` (or `\star`, `\circ`,
  `\bullet`, ...), one only, on a set named by a capital letter;
- the axioms of a group, written as above: associativity, an element `e
  \in G` that is an identity on both sides, an inverse on both sides of
  every element. The names of the letters are free;
- optionally, the commutative law `\forall x, y \in G\ (x \ast y = y \ast
  x)`: the statement is then about abelian groups;
- optionally, subgroups: `H \subseteq G` together with `e \in H`, the
  closure `\forall x, y \in H\ (x \ast y \in H)` and an inverse in `H`,
  `\forall x \in H\ \exists y \in H\ (x \ast y = e)` (both sides also
  accepted). A part of `G` without all three conditions is refused;
- optionally, elements with a name, `a \in G`: the statement holds for
  every choice of them;
- any other hypothesis, in the notation below.

The reader recognizes the axioms and the conditions of the subgroups by
their form and moves them into the type of the statement ("for every group,
for every subgroup"); the other hypotheses stay hypotheses.

**The notation.**

- `x^{n}` is the power of the element `x` with an integer exponent: `x^{0}
  = e`, `x^{n + 1} = x^{n} \ast x`, `x^{-n} = (x^{-1})^{n}`, with `x^{-1}`
  the inverse of `x`. The exponent is a polynomial with integer
  coefficients in the integer letters, between braces (`x^{2 m - 1}`,
  `x^{m n}`); a single digit or a single letter can go without them
  (`x^2`, `x^n`). A product or a power is raised in parentheses:
  `(x \ast y)^{n}`, `(x^{m})^{n}`.
- The operation is written between its operands and has no precedence: a
  product of three elements needs parentheses, `(x \ast y) \ast z`.
- Integer letters are bound by `\forall` or `\exists` over `\mathbb{Z}`,
  `\mathbb{N}` (from 1) or `\mathbb{N}_{0}` (from 0); element letters over
  `G` or over a subgroup, `\forall x \in H\ (\ldots)` meaning `\forall x
  \in G\ (x \in H \implies \ldots)`.
- Atoms: `=` and `\neq` between elements, `\in` and `\notin` a subgroup;
  `=`, `\neq`, `<`, `\le`, `>`, `\ge`, `\mid`, `\nmid` between integers,
  where an integer may be `\gcd(a, b)`, the greatest common divisor, never
  negative.
- Notions such as the period of an element, a periodic or divisible group,
  the sets `G^{n} = \{x^{n} \mid x \in G\}` and `G[n] = \{x \in G \mid
  x^{n} = e\}` have no word: they are written with their definitions. "`x`
  has period `m`" is `x^{m} = e \land \forall j \in \mathbb{N}\ (j < m
  \implies x^{j} \neq e)` with `m \in \mathbb{N}`; "`w \in G^{n}`" is
  `\exists x \in G\ (w = x^{n})`; "`G` is divisible" is `\forall x \in G\
  \forall n \in \mathbb{N}\ \exists y \in G\ (x = y^{n})`.

**How it is decided** (chapters 70 and 71 of `main.c`). The powers of one
element commute, and `x^{a} \ast x^{b} = x^{a + b}`, `(x^{a})^{b} = x^{a
b}`; if `x` and `y` commute, `(x \ast y)^{a} = x^{a} \ast y^{a}`. So every
product of powers of commuting elements is determined by its vector of
exponents, and an equality, or a membership in a subgroup, says that a
vector lies in a subgroup of `\mathbb{Z}^{r}`, closed under integer
combinations. The engine proves a statement by natural deduction (for every,
implies, and, or, not, exists, with the hypotheses opened and instantiated
on the elements and the integer letters of the proof), and closes each
atom with such a combination, whose coefficients come from a linear system:

- `m \mid n` gives `n = m q` with a new integer `q`;
- `\gcd(a, b) = 1` gives `u a + v b = 1` (Bezout's identity);
- `w = T`, `A \ast w = B` or `w \ast A = B` defines `w`;
- a witness of `\exists y \in G` is a product of powers of the elements of
  the proof with unknown exponents, a witness of `\exists q \in \mathbb{Z}`
  an unknown polynomial, both found by the linear system;
- comparisons between integers are closed by adding hypotheses with
  nonnegative weights.

The answer is `PROVED by computation with exponents in the subgroup
generated by the elements involved`, with a `powers` certificate that
`checker.c` checks rule by rule (its chapter 46). Two elements may be
combined only if they commute: the group is abelian, or a hypothesis
says `x \ast y = y \ast x`.

A false statement is refuted by a finite group: `\mathbb{Z}_{d}` for `d`
up to 12, `\mathbb{Z}_{2} \times \mathbb{Z}_{2}`, `\mathbb{Z}_{2} \times
\mathbb{Z}_{4}`, `\mathbb{Z}_{3} \times \mathbb{Z}_{3}` and, when the
statement is not about abelian groups, `S_3` and `S_4`, with subgroups
generated by one element. The answer is `FALSE: counterexample it fails
in ...`, with the group and the values, and a `powers` certificate in which
the checker computes the statement in that group. The cyclic groups come
first for a reason: a statement about one element `x`, whose other element
letters are bound by "exists" in the claim and by "for every" in the
hypotheses, holds in a group when it holds in the cyclic subgroup generated
by `x`; so it is true in every group exactly when it is true in every
cyclic group, `\mathbb{Z}` included, which the finite search does not
try.

**Not decided yet** (`NOT PROVED`, never `FALSE`): claims that need the
period as an object, as "the period of `x^{k}` is `n/\gcd(n, k)`" (Euclid's
lemma); powers of two elements that do not commute, as "`x y` and `y x`
have the same period"; maps between groups, quotient groups, the order of a
finite group. A statement that is false only in groups outside the list
above stays `NOT PROVED`.

The blocks `powers`, `false_powers`, `book_powers`, `false_book_powers`
and `book_powers_beyond` of `quaerens/tests/all.tex` use every construct.

### 5.25 Lattices: the positive divisors, and the parts of a set up to finiteness

Statements about the greatest common divisor, the least common multiple
and divisibility between positive integers written with letters, the
lattice of the divisors of a number ordered by divisibility:

```latex
\forall a, b, c \in \mathbb{N}\ (\gcd(a, \operatorname{lcm}(b, c)) = \operatorname{lcm}(\gcd(a, b), \gcd(a, c)))   % PROVED
\forall a, b, c \in \mathbb{N}\ (a \mid c \implies \operatorname{lcm}(a, \gcd(b, c)) = \gcd(\operatorname{lcm}(a, b), c))   % PROVED
\forall a, b \in \mathbb{N}\ ((a \mid b \land b \mid a) \iff a = b)                                       % PROVED
\forall n, a, b \in \mathbb{N}\ ((a \mid n \land b \mid n) \implies \exists m \in \mathbb{N}\ (m \mid a \land m \mid b
    \land \forall w \in \mathbb{N}\ ((w \mid a \land w \mid b) \implies w \mid m)))                       % PROVED, m = \gcd(a, b)
\forall a, b, c \in \mathbb{N}\ (\operatorname{lcm}(a, \gcd(b, c)) = \gcd(\operatorname{lcm}(a, b), c))   % FALSE, a = 2, b = c = 1
```

**The form.** Every letter is bound by `\forall` or `\exists` over
`\mathbb{N}` (the positive integers), and a letter is not bound again
inside its own quantifier. The claim is built with `\land`, `\implies`
whose hypothesis is a conjunction of atoms, and `\iff` between two
conjunctions of atoms; an atom is `s \mid t` or `s = t`, where a term is a
letter, the number `1`, `\gcd(s, t)` or `\operatorname{lcm}(s, t)`. A
`\lor`, a negation, `\nmid`, `\neq`, another number or a product take the
statement out of the form, and it goes to the other rules unchanged.

**How it is decided** (rule 18p-70 of `main.c`). For a prime `p`, the
exponent `v_p` turns `\gcd` into `\min`, `\operatorname{lcm}` into
`\max`, `1` into `0` and divisibility into `\le`, so each claim "if the
atoms H hold, then C" holds for the positive integers if it holds for the
non-negative integers read that way; and such a claim holds as soon as it
holds when every letter is `0` or `1` (a failure at some values gives one at
`0` and `1` by cutting the values at the larger side of the conclusion).
The engine checks the `2^{k}` cases of each claim. A letter bound by
`\exists` is given a term of the `\forall` letters in view, made of
`\gcd` and `\operatorname{lcm}`: with at most four such letters every
term is tried, shortest first; with five, only `1`, the letters and their
`\gcd` and `\operatorname{lcm}` two at a time.

The answer is `PROVED by p-adic valuations, each claim checked with the
values 0 and 1 of its letters`, with a `divisors` certificate that
`checker.c` checks by redoing the count (its chapter 47); the engine also
computes the statement, with its witnesses, on the divisors of 72. Without
`\exists`, a claim that fails at `0` and `1` gives a counterexample with
the letters equal to `1` or `2`: `FALSE`, with a `divisors` certificate in
which the checker computes the statement at those numbers.

**Not decided yet** (`NOT PROVED`, never `FALSE`): a statement with
`\exists` for which no term works, and the statements outside the form, as
"the lattice of the divisors of `n` is Boolean exactly when `n` is
squarefree", which needs `d^{2} \mid n` and a `\forall`-`\exists` that
the terms do not reach.

The blocks `divisor_lattices` and `false_divisor_lattices` of
`quaerens/tests/all.tex` use every construct; `book_lattices` has the claims of
exercise 8.2.4 of Franciosi--de Giovanni.

**The parts of a set up to finiteness** (chapter 72 of `main.c`).
Statements on arbitrary sets, with quantifiers over their parts, Boolean
operations, inclusion and finiteness: the finite parts of a set, the
cofinite ones, and the lattices and rings they form.

```latex
|S| = \infty \implies \lnot \exists U \subseteq S\ (|U| < \infty \land \forall X \subseteq S\ (|X| < \infty \implies X \subseteq U))   % PROVED
\forall X, Y \subseteq S\ (((|X| < \infty \lor |S \setminus X| < \infty) \land (|Y| < \infty \lor |S \setminus Y| < \infty))
    \implies (|X \cap Y| < \infty \lor |S \setminus (X \cap Y)| < \infty))                                                  % PROVED
|S| = \infty \implies \exists X \subseteq S\ (|X| = \infty \land |S \setminus X| = \infty)                                    % PROVED, in ZFC
\lnot \exists U \subseteq S\ (|U| < \infty \land \forall X \subseteq S\ (|X| < \infty \implies X \subseteq U))                % FALSE, S empty
```

- Capital letters are sets; a letter bound by no quantifier is an
  arbitrary set, and the statement must hold for every choice of them.
- `\forall X \subseteq E\ P` reads "for every part `X` of `E`, `P`",
  `\exists X \subseteq E\ P` "there is a part `X` of `E` with `P`";
  several letters after one quantifier, `\forall X, Y \subseteq S`, are
  several quantifiers with the same set.
- Sets are built from the letters and `\emptyset` with `\cup`, `\cap`,
  `\setminus` and `\triangle`; the atoms are `|E| < \infty` (`E` is
  finite), `|E| = \infty` (`E` is infinite), `E = F`, `E \neq F`,
  `E \subseteq F`; the connectives are those of section 4.2.
- At most 5 letters and 6 quantifiers one inside another. A statement on
  sets without `|E| < \infty` or `|E| = \infty` is one of section 5.7, and
  keeps its method; one that the cardinality calculus of section 5.18 reads
  is decided there first.

How it is decided: every object lies in one region of the Venn diagram of
the letters, and the statement depends only on how many elements each
region has, and only up to `2^{q}`, with `q` the number of quantifiers one
inside another, or infinitely many: a part that works for one choice of the
sets divides each region into two parts, and the same region of another
choice of the same kind can be divided into parts of the same kind (an
infinite set is divided into two infinite parts with the axiom of choice,
so every verdict holds in ZFC). The engine gives each region of the free
letters `0, 1, ..., 2^{q}` or infinitely many elements, the objects
outside all the sets always infinitely many, and for each quantifier tries
every way of dividing the regions. The answer is `PROVED by counting the
elements of the regions, finite or infinite, in ZFC`, or `FALSE` with the
sizes of the regions of a counterexample; both carry a `finite-parts`
certificate, which `checker.c` checks by redoing the count (its chapter
47, 47f).

The blocks `finite_parts` and `false_finite_parts` of `quaerens/tests/all.tex` use
every construct; `book_lattices` has the claims of exercises 8.1.11 and
8.2.9 of Franciosi--de Giovanni.

### 5.26 Integrals over sets, curves and surfaces; potentials

An integral over a set, a curve or a surface is written with its domain in
the subscript, as books write it, and followed by `= value`, or by nothing
to ask for the value.

```latex
\int_{\{(x, y) \in \mathbb{R}^{2} \mid 0 \le x \le 1 \land 1 \le y \le 2\}} (x^{2} + y^{2}) \, dx \, dy = \frac{8}{3}   % proved: Fubini
\iiint_{\{(x, y, z) \in \mathbb{R}^{3} \mid x > 0 \land y > 0 \land z > 0 \land x + y + z < 1\}} 1 \, dx \, dy \, dz = \frac{1}{6}   % a volume
\int_{\{(x, y) = (t, t^{2}) \mid t \in [0, 1]\}} x \, ds = \frac{5\sqrt{5} - 1}{12}   % a line integral of a function
\int_{\{(x, y) = (t - \sin t, 1 - \cos t) \mid t \in [0, 2\pi]\}} (2 - y, x) \cdot dP = -2\pi   % the work of a field
\int_{\{(x, y) = (t, 0) \mid t \in [0, 1]\} + \{(x, y) = (1 - t, t) \mid t \in [0, 1]\} + \{(x, y) = (0, 1 - t) \mid t \in [0, 1]\}} (x + y) \, ds = 1 + \sqrt{2}
\int_{\{(x, y, z) \in \mathbb{R}^{3} \mid z = x + y \land 0 \le x \le 1 \land 0 \le y \le 1\}} 1 \, dS = \sqrt{3}   % the area of a graph
\int_{\{(x, y, z) = (u, v, 1 - u - v) \mid (u, v) \in \{(u, v) \in \mathbb{R}^{2} \mid 0 \le u \le 1 \land 0 \le v \le 1 - u\}\}} (x, y, z) \cdot n \, dS = \frac{1}{2}   % a flux
\int_{\partial^{+} \{(x, y) \in \mathbb{R}^{2} \mid x^{2} + y^{2} \le 1\}} (-y, x) \cdot dP = 2\pi   % read, not reduced
\int_{\partial \{(x, y, z) \in \mathbb{R}^{3} \mid 0 \le x \le 1 \land 0 \le y \le 1 \land 0 \le z \le 1\}} (x^{2}, y^{2}, z^{2}) \cdot n \, dS = 3   % outward flux, read
U(x, y) = x^{3} + xy + y^{2} \implies \nabla U = (3x^{2} + y, x + 2y)   % a potential (section 5.6)
```

- **The domain.** A set is `\{(x, y) \in \mathbb{R}^{2} \mid C\}` (or with
  three letters and `\mathbb{R}^{3}`), its conditions joined by `\land`;
  `\iint` and `\iiint` may be written for `\int`. The differentials
  `dx \, dy \, dz` name the letters of the set, in any order. A curve is
  one arc `\{(x, y) = (e_{1}(t), e_{2}(t)) \mid t \in [a, b]\}` (three
  components in space), or several joined by `+`, one after the other, in
  the direction of the parameter. A surface is a set of `\mathbb{R}^{3}`:
  a graph when its first condition is `z = g(x, y)` (or `x = g`, `y = g`),
  otherwise a surface given by an equation; or a parametrization
  `\{(x, y, z) = s(u, v) \mid (u, v) \in K\}`, `K` a set, whose normal is
  `s_{u} \times s_{v}` in the order of the letters written. `\partial^{+}`
  of a plane set is its boundary oriented positively; `\partial` of a set
  of space is its boundary with the outward normal; `\partial` of a
  parametrized surface is its boundary with the orientation induced by the
  normal.
- **The integrand.** A function with `\, dx \, dy`, `\, ds` (along a
  curve) or `\, dS` (over a surface); a field written as a tuple with
  `\cdot dP` (the work along a curve) or `\cdot n \, dS` (the flux through
  a surface). A parameter of the exercise goes under `\forall`:
  `\forall a \in \mathbb{R}^{+}\ (\int_{\ldots} \ldots = \ldots)`.
- **What the engine decides** (chapters 76 and 110). A set written as a
  normal domain, every letter between a lower and an upper bound that
  depend on the letters outside it (`0 < x < 1 \land x^{2} < y < \sqrt{x}`),
  is reduced by Fubini's theorem to single integrals, after proving that
  each lower bound is below its upper bound (76a). Any other set, and a
  normal domain whose single integrals chapter 30 does not compute, goes to
  chapter 110, which decides this family: every double or triple integral
  of a function over a bounded set described by inequalities joined by
  `\land` (with absolute values, roots, logarithms, trigonometric functions),
  when in one of the candidate coordinate systems the sections can be
  computed letter by letter and the single integrals are computed. The
  candidates are the Cartesian coordinates and the polar, cylindrical and
  spherical coordinates whose centre and semi-axes are read from the
  quadratic conditions without mixed terms (`x^{2} + 2y^{2} < 1` gives
  `x = r \cos t`, `y = \sqrt{\frac{1}{2}} r \sin t`; `x^{2} + y^{2} - 4x < 0`
  gives the centre `(2, 0)`), and those centred at the origin. The Jacobian
  determinant is computed from the derivatives and its sign proved on the
  parameters. A section is computed when every condition, divided by its
  positive factors, is a polynomial of degree at most 2 in the inner letter
  (or depends on that letter alone); the cases on the sign of a coefficient
  and on the largest lower bound become conditions on the outer letters, and
  each piece is integrated again with every rule, in another coordinate
  system if needed (threads along `z`, then polar coordinates on the
  shadow). An absolute value splits the set by the sign of its argument; a
  condition `P + C\sqrt{Q} > 0` with `C < 0` is squared. The value of the
  reduction is compared with an independent numerical estimate of the
  integral on the set as written (Halton points); if they disagree the
  verdict is `NOT PROVED`. A curve and a parametrized surface, or a graph,
  are reduced by the definitions, `\int_{a}^{b} f(e(t)) |e'(t)| \, dt`,
  `\int_{a}^{b} F(e(t)) \cdot e'(t) \, dt`, `\int_{K} f(s) |s_{u} \times
  s_{v}|`, `\int_{K} F(s) \cdot (s_{u} \times s_{v})`, and the integral over
  `K` as above. The single integrals are computed and proved by chapter 30
  (section 5.5), each with its certificate when chapter 30 writes one; the
  reduction itself has no certificate, and the verdict says so, with how
  many single integrals have one.

  ```latex
  \int_{\{(x, y) \in \mathbb{R}^{2} \mid 1 < x^{2} + y^{2} < 4 \land x > 0 \land y > 0\}} \frac{xy}{x^{2} + y^{2}} \, dx \, dy = \frac{3}{4}   % polar coordinates
  \int_{\{(x, y) \in \mathbb{R}^{2} \mid x^{2} + 2y^{2} < 1 \land x > 0 \land y > 0\}} xy \, dx \, dy = \frac{1}{16}   % elliptic coordinates
  \int_{\{(x, y, z) \in \mathbb{R}^{3} \mid x^{2} + y^{2} < z < 3x^{2} + 5y^{2} \land z < 8 - x^{2} - 3y^{2}\}} 1 \, dx \, dy \, dz = 4\pi \sqrt{2}
  \int_{\{(x, y, z) \in \mathbb{R}^{3} \mid \sqrt{x^{2} + z^{2}} < y < \frac{1}{2} x + 3\}} x |z| \, dx \, dy \, dz = \frac{384}{5}   % absolute value by cases
  ```
- **Potentials.** "`U` is a potential of `F`" is the gradient identity of
  section 5.6, `U(x, y) = \ldots \implies \nabla U = (P, Q)`, which holds
  wherever both sides are defined.

- **Boundaries** (chapter 111). `\int_{\partial^{+} D} (P, Q) \cdot dP` is
  reduced by Green's formula to `\int_{D} (Q_{x} - P_{y})`;
  `\int_{\partial D} (P, Q, R) \cdot n \, dS` of a set of space by the
  divergence theorem to `\int_{D} (P_{x} + Q_{y} + R_{z})`;
  `\int_{\partial S} (P, Q, R) \cdot dP` of a parametrized surface by
  Stokes's formula to the flux of the curl through `S`, with the normal
  `s_{u} \times s_{v}`. The derivatives are computed, and the premise that
  the field and its derivatives are defined on the closure of the set (or
  on the surface) is proved before the formula is used: a field singular at
  a point of the set is not reduced. The set must be bounded and described
  by inequalities, which gives the piecewise regular boundary the
  theorems ask for.

  ```latex
  \int_{\partial^{+} \{(x, y) \in \mathbb{R}^{2} \mid x^{2} + 4y^{2} \le 4\}} (-y^{3}, x^{3}) \cdot dP = \frac{15}{2}\pi   % Green
  \int_{\partial \{(x, y, z) \in \mathbb{R}^{3} \mid x^{2} + y^{2} < z < 1\}} (x^{2}, y^{2}, z) \cdot n \, dS = \frac{\pi}{2}   % divergence
  \int_{\partial \{(x, y, z) = (u, v, 1 - u - v) \mid (u, v) \in \{(u, v) \in \mathbb{R}^{2} \mid 0 \le u \le 1 \land 0 \le v \le 1 - u\}\}} (z, x, y) \cdot dP = \frac{3}{2}   % Stokes
  ```

- **Curves with parameters, and square roots of squares** (chapter 112).
  The family: every integral `\int_{\gamma} f \, ds` or
  `\int_{\gamma} F \cdot dP` along arcs `x = e(t)`, `t \in [a, b]`, whose
  components, ends, function or field and value contain parameters under
  `\forall` (over `\mathbb{R}` or `\mathbb{R}^{+}`, also with a hypothesis
  before `\implies`), when chapter 30 decides the single integrals that
  remain. Each single integral is asked under the same `\forall`; the lower
  end of each arc is proved to be at most the upper one. In the reduced
  integrand a square root whose radicand is a square, `\sqrt{B^{2}} = |B|`
  (also with sines and cosines: `\sqrt{\sin^{2} t + \cos^{2} t} = 1`,
  `\sqrt{1 - \cos^{2} t} = |\sin t|`), or has a square factor,
  `\sqrt{t^{2} Q} = |t| \sqrt{Q}`, is taken out, and an absolute value
  whose argument has a proved sign on `[a, b]` is removed; the rewriting is
  checked numerically against the integrand. A hypothesis that chapter 30
  does not read (`a > b`) is dropped when the integral does not need it:
  proving the stronger statement proves the original, but refuting it does
  not refute the original, which then stays `NOT PROVED`. When chapter 30
  does not answer with the parameters, an integrand that is a sum of
  functions of the parameters times functions of `t` is integrated by
  linearity, each function of `t` without parameters.

  ```latex
  \forall a, b \in \mathbb{R}^{+}\ (a > b \implies \int_{\{(x, y) = (-a\cos t, b\sin t) \mid t \in [0, \pi]\}} (y^{2}, x^{2}) \cdot dP = \frac{4}{3} a b^{2})
  \forall a \in \mathbb{R}^{+}\ (\int_{\{(x, y) = (a \cos t, a \sin t) \mid t \in [0, \frac{\pi}{3}]\}} x \, ds = \frac{\sqrt{3}}{2} a^{2})
  \int_{\{(x, y, z) = (t^{2}, t^{3} - t^{2}, t^{2}) \mid t \in [1, 2]\}} \sqrt{12 + 9x - 12\sqrt{z}} \, ds = \frac{95}{4}
  ```

- **Surfaces given by an equation** (chapter 113). The family: every
  integral `\int_{S} f \, dS` over `S = \{E(x, y, z) = 0\}` cut by
  inequalities joined by `\land`, when `E` is a polynomial of degree at
  most 2 in one of the letters of a candidate coordinate system of
  chapter 110 (Cartesian, cylindrical or spherical, with centre and
  semi-axes read from `E` and the conditions) that is not an angle, and the
  integrals over the parameters are computed. Each root of `E` in that
  letter is a branch, a parametrized surface over the two other letters;
  each branch is checked to lie on the surface exactly, its element of area
  is `|\nabla E| \, |\det D\Phi| / |\partial_{v} (E \circ \Phi)|`, and
  the branches are summed. Spheres, cylinders, cones, paraboloids written
  as equations, hyperboloids of one and two sheets, ellipsoids. An
  integral `\int_{\partial D} f \, dS` over the boundary of a solid
  described by inequalities is the sum over the pieces where one condition
  holds with equality and the others hold, each a surface given by an
  equation (a piece equal to an earlier one is counted once).

  ```latex
  \int_{\{(x, y, z) \in \mathbb{R}^{3} \mid x^{2} + y^{2} = 1 \land -1 \le z \le 1\}} (z^{2} - 2xy) \, dS = \frac{4}{3} \pi
  \int_{\{(x, y, z) \in \mathbb{R}^{3} \mid z^{2} - x^{2} - y^{2} = 1 \land 0 \le x^{2} + y^{2} \le 4\}} 1 \, dS   % two sheets
  ```

- **Parameters over sets and surfaces** (chapter 114). Every integral over
  a set, a graph, a parametrized surface, a surface given by an equation,
  or the boundary of a plane set or of a solid with a field (Green's
  formula, the divergence theorem, Stokes's formula), written under
  `\forall` of real parameters (over `\mathbb{R}` or `\mathbb{R}^{+}`,
  also with a hypothesis before `\implies`), when the set has no
  parameters, or loses them with a dilation `x_{i} \mapsto \lambda_{i}
  x_{i}` where each `\lambda_{i}` is a monomial in parameters proved
  positive (for a surface given by an equation, the same `\lambda` for
  every letter). The parameters of the integrand are constants of the
  reduction; the value is a formula in the parameters, compared with the
  one written under the same `\forall`, and refuted at a choice of
  positive values where they differ. A request receives the formula.
  Not handled: a parameter in the centre of the set (`(x - 1)^{2} + y^{2}
  \le b`), a radius that may be negative, a single integral that chapter
  30 does not compute with the parameters as constants, the boundary of a
  solid divided into its pieces (`\int_{\partial D} f \, dS`).

  ```latex
  \forall R \in \mathbb{R}^{+}\ (\int_{\{(x, y, z) \in \mathbb{R}^{3} \mid x^{2} + y^{2} + z^{2} = R^{2}\}} 1 \, dS = 4\pi R^{2})
  \forall a, b \in \mathbb{R}^{+}\ (\int_{\{(x, y) \in \mathbb{R}^{2} \mid \frac{x^{2}}{a^{2}} + \frac{y^{2}}{b^{2}} \le 1\}} x^{2} \, dx \, dy = \frac{\pi a^{3} b}{4})
  \forall a \in \mathbb{R}\ (\int_{\partial^{+} \{(x, y) \in \mathbb{R}^{2} \mid x^{2} + y^{2} \le 1\}} (2x^{2} + y^{2}, axy) \cdot dP = 0)
  ```

Not handled yet: a change of variables that is not one of the candidates
(`u = xy`, `v = \frac{x}{y^{2}}`), an unbounded set (an improper integral), a
condition of degree higher than 2 in every possible inner letter, a single
integral that chapter 30 does not compute, the boundary of a plane set
without its orientation (`\partial D` with `\cdot dP`), the flux through
a surface given by an equation (its
orientation is not written: write it parametrized), the parameters that
chapter 114 does not take out of a set. Such statements are read and answered `NOT PROVED`
with the reason. The notation has no gradient identity restricted to a
subset, no "there is no potential", and no arbitrary function inside a
field of several variables.

The blocks `book_multiple_integrals`, `book_curve_surface_integrals`,
`book_potentials`, their beyond blocks and false companions in
`quaerens/tests/all.tex` (chapters 3, 4 and 5 of S. Lancelotti, *Esercizi di
Analisi Matematica II*) use every construct.

### 5.30 Least and greatest solutions of systems of finite sets

A system of equations and inclusions between finite sets, with its least
(`\operatorname{lfp}`) or greatest (`\operatorname{gfp}`) solution: the
mathematics under the program analyses of 5.12 (Nielson, Nielson and
Hankin, *Principles of Program Analysis*, chapter 1 and Appendix A).

```latex
\operatorname{lfp}\left(X = \{a\} \cup Y,\ Y \supseteq X \cap \{a, b\}\right)                     % SOLVED: X = \{a\} \land Y = \{a\}
\operatorname{lfp}\left(X = \{a\} \cup Y,\ Y \supseteq X \cap \{a, b\}\right) \models a \in Y      % PROVED
\operatorname{gfp}\left(X = Y \cap \{a, b\},\ Y \subseteq X \cup \{c\}\right)                      % SOLVED: X = \{a, b\} \land Y = \{a, b, c\}
\operatorname{lfp}\left(\{\mathbf{fn}\ x \Rightarrow [x]^{1}\} \subseteq \widehat{C}(2) \implies \widehat{C}(4) \subseteq \widehat{\rho}(x),\ \ldots\right)
```

- **Elements** are written objects of syntax, listed between `\{` and
  `\}`: `(x, ?)`, `7`, `a + b`, `\mathbf{fn}\ x \Rightarrow [x]^{1}`. Two
  elements are equal when they are written with the same symbols, spaces
  apart: `1 + 1` is not `2`. A set given by a property (`\{(y, \ell) \mid
  \ell \in L\}`) is not read: its elements are listed. `\emptyset` and `\{\}`
  are the empty set.
- **Names** of sets are any text that does not start with a parenthesis or
  a brace: `X`, `A_{3}`, `\operatorname{RD}_{entry}(1)`, `\widehat{C}(2)`.
  Every name in the system is an unknown set.
- **Constraints**, separated by commas: `X = E` (at most one per set, and
  then no other constraint on it); in a least solution `X \supseteq E` or
  `E \subseteq X`, possibly preceded by conditions `A_1 \subseteq Y_1 \land
  \ldots \implies`, with `A_i` written sets (the conditional constraints of
  Control Flow Analysis, section 1.4); in a greatest solution `X
  \subseteq E` or `E \supseteq X`, without conditions.
- **Expressions** use `\cup`, `\cap` and `\setminus` (binding tighter than
  `\cup`), parentheses, written sets and names. The right side of
  `\setminus` contains no name: so the operator of the system is monotone,
  and by the theorem of Knaster and Tarski the least solution exists.
- **The greatest solution** is taken among the tuples of subsets of the
  universe `U` of the elements written in the system; a set without
  constraints is `U` there, and `\emptyset` in the least solution.
- **Claims** after `\models`, joined by `\land`: `X = A`, `X \subseteq A`,
  `X \supseteq A` or `A \subseteq X`, `e \in X`, `e \notin X`, with `A` a
  written set and `X` a set of the system.

Without claims the statement asks for the solution, and the answer is
`SOLVED`, written as claims `X = \{\ldots\} \land Y = \ldots` in the order in
which the system bounds its sets (that answer is read back). With claims
the verdict is `PROVED` or `FALSE`, with the element that separates a
claim from the solution:

```
   1. SOLVED by the least fixed point (chaotic iteration), certificate checked: X = \{a\} \land Y = \{a\}
   2. FALSE: counterexample (z, 2) \in \operatorname{RD}_{entry}(6) in the least solution; certificate checked
```

The solution is computed by chaotic iteration with a worklist (Table 1.5
and chapter 6 of the book). The certificate does not repeat the iteration:
it lists the elements in the order in which they entered (or, for the
greatest solution, were removed), each with the number of the constraint
that justifies it, and `checker` checks that each is justified by the
elements before it and that the result satisfies every constraint; then
the claims, or the answer. The theorem it proves is written at the top of
chapter 53 of `checker.c`.

**Abstract states.** A system whose constraints write `\mapsto` is a
system over the lattice of Constant Propagation (section 2.3.3 of the
book), `(Var \to \mathbb{Z}^{\top})_{\bot}`: a state is `\bot` or gives each
letter an integer or `\top`, ordered letter by letter with `n \sqsubseteq
\top`.

```latex
\operatorname{lfp}\left(A \sqsupseteq \{x \mapsto 1, y \mapsto \top\},\ B \sqsupseteq A \sqcup A[x \mapsto x + 1]\right)
    % SOLVED: A = \{x \mapsto 1, y \mapsto \top\} \land B = \{x \mapsto \top, y \mapsto \top\}
\operatorname{lfp}\left(A = \{x \mapsto 1, y \mapsto \top\},\ B = A[y \mapsto 2x]\right) \models B(y) = 2   % PROVED
```

- **Constraints**: `X \sqsupseteq E` or `X = E` (one equation per state,
  and then no other constraint).
- **Expressions**: `\bot`, a written state that gives a value to every
  letter of the system (`\{x \mapsto 1, y \mapsto \top\}`), a name,
  joins `E \sqcup F`, and updates `E[x \mapsto a]`: the state `E` with `x`
  equal to `a` computed on it with abstract arithmetic (integers, letters,
  `+`, `-`, `\cdot` or juxtaposition, the minus sign, parentheses, and
  `\top` for any value); an operand `\top` gives `\top`, and `\bot[x
  \mapsto a]` is `\bot`.
- **Claims**: `X = \bot`, `X = \{\ldots\}`, `X(x) = 3`, `X(x) = \top`.

The least solution is computed by chaotic iteration with a worklist (Table
2.8 of the book); the certificate `fixpoint-states` lists the updates in
order, each with its constraint and the new state, and `checker` recomputes
each join and then every constraint (chapter 54 of `checker.c`, where the
theorem is written). The system is written in the certificate in a line
form, translated by the engine from the statement it read.

**Joins over all paths.** The same system with `\operatorname{mop}` in
place of `\operatorname{lfp}` asks for its MOP solution (section 2.4.2 of
the book): for each name, the join of the states that the constraints give
when they are followed one at a time, without joining on the way.

```latex
\operatorname{mop}\left(A \sqsupseteq \{x \mapsto 1, y \mapsto \top\},\ B \sqsupseteq A[x \mapsto -x] \sqcup A,\ C = B[y \mapsto x \cdot x]\right)
    % SOLVED: A = \{x \mapsto 1, y \mapsto \top\} \land B = \{x \mapsto \top, y \mapsto \top\} \land C = \{x \mapsto \top, y \mapsto 1\}
\operatorname{mop}\left(A \sqsupseteq \{x \mapsto 0\},\ A \sqsupseteq A[x \mapsto x + 1]\right)          % NOT PROVED: infinitely many states
```

The system is read over finite sets of states: `\bot` is the empty set, a
written state the set that contains it, a name an unknown set, `\sqcup` the
union, and an update is applied to every state of a set. The answer joins
the states of each set of the least solution (`\bot` for an empty set), and
the claims (the same as above) are about that join. It always lies below
the least solution of the `\operatorname{lfp}` system (Lemma 2.32), and
equals it when the updates distribute over joins. The sets may be infinite
(a counter that grows around a loop), and the MOP solution of Constant
Propagation is not computable in general (Lemma 2.31): when the sets hold
more than 4096 states the verdict is `NOT PROVED`, with that reason. The
certificate `fixpoint-paths` lists the states in the order in which they
were found, each with the constraint that gives it from the states before
it; `checker` checks each, checks that every constraint applied to the sets
gives states already in them, and computes the joins (chapter 55 of
`checker.c`).

**Shape graphs.** A system whose constraints write `f^{SA}` or an abstract
location `n_{...}` is a system over sets of shape graphs, the lattice
`\mathcal{P}(SG)` of the Shape Analysis of section 2.6 of the book. It
reads any such system: any written compatible graphs, any statements of
the pointer language, any number of letters and selectors within the
limits below.

```latex
\operatorname{lfp}\left(A = \{(\emptyset, \emptyset, \emptyset)\},\ B = f^{SA}_{[\mathbf{malloc}\ x]}(A),\ C = f^{SA}_{[x.\mathtt{cdr} := x]}(B)\right)
    % SOLVED: ... C = \{(\{(x, n_{\{x\}})\}, \{(n_{\{x\}}, \mathtt{cdr}, n_{\{x\}})\}, \emptyset)\}
\operatorname{lfp}\left(A = \{G\},\ B = f^{SA}_{[x := y.\mathtt{sel}]}(A)\right) \models B = \{G_1, \ldots, G_6\}   % PROVED (Figure 2.20)
```

- **A shape graph** is `(S, H, is)`: `S` is `\emptyset` or `\{(x, n_{\{x\}}), \ldots\}`,
  `H` is `\emptyset` or `\{(n_{\{x\}}, \mathtt{cdr}, n_{\emptyset}), \ldots\}`, `is` is
  `\emptyset` or `\{n_{\emptyset}, \ldots\}`. An abstract location is
  `n_{\emptyset}` or `n_{\{x, y\}}`; letters are lowercase latin letters,
  selectors words written with `\mathtt{}`. Two graphs are equal when their
  three sets are, in whatever order they are written. A graph must be
  compatible (the five invariants of page 114 of the book); otherwise the
  statement is not read, and the reason names the invariant.
- **Constraints**: `X = E` (one per set, and then no other constraint) or
  `X \supseteq E`; `E` is a union `\cup` of written sets (`\emptyset` or
  `\{G, \ldots\}`), names, and transfer functions `f^{SA}_{[s]}(X)` applied
  to a name.
- **Statements** inside `f^{SA}_{[\,]}`: `p := a` or `\mathbf{malloc}\ p`,
  with `p` a letter or `x.\mathtt{sel}`, and `a` a pointer `p`, `\mathbf{nil}`,
  or an arithmetic of integers and pointers (`+`, `-`, `\cdot`, the minus
  sign, parentheses), which gives an integer and is treated as
  `\mathbf{nil}` (the analysis does not tell integers, `\mathbf{nil}` and
  undefined values apart).
- **Claims**: `X = A`, `X \subseteq A`, `X \supseteq A` or `A \subseteq X`,
  `G \in X`, `G \notin X`, with `A` a written set and `G` a graph.

The transfer functions are those of section 2.6.3: `[x := a]` removes
`x` (kill, the strong nullification), `[x := y]` adds `x` to the location of
`y`, `[x := y.\mathtt{sel}]` follows its three cases (a `\mathbf{nil}` or
missing field; a location `n_U`, renamed `n_{U \cup \{x\}}`; or the
summary location, from which a cell is materialized), `[x.\mathtt{sel} :=
a]` and `[x.\mathtt{sel} := y]` remove and add the edge (with the sharing
rules of Figures 2.21 and 2.22), `[\mathbf{malloc}\ x]` gives `x` a new
location, and the statements with a field on both sides, or with the same
letter on both sides, go through a fresh letter as the book says. **One
correction:** in case 3 the book asks the new sharing information `is''` to
map back exactly onto `is'`; since `is` only says which locations *may* be
shared (and the book keeps a location in it when it cannot tell), that
loses real states (the block `ppa_ch2_shape_correction` of
`quaerens/tests/all.tex` has a two-statement program where the book's rule claims
that two different cells are the same). Quaerens asks `is''` to map back
*into* `is'`; where `is'` is empty, as in every example of the book, the two
rules give the same graphs. The least solution is computed fact by fact
(each new graph is pushed once through the constraints that read its set);
the certificate `fixpoint-shapes` lists the graphs, the constraints and the
facts in order, and `checker` recomputes every transfer function with its
own shape graphs (chapter 56 of `checker.c`). Past 200000 graphs, 2^18
candidate graphs in one materialization, or 2^26 units of work, the
verdict is `NOT PROVED` with the reason.

The section `fixed_points` of `quaerens/tests/all.tex` has the systems of the book's
chapter 1 (the equations and constraints of Reaching Definitions for the
factorial program, and the constraints of the Control Flow Analysis of
Example 1.2), with their solutions, right and wrong, and small systems
that are not from a book; and the transfer functions of the figures of
section 2.6, right and wrong.

**Systems of intervals (chapter 4).** A system whose constraints are
`X \sqsupseteq E` between intervals of integers (Example 4.10: `\bot` or
`[a, b]` with `a` an integer or `-\infty`, `b` an integer or `+\infty`),
without `\mapsto`, is a system of intervals:

```latex
\operatorname{lfp}\left(X \sqsupseteq [0, 0],\ Y \sqsupseteq X \sqcap [-\infty, 9],\ X \sqsupseteq Y + 1\right)
    % SOLVED: X = [0, 10] \land Y = [0, 9]
\operatorname{lfp}_{\nabla}\left(X \sqsupseteq [0, 0],\ X \sqsupseteq X + 1\right)
    % SOLVED: X \sqsubseteq [0, +\infty]
\operatorname{lfp}\left(N \sqsupseteq [1, 100],\ I \sqsupseteq [0, 0],\ B \sqsupseteq I \sqcap [-\infty, \sup(N) - 1],\ I \sqsupseteq B + 1\right)
    \models I \sqsubseteq [0, 100]   % PROVED
```

- Expressions: integers (`3` is `[3, 3]`), written intervals, names, `+`,
  `-`, `\cdot` (interval arithmetic: the product has the least and the
  greatest of the four products of the ends, with `0 \cdot \infty = 0`),
  the minus sign, `\sqcup` (the least interval containing both), `\sqcap`
  (the intersection), parentheses, and intervals whose ends are computed:
  `[\inf(E) + c, \sup(F) - d]`, with `\inf(\bot) = +\infty` and
  `\sup(\bot) = -\infty`. `\inf` is read only on the left and `\sup` only
  on the right: the other way the interval would shrink as the system
  grows, and the least solution would not exist. This is how the filter of
  a test is written: after `x < y`, `x \sqcap [-\infty, \sup(y) - 1]`.
- `\operatorname{lfp}(...)` asks for the least solution: `SOLVED` if the
  iteration from `\bot` (every name computed from the values of the round
  before) stops within 2000 rounds, `NOT PROVED` otherwise.
- `\operatorname{lfp}_{\nabla}(...)` asks for the upper approximation of
  section 4.2: the widening `\nabla_K` of Example 4.15, with `K` the
  integers written in the system, until the operator is reductive; then the
  narrowing `\Delta_N` of Example 4.18, with `N` the largest absolute value
  in `K`. The answer `X \sqsubseteq [\ldots]` gives upper bounds of the
  least solution. It takes no claims.
- Claims after `\models` speak of the least solution: `X \sqsubseteq [a, b]`,
  `[a, b] \sqsubseteq X`, `X = [a, b]`, `k \in X`, `k \notin X`. They are
  decided with the two approximations: the iterates from `\bot` are below
  the least solution, the point of the widening is above it (Tarski, since
  the operator is reductive there). A claim that neither decides is `NOT
  PROVED`.

The certificate `fixpoint-intervals` has the system, the number of
iterations from `\bot` (which the checker recomputes by itself), the
reductive point (the checker verifies `F(P) \sqsubseteq P`) and the claims
with the verdict. The integers stay below `2^{60}`; beyond, the verdict
says that the computation leaves the integers of the machine. The blocks
`interval_claims`, `false_interval_claims` and `wrong_interval_systems` of
`quaerens/tests/all.tex` use every construct; `tools/fuzz/fuzz_intervals.py`
compares the answers with an oracle that iterates and widens in Python.

**Galois connections given by extraction functions (chapter 4).** A
statement `\operatorname{galois}(\ldots) \models \ldots` defines functions
on the integers and asks about the Galois connections they give (sections
4.3--4.5 of the book): an extraction function `\eta : \mathbb{Z}^n \to D`,
with `D` finite, gives `\alpha_{\eta}(V') = \{\eta(v) \mid v \in V'\}` and
`\gamma_{\eta}(D') = \{v \mid \eta(v) \in D'\}` (page 237).

```latex
\operatorname{galois}\left(\operatorname{sign}(z) = \begin{cases} - & z < 0 \\ 0 & z = 0 \\ + & z > 0 \end{cases},\
    \operatorname{twosigns}(z_1, z_2) = (\operatorname{sign}(z_1), \operatorname{sign}(z_2))\right)
    \models \alpha_{\operatorname{twosigns}}(\{(z, -z) \mid z \in \mathbb{Z}\})
    % SOLVED: \alpha_{\operatorname{twosigns}}(\{(z, -z) \mid z \in \mathbb{Z}\}) = \{(-, +), (0, 0), (+, -)\}
\operatorname{galois}\left(\ldots,\ \operatorname{plus}(z_1, z_2) = z_1 + z_2\right)
    \models \alpha_{\operatorname{sign}} \circ \operatorname{plus} \circ \gamma_{\operatorname{twosigns}}      % SOLVED: the table of Example 4.40
\operatorname{galois}\left(\ldots\right) \models \alpha_{\operatorname{signparity}} \circ \gamma_{\operatorname{signparity}} = \lambda m.m
    % FALSE: (0, \mathit{odd}) is the description of no integer point (Example 4.28)
```

- **Definitions**, separated by commas, each using only the functions
  defined before it: `F(z_1, \ldots, z_n) = ` followed by cases
  `\begin{cases} d & C \\ \ldots \end{cases}` (a function by cases, with
  descriptions as values), by a tuple of functions that give descriptions,
  `(\operatorname{sign}(z_1), \operatorname{range}(|z_1| - |z_2|))`, by one such
  call (a composition), or by an integer term (a function with integer
  values, such as `|z_1| - |z_2|`). Names are `\operatorname{word}`, a
  Greek letter such as `\eta`, or a latin letter, with an optional index;
  letters are latin, with an optional index.
- **Descriptions** are written text, equal when written with the same
  symbols: `-`, `0`, `<-1`, `\mathit{odd}`, and tuples `(-, +, <-1)`. The
  codomain of a function by cases is the set of the values of its cases; that
  of a tuple is the product of the codomains (so `Sign \times Parity`
  contains `(0, \mathit{odd})`, which no integer has). The cases must form a
  function: two cases with different values never hold at the same point,
  and some case always holds. This is proved first, with the method below;
  otherwise the statement is `UNSUPPORTED`, with the point that breaks it.
- **Conditions and terms** are those of integer arithmetic without
  quantifiers: integers, letters, `+`, `-`, products (`3z`, `2 \cdot |x|`),
  `|t|`, powers `x^{2}`, calls of integer functions, comparisons (also in
  chains), `t \equiv c \pmod{m}`, `m \mid t`, `m \nmid t`, `\lnot`, `\land`,
  `\lor`, `\implies`, `\iff`.
- **Sets** of `\mathbb{Z}^n`: `\mathbb{Z}`, `\mathbb{Z}^{n}`, `\mathbb{Z}
  \times \mathbb{Z}`, written points `\{0, 1, 3\}` or `\{(1, 2), (0, 0)\}`,
  `\{(x, y) \in \mathbb{Z}^{2} \mid C\}`, images `\{(z, 3z) \mid z \in
  \mathbb{Z}\}` or `\{2z \mid z \in \mathbb{Z} \land z > 0\}`, and
  concretisations `\gamma_{F}(D)`.
- **Items** after `\models`, joined by `\land`, all requests or all claims:
  `\alpha_{F}(S)` and `F[S]` (the same set: the descriptions of the elements
  of `S`), `\varsigma_{F}(D)` (the reduction, `D \cap F[\mathbb{Z}^n]`,
  Exercise 4.14), `(\alpha_{G} \circ h \circ \gamma_{F})(D)` (the operation
  induced by an integer function `h` applied pointwise, section 4.5.1; `h`
  may be left out), and the whole table `\alpha_{G} \circ h \circ
  \gamma_{F}` on the single descriptions, which determines it; with `= D`
  each becomes a claim. Other claims: `d \in \alpha_{F}(S)`, `d \notin
  \ldots`, `\gamma_{F}(D_1) = \gamma_{F}(D_2)` (or `\ne`), and `\alpha_{F}
  \circ \gamma_{F} = \lambda m.m` (a Galois insertion: true exactly when `F`
  is surjective, Lemma 4.27). A description written in an item must be in
  the codomain of its function.

Every item reduces to facts "the description `e` is the description of
some element of `S`". Each is decided with a witness (a point found in a
box around the origin, or by climbing back the elimination below), computed
again with exact integers, or with a refutation: the formula is split by
the residues of the letters modulo the moduli of its congruences and by
the signs of its absolute values, written in disjunctive normal form, and
every branch has linear constraints that Fourier--Motzkin elimination with
integer rounding contradicts. A comparison that is not linear (`x^{2} +
y^{2} < 100`) is left out of a refutation, which is sound (a weaker branch
without integer points); where it would be needed, the fact stays open and
the verdict is `NOT PROVED`, with the description and the set. The
certificate `galois` carries the definitions, the refutations that make
the cases a function, the facts and the claims; `checker` expands the
definitions itself, recomputes the witnesses and checks each refutation
case by case and branch by branch (chapter 58 of `checker.c`, where the
theorem is written). The blocks `galois_claims`, `false_galois_claims`,
`book_ppa_ch4_galois_requests`, `ppa_ch4_unseen_galois` and
`wrong_galois_statements` of `quaerens/tests/all.tex` have the examples of the book
(4.21, 4.28, 4.32--4.40), Exercise 4.21, functions the book does not use,
wrong claims and malformed statements; `tools/fuzz/fuzz_galois.py` compares
the answers with a separate computation over a box of integers.

**The intervals of sets of integers (Examples 4.19 and 4.26).** The
connection `(\mathcal{P}(\mathbb{Z}), \alpha_{\mathit{ZI}},
\gamma_{\mathit{ZI}}, \mathit{Interval})` is written with these names, and
a statement that uses only them has no definitions:

```latex
\operatorname{galois} \models \alpha_{\mathit{ZI}}(\{2z \mid z \in \mathbb{Z} \land z > 0\})
    % SOLVED: \alpha_{\mathit{ZI}}(\{2z \mid z \in \mathbb{Z} \land z > 0\}) = [2, +\infty]
\operatorname{galois} \models \alpha_{\mathit{ZI}}(\gamma_{\mathit{ZI}}([0, 3])) = [0, 3]   % PROVED
```

- `\gamma_{\mathit{ZI}}(I)`, with `I` an interval `[a, b]` or `\bot` (as in
  the systems of intervals), is the set `\{z \in \mathbb{Z} \mid a \le z
  \le b\}` and can be written wherever a set is written, also inside
  `\alpha_{F}` of an extraction function.
- `\alpha_{\mathit{ZI}}(S)` asks for the smallest interval that contains the
  set of integers `S` (`\bot` if it is empty); `\alpha_{\mathit{ZI}}(S) = I`
  claims it. A finite end is an element of `S` with a refutation of the
  elements beyond it; an infinite end is a ray `w + s\,d`, `s \ge 0`, inside
  the set, along which the head of `S` (an affine term) goes beyond every
  bound. Without either, the verdict is `NOT PROVED` (for example with a
  condition that is not linear, `z^{2} < 50`).

**Induced widening on integer sets (Exercise 4.23).** Write
`S \nabla_{K} T` after `\operatorname{galois} \models`. Each operand
may be a finite union of finite integer sets, `\emptyset`, `\mathbb{Z}`,
and concretized intervals `\gamma_{\mathit{ZI}}(I)`. The finite threshold
set `K` is explicit. Append `= \gamma_{\mathit{ZI}}(I)` to check a claim.

```latex
\operatorname{galois} \models \{2\} \nabla_{\{-4,6\}} \{0,4\}
    % SOLVED: \gamma_{\mathit{ZI}}([-4, 6])
```

For arbitrary subsets of the integers, take their extended infima and
suprema, writing `(a,b)` for the endpoints of the first hull and `(c,d)`
for the second. The empty set has formal endpoints
`(+\infty,-\infty)`. The following formula gives the full concrete set
asked for in the exercise.

- The lower bound stays at `a` when `a <= c`. Otherwise it is the greatest
  threshold at most `c`, with default `-\infty`.
- The upper bound stays at `b` when `d <= b`. Otherwise it is the least
  threshold at least `d`, with default `+\infty`.
- Return all integers between those bounds. Two empty operands give the
  empty set. Each operand is contained in the result. In an iterated
  widening, each moving bound passes strictly outward through a finite
  threshold set or reaches infinity, so both bounds eventually stabilize.

The independent `integer-set-widening` certificate binds the original
source, the written concrete set and the polarity of an equality.
Finite input integers have absolute value below `2^60`, as in the
interval system. The dedicated block and the standalone checker tests
cover moved endpoints, changed operand order and altered conclusions.

**Galois connections given by tables (Example 4.25, Exercise 4.13).** A
statement whose definitions declare finite lattices and the rows of a
table `\gamma_{X}(m) = v` asks whether the table is the upper adjoint of a
Galois connection:

```latex
\operatorname{galois}\left(\mathit{Sign'} = (\{\bot, -, 0, +, -0, 0+, \top\}, \{\bot \sqsubseteq -, \bot \sqsubseteq 0, \bot \sqsubseteq +,
    - \sqsubseteq -0, 0 \sqsubseteq -0, 0 \sqsubseteq 0+, + \sqsubseteq 0+, -0 \sqsubseteq \top, 0+ \sqsubseteq \top\}),\
    \gamma_{\mathit{IS'}}(\top) = [-\infty, +\infty],\ \ldots,\ \gamma_{\mathit{IS'}}(\bot) = \bot\right)
  \models \exists \alpha\ \forall l \in \mathit{Interval}\ \forall m \in \mathit{Sign'}\ (\alpha(l) \sqsubseteq m \iff l \sqsubseteq \gamma_{\mathit{IS'}}(m))
    % PROVED (Exercise 4.13)
```

- A lattice is declared as `\mathit{S} = \{a, \ldots\}`, a finite set of at
  most 6 atoms whose lattice is `\mathcal{P}(\mathit{S})` (elements written
  `\{a, b\}` or `\emptyset`), or as `\mathit{L} = (\{a, \ldots\}, \{a
  \sqsubseteq b, \ldots\})`, at most 64 elements with pairs that generate the
  order (the pairs of its Hasse diagram); the order must be antisymmetric
  and every pair must have a meet and a join. Names are `\mathit{word}`,
  with optional primes; elements are atoms such as `-`, `0+`, `\top`.
- The rows `\gamma_{X}(m) = v` give every element of the domain once; `v`
  is an interval (the codomain is then `\mathit{Interval}`) or an element
  of a declared lattice.
- Items: the adjunction `\exists \alpha\ \forall l \in A\ \forall m \in B\
  (\alpha(l) \sqsubseteq m \iff l \sqsubseteq \gamma_{X}(m))` (Proposition
  4.20), with `A` the codomain of `\gamma_{X}` (`\mathit{Interval}`,
  `\mathcal{P}(\mathit{S})` or a lattice name) and `B` its domain; the
  value `\alpha_{X}(l)` of the lower adjoint, asked or claimed (`=
  m`); the insertion `\alpha_{X} \circ \gamma_{X} = \lambda m.m`. A request
  for `\alpha_{X}` when there is no lower adjoint is `FALSE`, with the
  reason.
- A Moore family (Appendix A, Example A.3), with the declared lattices
  only: `\forall Y' \subseteq F\ (\bigsqcap Y' \in F)`, with `F` a set of
  elements of one declared lattice, written the same twice. It holds when
  `F` contains the greatest element (the meet of the empty subset) and the
  meet of each pair of its elements; a refutation names the missing meet.
- The decision is Lemma A.4: the table is completely multiplicative, hence
  the upper adjoint of a connection (Lemmas 4.22, 4.23), exactly when it is
  monotone, sends the greatest element to the greatest element and
  preserves the meet of every pair of incomparable elements;
  `\alpha_{X}(l) = \bigsqcap\{m \mid l \sqsubseteq \gamma_{X}(m)\}`. A
  refutation names the condition that fails, with its values. The
  certificate `galois-table` has only the data: `checker` redoes the
  computation (chapter 185 of `checker.c`).

The blocks `book_ppa_ch4_interval_galois`, `false_interval_galois_claims`,
`ppa_ch4_unseen_interval_galois`, `book_ppa_ch4_galois_tables`,
`false_galois_tables`, `ppa_ch4_galois_table_requests`,
`wrong_galois_table_statements`, `book_ppa_appA_moore_families` and
`book_ppa_appA_false_moore_families` of `quaerens/tests/all.tex` use every construct;
`tools/fuzz/fuzz_galois_intervals.py` compares the answers with an oracle
over boxes of integers and over every subset of the lattice.

### 5.29 Several angles: identities, implications and counterexamples

Statements about several independent angles, as in spherical trigonometry and
navigation (the sides and angles of a spherical triangle, the latitude, the
declination and the hour angle of a star), are written with a prefix of
`\forall` over real letters, each over `\mathbb{R}` or over an interval whose
endpoints are integer multiples of `\frac{\pi}{2}` (open or closed, or
`\pm\infty`), followed by a body without quantifiers:

- connectives (`\land`, `\lor`, `\implies`, `\iff`, `\lnot`) and comparisons
  (`=`, `\ne`, `<`, `\le`, `>`, `\ge`);
- numbers, `+`, `-`, products, quotients and integer powers of `\sin`,
  `\cos`, `\tan` and `\cot` of a linear combination of the letters with
  rational coefficients plus a multiple of `\frac{\pi}{2}`: `\sin(a + b)`,
  `\cos\left(\frac{\pi}{2} - \varphi\right)`, `\sin^{2}\left(\frac{p}{2}\right)`,
  `\tan(\pi - s)`;
- a comparison of one letter with a multiple of `\frac{\pi}{2}`, such as
  `\alpha = \frac{\pi}{2}`, `c \ne \frac{\pi}{2}`, `p > \frac{\pi}{2}`, read
  on the interval of the letter (where the sine or the cosine is monotone, or,
  for `=`, where the angle is determined by its sine and cosine);
- a product of letters compared with 0, such as `\varphi\delta > 0`, when
  every letter ranges inside `(-\pi, \pi)`;
- `\arcsin`, `\arccos` and `\arctan` only in an equality with a letter,
  `h = \arcsin(E)`: it says that `\sin h = E` and that `h` lies in
  `\left[-\frac{\pi}{2}, \frac{\pi}{2}\right]` (`[0, \pi]` for `\arccos`,
  `\left(-\frac{\pi}{2}, \frac{\pi}{2}\right)` for `\arctan`).

A theorem "in every spherical triangle" is written as an implication from the
three relations of the law of cosines, with the six letters in `(0, \pi)`; a
right triangle adds `\alpha = \frac{\pi}{2}`. As everywhere, a comparison is
true only where both sides are defined: write the condition `\cos c \ne 0`,
or `c \ne \frac{\pi}{2}`, where a tangent needs it.

```latex
\forall a, b, c, \alpha, \beta, \gamma \in (0, \pi)\ \left(\cos a = \cos b\cos c + \sin b\sin c\cos\alpha \land \cos b = \cos c\cos a + \sin c\sin a\cos\beta \land \cos c = \cos a\cos b + \sin a\sin b\cos\gamma \implies \frac{\sin\alpha}{\sin a} = \frac{\sin\beta}{\sin b}\right)   % proved, certified
\forall \varphi, \delta \in \mathbb{R}\ \left(\sin\varphi\sin\delta + \cos\varphi\cos\delta = \cos(\varphi - \delta)\right)   % proved, certified
\forall \delta \in \left(-\frac{\pi}{2}, \frac{\pi}{2}\right)\ \forall p \in \mathbb{R}\ \left(\sin 0\sin\delta + \cos 0\cos\delta\cos p > 0 \iff \cos p > 0\right)   % proved, certified
\forall a, b, c \in (0, \pi)\ \left(\cos a = \cos b\cos c \implies a < \frac{\pi}{2}\right)   % false: \sin a = 1, \cos a = 0; \sin b = 1, \cos b = 0; \sin c = 1, \cos c = 0
\forall \varphi, \delta \in \left(-\frac{\pi}{2}, \frac{\pi}{2}\right)\ \forall p, z \in (0, \pi)\ \left(z \ne \frac{\pi}{2} \land \cot\left(\frac{\pi}{2} - \delta\right)\sin\left(\frac{\pi}{2} - \varphi\right) = \cos\left(\frac{\pi}{2} - \varphi\right)\cos p + \sin p\cot z \implies z = \arctan\left(\frac{\sin p}{\tan\delta\cos\varphi - \sin\varphi\cos p}\right)\right)   % false: an obtuse z
```

How it is decided (chapters 80 and 81 of `main.c`). Every letter `x` becomes
the two numbers `s_x = \sin\frac{x}{d}` and `c_x = \cos\frac{x}{d}`, with
`s_x^{2} + c_x^{2} = 1`, where `d` is the largest denominator of `x` in the
arguments; the addition formulas turn the statement into comparisons between
polynomials, and the statement into a conjunction of clauses. Each clause is
refuted: assuming all its comparisons false, a polynomial that must be zero
(a combination of the assumptions and of the circles, found with the
characteristic sets of Ritt and Wu) is shown nonzero by the signs that the
intervals give. Where the algebra gives an angle only up to sign, as the law of
cosines gives the sine of an angle of the triangle, the positive square root
is chosen by the sign of the interval: that is how the law of sines follows.
A clause that cannot be refuted may be false: the program then looks for a
point where every sine and cosine is rational,
`\left(\frac{2t}{1 + t^{2}}, \frac{1 - t^{2}}{1 + t^{2}}\right)`, solving the
equations that fix an angle when the others are chosen, and computes there
exactly. A counterexample is printed as the sines and cosines of the letters
(of `\frac{x}{d}` for a letter with half angles), each in its interval.

Both verdicts come with an `angles` certificate, which `checker` checks by
itself (chapters 51 and 52 of `checker.c`): it translates the statement again,
recomputes every identity with its own polynomials and every sign, and
computes the statement exactly at the point of a counterexample.

What is not handled yet, and stays `UNSUPPORTED` or `NOT PROVED`: quantifiers
inside the statement (`\exists p` for the rising of a star); a comparison of a
combination of several letters with a constant (`|\varphi| + |\delta| <
\frac{\pi}{2}`), which can only be left out of a proof; constants in the
arguments that are not multiples of `\frac{\pi}{2}` (`\sin\frac{\pi}{6}`);
inverse functions inside an expression; roots, logarithms and absolute values
of trigonometric expressions; and conclusions that need true inequalities
between polynomials beyond the signs of their monomials, such as
`\cos\alpha \le 1` written as `1 - \cos\alpha \ge 0`. The blocks
`book_trigonometry_vol3`, `book_trigonometry_vol3_results`,
`book_trigonometry_vol3_beyond` and `false_trigonometry_vol3` of
`quaerens/tests/all.tex` hold the textbook (Monaco and Raiola, *Trigonometria Vol. 3*).

### 5.35 Hypotheses with "for every" inside the statement: the array property fragment

The hypotheses of a statement about maps without a rule (section 5.8) may
also stand inside the conclusion, under the `\forall` whose letters they
name. This is how the proof obligation of a loop that scans an array is
written, with an invariant "for every `k` before `i`":

```latex
f \colon \mathbb{Z} \to \mathbb{Z} \implies \forall i \in \mathbb{Z}\ ((\forall k \in \mathbb{Z}\ (0 \le k \land k < i \implies f(k) \ge 0) \land f(i) \ge 0)
    \implies \forall k \in \mathbb{Z}\ (0 \le k \land k < i + 1 \implies f(k) \ge 0))                % proved
f \colon \mathbb{Z} \to \mathbb{Z} \implies \forall i \in \mathbb{Z}\ (\forall k \in \mathbb{Z}\ (0 \le k \land k < i \implies f(k) \ge 0)
    \implies \forall k \in \mathbb{Z}\ (0 \le k \land k < i + 1 \implies f(k) \ge 0))                % false: i = 0, k = 0, f(0) = -1
f \colon \mathbb{Z} \to \mathbb{Z} \implies \forall n \in \mathbb{Z}\ ((n \ge 1 \land \forall j, k \in \mathbb{Z}\ (0 \le j \land j \le k \land k < n \implies f(j) \le f(k)))
    \implies f(0) \le f(n - 1))                                                                       % proved: a sorted array
```

The form (rule 18p-140 of `main.c`). The conclusion is read from the top:
a `\forall` adds a letter, an implication that contains a quantifier adds
the parts of its premise as hypotheses and goes on with its conclusion, and
the first condition without quantifiers is what must hold. Each hypothesis
is a condition without quantifiers, or a chain of `\forall` followed by a
condition without quantifiers, as in section 5.8; it may name the letters
bound before it, but not bind one of them again. The letters of the chain
are different. A "there is" inside a hypothesis is not handled.

The method. The hypotheses are taken, as in section 5.8, at the points
that the applications name, and also at the *index terms*: the arguments
of the applications that do not depend on the letters of a hypothesis, and
the bounds of its guards (`i` for `k \le i`, `i - 1` for `k < i`, `i + 1`
for `i < k`, the lower end of the set of a letter). Then the
Fourier–Motzkin elimination decides the statement with the letters, and
the answer is `PROVED by instances of the hypotheses and Fourier-Motzkin
elimination`, with a `functions` certificate.

`FALSE`, among the integers, when every hypothesis with `\forall` lies in
the *array property fragment* (Bradley, Manna and Sipma, 2006): its letters
appear in comparisons only as the whole argument of a map of one argument,
`f(k)`, or in the guard (to the left of the implication) in comparisons
`k \le e`, `k < e`, `k = e` with an expression `e` without them, with
coefficient 1 or -1, or `j \le k`, `j = k` between two of them. Then a
point of the elimination that satisfies every instance at the index terms
gives a true counterexample: each map takes its value at the greatest point
of its table not above the argument (at the least one, below all of them),
and the answer reads `FALSE: counterexample i = 0, k = 0, f(0) = -1, f(-1)
= 0`. The checker computes the index points by itself and evaluates every
hypothesis at all of them (chapter 65 of `checker.c`).

Outside the fragment (`f(k + 1)`, a letter compared with a value of a map
as in `f(k) \ge k`, a guard `k \ne n`, `2k < n` or under `\iff`, an
operation of two arguments, rational or real letters) the instances are
still taken, and they prove what they can; a point that satisfies them is
not a counterexample, and the answer is `NOT PROVED`. Inside the fragment
the method is complete as far as the elimination among the integers is
(18p-20 rounds, and a point with a coordinate that is not an integer gives
no maps), and as far as its limits: each instance with a guard multiplies
the cases of the elimination, and past the limit of the checker the answer
is `NOT PROVED`, with the reason.

The blocks `first_order_array_properties`, `first_order_beyond_fragment`
and their false companions in `quaerens/tests/all.tex` use every construct.

**Many hypotheses about arbitrary sets.** A statement of section 5.8 may
have hundreds of hypotheses, as the problems of the TPTP library do once
written in this notation: declarations, then one hypothesis per axiom, most
of them already a disjunction under its `\forall`, and a conclusion.

```latex
(P \subseteq S \land Q \subseteq S \land U \subseteq S \land a \in S \land a \in P
    \land \forall x \in S\ (x \notin P \lor x \in Q) \land \forall x \in S\ (x \notin Q \lor x \in U)) \implies a \in U   % proved
(R \subseteq S \times S \land P \subseteq S \land a \in S \land (a, a) \notin R
    \land \forall z \in S\ (\forall x \in S\ ((x, z) \in R) \lor z \in P)) \implies a \in P             % proved
```

Nothing changes in how they are written; three things change in how they
are decided (chapter 28 of `main.c`).

- When the clause saturation with its usual clauses finds no refutation, it
  is tried again with the textbook clausal form (rule 28u-20): the
  conjunction of the hypotheses is split, a hypothesis that is already a
  clause stays one clause, and only a conjunction, an existential or an
  equivalence in the middle of a clause is given a name. The certificate
  says `clausify flat`, and the checker builds the same clauses by itself
  (chapter 66 of `checker.c`). Statements with quantifiers over parts keep
  the usual clauses only.
- The proof by instances (28b--28e) is tried also when the models with one
  element for each set are too many to try: until 8 December 2026 the answer
  was then `NOT PROVED: the models with few elements are too many to try`.
  A proof is checked by its certificate, which holds for every choice of the
  sets, finite, infinite or empty.
- The search for a counterexample and the searches for a proof take turns in
  fixed slices of work (28g-1), so a counterexample is not kept waiting
  behind a long search for instances. The same statement gets the same
  verdict on every machine.

The blocks `first_order_flat_clauses`, `first_order_without_small_models`,
`first_order_pattern_stack` and `false_first_order_flat_clauses` in
`quaerens/tests/all.tex` use these cases.

The `first-order-source` certificate binds first-order proofs and
countermodels to the original LaTeX. Its version 1 reader supports named
arbitrary sets, quantified elements, explicitly declared constants, unary
subsets, binary relations, and functions of one or two arguments.
Declarations belong in the conjunction in the outer premise. Equality
and disequality of elements, membership in declared predicates, Boolean
connectives, and the hypothesis `S \ne \emptyset` retain their scope.
The checker independently reconstructs the signature and the formula
before validating the proof steps or evaluating the countermodel. Use
`checker --expect SOURCE true FILE` for proofs and `false` for
countermodels. Certifying a different formula requires its own source,
even when the two strings differ only by a bound variable name.

The historical `saturation`, `structure` and `counterexample` formats
still verify the statements written inside them. Inputs using constructed
sets, quantifiers over subsets or the search for an example can retain
those historical formats. They do not authenticate an external LaTeX
request.

### 5.36 Letters over all groups: examples, counterexamples, and the arithmetic of orders

A letter can run over all groups, written `\forall G \in \mathbf{Grp}` or
`\exists G_{1}, G_{2} \in \mathbf{Grp}`, in the notation of section 5.13:
each such letter is a group of its own, with its elements (`\forall x \in
G`), subgroups (`\forall H \le G`), normal subgroups, quotients `G / N`,
orders and indices, homomorphisms `\mathrm{Hom}(G_{1}, G_{2})` and
automorphisms `\mathrm{Aut}(G)`. `|G| < \infty` says that `G` is finite,
`|G| = \infty` that it is infinite; `\infty` stands only as a side of a
comparison `=`, `\neq`, `<`, `\le`, `>`, `\ge`, never inside an operation.

```latex
\exists G_{1}, G_{2} \in \mathbf{Grp}\ (G_{1} \not\cong G_{2} \land \exists H_{1} \trianglelefteq G_{1}\ \exists H_{2} \trianglelefteq G_{2}\ (H_{1} \cong H_{2} \land G_{1} / H_{1} \cong G_{2} / H_{2}))   % PROVED
\exists G_{1}, G_{2} \in \mathbf{Grp}\ (G_{1} \not\cong G_{2} \land \mathrm{Aut}(G_{1}) \cong \mathrm{Aut}(G_{2}))    % PROVED
\lnot \forall G \in \mathbf{Grp}\ \forall x, y \in G\ (x y = y x)                                             % PROVED
\forall G \in \mathbf{Grp}\ \forall H, K \trianglelefteq G\ (H \cong K \implies G / H \cong G / K)              % FALSE
\forall G \in \mathbf{Grp}\ (|G| < \infty \implies \forall H, K \le G\ (H \le K \implies |G : H| = |G : K| \cdot |K : H|))   % PROVED
\forall G \in \mathbf{Grp}\ (|G| < \infty \implies \forall H \le G\ (|H| \mid |G|))                            % PROVED
\forall G \in \mathbf{Grp}\ ((|G| < \infty \land 2 \mid |G|) \implies \exists x \in G\ (x \neq \mathrm{id} \land x^{2} = \mathrm{id}))   % NOT PROVED
```

**The family decided** (chapter 105 of `main.c`): statements whose head,
after an optional `\lnot`, is a chain of quantifiers of one kind over
`\mathbf{Grp}` (at most four letters), with below them a formula of
section 5.13 about the groups so named.

- `\exists G \in \mathbf{Grp}\ F`, or `\lnot \forall G \in \mathbf{Grp}\ F`:
  the engine seeks groups among the small groups for which `F` holds (does
  not hold); an example found gives `PROVED by a group found among the
  small groups`, with the groups named in the proof.
- `\forall G \in \mathbf{Grp}\ F`, or `\lnot \exists G \in \mathbf{Grp}\ F`:
  a counterexample found gives `FALSE`, with the groups named in the
  verdict.
- With a chain that says "for every", the proof of chapter 106 (below)
  competes with the search, in slices of work units taken in turn: the
  first certified answer wins.
- Otherwise `NOT PROVED`: no example or counterexample among the groups
  tried proves nothing about the others.

**The small groups** are all the groups of order at most 15 up to
isomorphism, and some of order 16 to 60 (the abelian groups of order 16,
`D_{16}`, `D_{8} \times \mathbb{Z}_{2}`, `Q_{8} \times \mathbb{Z}_{2}`,
`D_{18}`, `S_{3} \times \mathbb{Z}_{3}`, `\mathbb{Z}_{6} \times
\mathbb{Z}_{3}`, the Frobenius groups of order 20 and 21, `D_{20}`,
`S_{4}`, `A_{4} \times \mathbb{Z}_{2}`, `S_{3} \times \mathbb{Z}_{4}`,
`S_{3} \times \mathbb{Z}_{2} \times \mathbb{Z}_{2}`, `A_{5}`), each a
group of permutations given by generators, tried from the smallest; a
choice of several letters is tried in the order of its largest group. A
choice out of reach of the computation (the automorphisms of a group with
more than 32 elements) is skipped; the work budget (`--model-steps`)
stops the search.

**The certificate** writes each letter over `\mathbf{Grp}` with the group
found: `(exists-group v S F)` and `(forall-group v S F)`, with `inf` for
`\infty`. The checker (chapter 70 of `checker.c`) checks that `S` is a
group, computes the statement with it, and accepts only if every
`exists-group` stands where a witness proves the claim and every
`forall-group` where a counterexample refutes it.

**Proofs for every group: the arithmetic of orders** (chapter 106 of
`main.c`, chapter 71 of `checker.c`). The family proved: statements in
which every letter of a group, of a subgroup (`\forall H \le G`,
`\forall N \trianglelefteq G`) or of a homomorphism (`\forall f \in
\mathrm{Hom}(G_{1}, G_{2})`) is universal (`\forall`, or `\lnot \exists`),
and whose claim follows from Lagrange's theorem, the tower of indices
(`|A : C| = |A : B| \, |B : C|`), the bound `|K : H \cap K| \le |G : H|`,
the product formula (`|HK| \, |H \cap K| = |H| \, |K|`, `HK \subseteq G`)
and the homomorphism theorem (`|S| = |f(S)| \, |\ker f \cap S|`),
instantiated on the subgroups the statement names, with propositional
reasoning and linear arithmetic on the logarithms of the orders. What the
method reads:

- comparisons `=`, `\neq`, `<`, `\le`, `>`, `\ge` between products and
  written powers of orders and indices: `|G| < |H|^{2}`, `|G : H \cap K|
  \le |G : H| \cdot |G : K|`; the only constant is `1`;
- finiteness: `|X| < \infty`, `|X| = \infty`, also of an index, for
  groups that may be infinite;
- equalities and inclusions between `G`, its subgroups, `H \cap K`,
  `HK` written `\{h k \mid h \in H, k \in K\}`, `f(H)`, `\ker f`,
  `\{\mathrm{id}\}`;
- divisibilities `a \mid b` and `a \nmid b` between products of orders
  and indices, with the facts that give them: Lagrange (`|H|` and `|G :
  H|` divide `|G|`), the tower (`|G : K|` divides `|G : H|` for `H \le
  K`), the homomorphism theorem (`|f(S)|` divides `|S|`), a number that is
  another times a product of orders and indices, and a divisor that is at
  most the number it divides;
- a hypothesis `\forall d \in \mathbb{N}\ B(d)` (rule 45e), used on every
  order and index of the statement (`B` with an order in place of `d`):
  so "the index is a prime" gives `|G : K| = 1` or `|G : K| = |G : H|`
  for a divisor `|G : K|`; and when `B` says that two numbers are coprime,
  also Euclid's lemma (two coprime divisors of a number have their product
  as a divisor);
- `|G : H| = 1` with `H \le G` gives `H = G`.

Everything else (a constant other than 1, a sum, an element, a quantifier
that is not universal, a `\forall d` in the claim) is an opaque atom,
free to hold or not: the method then proves only what follows without
it. A proof
gives `PROVED by the arithmetic of orders and indices`; its written proof
lists the facts used. The certificate (`certificate group-orders`) carries
the statement, with `(grp)` as the domain of a letter over all groups, the
facts by name and arguments, and the tree of cases; the checker rebuilds
the statement and each fact, checks that the fact applies, and checks
each case.

Equal sets are substituted with three facts about any sets: two sets are
equal when each contains the other, inclusion is transitive, and a set
contained in `A` and in `B` is contained in `A \cap B`. They are
instantiated only toward the inclusions the statement writes, so from
`H = G_{1}` and `\ker f \subseteq G_{1}` the method reaches `\ker f
\subseteq H`, and from `H = K` it reaches `K \subseteq H \cap K`.

**Products with a normal subgroup** (rule 106b-3). For every letter `N`
of `\forall N \trianglelefteq K` and every subgroup `H` contained in `K`
that the statement names (a letter or an image `f(S)`), the method builds
the product `HN` itself, even when the statement does not write it: `HN`
is a subgroup, because `N` is normal. A product written in the statement,
`\{h n \mid h \in H, n \in N\}` or `\{n h \mid n \in N, h \in H\}`, is a
subgroup in the same way, also with `\ker f` as the normal factor (the
kernel is normal in the domain). On every such product it uses:

- the second isomorphism theorem in both directions, `|HN : N| = |H : H
  \cap N|` and `|HN : H| = |N : H \cap N|`, both finite or both
  infinite, with `|HN : N|` dividing `|H|` when `H` is finite;
- `H \subseteq HN`, `N \subseteq HN`, and `HN \subseteq G` for every
  subgroup `G` that contains `H` and `N`; and the tower of indices through
  `HN` for every index `|A : B|` with `B \subseteq HN \subseteq A`.

So "a finite subgroup whose order is coprime to the index of a normal
subgroup lies in it" is proved: `|HN : N|` divides `|H|` and `|G : N|`,
hence it is 1, hence `H = H \cap N`. With `N` only a subgroup, not normal,
nothing of this applies. Four more rules belong to the same step:

- `|G / N|`, with `N` normal in `G` (a letter of `\forall N
  \trianglelefteq G`, or `\ker f` with `G` the domain of `f`), is read as
  the index `|G : N|`: the quotient is the set of the cosets of `N`;
- a divisibility `a \mid b` written in the statement follows from `a =
  b` (so `|G_{1} : \ker f| \mid |f(G_{1})|`);
- divisibility is transitive: from a divisibility that a fact gives, `a
  \mid b`, and one that the statement or a hypothesis `\forall d` asks
  for, `a \mid c`, the method looks for the fact that gives `b \mid c`
  (Lagrange, the tower, the homomorphism theorem), and joins the two;
- `H \cap K` and `K \cap H` are the same set.

The equalities of the second isomorphism theorem are between cardinals:
the method compares numbers only when they are finite, so `|HN : N| = |H :
H \cap N|` in an infinite group without finiteness hypotheses stays NOT
PROVED.

Not reached yet: a divisibility that follows from an equality between
products only through a third factor (`|H| \mid |\{h k \mid h \in H, k
\in K\}| \cdot |H \cap K|`), a `\forall d` in the claim, coprime divisors
of coprime numbers (exercise 3.2.23), and counting arguments (an involution
paired with its inverse, the conjugates of a subgroup).

The blocks `group_letters` and `book_group_examples` of `quaerens/tests/all.tex`,
with their false companions, use every construct of the search;
`group_orders`, `normal_products` and `book_group_orders` hold theorems
about every group proved by the arithmetic of orders; `book_group_letters_beyond` holds
theorems of the book about every finite group, written in this notation
and not decided yet. Every block has its false companions, which the
search refutes.
`tools/fuzz/fuzz_group_letters.py` generates unseen statements of the
family and checks them against its own catalog of all the groups of order
at most 15.

### 5.46 Letters over all metric spaces, normed spaces and vector spaces

A letter can run over all metric spaces, written `\forall (X, d) \in
\mathbf{Met}`: `X` is any set (possibly empty) and `d` any distance on it.
Several spaces are listed together, `\forall (X, d_{X}), (Y, d_{Y}) \in
\mathbf{Met}`. `\forall V \in \mathbf{Vec}` runs over all real vector
spaces, and `\forall (V, \|\cdot\|) \in \mathbf{Nrm}` over all real normed
spaces, with the norm written `\|x\|`. These letters stand at the head of
the statement, after an optional `\lnot`, all with the same quantifier
(`\forall` or `\exists`); a set cannot be quantified inside a formula.

```latex
\forall (X, d) \in \mathbf{Met}\ \forall \varphi \colon X \to X\ (((x, y) \mapsto d(\varphi(x), \varphi(y))) \in \mathrm{Dist}(X) \iff \forall x, y \in X\ (\varphi(x) = \varphi(y) \implies x = y))   % PROVED
\forall (X, d) \in \mathbf{Met}\ \forall \varphi \colon X \to X\ ((x, y) \mapsto d(\varphi(x), \varphi(y))) \in \mathrm{Dist}(X)   % FALSE: X with 2 points
\forall V \in \mathbf{Vec}\ \forall d \in \mathrm{Dist}(V)\ \forall r \in \mathbb{R}^{+}\ \forall x \in V\ (\forall \varepsilon \in \mathbb{R}^{+}\ \exists y \in V\ (d(y, 0) < r \land d(y, x) < \varepsilon) \implies d(x, 0) \le r)   % PROVED
```

Inside the formula:

- letters of the points and of the vectors: `\forall x, y \in X`, `\exists w \in
  W`; of the reals and of the indices: `\forall \varepsilon \in
  \mathbb{R}^{+}`, `\forall t \in [0, T)`, `\forall \rho \in (0, 1)`,
  `\forall n \in \mathbb{N}` (from 1), `\mathbb{N}_{0}` (from 0); a domain
  is a guard, so `\forall x \in S\ F` is `\forall x\ (x \in S \implies F)`
  and `\exists x \in S\ F` is `\exists x\ (x \in S \land F)`;
- maps: `\forall \varphi \colon X \to X`, `\forall f \colon X \to Y`,
  `\forall \varphi \colon [0, +\infty) \to \mathbb{R}`, families `\forall f
  \colon [0, T) \times X \to Y` applied as `f_{t}(x)` or `f(t, x)`,
  sequences `\forall x \in X^{\mathbb{N}}` with values `x_{n}`, sequences of
  indices `\mathbb{N}^{\mathbb{N}}`; a map with an interval as domain is read
  as defined on all of `\mathbb{R}`, and the statement says what it says only
  on the interval (where every application has its argument in the domain
  the two readings agree);
- subsets `\forall D \subseteq X`, subspaces `\forall W \le V` (the
  subspace axioms become a hypothesis), sequences of subsets `\forall K
  \colon \mathbb{N} \to \mathcal{P}(X)` with `x \in K_{n}`; membership `x
  \in D`, `x \notin W`;
- distances and norms as letters: `\forall d \in \mathrm{Dist}(V)`,
  `\exists N \in \mathrm{Norm}(V)`; `E \in \mathrm{Dist}(X)` (with `E` a
  letter or `(x, y) \mapsto e`) says that `E` satisfies the four axioms,
  `E(x, y) \ge 0`, `E(x, y) = 0 \iff x = y`, `E(x, y) = E(y, x)`, `E(x, z)
  \le E(x, y) + E(y, z)`; `N \in \mathrm{Norm}(V)` the four axioms of a
  norm, with `N(t x) = |t| N(x)`;
- terms: `+`, `-`, products (a real times a vector, `t x`), `\frac{a}{k}`
  with `k` a number, powers with a small integer exponent, `|a|`,
  `\min(a, b)`, `\max(a, b)`, `\|v\|`, the vector `0`;
- limits, written out by the reader: `\lim_{n \to \infty} e = L` is
  `\forall \varepsilon > 0\ \exists N \in \mathbb{N}\ \forall n \ge N\ (|e
  - L| < \varepsilon)`; `\lim_{t \to c^{+}} e = L` (and `c^{-}`, `c`) the
  same with `\delta`. Convergence in a space is written `\lim_{n \to \infty}
  d(x_{n}, x) = 0`; Cauchy sequences, completeness, density, continuity,
  closures and balls are written with these quantifiers.

A quantifier binds what immediately follows it (section 4.2). The
concrete distance on the reals, `((x, y) \mapsto e) \in
\mathrm{Dist}(\mathbb{R})`, is rewritten as the four axioms in the
notation of section 5.3 and decided by Quaerens Math.

**Proofs for every space** (chapter 167 of `main.c`, chapter 122 of
`checker.c`). The negation of the statement, in negation normal form,
starts a first-order tableau with closed instances: a `\forall` gives
instances with the terms of the branch, an `\exists` a new constant, a
disjunction two branches. Instances are chosen by the applications of the
body (`d(x, y)`, `\varphi(x)`, `x_{n}`), by the tolerances of a real
letter (the new real constants, their half and third, the gaps of strict
inequalities, `\varepsilon (1 - \rho)`), by the sums `N_{1} + N_{2}` of
index constants, and the triangle inequality along paths of known
distances. A branch closes by congruence (equal arguments give equal
values) or by a weighted sum of its inequalities that is a false
inequality between numbers (Farkas); products of two inequalities give the
nonlinear steps. The family decided: first-order statements on metric,
normed and vector spaces whose proof uses instances of the hypotheses with
the terms of the problem, equality and linear arithmetic: the axioms of a
distance built from another (`d(\varphi(x), \varphi(y))`, `\varphi(d(x,
y))` with `\varphi` increasing and subadditive, `d_{X} + d_{Y} \circ f`),
closures and balls, translation-invariant and homogeneous distances. A
proof gives `PROVED by a first-order tableau over every metric space`; the
certificate (`certificate metric`) carries the statement and the tree of
steps, and the checker rebuilds every formula and checks every closure.
Not reached: a construction (a sequence defined step by step, a
subsequence), an induction, a theorem that is not among the hypotheses
(the contraction principle, the intermediate value theorem, compactness by
covers), and some proofs with deeply nested `\varepsilon`-`\delta`
hypotheses, beyond the work budget.

**Counterexamples and examples among the finite spaces** (chapter 168).
Each set of points gets one to three points; each map at the head of the
formula a value from a catalog (the distances with values from 1/2 to 3,
all tables of a map between finite sets, piecewise linear functions of a real
variable, families with one value at `t = 0` and another elsewhere,
sequences constant from an index on). Where the formula, computed on the
structure, is false (true for a `\exists` head), the tableau proves it from
the structure's own description: the points are distinct, there are no
other points, the tables and the definitions. The verdict is `FALSE` with
the sizes of the sets, and the certificate carries the structure (`model`,
`carrier`, `table`, `define`). With `\exists` at the head the same
search looks for an example, and the verdict is `PROVED` with the
structure that satisfies the formula; no proof is attempted for the
negation, so such a statement is never `FALSE`. A vector space is
infinite: no finite model reaches it, and a false statement about vector
spaces stays `NOT PROVED`.

The blocks `metric_spaces`, `book_metric_spaces` and their false
companions use every construct; `book_metric_spaces_beyond` holds the
exercises of chapter 1 of Muratori, Punzo and Soave that the engine does
not decide yet, faithfully written. `tools/fuzz/fuzz_metric_spaces.py`
generates unseen statements of the family and checks the answers on its
own finite metric spaces.

### 5.38 Multisets of the values of a map, and witnesses of a "there is"

A multiset is the collection of the values of a map on a stretch of
integers, each counted as many times as it occurs, without the order:

```latex
(a \colon \mathbb{Z} \to \mathbb{Z} \land b \colon \mathbb{Z} \to \mathbb{Z}) \implies \forall n, i, j \in \mathbb{Z}\ (0 \le i \land i < n \land 0 \le j \land j < n
    \land \operatorname{mset}(a, 0, n) = \operatorname{mset}(b, 0, n) \implies \operatorname{mset}(a[i \leftarrow a(j)][j \leftarrow a(i)], 0, n) = \operatorname{mset}(b, 0, n))   % proved
a \colon \mathbb{Z} \to \mathbb{Z} \implies \forall n, i, j \in \mathbb{Z}\ (0 \le i \land i < n \land 0 \le j \land j < n
    \implies \operatorname{mset}(a[i \leftarrow a(j)], 0, n) = \operatorname{mset}(a, 0, n))                                    % not proved: a copy, not a swap
```

- `\operatorname{mset}(F, l, h)` is the multiset of the values `F(k)` for
  the integers `k` with `l \le k < h` (empty if `h \le l`). `F` is a map of
  one argument declared in the premise, without a rule (section 5.8), or a
  map updated at a point, `F[i \leftarrow e]`: equal to `F` except at `i`,
  where it holds `e`; updates are applied from the left.
- A sum of multiset expressions adds the occurrence counts in every
  summand, including repeated summands. The independent checker rebuilds
  the additions and the range obligations for each updated summand.
- For integer polynomial indices, an empty range has count zero. Extending
  `[l,p)` to `[l,p+1)` adds one occurrence of the value at `p` when
  `l <= p`. When `p < l`, the extended range is empty. A singleton counts
  just its element. The optional certificate line `range-counts 1` lets the
  checker reconstruct these counts from the original maps and limits.
  When two ranges of the same map have equal lower and upper endpoints,
  `range-equalities 1` lets the checker reconstruct the conditional equality
  of their counts. Both endpoints and the value being counted are checked.
- A multiset stands only as a side of an equality `=` or a difference
  `\ne` with another multiset: the same values, each the same number of
  times, or not. The statement is among the integers, its letters under a
  chain of `\forall` read as in section 5.35 (hypotheses inside the
  statement). A comparison of multisets may stand anywhere in the
  statement, but neither under a quantifier inside the statement nor under
  `\iff`.

The method (rule 18p-180 of `main.c`). Two multisets are equal when every
integer `v` occurs as many times in both. A new letter `v` stands for any
integer, and the number of times it occurs in each multiset becomes a new
letter, the count: of a map with unexpanded bounds, a letter about which nothing is known; of an
updated map, the count before the update, minus 1 if the old value at the
point was `v`, plus 1 if the new one is. The old value is read over the
write: `F[j \leftarrow d]` at `i` is `d` where `i = j` and `F(i)` elsewhere,
one case per update. The count after an update is that only when the
point lies in the stretch, so an equality to prove also asks that the
points of its updates do, and one among the hypotheses says its counts
only where they do. The reduced statement, without multisets, is decided
by the rule of maps without a rule (section 5.8 and 5.35), or by the
elimination of Fourier and Motzkin when it has no map left. The answer is
`PROVED by counting the occurrences of each value, ...`, with a
`multisets` certificate that `checker` reduces again by itself (chapter 80
of `checker.c`). The rule never answers `FALSE`: a point of the reduced
statement gives the counts values that no map needs to have. Quaerens CS
finds false programs by running them.

Differences, and equalities away from the top (rule 18p-180a, chapter 155
of `checker.c`). `\operatorname{mset}(X) \ne \operatorname{mset}(Y)` is the
negation of the equality: some value occurs a different number of times. An
equality to prove under `\land` and to the right of `\implies` from the
top of the conclusion counts at `v`, as above; one elsewhere in a place
where it must be shown (under `\lor` or `\lnot`, a difference among the
hypotheses) counts at a value of its own, a new letter `w`, which the
proof of the theorem chooses where the multisets differ; one that is known
(an equality among the hypotheses, a difference to prove) holds at every
value, and is taken at `v`, at each `w`, and at the witnesses. A
difference to prove needs a value where the counts differ: the rule tries
the values that the updates of its sides write and erase, one at a time and
then together, and the certificate carries them in a line
`value T_1 ... T_m` after the statement:

```latex
a \colon \mathbb{Z} \to \mathbb{Z} \implies \forall n \in \mathbb{Z}\ (0 < n \land a(0) = 1 \implies \operatorname{mset}(a[0 \leftarrow 2], 0, n) \ne \operatorname{mset}(a, 0, n))   % proved: the value 2
a \colon \mathbb{Z} \to \mathbb{Z} \implies \forall n, i, j \in \mathbb{Z}\ (0 \le i \land i < n \land 0 \le j \land j < n
    \implies \operatorname{mset}(a[i \leftarrow a(j)][j \leftarrow a(i)], 0, n) \ne \operatorname{mset}(a, 0, n))   % not proved: a swap keeps the multiset
```

Not handled: the counts of one map on two different stretches are not
related (`\operatorname{mset}(a, 0, n + 1)` is not known from
`\operatorname{mset}(a, 0, n)` and `a(n)`), nor two multisets joined; a
"for every" among the hypotheses does not enter the counts.

The blocks `multiset_counts`, `false_multiset_counts`,
`multiset_inequality_counts` and `false_multiset_inequality_counts` of
`quaerens/tests/all.tex` use every construct.

**A "there is" in the conclusion.** Next to maps without a rule, a
`\exists k \in \mathbb{Z}\ (B)` may stand in the conclusion, in a positive
position (under `\land`, `\lor`, to the right of `\implies`, with an even
number of negations and left sides of `\implies` above it, not under `\iff`
and not under a quantifier of the conclusion other than the `\forall` of
the statement), with `B` without quantifiers:

```latex
a \colon \mathbb{Z} \to \mathbb{Z} \implies \forall n, m, j \in \mathbb{Z}\ (0 \le j \land j < n \land a(j) = m \land a(n) < m
    \implies \exists k \in \mathbb{Z}\ (0 \le k \land k < n + 1 \land a(k) = a(n)))                     % proved: k = n
```

Rule 18p-181 replaces it with `B` at a witness: a term of the statement in
the letters of the `\forall` above it, among the arguments of the
applications, the bounds of the guards of `k` in `B` (`e` for `k = e`,
`k \le e`, `e \le k`; `e - 1` for `k < e`; `e + 1` for `e < k`) and those
letters, at most six. It tries each term alone, then the disjunction of the
first two, of the first three, and so on (a witness that changes with the
case, after an `\mathbf{if}`). The statement with the witnesses is stronger,
and when the rule of maps without a rule proves it the answer is
`PROVED by witnesses among the terms, ...`, with a `witnesses` certificate
whose `witness` entries the checker substitutes by itself (chapter 81 of
`checker.c`). The rule never answers `FALSE`. The blocks
`witness_statements` and `false_witness_statements` use every construct.

**There is with several letters.** The `\exists` may bind a chain of
letters, `\exists i, j \in \mathbb{Z}\ (B)`, at most three (rule 18p-181a):
the witness is a tuple of terms, one per letter, substituted together. The
candidates of each letter are those above, with the arguments of the maps
that `B` applies to that very letter first, so that the witnesses written by
the same term (`d = |a(k) - b(l)|`) stand at the same place of every list;
the tuples tried are the aligned ones (the `k`-th of every list), then the
others in diagonal order. The `witness` entry of the certificate lists the
terms of each tuple one after the other.

```latex
(a \colon \mathbb{Z} \to \mathbb{Z} \land b \colon \mathbb{Z} \to \mathbb{Z}) \implies \forall m, n \in \mathbb{Z}\ (0 \le m \land 0 \le n \land a(m) = b(n)
    \implies \exists i, j \in \mathbb{Z}\ (0 \le i \land 0 \le j \land a(i) = b(j)))   % proved: (i, j) = (m, n)
```

When no tuple and no disjunction of the first ones proves the statement, and
`B` has comparisons that do not name the letters of the `\exists` (as
`y + a(x) \ge z` after a conditional), the witness is chosen case by case
(rule 18p-181b): for every combination of the values of at most three such
comparisons, a tuple with which the statement holds in that case; then the
disjunction of the tuples chosen is proved, with the usual certificate. Next
to maps of one argument, operations of two arguments may stand
(`\ast`, the maps of the functions over arrays of section 5.12); their
arguments are candidates where `B` puts the letter in the same place.

**Many cases: the negation by branches.** The elimination of 18p-20 writes
the negation of a condition as a list of cases (section 5.35), and stops
past the limit of the checker, $4096$ cases: twelve hypotheses
`(a \le 0 \lor 1 \le a)` are already too many, even if none of them
matters. Rule 18p-183 then searches the cases by branches (Davis, Logemann
and Loveland, with the theory, DPLL(T)): it takes one comparison at a time,
true or false (for `=` and `\neq`, `A < B`, `A = B` or `B < A`), the one
that the point of the case still open violates; a branch ends as soon as the
comparisons taken, with what the negation then requires, are impossible, or
when the condition is already true there; and a split whose first branch
ends without using the value of its comparison is removed. The certificate
carries the tree, `tree s 26 c l s 27 c l c` (`s J` splits on the comparison
numbered `J`, `c` and `l` are the leaves), and the checker numbers the
comparisons, evaluates the condition and derives the cases by itself
(chapter 83 of `checker.c`). Where the cases of the list are few, nothing
changes. A false statement keeps an open branch, whose point is checked on
the statement as written. The blocks `case_tree_statements`,
`false_case_tree_statements`, `witness_chain_statements` and
`false_witness_chain_statements` use every construct.

**Quotients and remainders next to maps.** A statement with maps without a
rule may also take `\operatorname{div}` and `\bmod` between letters
(section 5.12, the binary search of an array):

```latex
a \colon \mathbb{Z} \to \mathbb{Z} \implies \forall l, h \in \mathbb{Z}\ (l < h \land a(l) = 0 \implies (l + h) \operatorname{div} 2 < h)   % proved
```

Rule 18p-182 gives every pair of a quotient and a remainder written the
same way two new letters with the definition of Euclidean division, as
rule 18p-23 does without maps, and the rule of maps without a rule decides
the statement with the new letters (a `quotients` certificate, chapter 82
of `checker.c`). `\operatorname{xor}` next to maps is not handled. The
rule never answers `FALSE`. The blocks `quotient_map_statements` and
`false_quotient_map_statements` use every construct.

A quotient or a remainder of a letter bound inside the statement (the
parent `(j - 1) \operatorname{div} 2` of a heap, under `\forall j`), or in
the rules of a map given in the premise (`G(y, x \bmod y) = G(x, y)`), is
read by rule 18p-182a as the value of a map of two arguments, about which
only Euclidean division is assumed: the definition, split into the range of
the remainder and `a = b q + r`, and four of its consequences of first
degree, which help where the divisor is a letter (two numbers `x < z` with
the same remainder differ by at least `|b|`; a dividend between `0` and
`|b| - 1` is its own remainder, with quotient `0`; subtracting `b` from
the dividend keeps the remainder and lowers the quotient by one). A
remainder of a sum with an already reduced index, `((h + 1) \bmod c + j)
\bmod c`, is read as `(h + 1 + j) \bmod c`. The certificate is a
`quotients` certificate with a `division` entry (chapter 223 of
`checker.c`, which writes the laws by itself):

```latex
(g \colon \mathbb{Z} \to \mathbb{Z}) \implies \forall a, b \in \mathbb{Z}\ (\forall j \in \mathbb{Z}\ (1 \le j < a \implies g((j - 1) \operatorname{div} 2) \le g(j)) \implies (1 \le b \land b < a \implies g((b - 1) \operatorname{div} 2) \le g(b)))   % proved
(a \colon \mathbb{Z} \to \mathbb{Z}) \implies \forall h, c, d, t \in \mathbb{Z}\ (0 < c \land 0 \le d \land d < t \land t < 2c \land (h + d) \bmod c = (h + t) \bmod c \land a(d) = 0 \implies a(t) = 0)   % not proved: false at c = 1
```

The blocks `quotient_bound_statements` and `false_quotient_bound_statements`
use every construct. When the elimination gives no point (products of
letters and values of maps, as in the steps of the power by squaring), the
congruences whose arguments the equalities of the statement already make
equal are taken first (18p-22g; a letter that its integer bounds leave with
one value counts as an equality), and among the facts that a point refutes
those without products come first (18p-22h).

### 5.31 Geometry: points, lengths, angles, areas

Statements of Euclidean geometry, in the plane or in space, written as books
write them but with every hypothesis in the formula. Points are capital
letters, with primes or subscripts (`A'`, `P_{1}`), quantified over
`\mathbb{E}^{2}` (the plane) or `\mathbb{E}^{3}` (space); real letters are
lowercase and quantified over `\mathbb{R}` or `\mathbb{R}^{+}`.

```latex
\forall A, B, C \in \mathbb{E}^{2}\ ((\triangle ABC \land |AB| = |AC|) \implies \angle ABC = \angle ACB)   % PROVED: base angles
\forall A, B, C, M, N \in \mathbb{E}^{2}\ ((B \ne C \land M = \frac{A + B}{2} \land N = \frac{A + C}{2}) \implies MN \parallel BC)
\forall A, B, C \in \mathbb{E}^{2}\ (\angle BAC = 90^{\circ} \implies |BC|^{2} = |AB|^{2} + |AC|^{2})   % Pythagoras
\forall A, B, C, D \in \mathbb{E}^{2}\ ((A \ne B \land D \in \overline{AB} \land |AD| = 3 \land |DB| = 7) \implies |AB| = 10)
\forall A, B, C \in \mathbb{E}^{2}\ (\triangle ABC \implies \angle BAC + \angle ABC + \angle BCA = 180^{\circ})
\forall A, B, C, O \in \mathbb{E}^{2}\ \forall x \in \mathbb{R}\ ((O \in \overline{AB} \land O \ne A \land O \ne B \land C \ne O
    \land \angle AOC = (3x)^{\circ} \land \angle COB = (x + 20)^{\circ}) \implies x)          % SOLVED: x = 40
\forall A, B \in \mathbb{E}^{2}\ ((A = (1, 2) \land B = (4, 6)) \implies |AB|)             % SOLVED: |AB| = 5
\forall A, B, C, D, K, L, M, N \in \mathbb{E}^{3}\ ((K = \frac{A + B}{2} \land L = \frac{C + D}{2} \land M = \frac{A + C}{2}
    \land N = \frac{B + D}{2}) \implies \frac{K + L}{2} = \frac{M + N}{2})
```

**What each object means, in coordinates.** A point is the vector of its
coordinates in `\mathbb{R}^{2}` (or `\mathbb{R}^{3}`), so every statement has
one meaning:

- `|AB|` is the distance `\sqrt{(x_B - x_A)^{2} + (y_B - y_A)^{2}}`;
- `\angle ABC` is the measure, in radians, in `[0, \pi]`, of the angle
  between the vectors `A - B` and `C - B`; `x^{\circ}` is `x \pi / 180`, so
  `\angle ABC = 60^{\circ}` reads as in the books;
- `AB \parallel CD` and `AB \perp CD`: the vectors `B - A` and `D - C` have
  zero cross product, or zero dot product;
- `P \in \overleftrightarrow{AB}`, `\overline{AB}`, `\overrightarrow{AB}`:
  `P = A + t (B - A)` with `t` real, in `[0, 1]`, or `t \ge 0`;
  `P \in \operatorname{int}\angle AOC`: `P = O + s (A - O) + t (C - O)` with
  `s, t > 0`;
- `\triangle ABC`: `A`, `B`, `C` are not collinear;
  `\triangle ABC \cong \triangle DEF`: `|AB| = |DE|`, `|BC| = |EF|`,
  `|CA| = |FD|`; `\triangle ABC \sim \triangle DEF`: the three ratios of
  corresponding sides are equal; `\overline{AB} \cong \overline{CD}` is
  `|AB| = |CD|`, `\angle ABC \cong \angle DEF` is the equality of the
  measures;
- `\operatorname{area}(P_{1} \ldots P_{n})` is half the absolute value of the
  shoelace sum (the area of the polygon when it is simple), in the plane;
  `\operatorname{perimeter}(P_{1} \ldots P_{n})` the sum of the sides;
- a point is also written with its coordinates, `(1, 2)`, or as a
  combination of points: `\frac{A + B}{2}`, `A + t(B - A)`, `2A - B`.

**Conditions of existence.** A line `AB` needs `A \ne B`, an angle `ABC`
needs `A \ne B` and `C \ne B`, `|AB|` in a denominator needs `A \ne B`, a
similarity needs six nonzero sides. In a hypothesis they are hypotheses
too; in a claim they must be proved. A configuration the book leaves to its
figure (a point between two others, a triangle that is not degenerate, two
points that are distinct) is written explicitly, and the choice is
recorded in the block's introduction.

**The form.**

```
statement := { \forall names \in (\mathbb{E}^{2} | \mathbb{E}^{3} | \mathbb{R} | \mathbb{R}^{+}) } body
body := '(' body ')' | [ conjunction \implies ] (conjunction | expression)
conjunction := atom { \land atom }
atom := '(' conjunction ')' | expression rel expression     rel: = \neq < \le > \ge \cong
      | P P (\parallel | \perp) P P | expression \in (\overleftrightarrow | \overline | \overrightarrow){P P}
      | expression \in \operatorname{int}\angle P P P
      | \triangle P P P [ (\cong | \sim) \triangle P P P ] | \overline{P P} \cong \overline{P P}
```

Expressions are typed: a number (lengths, angles, areas, letters, `\pi`,
with `+ - \cdot \times`, juxtaposition, `\frac`, `\sqrt`, `^{n}`,
`^{\circ}`) or a point (names, coordinates, sums of points, a number times a
point, a point divided by a number). `=` and `\neq` compare two of the same
type, the orders two numbers. A body with an expression alone after
`\implies` is a **request**: it asks for the value of a number, or the
coordinates of a point.

**Points defined by the hypotheses.** A hypothesis `P = e`, with `P` not in
`e`, defines `P`; so does a membership `P \in \overline{AB}` (with a new
parameter `t`), and `P \in \operatorname{int}\angle AOC`. When the
membership `O \in \overline{AB}` names last (in the order of the quantifier)
an end `B`, and the statement says `O \ne A`, it builds `B` beyond `O`,
`B = O + u (O - A)` with `u \ge 0`: so two lines crossing at `O` are written
`O \in \overline{AB} \land O \in \overline{CD}` with `O` quantified first.
The order of the points in the quantifier is the order of construction. A
membership that does not define its point (the point is defined by another
hypothesis: a point inside two angles, the crossing of two segments) keeps
its own parameters, with their signs: the point is `s A + t B` with
`s, t \ge 0`, or `O + s (A - O) + t (C - O)` with `s, t > 0`.

**How it is decided** (chapters 90 to 96 of `main.c`).

- The free points get indeterminate coordinates, the defined ones are
  substituted; each hypothesis becomes polynomials that vanish, each `\ne`
  and triangle a polynomial that does not, each length `|AB|` an
  indeterminate `l` with `l^{2} = |B - A|^{2}` and `l \ge 0`. An angle equal
  to another, or to a multiple of `30^{\circ}` or `45^{\circ}` between `0`
  and `180^{\circ}`, is an equation between cosines.
- A claim `g = 0` is proved by an identity `g = \sum c_{i} h_{i} + c (1 - w s)`,
  `h_{i}` the hypotheses, `s` a product of facts that do not vanish
  (Rabinowitsch's trick); the cofactors come from a Groebner basis (chapter
  91), first with the definitions of the auxiliary quantities alone, then
  with every hypothesis. The defined quantities (lengths, roots, areas,
  sines) are compared first in the order of the monomials, so that their
  relations are reduced by substitution. For lengths the rule of the square
  applies: `A - B = 0` with `A, B` sums of nonnegative quantities follows
  from `A^{2} - B^{2} = 0`; and the lemmas `|AP| = t |AB|`, or more
  generally `|PQ| = N |XY|` with `N` a polynomial in the parameters
  written as a nonnegative form (its Bernstein form), relate the roots of
  squares that differ by the square of a polynomial factor.
- A relation between angle measures in degrees (`\angle A + \angle B +
  \angle C = 180^{\circ}`, a linear pair, vertical angles, the addition of
  two adjacent angles) is found in numerical samples, and proved exactly:
  each angle is the argument of a unit complex number, the relation is a
  polynomial identity between them, and the range of the sum excludes the
  other multiples of `360^{\circ}` (an angle whose measure a hypothesis
  fixes strictly between `0` and `180^{\circ}` is never null or flat).
  The samples satisfy every polynomial hypothesis: when the exact sample
  cannot (`|AB| = |CD|` between free points), Newton's method solves the
  hypotheses numerically, only to search. Two angles equal or
  supplementary (`\angle BCA = \angle CAD` in two triangles with equal
  sides) are proved first through their cosines: the cosine is one to one
  on `[0, 180^{\circ}]`, so one polynomial identity suffices.
  Besides the angles of the statement, the angles that its incidences form
  are measured too (`P \in \operatorname{int}\angle XOY` gives `XOP`, `POY`
  and `XOY`; a point of a segment gives the adjacent angle; a triangle its
  three angles), when their sides are distinct by the hypotheses. Only
  the relations that the claim or the request needs are proved. The claims
  and the requests on angle measures are linear combinations of the
  hypotheses and of these relations.
- A planar implication about sums of angle measures also has a direct
  incidence proof (94g). Its antecedent may contain angle equalities,
  distinct points, triangles, perpendicular lines and interior-angle
  memberships. The direct fragment uses a parenthesized implication,
  plain capital-letter point names and sums or differences with integer
  degree constants. The `geometry-incidence-angles` checker rereads the
  original LaTeX.
  An interior ray splits the smaller angle into two angles. If `P`
  is inside `AOB` and `Q` is inside `POB`, the ray `OP` also splits
  `AOQ`. The two incidence premises are identified in the certificate.
  The checker verifies that each angle used is defined, also when the
  boundary rays coincide or are opposite. Perpendicular lines with a
  shared vertex supply a right angle, and a triangle supplies its
  interior angle sum. The checker recomputes these rows and verifies
  a rational linear combination for every conclusion.
- A false statement is refuted by an exact counterexample: rational
  coordinates where every hypothesis holds and the claim fails, the roots
  computed in `\mathbb{Q}(\sqrt{p_{1}}, \ldots, \sqrt{p_{k}})`.
- A request is computed in two configurations of the hypotheses, solved
  from the angle measures, or, when no configuration with rational
  coordinates is found, computed from the normal forms of a Groebner basis:
  the minimal polynomial of the asked quantity modulo the hypotheses (of
  degree at most 4, its roots rational or of the form `x + y \sqrt{n}`; for
  an angle, of its cosine). The value is written, read back, and proved as
  a claim: `SOLVED` only with that proof.
- A request is answered only for a figure that exists. Contradictory
  hypotheses (a triangle with sides 3, 4 and 10, two angles of `100^{\circ}`
  in a triangle) imply every value, because there is nothing to check it
  on; so `SOLVED` also needs a **witness**: a configuration where every
  hypothesis holds, certified by `checker.c` (chapter 96 of `main.c`, 59g of
  `checker.c`). It is an exact sample with rational coordinates, or small
  boxes around a numerical solution, where Krawczyk's interval test proves
  that the equations of the hypotheses have a solution in the boxes and
  every inequality (a point inside a segment, distinct points, the measure
  of an angle between `0` and `180^{\circ}`) holds on all of them. Without a
  witness the request is `NOT PROVED`, and the reason says that the
  hypotheses may be inconsistent.

**Families decided.** Each method decides a whole family of problems, not a
list of exercises; `tools/fuzz/fuzz_geometry.py` draws new members of each
family, with an oracle of its own, and counts how many are decided (every
one drawn so far: 100 to 120 per family with the seeds 101 to 606, 60 more
with 808, 909, 1010 and 1313; the triangles with equal sides 24 of 24 with
1111 and 1212). The family `contradictions` adds to a request of the
first families a hypothesis that gives the asked quantity a wrong value:
no figure exists, and none may be solved (100 of 100 unanswered, seeds 707 to 1313):

| Family | Example | Method |
|---|---|---|
| points of a segment in an order given by memberships, some distances given; any distance, sum or ratio | `B \in \overline{AE} \land C \in \overline{BE} \land \ldots \implies \frac{\|AC\|}{\|BC\|}` | normal forms, lemmas with a polynomial factor |
| a triangle with its sides given, or a right angle with its legs; a median, a height, the area, the hypotenuse | `\triangle ABC \land \|BC\| = 5 \land \ldots \implies \operatorname{area}(ABC)` | normal forms (values with a square root) |
| rays from a vertex in an order given by interiors of angles, some angles given; any angle between two rays | `B \in \operatorname{int}\angle AED \land C \in \operatorname{int}\angle BED \land \ldots \implies \angle BED` | relations between measures, angles of the incidences |
| the angles of a triangle, the exterior angle, the angles of two crossing lines | `\triangle ABC \land C \in \overline{BD} \land \ldots \implies \angle ACD` | relations between measures |
| triangles congruent by three sides or by two sides and the angle between them, isosceles triangles: corresponding sides and angles, a measure through them | `\|AB\| = \|CD\| \land \|BC\| = \|AD\| \land \angle BCA = (2x)^{\circ} \land \ldots \implies x` | Groebner basis; angles with equal cosines found in numerical samples |
| points built as affine combinations; incidence, parallelism, equal points, ratios of lengths | `M = \frac{A + B}{2} \land \ldots \implies MN \parallel BC` | Groebner basis, counterexamples |

A hypothesis `|AB| = c` with `c` a positive number also says `A \ne B`; a
pair of points that a claim needs distinct (`|BC|` in a denominator) is
proved distinct first, and then used as such.

Every other geometry verdict `PROVED`, `FALSE` and `SOLVED` has a `geometry` certificate,
which `checker.c` (its chapter 59) checks by translating the statement into
polynomials by itself and multiplying out each identity, or by recomputing
the counterexample; the certificate of a `SOLVED` also carries the witness
of the hypotheses, which the checker verifies with exact numbers and
rational intervals.

**Not decided yet** (`NOT PROVED`, never `FALSE`): inequalities as claims
(a point between two others, `|AB| < |AC|`), relations between angle
measures that are not refuted (a wrong angle sum stays `NOT PROVED`), angle
measures in space, values whose minimal polynomial has degree above 4 or
roots that need more than one square root, circles and arcs as objects (an
arc is measured by its central angle), transformations, volumes, and loci
and constructions, which are not statements.

The blocks `geometry_theorems`, `false_geometry_theorems`,
`geometry_requests`, `geometry_angle_measures`,
`false_geometry_angle_measures`, `geometry_measure_families` (with its
`false_` block: samples of the families above), `geometry_vacuous_requests`
(requests whose hypotheses have no figure), `book_geometry_ch01` (with
its `_false` block) and `book_geometry_ch02` and `book_geometry_ch03` (each with its `_false`,
`_theorems`, `_theorems_false` and `_beyond` blocks: chapters 1 to 3 of B.
Rich, P. Schmidt, *Schaum's Outline of Geometry*) of `quaerens/tests/all.tex` use
every construct. The direct angular incidence cases are in
`book_geometry_ch02_incidence_theorems`, `geometry_incidence_angles`
and `false_geometry_incidence_angles`.

### 5.47 Ordinary differential equations: solution sets, initial value problems, families

On a declared nonempty open real interval, a bare request for $y^{(n)}=P(x)y+Q(x)$ with rational
polynomials and positive integer order also admits an exact Taylor family.
The first $n$ coefficients of the entire extension at zero vary freely when no initial
data are given, including when zero lies outside the interval. Multiplication by $P$
convolves the coefficients of $y$, and each monomial in $Q$ contributes
a Kronecker delta. The factor $j!/(j+n)!$ recovers the next coefficient.
The recurrence represents the complete convergent series, including
the two-dimensional solution space of the Airy equation $y''=xy$.
For $y^{(n)}=0$ the displayed finite sum has degree at most $n-1$.
This representation accepts decimal orders directly.
If zero belongs to the interval, any subset of the first $n$ derivatives
may be prescribed there using distinct derivative orders and closed rational
values. Each $y^{(k)}(0)=v$ fixes $k!\alpha_k=v$ in the displayed family.
Any remaining initial coefficients are free. The same condition works for
terminating Taylor polynomials and for entire series such as the Airy initial
value problem $y''=xy$, $y(0)=1$, $y'(0)=0$.
The standalone checker independently reads the original request and the
displayed family, including these data and the recurrence. The `ode-series`
certificate uses version 2 when initial constraints occur and version 1 for
unconstrained families. Both support `checker --expect SOURCE RESULT FILE`.


An equation in an unknown function `y` of one real variable is written as
the **set of its solutions** on an open interval `I`:

```latex
\{y \in C^{1}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y' + 2xy = x)\}
\{y \in C^{1}((0, +\infty)) \mid \forall x \in (0, +\infty)\ (xy' + y = x^{2})\}
\{y \in C^{2}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y'' - 3y' + 2y = e^{3x}) \land y(0) = 1 \land y'(0) = 0\}
```

- `C^{n}(I)` is the class: `n` times continuously differentiable on `I`;
  `n` must be the order of the equation, the highest derivative written.
- `I` is `\mathbb{R}`, `\mathbb{R}^{+}`, or `(a, b)` with `a` a rational
  number or `-\infty` and `b` a rational number, `+\infty` or `\infty`. It is
  written twice, in `C^{n}(I)` and in `\forall x \in I`, and the two must be
  the same. Intervals are open, as in the existence theorems.
- Inside the parentheses after `\forall`, `y`, `y'`, `y''`, `y'''`,
  `y^{(4)}` (also `y^{\prime}`, and `y(x)`, `y'(x)`) stand for the values of
  the function and of its derivatives at `x`. Any letter can be the unknown
  and any other the variable: `\{Q \in C^{1}(\mathbb{R}) \mid \forall t \in \mathbb{R}\ (Q' = -2Q)\}`.
  The equation names only the variable and the unknown: a parameter (`y' +
  ay = 0` with `a` a constant) is not read yet.
- Initial conditions follow the parentheses, joined by `\land`:
  `y(0) = 1`, `y'(2) = -\frac{1}{3}`. The point is a rational number inside
  `I`; the value is any number written without letters (`e`, `\sqrt{2}`).
- A **family** of functions is `\{x \mapsto G \mid c_{1}, c_{2} \in \mathbb{R}\}`,
  with the arbitrary constants after `\mid` (a letter, or a letter with a
  number as subscript: `c`, `c_{1}`, `c_1`), or `\{x \mapsto G\}` for one
  function. One function alone is `(x \mapsto G)` (also with `\left(`).

The forms of a statement:

```latex
\{y \in C^{1}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y' + 2xy = x)\}                                    % solved: the family of all solutions
\{y \in C^{1}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y' + 2xy = x)\} = \{x \mapsto \frac{1}{2} + c e^{-x^{2}} \mid c \in \mathbb{R}\}   % proved
\{y \in C^{1}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y' + 2xy = x) \land y(0) = 3\} = \{x \mapsto \frac{1}{2} + \frac{5}{2}e^{-x^{2}}\}   % proved
\left(x \mapsto e^{3x}\left(-\frac{1}{4} + \frac{x}{2}\right)\right) \in \{y \in C^{2}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y'' - 3y' + 2y = e^{3x}(1 + x))\}   % a particular solution
\{x \mapsto c e^{-x} \mid c \in \mathbb{R}\} \subseteq \{y \in C^{1}(\mathbb{R}) \mid \forall x \in \mathbb{R}\ (y' + y = 0)\}   % every member is a solution
```

`S = F` (or `F = S`) says that the family is **all** the solutions: "the
general solution" of the books. `(x \mapsto G) \in S` says that `G` is a
solution (a "particular solution"), `F \subseteq S` that every member of the
family is. A request, `S` alone, is answered `SOLVED` with the family, which
the program reads back and certifies as `S = F` before giving it.

**What is proved, and how.** The certificate ode (checker.c, chapter 125)
carries the equation as written, the family and its derivatives. The checker
differentiates the family itself, substitutes it into the equation and
checks with exact algebra that the two sides agree for every `x` in `I` and
every value of the constants, that every expression is defined and smooth on
the whole of `I` (its domain conditions are polynomials without roots inside
`I`, by Sturm's theorem), and that the initial conditions hold. Then:

- for `S = F` with a **linear** equation (the checker reads the
  coefficients itself): the coefficients are continuous on `I` and the
  leading one never vanishes there, so by the existence and uniqueness
  theorem the solutions with `m` initial conditions at one point form an
  affine space of dimension `n - m`; the family is affine in its `n - m`
  constants and its functions are linearly independent (a matrix of their
  derivatives at a point of `I` is invertible), so it is the whole set;
- for `S = F` with a **nonlinear** first order equation and one initial
  condition: the equation solved for `y'` is smooth near the graph of the
  solution, and by the Picard--Lindel\"of theorem the solution is unique.

A claim is `FALSE` with a value of the constants and a point of `I` where the
two sides of the equation differ, an initial condition that fails, or (for `S
= F`) a family with fewer constants than the dimension of the set of
solutions.

**What the program finds.** For requests, two methods (chapter 172 of
main.c), each for a stated family of equations:

- **constant coefficients**, any order up to 6: `a_n y^{(n)} + ... + a_0 y = f`
  with rational `a_k`, when the characteristic polynomial has rational roots
  and a remainder of degree at most 2, or of degree 4 with two factors of
  degree 2 with integer coefficients (`(r^2 + 4)(r^2 + 9)`, `(r^2 + 1)^2`,
  `r^4 + 4`), or a biquadratic `r^4 + p r^2 + q` that splits over the
  rationals; `f` a sum of
  polynomials times `e^{ax}`, `\cos(bx)`, `\sin(bx)` with rational `a`, `b`
  (undetermined coefficients, with resonance);
- **homogeneous Euler equations** on an open interval entirely on either side of zero. For coefficients proportional to the Euler powers, the engine expands the indicial polynomial in the falling-factorial basis. For rational real roots it constructs powers of the absolute value of the independent variable, with logarithmic factors for repeated roots. Initial values use the same fitting and independent completeness check as other linear equations;
- **separable quadratic initial value problems**, $y'=A(x)(y-h)^2+B(x)$ with $y(t)=h$. When $B/A=s^2$ is a positive rational square, the phase is an antiderivative of $B/s$ normalized to vanish at $t$. The candidate $h+s\tan(\mathrm{phase})$ requires a check of the equation, the initial value and regularity throughout the interval. The checker uses directed dyadic enclosures for trigonometric divisors;
- **linear first order**, `a_1(x) y' + a_0(x) y = f(x)`, with an integrating
  factor and antiderivatives that chapter 30 finds.

With `n` initial conditions at one point the constants are solved exactly.

**Not yet.** Equations with parameters; intervals or initial points at
irrational numbers (`\frac{\pi}{2}`); coefficients like `\tan x`, whose domain
condition is not a polynomial; families whose regularity depends on the
constants; implicit solutions of nonlinear equations; systems; Laplace
transforms; series outside the polynomial-linear fragment above; boundary value problems. A solution with a
pole inside the interval is not certified as "not of class `C^n`": the claim
stays `NOT PROVED`.

### 5.48 Fourier analysis

Fourier coefficients, Fourier series and the sums they give are written
with the notation of the books (Stein and Shakarchi, *Fourier Analysis*;
the Fourier expansions of Trench), with every convention explicit.

**The function.** A function is given in front of the statement, before
`\implies`, as for sequences of functions (5.15): `f(x) = E`, or by cases,

```latex
f(x) = \begin{cases} -1 & -\pi < x < 0 \\ 1 & 0 < x < \pi \end{cases} \implies \ldots
```

Each condition is an interval of the variable (`a < x < b`, with `<` or
`\le` at either end) or a point (`x = c`, which changes no integral, only
the value of `f` there). With cases, the pieces must follow one another on
an interval `[a, b]`: that interval is the period, and `L = b - a` its
length. A single piece is written as a case too:
`f(x) = \begin{cases} |x| & -\pi \le x \le \pi \end{cases}`.

**Fourier coefficients.** `\hat{f}(u)` is, by definition,

```latex
\hat{f}(u) = \frac{1}{L} \int_{a}^{b} f(x) e^{-\frac{2 \pi i u x}{L}} \, dx
```

the convention of Stein and Shakarchi: on `[-\pi, \pi]` it is
`\frac{1}{2\pi}\int_{-\pi}^{\pi} f(x) e^{-i u x} \, dx`, on `[0, 1]` it is
`\int_{0}^{1} f(x) e^{-2\pi i u x} \, dx`. The argument `u` is the index
(`\hat{f}(n)`), an expression of first degree in it (`\hat{f}(2k + 1)`), or
a number (`\hat{f}(0)`). Other conventions are written with their
integral, and `f(x)` may stand inside it: the coefficients of Trench on
`[-L, L]` are `\frac{1}{L}\int_{-L}^{L} f(x) \cos\frac{n \pi x}{L} \, dx`
and `\frac{1}{L}\int_{-L}^{L} f(x) \sin\frac{n \pi x}{L} \, dx`, the sine
coefficients on `[0, L]` are `\frac{2}{L}\int_{0}^{L} f(x) \sin\frac{n \pi x}{L} \, dx`.
A number in front of an integral, `\frac{1}{2\pi}\int \ldots`, is part of
the statement.

**The index.** `\forall n \in D\ (G \implies P)`, with `D` one of
`\mathbb{N}` (from 1), `\mathbb{N}_{0}`, `\mathbb{Z}`, possibly with
`\setminus \{c_1, c_2\}`, and the condition `G` (optional) made of
comparisons of `n` with integers (`n \neq 0`, `n \ge 2`, `n = 0`) joined by
`\land`. `P` is `S = V`, with `S` a coefficient or an integral (with its
factor in front) and `V` an expression in `n`, or a value by cases as the
books write it, one row `n = c` for each exceptional index and one general
row that excludes exactly those:

```latex
f(x) = \begin{cases} |x| & -\pi \le x \le \pi \end{cases} \implies \forall n \in \mathbb{Z}\ \left(\hat{f}(n) = \begin{cases} \frac{\pi}{2} & n = 0 \\ \frac{-1 + (-1)^{n}}{\pi n^{2}} & n \neq 0 \end{cases}\right)
\forall n \in \mathbb{N}\ \left(\frac{1}{\pi}\int_{-\pi}^{\pi} x^{2} \cos(n x) \, dx = \frac{4 (-1)^{n}}{n^{2}}\right)
\forall n \in \mathbb{Z}\ \left(\frac{1}{2\pi}\int_{-\pi}^{\pi} e^{i n x} \, dx = \begin{cases} 1 & n = 0 \\ 0 & n \neq 0 \end{cases}\right)
f(x) = \begin{cases} x - \frac{1}{2} & 0 \le x \le 1 \end{cases} \implies \forall n \in \mathbb{Z}\ \hat{f}(n)          % solved
```

Without `= V` the statement is a request: the coefficient is computed
(`SOLVED`), written with `(-1)^{n}`, `i^{n}` and `(-i)^{n}`, by cases at
the exceptional indices, and read back as a statement that must be proved.
Without `\forall` the statement is about one number (`\hat{f}(0) =
\frac{\pi}{2}`). `i` is the imaginary unit and `e` Euler's number; they are
not letters of the statement.

**The family decided (chapter 181 of `main.c`).** On each piece the
integrand is a sum of products of polynomials in `x`, exponentials
`e^{u}`, sines and cosines of arguments of first degree in `x`, and
absolute values of expressions of first degree (the piece is divided where
their argument vanishes). The kernel's frequency is of first degree in the
index, and every endpoint `b` makes the index enter `e^{z b}` as
`e^{i \pi r n}` with `r` rational: the endpoints are rational multiples of
the half period, as in every book. In this family every statement is
decided: the integral of `x^{m} e^{z x}` is computed exactly for a
symbolic index, its value depends on `n` modulo a small `Q` only through
`e^{i \pi r n}`, and in each residue class the difference between the
computed and the stated value must be the zero rational function of `n`;
at the indices where an exponent vanishes (`n = 0`, or `n = \pm 1` for
`\cos x`) the integral is computed again. A false statement is refuted at
an index where the two sides surely differ. The certificate
(`certificate fourier-coefficient`, chapter 130 of `checker.c`) holds the
pieces as written and the stated value; the checker recomputes everything
with its own code, and also certifies the counterexamples.

**Bilinear integrals with two integer indices (chapter 181g).** Two
different indices can share \(\mathbb{N}\), \(\mathbb{N}_0\), or
\(\mathbb{Z}\). Write a grouped binder or two consecutive binders with
the same domain. An optional implication guard restricts the claim to
equal or unequal indices.

```latex
\forall n,m \in \mathbb{N}\ (n \ne m \implies \frac{1}{\pi}\int_{-\pi}^{\pi} \cos(n x)\cos(m x)\,dx=0)
\forall n \in \mathbb{N}\ \forall m \in \mathbb{N}\ (n=m\implies\int_0^{\pi}\sin(n x)\sin(m x)\,dx=\frac{\pi}{2})
```

Each factor is a sine or cosine with argument \(x(A n+B m+C)\)
and exact integer coefficients \(A,B,C\). The integration endpoints
are integer multiples of \(\pi\). For a sine paired with a cosine, the
interval must be symmetric about zero or have length an integer multiple
of \(2\pi\). A prefactor can be rational or rational divided by \(\pi\),
and the value is rational or a rational multiple of \(\pi\).
The method applies product-to-sum and determines whether the resulting
frequencies vanish everywhere or nowhere on the guarded domain.
`fourier-bilinear` binds the original LaTeX source and verdict. The
standalone checker derives the normalization, domain and frequencies
again. A refutation supplies two admissible integer indices.
A nonzero cosine mode integrates to zero on the stated interval.
If a mode can change its status across the domain, a single claimed
constant may fail at a checked witness.

Real parameters in endpoints or frequencies, and integrands such
as \(\ln x\), \(1/x\), and \(e^{\sin x}\), are outside these
Fourier coefficient methods.

**Sums of series.** The numerical series of section 5.14 whose sums the
books obtain from a Fourier series are decided by rule 182 when chapter 47
does not compute the sum:

```latex
\sum_{n=1}^{\infty} \frac{1}{n^{2}} = \frac{\pi^{2}}{6}
\sum_{k=0}^{\infty} \frac{1}{(2k+1)^{4}} = \frac{\pi^{4}}{96}
\sum_{n=1}^{\infty} \frac{(-1)^{n+1}}{n} = \ln 2
\sum_{n=1}^{\infty} \frac{1}{(4n^{2} - 1)^{2}}                                            % solved: (pi^2 - 8)/16
\chi(n) = \begin{cases} 0 & n \equiv 0 \pmod{3} \\ 1 & n \equiv 1 \pmod{3} \\ -1 & n \equiv 2 \pmod{3} \end{cases} \implies \sum_{n=1}^{\infty} \frac{\chi(n)}{n} = \frac{\pi}{3\sqrt{3}}
```

A sum over the odd `n \ge 1` is written with `n = 2k + 1`. A function on
the integers given by residues (a Dirichlet character, or any periodic
sequence, such as the signs `1 - \frac{1}{2} + \frac{1}{4} - \frac{1}{5} +
\cdots`) is written in front of the series, one row `v & n \equiv r
\pmod{q}` for every residue `r` modulo `q`, with the same `q`.

The family decided (chapter 182 of `main.c`): the term is a rational
function of the index whose denominator splits into factors of first
degree with rational roots, with a numerator of lower degree, times the
phases `(-1)^{n}`, `i^{n}`, `\cos\frac{n\pi}{2}`, or the function given by
residues. The term is split into partial fractions, the indices into
residue classes (the indicator of a class is a finite Fourier sum), and
the tail into the series `\sum_{m \ge 1} \frac{e^{i \pi \theta m}}{m^{j}}`,
summed by the Fourier series of the Bernoulli polynomials: the
combinations with the parity of the power `j` are rational multiples of
`\pi^{j}` (with `\sqrt{2}`, `\sqrt{3}` and the like from the roots of
unity), and for `j = 1` the logarithms of `2` and `3` appear. A stated sum
that differs from the computed one is refuted: the series converges, to
another number. Outside the family the verdict is chapter 47's: `\zeta(3)`,
the constant of Catalan, the even characters whose `L(1, \chi)` is the
logarithm of a unit (`\ln(1 + \sqrt{2})`), poles that are not rational
(`\frac{1}{n^{2} + 1}`), and letters in the term. The certificate
(`certificate fourier-sum`, chapter 131 of `checker.c`) holds the partial
fractions, which the checker verifies by multiplying out, and the checker
computes the sum again; square roots other than of 2, 3 and 6 are not in
its notation.

The blocks `book_fourier_sums`, `fourier_sum_engine`, `false_fourier_sums`
and `fourier_sum_requests` of `quaerens/tests/all.tex` use every construct.

**A Fourier series that converges to its function.** "Show that the
function is equal to its Fourier series" is written as a series of
functions (section 5.22) whose sum is the function on an interval, given
by the condition on `x` or as the domain of `x`; a constant in front of
the series goes to the other side, a sum over the odd `k` is written with
`2k + 1`:

```latex
\forall x \in \mathbb{R}\ \left(-\pi < x < \pi \implies \sum_{n=1}^{\infty} \frac{2 (-1)^{n+1} \sin(n x)}{n} = x\right)
\forall x \in [-\pi, \pi]\ \left(\sum_{k=0}^{\infty} \frac{-4 \cos((2k+1) x)}{\pi (2k+1)^{2}} = |x| - \frac{\pi}{2}\right)
f(x) = \begin{cases} -\frac{\pi}{2} - \frac{x}{2} & -\pi < x < 0 \\ 0 & x = 0 \\ \frac{\pi}{2} - \frac{x}{2} & 0 < x < \pi \end{cases} \implies \forall x \in (-\pi, \pi)\ \left(\sum_{n=1}^{\infty} \frac{\sin(n x)}{n} = f(x)\right)
\forall x \in (0, \pi)\ \left(\sum_{k=0}^{\infty} \frac{4 \sin((2k+1) x)}{\pi (2k+1)} = 1\right)          % the sine series: the odd extension
```

The family decided (chapter 183): the term is a sum of `c(n)` times sines,
cosines or `e^{\pm i \omega (A + M n) x}`, with `c` as in the coefficients
above, and the interval is a period `T = 2\pi/\omega` of the series, or
`(0, \frac{T}{2})` (the function is then extended as odd or even). The
series is the Fourier series of the function `F` on the period when its
coefficients are those of `F` and every other coefficient of `F` is zero:
each of these identities is a statement of rule 181, proved with its
certificate. Then the partial sums are the symmetric partial sums of the
Fourier series of `F`, which by Dirichlet's theorem converge at every
point to the mean of the one-sided limits of `F`; at the ends of the pieces
inside the interval, and at its closed ends, the one-sided limits are
computed exactly. A closed end where `F` jumps, or a value at a jump that
is not the mean, is refuted at that point. Dirichlet's theorem and the
values at the jumps are not in the certificate notation, and the verdict
says so. Not yet decided: coefficients with a parameter (the plucked
string, the tent of half-width `\delta`), a series whose coefficients are
not those of the function (`NOT PROVED`, with the reason), and two-sided
sums `\sum_{n=-\infty}^{\infty}` (write the pairs of `n` and `-n` together).

The blocks `book_fourier_series`, `fourier_series_engine` and
`false_fourier_series` of `quaerens/tests/all.tex` use every construct.

The blocks `book_fourier_coefficients`, `fourier_coefficient_engine`,
`false_fourier_coefficients` and `fourier_coefficient_requests` of
`quaerens/tests/all.tex` use every construct; `tools/fuzz/fuzz_fourier.py` measures
the family on random functions.

## 6. Exercises written in words

The program reads no prose, in any language. An exercise from a book, a
photo or any other source is written in the formal notation by whoever
transcribes it, a person or an AI, before it is given to the program.
Every hypothesis and every quantifier of the words must appear in the
formula, no more and no less. Some common translations:

| Written in words | In the formal notation |
|---|---|
| for every integer `n \ge 2`, `C` | `\forall n \in \mathbb{N}\ (n \ge 2 \implies C)` |
| for every `n \ge 0`, `C` | `\forall n \in \mathbb{N}_{0}\ (C)` |
| with `a \neq 1`, `C` for every `n \ge 1` | `\forall n \in \mathbb{N}\ (a \neq 1 \implies C)` |
| `X` is an even integer | `2 \mid X` |
| `d` divides the integer `X` | `d \mid X` |
| Let `a_0 = 1` and `a_{n+1} = 2a_n + 1`. Then `a_n = 2^{n+1} - 1` for every `n \ge 0` | `a_{0} = 1 \land \forall n \in \mathbb{N}_{0}\ (a_{n+1} = 2 a_{n} + 1) \implies \forall n \in \mathbb{N}_{0}\ (a_{n} = 2^{n+1} - 1)` |

A remark that is not a hypothesis, such as the name of a formula ("the
Dirichlet kernel") or a convention of the book (`(-1)!! = 1`), goes in a
`%` comment above the `\item`. If the words are ambiguous, the
formalization follows the reading that the book's answer confirms.

## 7. The answers

The program prints one line per statement, then a summary.

| Verdict | Meaning |
|---|---|
| `PROVED` | the proof was built and re-checked |
| `SOLVED` | the answer was found and read back: solutions, derivative, antiderivative or limit |
| `FALSE` | the statement is false, with a counterexample when there is one to show |
| `NOT PROVED` | the method applies but does not close, a check did not pass, or a computation stopped at a resource limit |
| `UNSUPPORTED` | the statement uses notation or reasoning out of reach; the reason follows |

The verdict also says **which method** was used and **whether there is a
certificate**:

```
PROVED by induction on n >= 1; certificate checked: defined and equal for every n
PROVED by the complete count over the integers; certificate checked
PROVED by completing the squares; certificate checked
PROVED by the quantifier rules; without a certificate
PROVED by computation; certificate checked
PROVED as an identity, where both sides are defined; certificate checked
FALSE: does not hold for n = 2
```

A statement that mixes two disciplines no single method reads together,
such as an integral inside an inequality or a sum inside a limit, is
answered by the compositional search: `PROVED by composing methods;
certificate checked` (or `SOLVED by composing methods`, or `FALSE` with the
counterexample of the method that decided the rest). The certificate is a
`certificate composed`: each lemma with the certificate of its method, and
the lines of natural deduction that join them. No notation is added: the
statement is written as usual, and the search finds the pieces. The note
after the method, as in `PROVED by composing methods (search: 3 goals, 3
method calls, 1 pruned)`, says how much the search worked: the goals it
created, the calls to the methods, and the attempts it discarded.
A closed limit can stand inside a statement or a request, as a number:
`\forall a \in \mathbb{R}\ (a^{2} + \lim_{x \to 0} \frac{\sin x}{x} > 0)`,
`\{a \in \mathbb{R} \mid a^{2} < \lim_{x \to 0} \frac{e^{x} - 1}{x}\}`.
Its argument must be one group, a `\frac{...}{...}` or a parenthesis, so
that where it ends is written, not guessed; the search computes the limit
and puts its value in its place. At the head of a statement,
`\lim_{x \to 0} \frac{\sin x}{x} = 1` is the limit of everything up to
the `=`; but when the group is followed by another limit, as in
`\lim_{x \to 0} \frac{\sin 2x}{x} + \lim_{x \to 0} \frac{\sin 3x}{x} = 5`,
the argument of the first limit is its group (a limit is never written
inside the argument of another), and the statement is a sum of closed
limits. When the pieces are replaced by their values and only numbers are
left, the search certifies the comparison by an exact computation, so
`\lim_{x \to 0} \frac{\sin 2x}{x} + \lim_{x \to 0} \frac{\sin 3x}{x} = 6`
is `FALSE` with a certificate.
A request with a root as one side of its comparison, `\{x \in \mathbb{R}
\mid \sqrt{x^{2} + 1} = 2x - 1\}`, `\{x \in \mathbb{R} \mid \sqrt[3]{x^{2}
- 1} = x - 1\}`, `\{x \in \mathbb{R} \mid \sqrt{x^{2} - 3x} < x - 1\}`, is
written as usual too: where the sign table gives no certificate, or the
dispatch does not read it, the search solves it on its domain or through
its candidates, and the answer is `SOLVED by composing methods` with a
certificate.
An existence with such a piece, `\exists a \in \mathbb{R}\ (\int_{0}^{a} x
\, dx = 2)`, is proved by a witness that the search finds by solving the
request of its condition; if that request has no solution, the existence is
`FALSE` with a certificate.

For an inequality proved by induction the certificate part reads
"defined and ordered as the statement says for every n". "By computation"
is a statement with no letter at all (`2^{3} = 8`); "as an identity" one
with letters but no `n` (`\frac{x^{2} - 1}{x - 1} = x + 1`). A statement
without a quantifier in which `n` does not occur is never called an
induction (rule 20b). An inequality with letters and no quantifier, such
as `x^{2} + 1 > 0`, needs its quantifier:
`\forall x \in \mathbb{R}\ (x^{2} + 1 > 0)`.

Two numbers can also be written with `\ne` (or `\neq`), as in `1 \ne 2` or
`\pi \neq 3`. Of two real numbers exactly one is smaller, or they are
equal, so the engine asks whether one side is smaller than the other
(rule 20d), and the verdict says which:
`PROVED by computation, since the left side is the smaller one`, with the
certificate of that comparison. When neither side is smaller the statement
is false: the two sides are equal, or one has no value, and then no
comparison with it holds, `\ne` included. With letters, `\ne` goes inside the
quantifier: `\forall x \in \mathbb{R}\ (x^{2} + 1 \neq 0)`.

- **"certificate checked"** means the result was re-checked by the
  independent checker `checker.c`, which shares no code with the engine.
  The comment at the top of `checker.c` states exactly what an accepted
  certificate proves, including its hypotheses (for example "equal where
  both sides are defined").
- **"without a certificate (...)"** means the engine re-checked the result
  by a second method, but the certificate notation does not cover it. The
  reason follows in parentheses.
- **`UNSUPPORTED`** says nothing about whether the statement is true. It
  says what the reader or the engine cannot handle. Rewriting the statement
  in one of the forms of section 5 is often enough.
- **Resource limits.** A statement that is read, and whose computation
  stops at a limit fixed by the program, is `NOT PROVED`, never
  `UNSUPPORTED`: it is open, and the same method could finish with a larger
  resource. The reason then contains `(resource limit: NAME)`, and the graph
  export (section 9) carries the same name in the `resource` attribute of
  the verdict node. `NAME` is one of seven, and only these:

  | Name | What ran out |
  |---|---|
  | `work budget` | the work units, steps, rounds or attempts of a computation or a search, such as `--composition-work` |
  | `arithmetic width` | numbers wider than the arithmetic: 64 or 128 bits, the digits of the exact numbers, the limits of the checker |
  | `polynomial degree` | the degree of a polynomial above the bound of a method |
  | `problem size` | the number of cases, rows, letters, sets, maps, equations or nodes a method has room for |
  | `memory` | the working memory |
  | `text length` | the length of a statement (4096 characters) or of a text the engine writes: a proof, an answer, a condition |
  | `recursion depth` | the nesting of a statement, the stack budget (`--stack-budget`), the depth of a recursion |

  A limit is a resource when the same method, on the same input, would
  finish with that constant larger; it is a form when the method has no
  algorithm for the input, whatever the constants. Where one refusal could
  come from either, the engine gives two reasons, one for each case; the
  few refusals whose cause a method cannot tell apart (such as "numbers too
  large, or a root inside another") are not counted as resources. A value
  outside its type, such as a constant beyond the largest binary64, is a
  form: the type has no such value, whatever the program's constants. In
  Quaerens CS the same holds for a triple: a reader limit, or a
  verification condition that Quaerens Math leaves open at a resource
  limit, gives `NOT PROVED` with the resource named.
- **Correction hints.** When an `UNSUPPORTED` statement contains a known
  notation error, the reason ends with `; ` and what to write instead. The
  verdict stays `UNSUPPORTED`, and the statement is never rewritten for you:
  the hint only names the writing that the reader accepts. The errors
  recognized are:

  | Written | Hint |
  |---|---|
  | a Unicode symbol: `∀`, `ℕ`, `≤`, `⌊`, `²`, `α`... | `write \forall for ∀, \mathbb{N} for ℕ and \le for ≤` (one exact command for each symbol that has one; `→` gets `\implies` or `\to`) |
  | a character with no LaTeX the reader reads, such as `≈` | `the character ≈ is not read: the notation is LaTeX (section 4)` |
  | `\mathbb{e}` | `write e for \mathbb{e}` |
  | `\forall x \in A, \forall y \in B` | `write the quantifiers one after the other, without a comma` |
  | `P \to Q` as an implication | `an implication is written \implies` |
  | a Hoare triple, with `:=`, sent without `--cs` | `send the Hoare triple with --cs` |
  | with `--cs`: `while`, `do`, `div`, `and`... without their command, or `\textbf{while}` | `did you mean \mathbf{while}, \mathbf{do}, \operatorname{div} and \land?` |
  | with `--cs`: a statement of Quaerens Math | `this is a mathematical statement, not a program triple: send it without --cs` |
  | with `--cs`: `2^{k}`, a power with a letter exponent | the recursive `\mathbf{function}` that computes it (section 5.12) |
  | with `--cs`: a brace `{` not closed, or a `}` that closes nothing | its place, `the brace { at character 175 is not closed by a } (near '{od\ [x = n]')` |

  A word of the program language is suggested only when one of the written
  words has a letter that the `\forall` does not declare: with `d` and `o`
  declared, `do` may be their product. In a statement of Quaerens Math,
  `2^{k}` with an integer `k` is a valid writing, and gets no hint: when no
  method decides it, the limit is the method's (section 8).
- **"WARNING: ... proof steps ... were discarded"** may appear at the end.
  It means an engine step failed its independent check. The verdict of that
  statement has already been lowered to `NOT PROVED`.

**A statement brought to its canonical form** (section 4.5). The proof
opens with the written statement and its canonical form ("the written
statement ... is equivalent to ..."), then lists each step: the subformula
before and after, and the rule. The canonical form is written with only the
parentheses it needs. The two forms are also compared with exact rationals
on finite sets of values: this checks the rewriting, and is not a proof over
an infinite set. A certificate of the family `normal-form` contains the
written statement, the canonical one and the certificate of the method; the
checker rebuilds the canonical form with its own code and checks that the
method's certificate proves exactly it. A certificate of an older family,
without this link, is not presented as a certificate of the written
statement.

**A well-formed statement that stays open.** The reason names the method
that tried it, the phase (reading or decision), the part of the statement it
did not accept and the form accepted there, and shows the canonical form
tried. A statement about integers is never described as a problem about
real variables.

## 8. Known limits of the formal notation

Written this way, the following statements are not yet handled as one would
expect. The answer is `UNSUPPORTED` or `NOT PROVED`, never a wrong
verdict.

- **Quantifiers that alternate over the integers** (section 5.2) are
  decided only by a small witness or counterexample in `[-3, 3]`; this is not
  a decision procedure for linear integer arithmetic (Presburger arithmetic,
  Cooper's method). More than two blocks, or more than two letters in a
  block, as in `\neg\exists a,b,e\in\mathbb{Z}\ \forall c\in\mathbb{Z}\ (c\le a+b+e)`, are `UNSUPPORTED`; so is a
  division in such a statement, as in `\neg\forall a\in\mathbb{Z}\ \exists c\in\mathbb{Z}\ (c/2>a)`,
  since the integer certificate notation has no division. When the search
  ends without a decision, the reason says why, with one of these phrases:
  "exhausting this finite outer window proves nothing", "some outer guards
  could not be evaluated exactly", "some inner statements are outside the
  supported count and elimination fragment", "some inner statements remain
  undecided by the available count and elimination methods", "some
  computations or certificates reached a work, arithmetic or representation
  limit", "supports two alternating blocks of one or two variables each".
- **Nested transcendental conditions** (section 5.21) are solved with an
  infinite family only when every condition is an affine function of
  `\sin`, `\cos` or `\tan` of one argument monotone on the window, with an
  explicit inverse; otherwise the partition must cut a bounded window into
  finitely many certified cells, and an unbounded oscillation, an argument
  that turns back (`x \ln x`) or a cancellation beyond the work budget
  leaves the answer `NOT PROVED` with a certified partial result.
- **Equivalent writings** (section 4.5) cover only the steps listed there.
  The absolute value of an expression that is not affine, or that may be
  undefined, is not split into cases; a non-strict condition such as
  `\rho \ge 0` does not supply a positive radius. A statement "there is
  ... for all ..." over the integers is decided only by a small witness:
  when the search finds none the answer is `NOT PROVED`, never `PROVED`, as
  for `\exists n \in \mathbb{Z}\ \forall m \in \mathbb{Z}\ (m\le n)`
  (there is no largest integer). The canonical form adds no method: a
  well-formed statement can still stay undecided.
- **Order relations with more than one variable**, except a parameter and
  a variable (rule 18t), comparisons of degree at most two or of degree one
  with every letter under `\forall`, affine real quantifier projection
  (18p-27), bounded polynomial positivity, real quotient domains and cleared
  denominators (18p-28, 18p-29, 18p-29a), and what can be rewritten into
  one or two letters (section 5.3); or over the integers with expressions
  that are not polynomials (outside the induction of section 5.1).
- **`\gcd` and `\operatorname{lcm}` with a letter**, such as
  `\forall n \in \mathbb{N}\ (\gcd(n, n + 1) = 1)`: they are computed
  only between numbers outside the primitive-pair calculus (section 5.18)
  and the lattice of the positive divisors (section 5.25), which takes
  letters, `1`, `\gcd`, `\operatorname{lcm}` and divisibility, but not
  sums, products or other numbers. A false statement of this kind can still
  be refuted by a counterexample.
- **Inequalities by induction with a square root, a logarithm or `\pi` in
  the inductive step** are proved, but without a certificate: the
  certificates of inequalities need polynomials in `n` there.
- **Inequalities by induction with a letter** are handled when the letter
  has its own `\forall` over `\mathbb{R}` or `\mathbb{Q}` and its
  hypotheses are bounds by a number (section 5.1). A free letter, a letter
  over the integers, or a hypothesis such as `x^{2} \le 1` is not used; a
  step whose signs need more than the bounds (`x^{2} - x + 1 > 0` for every
  `x`) gives `NOT PROVED`.
- **Fixed-order derivatives with real parameters** (section 5.5) outside
  the globally regular class with individual positive or nonzero restrictions
  are not yet generally decided; arbitrary parameter conditions and automatic
  case splitting are not part of rule 27q. Derivatives of arbitrary
  unspecified functions are written via the difference quotient in section
  5.20.
- **Mixed elementary comparisons and analytic partitions** (section 5.3):
  subdivision stops at its deterministic budget of 2,048 cells, 4,096
  subdivision visits and 20 levels. Poles that accumulate (such as
  `\tan\left(\frac{1}{x - 1}\right)` on `[\frac{1}{2}, \frac{3}{2}]`),
  isolated transcendental poles, unresolved tangencies or nonrational domain
  boundaries stay `NOT PROVED` ("analytic subdivision is incomplete: ...; no
  complete solution set is claimed") with a checked partial certificate
  rather than a complete `SOLVED` answer. Local root definitions do not
  persist across statements and do not support arbitrary arithmetic on
  implicit roots.
- **Direct trigonometric preimages and windows** (section 5.4): inner maps
  beyond `x^{d}`, `e^{ax + b}`, `\ln(ax + b)`, `\sqrt{ax + b}` and
  `c/(ax+b)`, or a
  parameter next to the variable, are outside rules 18p-30–18p-32. Rational
  windows are kept as exact conjunctions with the periodic family without
  numerically sorting transcendental endpoints.
- **Arbitrary real functions and proof composition** (section 5.20): the
  engine does not assume Weierstrass's theorem or completeness of
  `\mathbb{R}`. Rolle without the explicit attained-extrema hypothesis is
  refused (`UNSUPPORTED: outside the supported polynomial epsilon-delta
  language of arbitrary real functions`); so are composition claims whose
  functions are declared only on an interval rather than on `\mathbb{R}`.
  Statements exceeding the local germ limits (16 primitive objects, degree
  at most 4, 96 facts, 16 conclusions) or the piecewise-affine countermodel
  budget stay `NOT PROVED` or `UNSUPPORTED`: the work budgets, the facts, the
  primitive objects and the declared functions name their resource
  (`NOT PROVED`, section 7), while a statement with more conclusions than the
  germs have room for is not read by this method, and other methods answer.
- **Limits of sequences of integrals without a closed form** (section
  5.5) whose limit is not `0`, such as
  `\lim_{n \to +\infty} \int_{0}^{1} \frac{x}{1 + x^{2n}} \, dx = \frac{1}{2}`:
  they need the dominated or the monotone convergence theorem, and the
  answer is `NOT PROVED`. So does an integral whose closed form the
  engine cannot show valid for every `n > 0`, such as
  `\int_{1}^{n} \frac{dx}{x}`. The limit `0` is proved by a bound, without
  a certificate.
- **Numerical series** (section 5.14) that need Raabe's test in full
  (the ratio tending to `1` from above is decided), Stirling's estimate (`\frac{1}{2^{\ln(n!)}}`), a bound on a term
  that oscillates without a limit (`\frac{2 + \sin n}{n^{a}}`) or an
  identity that changes the term (`\sin\left(\frac{n^{2}+n+1}{n+1}\pi\right)
  = (-1)^{n} \sin\frac{\pi}{n+1}`) give `NOT PROVED`. The sum of a series
  that is neither geometric nor telescoping is not computed. With a
  parameter only geometric series and power series (section 5.22) are
  handled. Series of a sequence given
  only by its hypotheses ("let `a_{n} > 0` with `\sum a_{n}` convergent")
  have no notation yet (limits of arbitrary sequences without sums are in
  section 5.19).
- **Groups of permutations with a letter for the degree or for a length**
  (section 5.13), such as `S_{n}` with `n` a letter or a cycle of length
  `k`: the notation has `\mathrm{Sym}(n)` only with a number. The elements
  of a group with a name (`\mathrm{Q}_{8}`, `(\mathbb{Z}_{n}, +)`) have no
  names, maps between two groups (an isomorphism given by its values, a
  homomorphism, an automorphism) cannot be written, and a quantifier ranges
  over the elements or the subgroups of one group, never over groups.
  Infinite groups, such as `\mathbb{Z}` or `\mathbb{Q}`, and groups that
  are not finite products of the named ones are written with the
  structures of section 5.8.
- **Powers in a group given by its axioms** (section 5.24): a power of an
  element in a monoid or in a ring (`a^{n}` with the multiplication of a
  ring, a nilpotent element), the period as an object (`o(x)`), the least
  common multiple, maps between two groups, quotient groups and the order of
  a finite group have no notation there; claims that need Euclid's lemma or
  the powers of two elements that do not commute stay `NOT PROVED`.
- **Rings that are not finite rings of section 5.16**: `\mathbb{Z}`,
  `\mathbb{Z}[x]`, `\mathbb{Q}[x]` (but for the divisors and the
  factorizations of given polynomials, at the end of section 5.16) and its
  quotients, `\mathbb{Z}[i]`,
  rings of matrices, `\mathbb{Z}_{n}` with a letter for `n`, and the
  polynomials over `\mathbb{Z}_{n}` with `n` not prime are not in that
  notation; maps between two rings (a homomorphism given by its values)
  cannot be written, and a letter does not run over rings, over subsets of
  a ring that are not ideals, or over the polynomials of `\mathbb{Z}_{p}[x]`
  without one of the three guards.
- **Maps without a rule** (section 5.8): the hypotheses are taken only at
  the points that the statement names and at those they give, up to a
  depth of four. A statement that needs induction on the map, such as
  `\forall n \in \mathbb{N}_{0}\ (f(n) = \frac{n(n + 1)}{2})` from
  `f(0) = 0` and `\forall n \in \mathbb{N}\ (f(n) = f(n - 1) + n)`, is not
  decided (written `2 f(n) = n(n + 1)`, without the division among the
  integers, it gives `NOT PROVED`); written with a sequence,
  `a_{0} = 0 \land \forall n \in \mathbb{N}\ (a_{n} = a_{n - 1} + n)
  \implies \forall n \in \mathbb{N}_{0}\ (a_{n} = \frac{n(n + 1)}{2})`
  (section 5.1), it is proved. Nor are decided a chain longer than the
  depth allows (`f(0) = f(9)` from `f(x) = f(x + 1)`), a conclusion with
  `\exists`, a map of two arguments written with a letter (`f(x, y)`, which
  the reader refuses; operations such as `\ast` are handled), parameters,
  relations, maps with values in pairs or between sets of different kinds
  (`f \colon \mathbb{Z} \to \mathbb{Q}`). A statement is `FALSE` only
  when every hypothesis is without quantifiers and the point that violates
  it applies every map inside its domain: `f(0)` with
  `f \colon \mathbb{N} \to \mathbb{N}` has no value in the book's reading,
  and the answer is `NOT PROVED`. Hypotheses that no map
  satisfies only along an infinite chain (a strictly decreasing map from
  `\mathbb{N}_{0}` to `\mathbb{N}_{0}`) give `NOT PROVED`.
- **Sequences of functions** (section 5.15): uniform convergence that
  is seen only at the maximum of `|f_n - f|`, found with a derivative
  (`(1 - x) x^{n}` on `[0, 1]`, `n x e^{-n \sqrt{x}} |\sin(n x)|` on
  `[0, +\infty)`) or with Dini's theorem, gives `NOT PROVED`; so does a
  pointwise limit that the expansions of chapter 29 do not reach with `x`
  as a letter (`\frac{2^{n} x}{1 + 2^{n} |x|}`, whose limit is the sign
  of `x`), or whose cases the sign table cannot describe (a sum such as
  `n x e^{-n x^{2}} + (x - 1)^{n}` asks the sign of `-x^{2} - \ln|1 - x|`).
  A value stated where there is no limit is not refuted, since the
  absence of a limit has no certificate. The value of `\lim \sup` is
  written only as `0`. Series of functions are in section 5.22.
- **Series of functions** (section 5.22): the sum of a power series whose
  coefficient ratio is not a rational function of `n`, or whose stated sum
  is wrong (it is not proved, but not refuted either, inside the disc), a
  term with a
  second letter (`a^{\sqrt{n}} (x - 1)^{n}`) or that is not a power series
  (`\frac{1}{1 + n^{2} x^{2}}`) inside a formula, a radius that the ratio
  and the root test do not give (`\sin n`), a boundary point that the
  sign table names without radicals, telescoping series with a letter,
  and total or uniform convergence of a term that is not a power series
  with a letter in the ends of the interval give `UNSUPPORTED` or `NOT
  PROVED`. Fourier coefficients, the sums of series obtained from them,
  and the convergence of a Fourier series to its function are written and
  decided as in section 5.48.
- **Inductive datatypes** (section 5.17): no datatype with a parameter
  (a list of anything), no two datatypes that contain each other (an
  expression with a list of expressions), no mutual recursion between
  functions, no sets, multisets or maps among the values, and no contract
  on a function. The proof is by induction on one letter of the statement,
  with the induction hypotheses and the lemmas instantiated at the calls
  that appear: a statement that needs a stronger or more general one
  (an accumulator, a lemma the book leaves to the reader) gives
  `NOT PROVED` until that lemma is written before it.
- `README2.md`, section "What it does not do yet",
  lists the other limits, field by field.

## 9. The semantic graph: `--graph-json`

```sh
./mathresearcher --graph-json graph.jsonl exercises.tex     # one graph per statement
./mathresearcher --cs --graph-json programs.jsonl programs.tex # one graph per Hoare triple
```

With `--graph-json FILE` both programs write, next to the usual verdicts, a
**typed directed graph for each item**: the statement, its letters and their
sets, the verdict, the solutions or the counterexample, the recorded steps
of the explanation, the certificates; for a program the commands, the
contracts, the control flow, the verification conditions and the run that
refutes it. It is written for anyone who wants the engine's results as data, without
reading LaTeX back, for example whoever trains a model on graphs.

The graph is a walk of the data structures the engine already has (the
reader's trees, the verdict, the explanation of chapter 40, the trees of
Quaerens CS). It is never rebuilt from the text of a proof, a document or a PDF.
The option changes nothing else: the verdicts, the certificates, the
document and the exit code are the same with and without it
(`test_graph_export`, `test_program_graphs`).

The schema is called `quaerens-graph`, version 5. This section is its
specification.

### 9.1 The file

The file is JSON Lines: UTF-8, one JSON object per line, lines ending in
`\n`. Strings are escaped as `\"`, `\\`, `\n`, `\t` and `\u00XX` for the
other control characters. Bytes from 128 up pass unchanged, since the input
is UTF-8. Keys appear in the order shown here.

Each input file opens with a header line:

```json
{"record":"header","schema":"quaerens-graph","version":5,"engine":"quaerens-math","input":"exercises.tex"}
```

- `engine` is `quaerens-math` or `quaerens-cs`: the engine that wrote the
  graph (`mathresearcher` without or with `--cs`).
- `input` is the file as given on the command line.

Then comes one line per `\item` of the file, in order:

```json
{"record":"item","item":2,"statement":"\\displaystyle \\forall a, b \\in \\mathbb{Z}\\ (a > b \\implies b < a)","nodes":[...],"edges":[...]}
```

- `item` is the number of the item in its file, from 1. A run on several
  files writes a header before the items of each file, and the numbering
  starts again from 1 under each header.
- `statement` is the formula of the item, as the engine took it from
  between the dollars. When no formula could be taken, it is the whole text
  of the item.
- If memory ran out while the graph was being written, the line is
  `{"record":"item","item":N,"error":"out of memory while writing the graph"}`.
  The verdict itself is unaffected.

**Deterministic.** The same input gives the same file, byte for byte, on
any machine. A node's identifier is its position in the walk; no memory
address enters the file.

**The proof text follows the document.** Only the `text` of `proof` nodes
depends on the other options. With `--proofs` it is the shorter text of the
compact document. Without a document, or with `--full-proofs`, it is the
full text. The structure of the graph is the same in every case. Without a
document, `--graph-json` turns on the explanations, as `--proofs` does. With
`--plain-proofs` the graph has no explanation steps.

### 9.2 Nodes

```json
{"id":3,"kind":"set","layer":"problem","integers":1,"reals":0,"complex":0,"text":"\\mathbb{Z}"}
```

`id` is the node's index in `nodes`, from 0, with no gaps. `kind` is a word
of the vocabulary below, and attributes depend on it. An absent attribute
means "does not apply". Values are strings, integers (0/1 for flags) or
arrays.

Each node belongs to one **layer**. Layers keep apart what must not be
confused:

| layer | contents |
|---|---|
| `problem` | the item before any work: syntax tree, letters and their sets, declarations; for a program the commands, contracts, invariants and measures |
| `result` | what the engine established: verdicts, solutions, counterexamples, runs, proofs, explanation steps, verification conditions and the new conditions they contain |
| `certified` | a certificate accepted by `checker.c` |
| `search`, `candidate` | attempts and results not yet verified. Version 1 writes none: the engine does not record them as data yet |

Every verdict says what kind of result it is, in `status`:

- `certified`: every condition the result rests on has a certificate that
  `checker.c` accepted. For a program this means every verification
  condition.
- `checked`: decided and checked again, but without a certificate.
  Examples: a triple refuted by a run that can be replayed, a condition
  that Quaerens Math finds false, a condition that is the constant
  `\mathbf{false}` (false in every state, so without a counterexample), a
  verdict whose certificate the language does not cover. `reason` or `note` says what is missing.
- `open`: no result (`not_proved`, `unsupported`).

### 9.3 Edges

```json
{"src":8,"dst":9,"kind":"operand","role":"left"}
```

Edges are directed, from `src` to `dst`, between nodes of the same line.

- `role` is the role of `dst` for `src`, when the kind has roles.
- `pos` orders siblings with the same role, from 0, when there can be
  several.

Operands keep their written role and order:

- in `a - b` the `left` is `a` and the `right` is `b`;
- in `a \bmod b` the `dividend` is `a` and the `divisor` is `b`;
- `a > b` is a `gt` node whose `left` is `a`, never an `lt` with the
  operands exchanged.

| kind | from → to | meaning |
|---|---|---|
| `operand` | node → child | syntax, with `role` (and `pos`) |
| `binds` | quantifier, `solve`, `sum`, `prod`, `triple` → variable | the letter this node binds |
| `ranges_over` | variable → set | the set of the letter |
| `refers_to` | `var` → variable | an occurrence of the letter |
| `member_of` | `in` → set | |
| `verdict` | statement or `vc` → verdict | |
| `answer` | verdict → solution | |
| `counterexample` | verdict → counterexample or run | |
| `proof` | verdict → proof | |
| `certified_by` | verdict → certificate | |
| `explained_by` | verdict → explanation | |
| `step`, `next`, `uses`, `table` | explanation structure | section 9.4 |
| `flow` | command → command | control flow (section 9.5) |
| `reads`, `writes` | command → variable | the letters a command reads and writes |
| `calls` | `apply` or `call` → routine | the declaration called |
| `param`, `result` | routine → variable | parameters and results, with `pos` |
| `ghost` | `while` → variable | the ghost letter of the loop (total correctness) |
| `condition` | verdict of a triple → `vc` | the verification conditions, with `pos` |
| `hypothesis`, `goal`, `from` | `vc` → condition, condition, origin | section 9.5 |

**Letters.** Each letter has one `variable` node, and every occurrence
points to it. Readers never have to compare names.

- In a statement of Quaerens Math, a letter that no quantifier binds has a
  node with `free` 1.
- In a program, a tree used in several places is a single node. The
  invariant in a loop and the same invariant among the hypotheses of a
  verification condition are the same node.

### 9.4 Statements of Quaerens Math

Arbitrary-sequence statements (section 5.19) have a `quantified` problem
graph using the same node and edge vocabulary. Each affine convergence
predicate is exported in its canonical epsilon-N form, including its bound
variables; the original spelling is retained in the input statement. No
verdict or certificate is needed to construct this problem graph. The
statements of 56c (a composite index, a bound, a limit that exists) are not
exported in this form yet: they get the general graph of the statement.

**Common nodes**

| kind | layer | attributes | meaning |
|---|---|---|---|
| `statement` | problem | `family` | the root. `family`: `quantified` for a statement read by the reader of quantified formulas; `other` for the families whose trees version 4 does not export yet (sets, matrices, limits, series, statistics, inductive datatypes, ...), which keep their verdict, certificate and explanation |
| `variable` | problem | `name`, `free` | a letter; `name` is the character, `pi`, a Greek name, or `#N` for a name the reader made up |
| `interval` | problem | `lower_closed`, `upper_closed`, `lower_infinite`, `upper_infinite` | interval domain; `operand` edges with roles `lower` and `upper` for finite endpoints; the bound variable has a `ranges_over` edge to this node. The lowered bounds remain in the formula body. |
| `set` | problem | `integers`, `reals`, `complex`, `low`, `strict`, `holes`, `text` | the set of a letter: `low` (a string) and `strict` for a lower bound, `holes` the excluded points (`"p/q"`), `text` as written |
| `verdict` | result | `outcome`, `status`, `method`, `reason`, `note`, `induction_on`, `base` or `witness` | `outcome`: `proved`, `refuted`, `not_proved`, `unsupported`, `solved` |
| `solution` | result | `text` | the solutions as written and read back |
| `counterexample` | result | `text` | |
| `proof` | result | `text` | the proof in LaTeX: a rendering, never read back |
| `certificate` | certified | `checker`, `text` | `checker` is `accepted`; the text is the one `--certificates` writes |

The root has an `operand` edge with role `claim` to the formula. Its
`verdict` edge goes to the verdict.

**Formulas**

| kind | operands (roles) | other |
|---|---|---|
| `forall`, `exists` | `body` | `binds` → variable; `pair`, `complex` for a pair of letters (rule 17t-2) |
| `solve` | `condition` | `binds` → variable; `pair`, `complex` as for `forall` |
| `and`, `or`, `iff` | `left`, `right` | |
| `implies` | `premise`, `conclusion` | |
| `not` | `arg` | |
| `eq`, `ne`, `lt`, `le`, `gt`, `ge` | `left`, `right` | as written |
| `in` | `element` | `member_of` → set; `negated` |
| `divides` | `divisor`, `multiple` | `negated` |
| `map_decl` | | `text`: the declaration (version 5 does not export its rule) |

**Expressions**

| kind | operands (roles) | other |
|---|---|---|
| `num` | | `value`, decimal |
| `const` | | `name`: `pi`, `e` (an `e` that no quantifier binds) |
| `var` | | `name`; `refers_to` → variable |
| `seq` | `index` | `name` (a letter with a subscript); `refers_to` → variable for an arbitrary sequence declared in section 5.19 |
| `neg` | `arg` | |
| `add`, `sub`, `mul` | `left`, `right` | |
| `div` | `dividend`, `divisor`, `defined_if` (for symbolic division) | the latter points to the condition that the divisor is nonzero; it is not an established fact |
| `pow` | `base`, `exponent` | |
| `sum`, `prod` | `lower`, `upper`, `body` | `binds` → the index |
| `call` | the first operand is `arg`, except `binom` `top`, `root` `radicand`, `intdiv`/`mod` `dividend`, `gcd`/`lcm`/`xor` `left`; the second is `log` `base`, `root` `index`, `binom` `bottom`, `intdiv`/`mod` `divisor`, `gcd`/`lcm`/`xor` `right`, and `arg2` for any other function | `fn`: `fact`, `binom`, `sin`, `cos`, `tan`, `cot`, `arctan`, `ln`, `log`, `root`, `abs`, `arcsin`, `arccos`, `double_fact`, `arccot`, `gcd`, `lcm`, `intdiv`, `mod`, `xor` |
| `apply` | `arg`, `arg2` | `map`: a declared map |
| `deriv` | `arg` (the function); `order` (the letter `n` of a derivative `\frac{d^{n}}{dx^{n}}`) | `name` (the letter of differentiation); `order`, an integer: the order, or 0 when the order is a letter |

**The explanation** (chapter 40 of `main.c`)

| kind | attributes | edges |
|---|---|---|
| `explanation` | `request`, `variable`, `equivalence` | from the verdict, `explained_by`; `step` (`pos` i) → each step; `table` → the sign table |
| `step` | `step` (the kind of step, as in `ExplainKind`), `group`, `count`, `flag`, `letter`, `formulas` (four LaTeX strings or `null`, as the engine wrote and read them back) | `next` → the following step; `uses` (`pos` k) → the steps it depends on |
| `sign_table` | `heads` (the columns), `lines` (objects `{"line","group","label","cells"}`): a cell of a sign line is `-1`, `0`, `1`, `2` (no value) or `3` (another case holds, rule 40c), a cell of a truth line `1` or `0` | |

`request` is `solve`, `forall`, `exists`, `derivative`, `derivative_claim`,
`induction`, `integral`, `antiderivative`, `limit`, `system` or `matrix`.

The kinds of step form a closed list, in the order of `ExplainKind`: `ask`,
`comparison`, `move`, `combine`, `factor`, `surd`, `absolute`, `case`,
`radical`, `zero`, `points`, `table`, `test`, `derivative_order`, `derive`,
`value`, `base`, `hypothesis`, `target`, `rewrite`, `rational`, `trinomial`,
`division`, `hermite`, `partial`, `piece`, `integrate`, `linearity`,
`constant_out`, `substitute`, `back`, `parts`, `parts_rule`, `reduction`,
`linearize`, `result`, `approach`, `expand`, `tends`, `derivative_sign`,
`pivot`, `row`, `impossible`, `solved`, `free`, `letter`, `power`, `return`,
`powers`, `exponents`, `logs`, `log_sign`, `exp_factors`, `exp_sign`,
`exp_argument`, `exp_binomial`, `param_cases`, `defined`, `domain`,
`domain_all`, `matrix_value`, `elimination`, `half_angle`, `angle`,
`at_pi`, `ends`, `turns`, `existence`, `clear`, `square`, `candidates`,
`candidate`, `pieces`, `sample`, `answer`. The kinds of line of a sign table are
`factor`, `value`, `comparison`, `condition`, `claim` and `agree`. A new
kind of step enters this list with its name in `graph_step_names[]`
(chapter 52 of `main.c`).

**Version 4 extensions (analytic partitions, trigonometric preimages and
arbitrary functions).** Version 4 adds structured nodes on the `problem`,
`result` and `certified` layers for the new families; export snapshots own
copied data and never reference a reused arena, and a subsequent ordinary
proof inherits no state from an earlier special method:

- **Analytic partitions (section 5.3):** `analytic_partition`,
  `analytic_cell` and `analytic_root` (`result` layer; edges `partition`,
  `cell`, `isolates`). Cell statuses are `certified_sign`,
  `certified_monotone_sign`, `unique_root`, `domain_excluded` and
  `unresolved`. Completeness describes coverage of the domain and may be true
  even when a proposed solution set is refuted; root isolating boxes and
  unresolved cells are never solution bands.
- **Trigonometric preimages and enclosures (section 5.4):** `trig_preimage`,
  `root_enclosure` and `endpoint_enclosure` (`result` layer; edges
  `preimage`, `root`, `endpoint`). Root enclosures record exact rational
  bounds, outward decimal bounds, the defining polynomial and whether the
  refinement target was reached; endpoint enclosures refer to the reference
  turn (`periodic_index` `0`). The reciprocal inverse records
  `inverse` as `reciprocal` and uses the same positive integer index
  convention with a separate zero turn as the exponential inverse.
- **Arbitrary real functions (section 5.20, chapter 57):**
  `arbitrary_function_calculus`, `function_variable`, `real_interval`,
  `function_center_site`, `function_fact`, `function_point_value`,
  `function_nearby_value`, `difference_quotient`, `function_polynomial`,
  `epsilon_delta_inference`, `domain_margin` and `weighted_premise`, exported
  separately on the `problem` and `certified` layers. Sites record center
  membership and accumulation sides separately from a fact's logical
  availability (`usable_sides`).
- **Proof composition with witness cases (section 5.20, chapter 58):**
  `function_case_composition`, `attained_bounds_hypothesis`,
  `scalar_hypothesis`, `universal_function_definition`,
  `epsilon_delta_derivative_hypothesis`, `strict_interval_certificate`,
  `polynomial_identity`, `derived_function_derivative`,
  `exhaustive_witness_cases`, `witness_case` (the nine endpoint/interior
  branches) and `midpoint_witness`, linking each branch to its certified
  local `arbitrary_function_calculus` subproof.

**Version 5 extensions (equivalent writings, section 4.5).** Version 5
records the canonical form. A `normal_form` node hangs from the statement by
an edge `normalizes_to`; its `normalization_step` nodes give the rule of each
step, with the subformula before and after (`normalization_fragment`). The
attributes `checked` and `finite_checks` describe the comparison of the two
forms on exact values, and `used_for_verdict` says whether the verdict was
decided on the canonical form. For a well-formed statement that stays open, a
`method_refusal` node keeps the written text, the canonical text, the input
of the method and the exact byte span of the refused part: the three texts
can differ when a method renames letters. When the method stopped at a
resource limit rather than at an unsupported form, its `resource` attribute
names the resource, with one of the seven names of section 7, and the
verdict is NOT PROVED, not UNSUPPORTED. The `verdict` node carries the same
`resource` attribute whenever its reason names a resource limit, in both
engines; it is absent otherwise. A `radius_witness` node records a
positive radius of the prefix used as the radius of a hypothesis; it is not
an equivalence, and a counterexample is never carried back through it.

**Typed linear algebra (section 5.9, chapter 140).** A parsed rank input has
`scalar_domain`, `matrix`, `dimension`, `matrix_entry`, `exact_scalar` and
`rank_query` nodes on the `problem` layer. Their field, characteristic and
shape come from the typed input, independently of the verdict. Every exact
coordinate is exported with decimal-string numerator and denominator for
its real and imaginary parts. A zero matrix may use `entry_form: "zero"`
with its explicit dimensions instead of listing zero entries.

An accepted certificate adds a `rank_result` node with `semantics: "exact"`,
`field`, `characteristic`, `dimensions`, `rank` and the truth of the requested
comparison. A `rank_witness` on the `certified` layer links the four matrices
C, F, G and H, including zero dimensions. No exact rank result is emitted
for an undecided request. Result snapshots own their matrix storage and
check the multiprecision generation before export; the next proof clears
them. These are additions to graph schema 5.

**Compositional linear algebra (chapter 141).** `linear_algebra_expression` nodes on the problem layer keep the source AST and object types. A verified result adds `linear_algebra_result`, `linear_algebra_step` and `linear_algebra_witness` nodes, with source dependencies, exact values, field and matrix dimensions. Spaces, ordered bases, quotient spaces and cosets retain distinct `object_type` attributes. No result node is exported for an unfinished verification.

### 9.5 Programs of Quaerens CS

| kind | layer | attributes | edges |
|---|---|---|---|
| `statement` | problem | `family`: `program`, or `other` for an item that does not read as a triple | `operand` `claim` → triple |
| `triple` | problem | `total` (1 for `[P]\ C\ [Q]`), `ask` (`none`, `wp`, `wlp`, `sp`, `def`) | `binds` (`pos` i) → the declared letters; `operand` `routine` (`pos` k), `pre`, `program`, `post`, `question` (the expression or condition of `\operatorname{Def}`); `flow` → the first command |
| `variable` | problem | `name`, `origin` | `ranges_over` → set. `origin`: `declared` (by the `\forall`), `ghost` (the value of the measure at the start of a turn), `fresh` (the arbitrary value of `\mathbf{var}`, the result of a call, a value before an assignment), `self` (the value of a function in its postcondition), `other` |
| `set` | problem | `integers` 1, `reals` 0, `complex` 0; for `\mathbb{N}_{0}` and `\mathbb{N}` also `low` `"0"` or `"1"` and `strict` 0 | one node per set, shared by all its letters |
| `routine` | problem | `name`, `method` (0 function, 1 method or lemma) | `param`, `result` (`pos` i) → variables; `operand` `requires`, `ensures`, `measure` (`pos` i), `value` (a function) or `body` (a method); `flow` → the first command of the body |
| `skip`, `assign`, `seq`, `if`, `while`, `assert`, `assume`, `declare`, `call` | problem | `while`: `loop`, its number from 1 | operands: `assign` `value` and `target` (`pos` k, simultaneous assignment); `seq` `first`, `second`; `if` `guard`, `then`, `else`; `while` `guard`, `invariant`, `measure`, `body`; `assert`, `assume` `condition`; `declare` `target`, `fresh`; `call` `arg`, `target`, `fresh` (`pos` k) and `calls` → routine. Data: `reads` → the letters the command itself reads (a `while` or `if` those of its guard), `writes` (`pos` k) → those it assigns |
| conditions | problem or result | | `true`, `false`; `eq` ... `ge` (`left`, `right`); `and`, `or` (`left`, `right`); `implies` (`premise`, `conclusion`) |
| expressions | problem or result | `num` `value`; `var` `name` | `var` → `refers_to`; `add`, `sub`, `mul`, `xor` (`left`, `right`); `neg` (`arg`); `pow` (`base`, `exponent`); `intdiv`, `mod` (`dividend`, `divisor`); `ite` (`test`, `then`, `else`); `apply` (`name`; `arg`, `pos` i; `calls` → routine), the call of a function |
| `verdict` | result | `outcome`, `status`, `reason`, `conditions`, `certified` | `answer` → solution; `counterexample` → run; `condition` (`pos` i) → each `vc` |
| `run` | result | `input` (as in the verdict, `x = 1, y = 0`, which `cs_replay()` runs again), `failed` (what breaks) | |
| `vc` | result | `vc` (`pre`, `guard`, `bounded`, `kept`, `exit`, `measure`, `asked`, `defined`, `result`), `loop`, `text` (the statement given to Quaerens Math) | `hypothesis` (`pos` i), `goal` → conditions; `from` → the `while`, the routine or the triple it comes from; `verdict` → the answer of Quaerens Math, with `certified_by` → its certificate and `counterexample` |

**Control flow.** The `flow` edges join the commands that run one after the
other; sequences have none, since the flow passes through the commands they
contain. The role says which branch is taken:

- from an `if`: `true` to the first command of `then`, `false` to that of
  `else`;
- from a `while`: `true` to the first command of the body, `false` to what
  follows the loop;
- from the last commands of a loop body back to the `while`: role `back`.
  This is the cycle of the loop. When that last command is itself a `while`,
  its exit edge keeps the role `false`.

**What the graph of a triple holds.**

- For a triple, the `vc` nodes are all the verification conditions, in the
  order of the reason of the verdict (`verification condition 3` is
  `pos` 2).
- For a request, they are the conditions of the equivalence of the answer.
  The conditions of its declarations are counted in `conditions` but not
  exported.
- New trees (a substituted postcondition, a negated guard) belong to the
  `result` layer. Trees shared with the program keep their `problem` node.

### 9.6 What version 5 does not export

These are gaps, and the data says so where it matters:

- **Trees of the other families** of Quaerens Math. Their root has
  `family` `other`; their verdict, certificate and explanation are
  exported.
- **Attempts and intermediate states of the search** (the `search` and
  `candidate` layers). The verdict names only the method that succeeded
  (`method`) and the reason of a failure (`reason`).
- **The rule of a declared map.**
- **The formulas inside explanation steps** are LaTeX strings, not trees.
- **The bindings of a run** are text (`input`), not nodes.
- **A tree the exporter cannot name** would be a node `unknown`. It cannot
  appear today: every kind of tree has its case, and the build of the tests
  (`-Wall -Werror`) refuses a kind without one. A reader may reject it.


### Symbolic vector-space proofs (chapter 141t)

The typed source reader accepts quantified fields, vector spaces, finite-dimensional
subspaces and linear maps. The basis proof kernel constructs an intersection basis,
extends it in both spaces, and proves the union independent; the analogous kernel
argument constructs and proves a complete image basis. Dimension identities follow
from exact rational combinations of verified list-length relations. All lengths are
arbitrary nonnegative integers, including zero.

For a finite subspace of a real or complex positive-definite inner-product space,
a finite Gram–Schmidt induction and residual orthogonality prove existence and
uniqueness of the distance minimizer. The ambient space need not be finite.
The certificate family `vector-space-proof/v1` binds the original source and every
basis or induction step. The standalone checker has its own source parser,
containment closure, scope/provenance checks and exact coefficient verifier.
Finiteness assumptions are local to the outer implication; cancellation of
potentially infinite dimensions does not establish a finite premise.

The shared shape reader now admits the scalar-field index of a quantified subspace
relation and matching nonempty `\|...\|` norm delimiters. Mathematical interpretation
still belongs to the typed domain reader. Proof graph nodes preserve the checked
step references and are matched against the accepted certificate by the benchmark's
method-evidence verifier. Unimplemented runtime requirements remain open.

This checkpoint implements the finite compositional core and the abstract proof
fragment. Polynomial/matrix carriers, universal coordinates, and complete symbolic
parameter case partitions are still in development. It does not mark the entire
vector-space/linear-map phase complete.

The compositional dispatch probe treats a standalone star as an adjoint hint only
after an actual matrix expression. Starred relations or families in set theory
continue to their original readers; explicit typed algebra operators retain their
own dispatch. This is covered by targeted probe cases and the complete historical
set-theory groups.

## Certified inner-product geometry (chapters 142 and 107)

Geometric requests accept complete finite matrix expressions from the typed
linear-space language. Use an explicit scalar domain `\mathbb{R}` or
`\mathbb{C}` on the outer operator. Matrix coordinates are exact rationals or
Gaussian rationals. A matrix argument supplies an ordered list of column
vectors; a projection target is a typed subspace such as
`\operatorname{span}_{\mathbb{R}}(A)`. A supplied metric is a square Hermitian
positive-definite matrix of the ambient dimension, verified independently
before it is used.

The following requests construct results, including the witnesses needed to
establish their completeness:

| Request | Meaning |
| --- | --- |
| `\operatorname{GramSchmidt}_{K}(A)` | Exact orthogonal basis in source-column order; dependent columns are omitted only after exact zero verification. |
| `\operatorname{Orthonormalize}_{K}(A)` | Complete orthonormal basis, with each column represented exactly as `b_j/\sqrt{d_j}`. |
| `\operatorname{OrthonormalExtension}_{K}(v)` | Ambient orthonormal basis beginning with the normalized nonzero vector `v`. |
| `\operatorname{proj}_{K}(U,v)` | Orthogonal projection onto the complete typed subspace `U`. |
| `\operatorname{Norm}_{K}(v)` | Nonnegative square root of the exact squared vector norm. |
| `\operatorname{Angle}_{K}(u,v)` | Principal angle in `[0,pi]` from the real inner product underlying the Hermitian product; both vectors must be nonzero. |
| `\operatorname{Gram}_{K}(A)` | Exact Gram matrix of the supplied columns. |
| `\operatorname{PositiveDefinite}_{K}(M)` | Whether `M` is Hermitian positive definite, with a complete positive basis or an exact counterexample. |
| `\operatorname{Householder}_{K}(x,j)` | Hermitian unitary reflection mapping `x` to the `j`th coordinate axis. |
| `\operatorname{Givens}_{K}(x,i,j)` | Unitary plane rotation eliminating component `j` using components `i,j`. |

Here `K` is `\mathbb{R}` or `\mathbb{C}`. Coordinate indices start at one.
An optional last matrix argument supplies the metric for GramSchmidt,
Orthonormalize, OrthonormalExtension, proj, Norm, Angle and Gram. The
Householder and Givens requests use the ordinary Euclidean/Hermitian metric.
The zero vector has no defined angle or orthonormal extension. Empty vector
spaces and dependent generating lists retain their explicit dimensions.

The Euclidean vector norm also accepts `\|E\|_2` and
`\left\|E\right\|_{2}`. Delimiter styles must match. In particular,
`\left\|(v-\operatorname{proj}_{K}(U,v))\right\|_{2}` computes the
projection distance. Its explicit subscript 2 always denotes the ordinary
Euclidean norm, including when a projection inside the expression uses a
separately supplied metric.

Normalized vectors retain their factors `b_j/\sqrt{d_j}`. Reflections and
rotations retain matrices `A+B\sqrt{d}`, with Gaussian rational coefficients
and the nonnegative real root. These are exact algebraic representations.
An angle is a symbolic `arccos(p/\sqrt{d})` with independently verified
`d>0` and `p^2<=d`; over complex spaces the chosen angle uses `Re(u^*Mv)`.
These result types are explicit. A geometric result cannot be silently
coerced back into a rational matrix argument, and unsupported nested
algebraic compositions receive a diagnostic.

### Exact certificates and proof graph

The `linear-algebra/geometry-v1` certificate binds the complete input source,
scalar domain, operation, every typed argument step, all witnesses and the
written answer. The independent checker consumes the source again and
checks dimensions, domains, each arithmetic identity and complete coverage.
It does not invoke an elimination or orthogonalization search.

For orthogonalization the witnesses are `A=BF`, `B=AH` and
`B^*MB=diag(d_j)` with positive `d_j`. Source-prefix conditions on `F,H`
bind the sequential Gram-Schmidt construction. They establish both spanning
and independence, including rank-deficient inputs. A metric is verified with
a full invertible basis and positive Gram diagonal. Projections carry their
coordinates and residual, so membership, residual orthogonality, uniqueness
and the Pythagorean best-approximation identity follow from checked data.
Reflections and rotations carry both radical coefficient matrices; the
checker verifies their unitary identities and the requested elimination.

The graph exports the original argument tree, scalar domain, source-bound
construction, exact basis and coordinate witnesses, and explicit algebraic
or symbolic result types. It never turns an approximate value into an exact
scalar. Budget exhaustion, a malformed source, an incomplete witness or a
changed displayed answer cannot result in acceptance.

### Declared binary64 Gram-Schmidt experiments

To request an actual numerical execution, use one of
`ClassicalGramSchmidt`, `ModifiedGramSchmidt` or
`ReorthogonalizedGramSchmidt`, with the exact model annotation
`_{\operatorname{binary64}_{\mathrm{RN-even}}}` and one real matrix argument.
The arithmetic uses separately rounded conversions, additions,
subtractions, multiplications, divisions and square roots. Subnormals,
round-to-nearest ties-to-even and signed zero are included; reassociation
and fused multiply-add are absent. Finite overflow receives an unsupported
result. A zero rounded norm is an explicit breakdown and a partial array,
not a successful orthonormal-basis construction.

Every primitive emits its resulting 64-bit encoding. The checker verifies
that encoding against exact adjacent rounding midpoints and independently
replays the declared classical, modified or reorthogonalized update order.
The certificate includes the actual rounded `Q,R`, exact rational values of
`||Q^*Q-I||_F^2` and `||A-QR||_F^2`, and independently verified upper bounds
for both norms. The reference `A` is the original exact input, including its
initial conversion error. The graph exports every rounding and all four
error values. The separate execution-evidence verifier binds graph and
certificate, independently recomputes the rational error products, and
compares two actual methods only when their original input matrices agree.
No fixed tolerance or expected algorithm ranking is used as a proof.

Geometric operations on typed finite objects require an explicit coordinate
representation. A polynomial space, a space of matrix objects, or an abstract
dual carrier is not silently assigned the Euclidean product on its internal
coefficient array. Use `matrix(T,B,C)` or explicit `coordinates` to declare the
representation before a coordinate Gram matrix or orthogonalization. An optional
numerical metric alone does not choose that identification.

## Exact bilinear, quadratic and Hermitian forms

The form operators use an explicit `Q`, `R` or `C` field subscript. A finite
argument is a square coordinate matrix or a verified composition of exact
matrix operations. A non-coordinate linear map must first be represented
using `matrix(T,B,C)`; its internal coefficient array does not silently
declare a bilinear pairing on the original carrier.

A quadratic polynomial over Q or R binds every coordinate explicitly:

```tex
\operatorname{matrix}_{\mathbb{R}}(
  ((x,y,z)\in\mathbb{R}^{3}\mapsto4x^2+3y^2+2z^2+2xy-2xz))
\operatorname{Definiteness}_{\mathbb{R}}(
  ((x,y,z)\in\mathbb{R}^{3}\mapsto(x+y+z)^2))
\operatorname{inertia}_{\mathbb{C}}(
  \begin{pmatrix}2&i\\-i&2\end{pmatrix})
\operatorname{LDL}_{\mathbb{R}}(
  \begin{pmatrix}0&2\\2&0\end{pmatrix})
```

The polynomial reader collects exact coefficients, not sampled values.
It accepts rational constants, distinct bound ASCII coordinate names,
addition, subtraction, products, constant denominators and integer powers
within the quadratic fragment. Every intermediate denominator is checked
before cancellation. Constant or linear residual terms, undeclared coordinates
and unsupported intermediate degrees are refused. A bound coordinate named
`i` or `e` remains that coordinate. A complex holomorphic polynomial is not
silently treated as a Hermitian form.

`matrix` reconstructs the unique symmetric matrix of the quadratic polynomial.
`rank`, `radical`, `inertia`, `signature`, `Definiteness` and
`CongruenceDiagonalization` accept that bound polynomial form. Except for
the form-specific `matrix` and `rank` requests, these operators also accept
explicit finite coordinate matrices; ordinary matrix rank retains its
existing certificate path.

Inertia is ordered `(positive,negative,zero)` and signature is positive minus
negative. `Definiteness` returns `classification(positive,negative,zero)` with
the corresponding definite, semidefinite, indefinite or zero classification
in the proof. A diagonalization returns `(S,D)` and verifies both inverse
products for S and the identity `S* A S=D`. Here star is transpose over Q/R
and conjugate transpose over C. Inertia requires symmetric/Hermitian input.

`radical` returns a complete span. An unqualified nonsymmetric form is refused
unless symmetry, Hermitian symmetry or alternation identifies the applicable
left/right radical convention. The complete kernel witness establishes both
independence and that no radical vector was omitted.

`Alternating` checks the zero diagonal and `A^T=-A` using ordinary transpose.
`SymmetricPart` and `SkewSymmetricPart` return `(A+A^T)/2` and `(A-A^T)/2`, also
over C; these are bilinear parts and are not the Hermitian parts of A.

`LDL` returns `(P,L,D)` with P a permutation, L unit lower triangular and D
Hermitian block diagonal with one- or two-dimensional blocks. The certificate
verifies `P* A P=L D L*` and the complete block structure. Zero-diagonal,
indefinite and singular inputs are supported. This exact pivoting method
does not make a floating-point stability promise.

Zero-dimensional matrices retain their usual empty identities and inertia
`(0,0,0)`. Rational and Gaussian-rational entries are exact, including integers
larger than 64 bits within the shared arithmetic budget. Every finite form
answer uses a source-bound `forms-v1` certificate and exports its typed argument
graph, complete witnesses and checked result.

`Congruence_D(A,B)` accepts two finite symmetric/Hermitian coordinate forms
or quadratic maps over the same declared field. It computes and independently
checks both invertible diagonalizations. Different inertia triples, including
different total dimensions, are a certified obstruction and return `REFUTED`.

Equal triples over R or C give the explicit factored transformation
`(S_A)(R)(inverse_B)`, with `P* A P=B`. The matrix R pairs diagonal entries
of equal sign and uses the positive square roots of their strictly positive
ratios. Zero coordinates use scaling one. All factors are invertible, with
inverse `S_B inverse_R inverse_A`; this does not rely on a numerical determinant.
The middle factor retains every positive radical explicitly.

Over Q, the producer matches diagonal entries in the same rational square
class and supplies each positive rational root. An integer Newton search
uses the common BigInt operations, charges its work before division and
verifies each proposed root by an exact square. Equal inertia without such
a transformation remains unsupported. This diagonal-matching construction
is not a complete rational-congruence decision procedure: for example,
diag(1,1) and diag(2,2) are rationally congruent by mixing coordinates but
are outside this particular construction. That failure never becomes a
noncongruence claim.

The forms-v1 extension verifies both congruences, both inverse pairs, the
named inertia triples, a complete bijective matching, every positive ratio,
the rational roots when required and all three written-answer factors in
their original order. The graph exports the same witnesses and exact root
definitions. Parameter classification and the general dimension-independent
inertia theorem remain distinct capabilities.

## Chapter 141p: complete exact families over a real parameter

The typed finite-space AST also has a source-bound family reader. Its roots are
`\forall t\in\mathbb{R}(E(t))`, for a complete family of values, and
`\{t\in\mathbb{R}\mid E(t) REL k\}`, for an entire solution set. A set
comparison is a separate source-derived integer node, with its exact direction
and strictness. The family reader declines universal propositions and extension
operators requiring another backend. The outer binder must be real; every inner
field annotation must agree. A bound letter `i` is that real parameter, not the
imaginary constant.

Read polynomial leaves structurally from the existing scalar AST. Every source
division must have a nonzero constant polynomial divisor after evaluating its
subexpressions; variable divisors are outside this source grammar even if a
later cancellation would remove them. Never use values at sampled parameter
points to bind a source leaf. The generic rank and kernel searches reuse
`generic_rank` and `generic_solve` from chapter 33. Copy their witnesses into
owned `LspMatrix` objects, restore the search arena, and verify the complete
product identities. There is no second rational or polynomial elimination.

All generic entries retain a common nonzero monic denominator. Register every
written denominator, construct a monic common multiple, and provide exact
identities `q*s=g^a`. The producer currently uses the monic lcm with `a=1`, or
`a=0` for the unit denominator. Denominator conditions remain visible even for
zero numerators. The displayed rational entries use these same denominators.

A complete certificate supplies `g=h*product(t-r)^multiplicity`, ordered
rational exceptional values, and the complete negative-remainder Sturm sequence
of the residual `h`. Equal sign-variation counts at both infinities prove that
`h` has no real zero. Exact rational-root enumeration may propose candidates;
its failure or an incomplete candidate list is never a coverage proof. Any
remaining real irrational exceptional root makes this version unsupported.
Every rational exceptional branch substitutes into the original polynomial
leaves and reuses the ordinary complete finite-space witnesses. If the requested
construction is undefined in any branch, do not emit a partial family.

The `linear-algebra/parameter-spaces-v1` checker reconstructs the original
binder, finite operation tree and final set relation independently. It verifies
all denominator identities, the factorization, the entire Sturm chain, every
branch product and the exact displayed answer. Only `ck_check` acceptance permits
`SOLVED`. A family never acquires an outcome from a successful generic search
alone. The graph exports the source AST and polynomial leaves before the search,
then the accepted complete partition, denominator witnesses and every branch.
Trace ownership includes all generic and point matrices; BigInt handles remain
valid only in their recorded `big_round`.

Resource limits are explicit implementation budgets, not mathematical rules:
existing `UPoly` stores degrees through 39, generic search sides through 16 and
minor orders through 6. The wrapper charges polynomial work, reserves/copies
search tables, and preserves zero dimensions without iterating over nonexistent
entries. Its table budget excludes the separately bounded BigInt pool and the
shared parsing arena. Rational-root enumeration is charged conservatively before
calling the existing routine. Do not silently relax these budgets or report a
partially visited partition as complete.

Permanent engine tests: `test_linear_algebra_parameter_spaces_core` and
`test_linear_algebra_parameter_spaces`. They exercise exact exceptional ranks,
complete kernels/images, rational roots, zero-free residuals, changing quotient
and coordinate dimensions, invalid divisions, contradictory fields, budget and
allocation refusals, empty extreme shapes, independent certificate acceptance,
mutated guards and graphs across consecutive multiprecision inputs. Keep the
historical parameter discussion and set-theory regression groups in the gate.


### Universal coordinate maps and complete decomposition families

Chapter73u treats the bound coordinates as formal coefficients over the declared
field, so the returned map covers all admissible objects. It uses the same
finite-space/carrier AST and complete-kernel constructor as chapter73. The
separate `linear-algebra/universal-spaces-v1` certificate independently rereads
the original binders, field, carrier, finite forest and full displayed answer.

For universal coordinates, write one bound vector, polynomial or matrix object:

```latex
\forall p\in\{p\in\mathbb{R}[x]_{\le3}\mid p(0)=0\land p(1)=0\}
 (\operatorname{coordinates}_{\mathbb{R}}(p,
  \operatorname{basis}_{\mathbb{R}}(
   \{p\in\mathbb{R}[x]_{\le3}\mid p(0)=0\land p(1)=0\})))
```

The answer is an exact coefficient map. With BS a complete basis of the bound
space and B the stated ordered basis, the checker verifies `B L BS=BS`.
Independence of B makes the coordinates unique; B may span a larger space.
Polynomial coordinates use increasing degree, matrix coordinates use row-major
entry order, and their mathematical carriers are never silently identified.
The outer object name must differ from the polynomial indeterminate. Dual
coordinate-vector carriers retain their dual flag; non-coordinate dual carriers
need a separate functional-coefficient grammar and remain unsupported here.

A complete decomposition family binds scalar parameters and two component
objects, with an explicit affine right-hand column:

```latex
\forall a,b\in\mathbb{Q}
 (\{(u,w)\in(\mathbb{Q}^1)\times(\mathbb{Q}^1)
    \mid u+w=\begin{pmatrix}a+b\end{pmatrix}\})
```

For A=[BU BW], the certificate checks `A K=0`, `T K=I`, `G A+K T=I`,
`Y=G R` and `E=R-A Y`, where R is the affine coefficient matrix independently
read from the source. It returns every pair obtained from
`Y(z,1)+K lambda`, mapped through the component bases. Consistency is exactly
`E(z,1)=0`; if needed, a complete complementary branch returns the empty set.
A zero-column K means the admissible pair is unique. An overlap is retained as
free parameters, rather than silently assuming a direct sum.

The first decomposition grammar uses coordinate-vector spaces and explicit
column matrices or dimensioned `0_{N\times1}`. Polynomial/matrix RHS carriers
remain outside this particular construction grammar. Distinct Latin binders
are required, and `i` stays the complex imaginary constant rather than a bound
name. All field annotations must agree. Nonlinear products, an undefined
source divisor, free letters, carrier mismatches and exhausted budgets refuse
the complete construction. Unsupported expressions never become partial maps
reported as complete. Dense tables have the existing working-memory budget;
the common multiprecision pool has its separate number-memory limit.

The graph records the original formal binders and structural affine source
map before solving. Accepted result nodes contain exact field/carrier metadata,
complete finite-space witnesses, the coordinate map or full kernel and
consistency identities, and every component/free map. Owned traces are cleared
between external problems; arbitrary-precision entries keep their number
lifetime until the matching result graph has been written.


## Minimum sums of products (chapter 28ab-1)

Write a truth table in binary input order, from all zeroes to all ones. The first of the distinct lowercase input letters is the most significant bit. An uppercase `X` marks an unspecified output. Supply one output per row for one to six inputs.

```tex
\operatorname{MinSOP}_{(a,b)}(0,1,1,1)
\operatorname{MinSOP}_{(a,b)}(0,1,1,1)\ni a\lor b
\operatorname{MinSOP}_{(a,b)}(X,1,0,X)\ni \neg a
```

The query returns a sum of products with the fewest product terms and, among those, the fewest literal occurrences. Products may be parenthesized. Write `\neg`, `\land`, and `\lor` for negation, conjunction and disjunction. A product uses each input at most once. The empty sum is `0`; the empty product is `1`. Membership accepts any minimizing expression, including tied minima. A false claim reports a disagreeing input row or the cost of a strictly cheaper cover.

The independent `boolean-cover` certificate binds the complete input and answer. Its lower bounds cover every choice of a prime implicant for the next required row. The checker reads the written expression, evaluates every specified row, counts its terms and literals, and verifies that the attainable cost equals the lower bound. Work or storage exhaustion leaves the request unproved.

### Lenient sum-of-products circuits (chapter 28ab-1b)

`\operatorname{LenientSOP}_{(a,b,c)}(1,1,0,1,1,0,0,1)` asks for a lenient sum-of-products implementation of a fully specified truth table. A partial input assigns each letter either 0, 1 or an unknown value. Whenever every completion agrees on the output, the AND/OR/NOT circuit must already force that output from the known inputs. A true product needs every one of its literals known true. A false product needs one known false literal.

The solver returns the sum of all prime implicants that cover true rows. Membership with `\ni` asks whether a submitted expression is lenient and computes the required function. Redundant terms are allowed. The independent `boolean-lenient` certificate replays all partial input assignments. A false claim identifies a complete row with the wrong output or a particular partial assignment on which the proposed circuit leaves the output unknown. In a reported partial assignment, `X` denotes an unknown input bit.

### Functional completeness of Boolean gates with constants (chapter 28ab-1c)

```tex
\operatorname{UniversalBasis}((2,(0,0,0,1)),(1,(1,0)))
\operatorname{UniversalBasis}((2,(0,1,1,0)))
```

The predicate asks whether arbitrary finite acyclic compositions of the supplied gates, input projections and both Boolean constants can realize every Boolean function. Each entry gives the arity (zero to six) and its complete binary truth table in increasing binary input order. Multiple outputs of a component may be listed as separate gates with the same input order. The empty family supplies only constants and projections.

A positive `boolean-basis` certificate gives a decreasing edge on one gate and an odd-parity square on the same or another gate. With fixed inputs the edge realizes NOT. Complementing inputs and output as necessary converts the square to AND. For an incomplete family, the certificate establishes that every gate preserves the product order, or that each gate is affine over the two-element field. The independent checker tests all comparable pairs for the order claim or reconstructs each affine map from the origin and the unit vectors. For the two examples above the results are respectively `PROVED` and `FALSE`.

The worst-case term count across all fully specified Boolean functions on a given number of inputs is written as `\operatorname{MaxSOPTerms}(n)`. Here `n` is a nonnegative integer literal. The cost counts products of literals and allows the constant functions. The empty sum costs zero and the empty product costs one term. An equality compares an exact count; `\le` checks a proposed upper bound.

```tex
\operatorname{MaxSOPTerms}(3)
\operatorname{MaxSOPTerms}(3)\le4
```

The `sop-capacity` certificate checks a partition along one input, a product for each possible restriction on an edge, and a parity function that requires one product per edge. A nullary function uses the singleton input space. The reported count uses exact integers.

## Minimum-cost single-gate wiring (chapter 28ab-3)

`\operatorname{GateCatalog}_{(m,c)}((target bits),((cost,arity,(gate bits)),...))` selects an entry that realizes a Boolean target by wiring its ports. Both target and candidate tables use increasing binary input order, first input most significant. Each candidate port may be wired to any of the `m` target inputs, with repetition. The flag `c=1` also permits both constant bits; `c=0` permits only input signals. Every candidate has an explicit nonnegative cost. A nullary candidate can be used without available signals. The current representation holds up to six inputs per table.

```tex
\operatorname{GateCatalog}_{(1,0)}((0,1),((3,1,(0,1)),(2,2,(0,0,0,1))))
\operatorname{GateCatalog}_{(1,0)}((0,1),((3,1,(0,1)),(2,2,(0,0,0,1))))\ni2
```

The written result is `(cost,(indices))`, listing every attaining entry in catalog order, with indices starting at one. If every entry fails, the result is `\varnothing`. Membership asks whether an index is optimal. The `gate-catalog` certificate supplies concrete wirings for all optimal entries. The checker verifies each on the complete target table and rules out any omitted candidate of equal or smaller cost by finite enumeration of admissible wiring prefixes.

## Observable equivalence of a Moore machine (chapter 28ab-4)

`\operatorname{MoorePartition}_{m}((o_1,(destinations)),...)` takes a complete deterministic Moore machine on symbols zero through `m-1`. States are numbered from one in source order. Each row gives its nonnegative integer output and exactly one successor state per symbol, in increasing order of the input symbol. All destinations must be declared states. The empty alphabet and empty machine are permitted.

```tex
\operatorname{MoorePartition}_{1}((0,(2)),(1,(2)),(0,(2)))
\operatorname{MoorePartition}_{1}((0,(2)),(1,(2)),(0,(2)))\ni(1,3)
```

The written partition groups states with identical output sequences on every finite input word, including the empty word. Classes and their members are ordered by smallest state number. Pair membership asks whether the states are equivalent; a false verdict includes a separating input word. The `moore-partition` certificate verifies all quotient transitions, all class outputs, and one concrete distinguishing word for every pair of distinct class representatives.

## Minimum-period synchronous pipelines (chapter 28ab-5)

`\operatorname{PipelineCuts}_{K}(P,((delay,(predecessor IDs)),...), (output IDs))` models a finite acyclic circuit with a specified positive number of synchronous stages. The first `P` nodes are independent primary signals available in stage one. The remaining nodes are single-output combinational gates in topological order, with nonnegative integer propagation delays in a common unit. Node IDs start at one. A predecessor must be an earlier node. The same signal may feed several gates. The output list is nonempty. Every designated output passes through a final register. All registers have zero propagation delay and zero setup time.

```tex
\operatorname{PipelineCuts}_{2}(1,((1,(1)),(3,(2)),(3,(2))),(3,4))
\operatorname{PipelineCuts}_{2}(1,((1,(1)),(3,(2)),(3,(2))),(3,4))\ni(1,2,2)
```

A row can also use `(delay,pins,(predecessor IDs))`, where `pins` is a positive number of distinct physical output signals. The components consume consecutive signal IDs following the primary inputs, starting with their first output pin. All pins of the same component have the specified delay from every listed input and share its stage. The returned stage vector still has one entry per component. Register chains can be shared only by consumers of the same signal ID. Constant inputs that are available in every stage do not need a signal ID.

The optimization first minimizes the clock period, then the total number of registers among placements attaining that period. A physical signal may share a chain of registers across fanout, with taps at the stages in which consumers need it. A primary input and an output may themselves require registers to align with the fixed stage count. The written result gives the period, latency, throughput, register count and one attaining gate-stage vector. In the example the result is `(3,6,\frac{1}{3},3,(1,2,2))`. The stage vector determines the full register placement. For each signal, insert one register at every boundary from its production stage up to its latest consuming stage, with an external output consumed in stage `K+1`. A zero period has undefined reciprocal throughput `\bot`. Membership `\ni` tests whether a proposed gate-stage vector attains both optima. Several stage vectors may qualify. Time and printed totals currently fit signed 64-bit integers.

The `pipeline-cuts` certificate gives a feasible stage assignment and a nonnegative weighted sum of timing and signal-lifetime inequalities proving the register lower bound. The checker recomputes same-stage delays and rejects a proposed positive period whenever the preceding integer period is feasible. Gate delays are integral, so a placement's critical delay is integral. The calculations assume ideal external registers and use the explicit propagation delays in the source.

With `\operatorname{FreePipelineCuts}(P,((delay,pins,(predecessor IDs)),...), (output IDs))`, both optima range over every positive pipeline depth. The returned tuple begins with the chosen depth, followed by the same five fields. For example, `\operatorname{FreePipelineCuts}(1,((3,(1)),(4,(2))),(3))` returns `(2,4,8,\frac{1}{4},2,(1,2))`. The placement claim is `\ni(K,(gate stages))`. Any optimal depth and placement are accepted. The longest single-gate delay bounds the best possible period. A feasible witness attains it. The checker verifies a register lower bound in which the symbolic depth has coefficient zero, establishing the bound simultaneously at every depth.

At a specified integral clock period, `\operatorname{ClockPipeline}_{T}(P,((delay,pins,(predecessor IDs)),...), (output IDs))` minimizes the required depth. It returns `\varnothing` if an indivisible component exceeds the clock, or the tuple `(K,T,K*T,throughput,registers,(gate stages))`. The chosen placement minimizes register count at the least depth. Membership `\ni(K,(gate stages))` asks whether the proposed placement respects the given clock and reaches the least depth. This permits alternate minimum-latency placements with different register counts. The written proof gives the input alignment of a submitted valid placement. The checker verifies the exact requested clock, a schedule and infeasibility with one fewer stage. At zero clock the reciprocal rate is `\bot`.

For a synchronous component, write `(minimum period,pins,cycles,(predecessor IDs))`, with positive transaction latency in cycles. Inputs must be available at the beginning of the assigned stage. A primary input and an already registered predecessor can be used on their availability edge. A combinational predecessor needs an external register at the interface. A transaction starting in stage `s` produces registered output available at the beginning of stage `s+cycles`. The stage vector lists component start stages. The register count covers added external registers. Built-in registers are part of the component. A synchronous output already available at the external observation edge requires zero further registers. With fixed depth the result can be `\varnothing` when required component latencies alone exceed the depth. For a common fractional time unit, scale all delays to integers and convert both latency and reciprocal rate back to the original units.

```tex
\operatorname{FreePipelineCuts}(1,((4,1,2,(1)),(2,1,3,(2))),(3))
```

These two sequential components start in stages 1 and 3. Their five-cycle composition attains period 4 with zero external registers. The answer is `(5,4,20,\frac{1}{4},0,(1,3))`.

## Ideal CMOS switch networks (chapter 28ab-9)

The subscript contains the number of input signals and the number of nodes. Nodes are numbered from zero. Each edge `(u,v,n,g)` is an undirected NFET switch controlled by pin `g`; use `p` for a PFET. Pin zero is constant low, pins 1 through the input count are data signals in most-significant-first order, and the next pin is constant high. NFETs conduct on high and PFETs on low.

```tex
\operatorname{SwitchTable}_{(1,3)}((0,1,2),((1,2,p,1),(2,0,n,1)))
\operatorname{SwitchPath}_{(1,3)}((2,0),((2,0,n,1)))=\mathtt{01}
\operatorname{LenientSwitch}_{(1,3)}((0,1,2),((1,2,p,1),(2,0,n,1)))
```

The voltage terminals in the first and third queries are ground, supply and output. For each binary assignment, the output reports `0` or `1` for a single driving rail, `Z` for a floating output, and `X` if a conducting path shorts the rails anywhere in the network. The first query gives `\mathtt{10}`. A path query reports connectivity between two chosen nodes. Either table can be compared with a proposed string using equality.

Leniency requires a valid binary output on every total input. Whenever every completion of a partial input gives the same bit, the output must retain a conducting path to that rail through switches held closed by known controls. Closing all switches whose gate is changing must still keep the two rails separate. This models arbitrary relative switching delays on changing inputs. The checker independently visits conducting edges and checks the partial-input condition.

### Completion profiles for single direct-input CMOS gates (chapter 28ab-9a)

`\operatorname{CMOSProfile}_{n}` takes one character for each of the `2^n` input rows in increasing binary order, for positive `n`. A `0` or `1` states an observed output. An `X` leaves the output unspecified. The optional second argument is a tuple of triples `(i,j,b)`, where `i` and `j` are zero-based row indices. A parity `b=0` requires equal outputs, and `b=1` requires opposite outputs.

```tex
\operatorname{CMOSProfile}_{2}(\mathtt{XXXX})
\operatorname{CMOSProfile}_{2}(\mathtt{XXXX},((0,1,1),(2,3,1)))=\mathtt{1010}
\operatorname{CMOSProfile}_{2}(\mathtt{X01X},((1,2,0)))=\varnothing
```

The profile of the first query is `\mathtt{1XX0}`. Each position gives the bit shared by all compatible tables or `X` when both bits occur across the compatible tables. Two positions marked `X` may depend on one another. A conflicting specification has profile `\varnothing`. An equality tests the entire profile.

The model uses separate PFET pullup and NFET pulldown circuits sharing only the output, with raw input signals as their only switch controls and no hardwired path to either rail. Exactly one rail drives every total input. The realizable functions are precisely the antitone tables with output one at the all-zero input and zero at the all-one input. An increasing input can only add conducting NFET paths and remove PFET paths. For each minimal zero row, a series NFET branch controlled by its one bits realizes all rows above it. For each maximal one row, a series PFET branch controlled by its zero bits realizes all rows below it. Parallel branches realize the two complementary sets of rows.

The standalone `cmos-profile` certificate rereads the source and recomputes which values can appear using the implication relation of the constraints. With `checker --expect SOURCE RESULT FILE`, use the exact certified source text, including any leading `\displaystyle`. Use the written profile as the result for a query and `true` or `false` for an equality. Deterministic work, memory and answer-length limits can leave a request unproved.

## Binary error detection and correction (chapter 28ab-8)

A binary codebook is an ordered list of distinct equal-width words. Write a word as `\mathtt{0101}`, retaining every leading zero. The empty string has width zero.

```tex
\operatorname{CodeDistance}((\mathtt{000},\mathtt{011},\mathtt{101},\mathtt{110}))
\operatorname{NearestCode}((\mathtt{00},\mathtt{11}),\mathtt{01})
\operatorname{AmbiguousWord}_{1}((\mathtt{00},\mathtt{11}))\ni\mathtt{10}
```

The first finds the minimum distance, number of detectable errors and number of correctable errors. These worst-case guarantees are `(2,1,0)` for that code. A code with fewer than two words has profile `(\bot,\bot,\bot)`. A profile can be compared with a proposed triple using equality. The second query returns the distance to the closest codewords and every one-based label that attains it, in source order. The example gives `(1,(1,2))`. An empty codebook yields `(\bot,())`. Membership after this query tests a proposed label. The third operator returns one received word consistent with two distinct messages within the stated radius, or `\varnothing` if their balls are disjoint. Membership checks any proposed ambiguous word.

A binary affine code is specified by its width, the masks of its parity equations and one target bit per equation. A mask selects positions to XOR. The XOR equals its target bit. Zero rows, repeated checks, zero width and an empty collection of checks are permitted.

```tex
\operatorname{ParityDistance}_{3}((\mathtt{111}),\mathtt{1})
\operatorname{SyndromeErrors}_{3}((\mathtt{111}),\mathtt{1},\mathtt{000})
```

The first query computes the same distance profile for all words satisfying the checks. The second returns the minimum weight of an error mask compatible with the reception, the number of such minimum masks and the lexicographically least one. Here all three single-bit masks are possible and the result is `(1,3,\mathtt{001})`. Membership accepts each of those three masks. An inconsistent system gives `(\bot,0,\bot)` for a reception and an undefined distance profile. The public certificates `binary-channel` and `parity-channel` check the source. For an affine code, the checker verifies a feasible anchor or a contradictory combination of equations and enumerates error supports to establish the weight bound and ties.

## Signed fixed-width words (chapter 28ab-7)

For a positive bit width `w`, `\operatorname{WordRange}_{w}` gives the inclusive least and greatest representable integers. The word operator takes the width and output radix in its subscript, followed by a sum or difference of decimal integers and numerals. A decimal integer denotes its mathematical value. A numeral `\mathtt{digits}_{b}` denotes a word at the given width. Its unsigned value must be below the modulus. Bases 2 through 36 use digits 0 through 9 and uppercase A through Z.

```tex
\operatorname{WordRange}_{5}
\operatorname{Word}_{(8,16)}(\mathtt{B3}_{16}+\mathtt{B1}_{16})
\operatorname{Word}_{(6,2)}(-21)=(-21,1,-21,\mathtt{101011}_{2})
```

The range in the first query is `(-16,15)`. The second gives `(-156,0,100,\mathtt{64}_{16})`. Its four fields are the exact sum of the signed operands, a bit indicating signed representability, the wrapped signed value and the unsigned word printed in the requested radix. The numeral has the shortest fixed length sufficient for every word of that width, including leading zero digits. Equality checks the complete result, including that padding and radix. The `fixed-word` checker reads the submitted digits with positional weights, checks their width and proves their value congruent to the mathematical sum modulo the word modulus.

## Binary prefix codes (chapter 28ab-6)

`\operatorname{Huffman}(w_1,...,w_n)` accepts nonnegative integer symbol frequencies. Rational probabilities may be scaled to common integer frequencies. The result gives the minimum weighted number of bits, its average per symbol and one tuple of binary words in the original symbol order. A singleton uses the empty word. An empty alphabet has no words and zero total cost. A zero total frequency gives an undefined average `\bot`.

```tex
\operatorname{Huffman}(1,2,3)
\operatorname{Huffman}(1,2,3)\ni((0,1),(0,0),(1))
```

The first query gives `(9,\frac{3}{2},((1,0),(1,1),(0)))`. Membership asks whether any tie choices and branch orientations in Huffman's algorithm can produce the submitted words. Its check includes completeness, distinctness, absence of prefixes and the sibling weights of every branch. Some equal-cost binary prefix codes have a different sibling structure. The `huffman-code` certificate gives the two current nodes merged at each step. The checker verifies their minimal weights, resulting weighted length and paths to the symbols, and independently tests a submitted codebook by ordering its sibling-weight intervals.

## Byte-addressed LRU cache traces (chapter 28ab-2)

```tex
\operatorname{LRU}_{(2,2,4)}((i,0),(r,9),(w,2),(r,16))
\operatorname{SteadyLRU}_{(1,2,4)}((w,0),(r,4),(i,8))
\operatorname{LRU}_{(1,1,4)}((r,0),(w,3),(i,4))=(1,1,1,1,1,0,1,\frac{1}{3})
```

The geometry gives the number of sets, ways per set and bytes per line. Each must be positive. An event is an instruction fetch `i`, data read `r` or data write `w` at a nonnegative byte address. The three access kinds share one cache. The block number is the integer quotient of the address by the line size. Its remainder modulo the number of sets selects the set. Every miss allocates a line. Each write dirties the line. An evicted dirty line produces one writeback. The final state is retained without an implicit flush.

The eight results are instruction references, instruction misses, data reads, data read misses, data writes, data write misses, dirty evictions and the overall hit fraction. The empty event list has zero counts and an undefined hit fraction `\bot`. An equality tests a supplied tuple, allowing an equivalent fraction. The ordinary operator starts cold. The steady operator warms the cache for one complete pass and measures the next pass. It certifies the steady result only after verifying identical blocks, relative recency and dirty bits across the measured pass. The standalone `cache-trace` checker independently replays the source using last-use timestamps and rechecks the written tuple.

The cold-start `FIFO` operator returns the same eight metrics with first-in-first-out replacement. A hit preserves insertion order. For the complete history, `LRURows` and `FIFORows` each return a sequence of `(hit,set,way,block)` entries in memory-reference order. Hit bits are 0 or 1. Sets and ways are numbered from zero. Empty ways fill from the lowest number. On a miss the new block replaces the previous occupant of its reported way. Starting with an invalid cache, these rows reconstruct its entire tag table. Equality can check a complete proposed sequence, including its length. An empty trace returns `()`.

```tex
\operatorname{LRURows}_{(1,2,4)}((r,0),(r,4),(r,2),(r,8))
\operatorname{FIFORows}_{(1,2,4)}((r,0),(r,4),(r,2),(r,8))
```

A cache reference list may contain a finite affine segment (chapter 28ab-2a).

```tex
\operatorname{LRU}_{(4,2,8)}((i,0),\operatorname{Stride}_{16}((i,8,0),(r,316,-4)),(i,12))
```

For iteration `k` from zero through count minus one, each triple gives the event kind and byte address `base + k * step`. Triples execute in the written order. Different segments may appear in one list. The count and base addresses are nonnegative; steps may be signed. Every visited address must lie between zero and the largest signed 64-bit integer. An empty body and a zero count produce no references. Counts, expanded events, result length and independent replay consume the corresponding deterministic budgets.

For a measured suffix use `LRUAfter` or `FIFOAfter`. The fourth geometry parameter is the count of initial references to execute before starting the counters. The entire cache state carries across that boundary, including dirty bits and replacement order. For the final state of one set use `LRUSet` or `FIFOSet`, with its zero-based index as the fourth parameter. Each output row is `(valid,way,first byte address,dirty)` in physical way order. An invalid way has zero address and dirty fields. A proposed state can be checked with equality.

```tex
\operatorname{LRUAfter}_{(1,1,4,2)}((w,0),(r,1),(r,8))
\operatorname{FIFOSet}_{(1,2,4,0)}((w,6))=((1,0,4,1),(0,1,0,0))
```

A cache snapshot can be queried directly with CacheRead (chapter 28ab-2b). Its parameters are the numbers of sets and ways, bytes per word and words per line. Its arguments are a word-aligned byte address and the full sequence of lines, ordered first by set, then by physical way. Each line contains its valid bit, dirty bit, tag and words in ascending address order.

```tex
\operatorname{CacheRead}_{(1,2,1,2)}(5,((1,1,2,(81,92)),(0,0,0,(X,X))))=92
\operatorname{CacheRead}_{(1,2,1,2)}(2,((1,1,2,(81,92)),(0,0,0,(X,X))))=\bot
```

All four geometry parameters must be positive. An invalid line must have its dirty bit cleared. Valid tags must be distinct within each set. An unsigned decimal payload fits its specified word width and the current signed 64-bit literal range. An unspecified cell is written as `X`. An unknown cell selected by a hit leaves the value unproved. A miss returns `\bot`. A solved request returns the selected decimal word or miss, and equality checks a proposed result. The standalone `cache-image` certificate reassembles the address and retrieves its value directly from the supplied image.

## Typed finite Boolean linear algebra (chapter 141)

Closed finite linear algebra expressions can form Boolean formulas with
`\lnot` / `\neg`, `\land` / `\wedge`, `\lor` / `\vee`, `\implies`,
and `\iff`. Every operand has Boolean type; integers and matrices are not
coerced to truth values. Comparisons bind before negation, conjunction,
disjunction, implication, and equivalence in that order. Implication is
right associative. A repeated equivalence needs explicit parentheses.

The source predicate `\det_D(E)\ne0` (also `\neq0`) uses a complete
rank witness for a square endomorphism. The optional field subscript
follows the existing Q/R/C/prime-field rules. The source predicate
`\det_D(E)=0` is parsed as Boolean negation of the same nonsingularity
predicate. The right operand is the integer literal zero. Numeric
determinant requests remain with their existing reader when this complete
typed predicate grammar declines them.

The matrix expression E retains its mathematical input and output
carriers. Equal coordinate counts do not identify a polynomial carrier,
a matrix carrier, a vector carrier, or their duals. A dimension-zero
endomorphism is nonsingular, consistently with its determinant one.

Each nonsingularity certificate includes A=C F and G A H=I_r. These
products prove both rank bounds, so the truth value is exactly r=dim(E).
A false predicate has the same complete witnesses as a true one. Boolean
parents verify every source child, including a child whose truth value
would be unnecessary for short-circuit evaluation. Undefined scalar
entries therefore cannot disappear behind a true disjunction or false
conjunction.

This is an incremental `linear-algebra/spaces-v1` contract. Its new
source-derived postorder step kinds are `nonsingular`, `not`, `and`, `or`,
`implies`, and `iff`. The standalone checker independently reads the
source, verifies each rank product and truth function, and binds the root
claim to that result. The public route emits PROVED or REFUTED only after
that checker accepts the complete certificate. The existing parameter
family and universal-object certificate languages do not silently inherit
these new operations.

The graph preserves the predicates, connective children, exact field,
Boolean value, and all four rank witness matrices. The existing table,
operation, source, certificate-text, and separate multiprecision budgets
remain in force. A refused parse or exhausted budget gives no Boolean
conclusion.


## Complete triangular spectral parameter families (chapter 143p)

For a real scalar parameter and a closed typed matrix expression E(t), the
engine provides four source operations:

```tex
\forall t\in\mathbb{R}(\operatorname{Spec}_{\mathbb{R}}(E(t)))
\forall t\in\mathbb{R}(\operatorname{AlgebraicMultiplicities}_{\mathbb{R}}(E(t)))
\forall t\in\mathbb{R}(\operatorname{GeometricMultiplicities}_{\mathbb{R}}(E(t)))
\{t\in\mathbb{R}\mid\operatorname{Diagonalizable}_{\mathbb{R}}(E(t))\}
```

The operator field is explicit. The parameter letter comes from its binder;
the notation is not restricted to t. The finite argument uses the shared
typed parameter AST, original rational-polynomial scalar leaves and exact
rational-function operations of chapter 141p. Its verified result must be
an ordinary coordinate-vector endomorphism. The explicit diagonal-class
methods require upper or lower triangularity in every branch. For
nontriangular `Spec` requests see the characteristic-root relation below.
A numeric sample never establishes a shape.

Every diagonal position is assigned to one exact eigenvalue class, and
the number of positions in that class is its algebraic multiplicity. The
triangular characteristic identity proves that these are all eigenvalues.
For each pair of generic classes, a polynomial identity
delta*s=g^a proves distinctness throughout the generic guard g!=0; delta
is formed before cancellation. The complete eigenspace certificates
(A-lambda I)V=0, TV=I, G(A-lambda I)+VT=I establish every geometric
multiplicity. Diagonalizability is decided from the sum of those complete
dimensions, including a complete certificate for a false branch.

The `parameter-spectral-v1` certificate has its own typed result contract;
it is never replaced by a rank result. It reuses the exhaustive
`rational-v1` partition: all real zeros of the guard are listed as exact
rational points, and a complete Sturm chain certifies that the residual
has no real zeros. Every point branch evaluates the original polynomial
leaves and recomputes all spectral classes. A collision can therefore
change both algebraic and geometric multiplicity without retaining an
invalid generic class map.

Construction answers list the exact exceptional cases and the generic
case. Diagonalizability returns the whole real solution set, including
finite sets, their complements, the empty set, or all real numbers. The
zero-dimensional operator has empty spectrum and is diagonalizable.
Every written scalar function and case condition is bound by the
independent checker to the verified class and complete partition.

The graph includes the source parameter binder and typed polynomial
argument before solving. Accepted results add the complete partition,
triangular orientation, total diagonal-class map, eigenvalues,
multiplicities, pairwise separation products, and complete eigenspace
witnesses. All such results have exact semantics and field R.

This first partition variant refuses a remaining irrational real guard
root, a nontriangular argument for explicit classes or multiplicities,
another free parameter, a changed field,
or an undefined exceptional expression. It does not silently omit a real
case. Algebraic point replay requires an additional partition contract.
Existing scalar degree, operation, table, text and separate BigInt budgets
remain in force. No new rational or rational-function elimination routine
is introduced; the shared complete rank and kernel constructors are used.

A source set-builder may use either `\mid` or a bare `|` after its explicit
bound name list and domain inside escaped set braces. The common shape
reader recognizes that separator from its actual context and still checks
the entire defining condition, including nested absolute values. Missing
conditions, incomplete equations, unpaired bars and missing delimiters
remain malformed; this is a grammar rule, not a bypass of structural
validation or a proof rule.


### Exact rational counterexample fallback

After the existing nonlinear search has tried its historical integer points,
the engine may try at most 2,048 additional candidates with one or two rational
coordinate perturbations. Each candidate must satisfy every declared scalar
domain and every constraint of the open case. A FALSE verdict is emitted only
after the independent `numbers` checker evaluates the full original statement
at that exact assignment. A failed search does not establish truth; true
statements outside the supported proof rules remain open. Previously found
integer witnesses and product-sign proof certificates retain their priority.

## Exact finite spectra and algebraic eigenvectors

Use an explicit real or complex domain for `charpoly`, `minpoly`, `Spec`,
`eigenspaces`, `AlgebraicMultiplicities`, `GeometricMultiplicities`,
`Diagonalizable`, `OrthogonalDiagonalization`, `UnitaryDiagonalization`,
`SpectralDecomposition`, `GeneralizedSpectrum`,
`GeneralizedOrthogonalDiagonalization`, `JordanChains`, and `Gershgorin`.
All are written as `\operatorname{Name}_{\mathbb{R}|\mathbb{C}}(A)`;
the two generalized operators take `(A,B)`. Arguments may use supported
compositional exact matrix expressions. The matrices must be square and have
explicit coordinate semantics. Non-coordinate carriers need an explicit
matrix representation before using this finite coordinate protocol.

Characteristic and minimal polynomials use the variable `x`. The latter is
certified by annihilation together with independence of all lower powers.
Eigenvalues retain exact rational/Gaussian values or a defining real
polynomial and a rational open interval selecting exactly one root.
The returned `alpha_i` definitions are part of the mathematical answer.
Eigenspace bases are complete, not only lists of some valid eigenvectors.
Algebraic and geometric multiplicities have separate meanings and proofs.
`Diagonalizable` decides the complete sum of eigenspace dimensions over the
declared field. Thus a real matrix can have empty real spectrum and still
have a complete nonempty complex spectrum in a separate request.

An orthogonal or unitary answer is `(Q,D)`. Normalized vectors keep the exact
form `b/sqrt(d)` with verified `d>0`. Spectral decomposition returns
`SpectralBlocks{(alpha_i,Q_i)}`; these define every projector `Q_i Q_i*` and
`A=sum alpha_i Q_i Q_i*`. The generalized definite answer satisfies
`Q* B Q=I` and `Q* A Q=D`; symmetry and positive definiteness are verified.
`JordanChains` returns complete bottom-to-head chains and their lengths for
each represented eigenvalue. `Gershgorin` displays exact row discs, rational
outer radii, and separated group labels; the accompanying proof gives the
certified eigenvalue count of each separated group.

The `linear-algebra/spectral-v1` certificate independently verifies the full
source, its core arguments, polynomial identities, all root coverage and
multiplicity claims, complete kernel identities, normalizations, and the
entire displayed answer. No approximate equality replaces an exact test.
For example, the eigenvalues of `[[1,2^{-180}],[2^{-180},1]]` remain distinct.

This finite tranche also supports exact complex isolating discs for
nonreal algebraic roots, as specified below. Incomplete root searches do
not produce a partial complex spectrum. Parameter-dependent explicit
spectral partitions and dimension-independent spectral proofs remain
distinct capabilities; unsupported requests retain their explicit unresolved
obligations.

### Certified spectra of triangular real parameter families

`parameter-spectral-v1` certifies complete real spectral constructions for one bound real parameter. Accepted roots are `Spec`, `AlgebraicMultiplicities`, and `GeometricMultiplicities` under a universal family binder, or `Diagonalizable` in a real parameter solution set. The root field annotation is explicit. The finite argument may be composed, but its source-bound result must be a square coordinate-vector endomorphism. Explicit eigenvalue classes require upper or lower triangularity on every branch; nontriangular `Spec` uses the exact characteristic-root relation below.

The checker reuses the complete rational-exception parameter partition and its exact polynomial, denominator and Sturm identities. Every diagonal position belongs to exactly one nonempty eigenvalue class, whose occurrence count gives algebraic multiplicity; generic class differences must be nonzero on the complete guard and point collisions are reclassified. Geometric multiplicities and both Boolean outcomes require all three complete-kernel identities for each class. Answers preserve every branch value, multiplicity, parameter condition and scalar domain. A remaining irrational real exception is outside this first partition variant and cannot be omitted.

The standalone permanent group `checker/test_parameter_spectral_certificates` includes independently constructed valid witnesses, malformed or incomplete spectra, undefined displayed divisors, wrong branch answers, and work/depth boundaries. New source groups are checked before normalized parsing; the older rank and parameter certificate families keep their existing contracts.

### Complete exact finite matrix decompositions

Chapter 146 accepts explicit LU over Q/R/C and compact QR, rank-revealing QR,
and positive-diagonal Cholesky over R/C. Inputs retain typed coordinate
carriers. Polynomial or matrix-object maps require their explicit coordinate
representation. No implicit irrational extension of Q is used for QR or
Cholesky, and every source divisor is checked before cancellation.

LU returns `(P,L,U)` with `P A=L U`: P is a row permutation, L unit lower
triangular, and U upper trapezoidal. Singular and rectangular inputs remain
valid, including empty shapes. The rational constructor uses the existing
chapter-32 determinant elimination, factored into `matrix_lu`; the determinant
wrapper retains its square-matrix contract and pivot ordering. Complex input
uses the corresponding shared Num operations because Matrix stores rationals.
This first exact constructor chooses the first nonzero pivot. It makes no
partial/complete numerical pivoting or backward-stability guarantee.

QR reuses the exact Gram-Schmidt witnesses `A=B F`, `B=A H` and
`B* B=diag(d)>0`. The returned compact factors are
`Q[i,j]=B[i,j]/sqrt(d[j])`, `R[i,j]=F[i,j]*sqrt(d[i])`; the positive roots
remain explicit. Q has exactly rank(A) columns. RankRevealingQR additionally
returns a checked column permutation P, with `A P=Q R` and a nonsingular
leading square block of R. Rank is proved by complete factor identities,
without a floating-point threshold or a claim that the chosen column order
optimizes numerical conditioning.

Cholesky asks for a square lower triangular C with strictly positive real
diagonal and `A=C C*`. It reuses the exact LDL kernel and returns
`C=L diag(sqrt(d))` only after verifying a unit lower L and strictly positive
diagonal d. A non-Hermitian entry pair or a nonzero vector with `v* A v<=0`
is an independently checked obstruction. Singular positive-semidefinite
LL* factors have a different contract; refusing a positive-diagonal Cholesky
factor does not assert that every possible singular LL* factor is impossible.

The independent `linear-algebra/decompositions-v1` checker reads the original
source and every displayed factor, verifies dimensions, field/carrier,
permutations, triangular zeros, exact products, complete rank, root signs and
obstructions. The graph exports the same source-bound witnesses and cannot
reuse a trace from a previous arbitrary-precision generation. Work and memory
exhaustion refuse the whole requested factorization. The permanent suite
includes public CLI cases, adversarial certificate mutations, known-rank
families, determinant parity, empty dimensions and explicit budget refusals.

Parameter-dependent Cholesky, alternative numerical QR algorithms and numerical
stability certificates remain subsequent extensions. Complete exact SVD and
polar factors have the additional witnesses described in the next section.

### Complete exact SVD and canonical polar decomposition

`SVD_D(A)` and `Polar_D(A)`, D=R/C, reuse the exact spectral kernel on the
source-bound Gram matrix A* A. Each complete eigenspace remains in its own
selected algebraic embedding. Its positive normalization factors stay explicit;
no algebraic value is coerced into Num and no operation combines unrelated
root pointers. All squared singular roots must be real and nonnegative.

SVD returns full `(U,Sigma,V)` with `A=U Sigma V*`, `U*U=I_m`, `V*V=I_n`.
Sigma has the original m by n shape, nonnegative decreasing singular values
and all required zeros. Repeated values keep their complete multiplicities.
The right zero space and the complete kernel of A* provide every null column,
including empty, rectangular and rank-deficient inputs. Ordering is proved
by exact scalar comparison or disjoint rational root intervals.

The independent checker reconstructs A* A from the original typed AST and
verifies characteristic/root coverage, complete eigenspaces, W=A B, squared
normalizers alpha*d, zero images, the complete left kernel and every printed
entry of U, Sigma and V. Within-block products use one embedding at a time;
Hermitian orthogonality and complete block dimensions justify the full
reconstruction without an unavailable compositum arithmetic operation.

Polar returns the canonical partial isometry U and positive-semidefinite H,
with `A=U H`, `H^2=A* A` and `ker(U)=ker(A)`. The answer explicitly expands
their finite normalized spectral block products. Square invertible input
additionally gives a unitary/orthogonal U and positive-definite H; singular
square input does not imply a unitary U under this canonical contract.

Both constructions extend `decompositions-v1`. They retain source and answer
binding, complete graph witnesses and generation-safe root ownership. An
allocation or arithmetic refusal cannot leave a partial full decomposition
labelled complete. The test families include original-source mutations,
complex adjoints, repeated and close values, arbitrary rational rotations of
known singular spectra, full nullspaces and explicit budget exhaustion.

This is an exact algebraic construction. Forming A* A does not provide a
floating-point stability guarantee; numerical bidiagonalization, Golub-Kahan
iteration and verified backward-error bounds need their separate contracts.

### Symmetric operators in arbitrary finite dimension (143t)

The abstract proof path accepts an arbitrary natural dimension, arbitrary real square matrices of that dimension, a source symmetry assumption, and an existential orthogonal diagonalizing matrix. For example:

```tex
\forall n\in\mathbb{N}\ \forall A\in\mathbb{R}^{n\times n}\
(A^T=A\implies\exists Q\in\mathbb{R}^{n\times n}\
 (Q^TQ=I_n\land\operatorname{Diagonal}(Q^TAQ)))
```

This produces a dimension-independent proof by compactness of the unit sphere, a Rayleigh maximizer, an invariant orthogonal complement and natural induction. The zero-dimensional case is included. The complement basis reuses the existing finite Gram--Schmidt proof kernel. Its certificate is `vector-space-proof`, version 1, with explicit family `symmetric-operator-v1`; existing abstract certificates without a family line retain their grammar.

Products keep their order, and transposition reverses the word. Renaming, product reassociation, indexed identities, reversed symmetry equalities, both square orthogonality equalities and a consistently transposed witness orientation are supported. Every conjunct is checked. The input must retain the real field, matching symbolic dimensions, its actual symmetry premise, and the witness's existential scope. Missing premises, simultaneous claims about unrelated operators, changed fields and additional unsupported conclusions do not receive this proof.

The real compactness, continuous-extremum and positive-square-root foundations are explicit checked inference schemas. The finite eigenvalue solver and finitely many test dimensions do not establish this universal claim. All source and proof budgets fail closed. Use round grouping for a quantified body after a matrix domain; a `\left[` body currently reaches the common shape gate's existing domain-boundary limitation.


### General inertia invariance under invertible congruence

The symbolic vector-space proof reader now also proves real inertia invariance
in arbitrary natural dimension. Its complete source can be written as:

```tex
\forall n\in\mathbb{N}\ \forall A,P\in\mathbb{R}^{n\times n}\
((A^T=A\land\det(P)\ne0)\implies
 \operatorname{inertia}_{\mathbb{R}}(P^TAP)=\operatorname{inertia}_{\mathbb{R}}(A))
```

This produces `PROVED` with the independent `vector-space-proof` family
`inertia-congruence-v1`. The dimension remains symbolic and includes the empty
case. The reader retains every source binder, matrix word, hypothesis and
inertia equality. It accepts renamed matrices and dimension, nested
implications, reassociated products, correctly indexed identity factors,
transpose normalization and either orientation of an invertible change. A
product change such as `PQ` requires that exact determinant assumption and
uses the ordered congruence `Q^TP^TAPQ`. Unsupported extra conclusions are
never discarded.

The proof derives a two-sided inverse from the nonzero determinant, uses two
complete checked spectral inductions, and partitions each orthogonal basis by
real sign. For each sign it proves maximal dimension by a zero intersection
and the existing basis-extension rules. Invertible transport supplies both
index inequalities, and the zero index follows from the complete partition.
No finite spectrum or tested matrix sizes stand in for the theorem. The
semantic graph contains all outer steps, both spectral subproofs and all four
basis-dimension subproofs. The known common NF59 boundary for a quantified
matrix body beginning with `\left[` remains; use round grouping for public
input. The independent source reader still checks correctly paired brackets.

## Complete algebraic exceptional parameters

The polynomial real-parameter space and triangular spectral languages
above also support irrational exceptional parameters. The original
rational certificate variants remain accepted. A source that needs the
extended partition is returned with `parameter-spaces-v2` or
`parameter-spectral-v2`, independently verified before it receives a
decided verdict.

For example, the following requests cover the entire real line:

```latex
\forall t\in\mathbb{R}(\operatorname{kernel}_{\mathbb{R}}(
  \begin{pmatrix}t^2-2&t&1\end{pmatrix}))
\{t\in\mathbb{R}\mid\operatorname{rank}_{\mathbb{R}}(
  \begin{pmatrix}t^3-2\end{pmatrix})=0\}
\forall t\in\mathbb{R}(\operatorname{GeometricMultiplicities}_{\mathbb{R}}(
  \begin{pmatrix}t&1\\0&t^2+t-2\end{pmatrix}))
\{t\in\mathbb{R}\mid\operatorname{Diagonalizable}_{\mathbb{R}}(
  \begin{pmatrix}t&1\\0&t^2+t-2\end{pmatrix})\}
```

The answer declares each real exceptional number as an exact scalar or an
alias `\alpha_j=\operatorname{Root}_{(l,h)}f(x)`, where the rational open
interval contains exactly one root. Gcd, squarefree and Bezout identities,
exact multiplicities, complete Sturm counts and ordered disjoint regions
prove that no exceptional real value is missing. Algebraic values are
rational functions of the single root selected by their branch. A
reducible defining polynomial does not cause the program to assume a
quotient field: zero and division are checked at the actual isolated root.

Every exceptional branch replays the original typed AST and its original
polynomial coefficients. Its bases, ranks, complete kernels, complete
images, intersections, quotients and coordinates have the same complete
product witnesses as the rational language. Computed dimensions may
change at a root and are recomputed there. Triangular spectral branches
reclassify every diagonal entry at collisions and verify all requested
eigenspaces again.

Source coefficients still belong to Q[t]. A source variable denominator,
an undeclared second scalar, a silently changed field or a point where a
requested inverse does not exist is refused explicitly. Cancelling a
removable source expression cannot make it defined at its missing point.
The `parameter-spaces-v2` generic branch is a domain of constant integer
results, not a sign-invariance proof for definiteness on disconnected
intervals; ordered sign-cell form classification has its separate
certificate contract.

The extended graph binds each algebraic matrix and witness to its one
parameter-root node. Root storage outlives all matrices that borrow it,
and the graph checks the current multiprecision generation before
exporting numeric values. Work, degree and memory budgets remain
explicit; exhaustion returns no uncertified partial family.

### Complete ordered cells for real parameter forms

The form operators `Definiteness`, `inertia`, `signature`,
`CongruenceDiagonalization`, and `Cholesky` accept one explicitly bound real
parameter and return a complete family. The predicate `PositiveDefinite`
constructs the exact solution set. Each operator has its explicit real
subscript. For example:

```latex
\forall t\in\mathbb{R}(\operatorname{Definiteness}_{\mathbb{R}}
  (((x,y)\in\mathbb{R}^2\mapsto t x^2+2xy+t y^2)))
\forall a\in\mathbb{R}(\operatorname{inertia}_{\mathbb{R}}
  (((u,v)\in\mathbb{R}^2\mapsto (a+1)(u+v)^2+(a-1)(u-v)^2)))
\forall t\in\mathbb{R}(\operatorname{Cholesky}_{\mathbb{R}}
  (\begin{pmatrix}1&t\\t&1\end{pmatrix}))
\{t\in\mathbb{R}\mid\operatorname{PositiveDefinite}_{\mathbb{R}}
  (\begin{pmatrix}1&t\\t&1\end{pmatrix})\}
```

A quadratic source uses the same bound-coordinate grammar as a finite
quadratic form. Its coefficients are read exactly in Q[t]; the parameter
must differ from all bound coordinates. Sums, products, parentheses and
powers retain their usual parsed structure. Divisors must evaluate
identically to nonzero rational constants, and every original divisor is
checked before cancellation. A free second scalar, a nonhomogeneous
expression, a coordinate term above degree two or an undefined source
division is refused explicitly. The source is never reconstructed by
substituting sample values into its text.

A matrix source uses the existing typed parameter AST, including supported
matrix compositions and globally defined inverses. Its result must be a
real symmetric coordinate endomorphism of the same dimension in every
cell. The current form fragment requires symmetry as an identity in Q(t).

The answer declares a complete ordered list of exact real algebraic
boundary values and covers every open gap and every boundary singleton.
It may include extra boundaries needed by a change-of-basis construction.
An inertia `(p,n,z)` records positive, negative and zero dimensions;
`classification(p,n,z)` uses those same counts. Both positive and negative
counts mean indefinite. A nonzero one-sided inertia with `z>0` is
singular semidefinite; the zero form is both positive and negative
semidefinite. `signature` returns `p-n`, while
`CongruenceDiagonalization` returns the checked pair `(S,D)` satisfying
`S^T A S=D` with invertible S.

For `Cholesky`, a positive-definite cell returns a square lower triangular
factor C with strictly positive diagonal and `A=C C^T`. Its entries retain
the positive square roots explicitly. Every other cell returns
`NoPositiveDiagonalCholesky`, with a checked nonzero direction whose
quadratic value is nonpositive. This is the obstruction to that specified
positive-diagonal factor. A singular positive-semidefinite matrix can
still have a factorization with a zero diagonal, so that broader
factorization is not claimed impossible. The empty matrix has its vacuous
empty factor. For the displayed two-by-two family, the positive-definite
set is exactly `(-1,1)`; both endpoints have a nontrivial null direction.

The independent `parameter-forms-v1` and `parameter-cholesky-v1` checkers
replay the original source, both inverse identities and the full
congruence. Coverage identities include every construction denominator
and every nonzero diagonal numerator. Together with the complete root
partition, they prove that each diagonal sign is constant throughout each
open gap. Only then is an exact rational sample used to determine that
constant sign, after its strict interior membership is verified. At
each boundary the original AST and a complete congruence are replayed in
one isolated algebraic embedding. All cells, signs, written answers,
radicals and obstructions are mandatory.

The graph preserves the parameter binder, quadratic coordinate binders,
coefficient matrix, root coverage, every congruence, every cell and each
factor or obstruction. Numeric values belong to the same multiprecision
generation as the accepted result. Node subtypes use distinct attributes
(`carrier_kind`, `branch_kind`, `root_kind`, `cell_kind`), preserving the
reserved JSON `kind` of each node.


### Integer affine solution sets

```latex
\{(x,y)\in\mathbb{Z}^{2}\mid 6x+10y=14\}
\{(x,y,z)\in\mathbb{Z}^{3}\mid 2x+4y+6z=2\land x+y=1\}
```

The first set is `\{(4+5\lambda_{1},-1-3\lambda_{1})\mid \lambda_{1}\in\mathbb{Z}\}`. The exponent gives the number of distinct bound lowercase letters. Write affine equations using integer literals, addition, subtraction and scalar products, joined by `\land` or written in `cases`. The current tuple reader supports 2–12 coordinates and up to 16 equations.

For `Ax=b`, the certificate contains integer matrices `U,V` and their integer inverses, with `UAV=D` in Smith normal form. In the new coordinates each nonzero diagonal entry must divide its entry of `Ub` and every zero row requires a zero right side. An obstruction gives `\varnothing`. Otherwise the result gives a particular point and one independently bound integer parameter per free column. The standalone `integer-lattice` checker reads the source and displayed family, verifies the inverse and product identities, checks the point against all original equations and checks every free direction.

### Exact canonical forms and complete transformations (76, checker51)

The explicitly typed operators `Smith`, `ColumnHermite`, `RationalCanonical`,
`Similarity`, `Jordan` and `Schur` use the shared dynamic matrix AST and exact
polynomial arithmetic. Their `canonical-v1` certificates bind the entire
original source, every intermediate source expression, all witnesses and the
complete displayed answer. No exercise identifiers or dimension-specific
lookup table are involved.

- `\operatorname{Smith}_{\mathbb{Z}}(A)` returns `(D,U,V)` with `UAV=D`.
  The checker verifies two-sided integer inverses of both transformations,
  the diagonal shape, positive nonzero pivots followed by zeros and successive
  divisibility. The same operator over `\mathbb{Q}[t]` uses monic polynomial
  pivots and polynomial inverses. The written indeterminate is bound; another
  free letter, a nonunit denominator or cancellation of a nonunit inverse is
  refused. Empty and rectangular matrices retain their full dimensions.
- `\operatorname{ColumnHermite}_{\mathbb{Z}}(A)` returns `(H,V)` with `AV=H`
  and an integer inverse of `V`. Nonzero columns precede zero columns; the first
  nonzero entry of each column is positive; pivot rows strictly increase;
  entries to the left of each pivot lie in `[0,pivot)`. This is the documented
  column-lattice convention.
- `\operatorname{RationalCanonical}_{\mathbb{Q}}(A)` returns `(F,P,(f_i(x)))`.
  The producer reduces `xI-A` over the polynomial ring and evaluates inverse
  Smith generators at `A` to construct complete cyclic bases. The checker
  independently verifies monic nonconstant invariant factors in divisibility
  order, their complete degree sum, the exact companion blocks, `AP=PF` and
  both inverse products for `P`. The operation also accepts exact real or
  complex source coefficients in the existing scalar representation.
- `\operatorname{Similarity}_{\mathbb{R}}(A,B)` compares complete invariant
  factor lists over the declared field, also allowing `Q` and `C`. A positive
  decision includes an independently verified invertible `S` with `AS=SB`.
  Different invariant factors refute similarity even when the characteristic
  and minimal polynomials agree.
- `\operatorname{Jordan}_{\mathbb{R}}(A)` and its complex-field counterpart
  return exact root definitions and `(J,P)`. They reuse the full characteristic,
  root, eigenspace and generalized-kernel certificates from75/50. Every chain
  equation and its independence witness is checked. Distinct certified primary
  spaces form a direct sum and their dimensions must sum to the original
  dimension, which proves that the displayed complete `P` is invertible.
  Real algebraic columns preserve their separate isolated root embeddings.
- `\operatorname{Schur}_{\mathbb{R}}(A)` returns `(Q,T)` with a real
  quasi-triangular `T`; over `C`, `T` is triangular. The exact witnesses are
  `B`, positive squared norms `D` and `G=B*AB`, with `B*B=diag(D)`.
  The displayed factors are `Q_j=B_j/sqrt(D_j)` and
  `T_ij=G_ij/sqrt(D_i D_j)`. The checker verifies the complete block partition,
  all required zero entries and an exactly negative discriminant for each
  real two-dimensional diagonal block.

Source and witness entries stay in the declared ring or field. Integer
unimodularity cannot be replaced by invertibility over `Q`. The checker does
not repeat Smith pivot search, cyclic-generator search, Jordan-chain search
or Gram--Schmidt construction: it verifies pure identities and the complete
canonical conditions. Graph schema5 exports the original source AST, all
matrix and polynomial entries, transformations and inverses, invariant lists,
complete primary Jordan spaces or normalized Schur blocks.

The shared root routine can now deflate its already certified rational real
roots and complete a remaining real quadratic with exact Gaussian roots,
after checking both by substitution in the original squarefree polynomial.
It preserves the real-only path, Sturm completeness, real-root order,
multiplicities and root ownership. Complex isolating discs now extend
this path when the older exact-scalar and real-interval routines cannot
cover the complex spectrum. The current Schur producer constructs
exact rational/Gaussian invariant flags; a general algebraic flag requiring
arithmetic across embeddings is explicitly refused. All methods retain the
shared work, memory and exact-arithmetic budgets, with no numerical fallback.

Permanent regression groups: `linear_algebra/test_canonical_forms`,
`linear_algebra/test_canonical_root_deflation`,
`checker/test_canonical_certificates`. They cover all six operators, fixed
benchmark sources, deterministic matrix families, alternate independently
written witnesses, complete transformations, source/answer mutations,
noncanonical but algebraically coherent counterexamples, budget exhaustion,
state recovery and complete public graphs.


## Checkpoint 08 — verified numerical linear algebra

Chapter 147 and independent checker 54 extend the existing typed matrix AST
with finite bound-index generators and explicitly scoped numerical requests.
The runtime remains C11 in main.c/checker.c. Exact data are retained separately
from rounded candidates; every public numerical answer is independently checked.

Supported numerical requests include matrix 1/infinity/Frobenius/spectral norm
bounds over real or complex exact coordinates, binary64 round-to-nearest ties-to-even,
exact scalar expressions, adaptive dyadic solving, fixed-precision inverse
verification, mixed-precision iterative refinement using one retained binary64 LU,
sequential/pairwise/Kahan summation, and homogeneous real inverse perturbation bounds.
Arbitrary dyadics reuse chapter61 and round downward with 2–4000 significand bits;
checker54 verifies their cells with independent integers rather than using Mf.

Adaptive attempts, numerical pivot breakdowns, exact residuals, proven error bounds,
and every separately rounded primitive remain in certificates and result graphs.
A certified incomplete execution does not refute mathematical invertibility or
claim that the requested tolerance was met. Matrix norms use all entries or a
complete certified Gram spectrum, and perturbation restrictions are derived from
exact coefficient identities and a Neumann contraction condition. Bound indices
use the shared scalar AST; free names and original undefined divisors are refused.

Limits: finite exact matrix entries and existing operation/memory/certificate
budgets still apply. The verified LU algorithms currently require real square
coordinate matrices and the infinity norm. An irrational matrix norm inside a
binary64 scope remains unsupported. A sufficient perturbation radius is not
claimed necessary. Sparse, Krylov, approximation, tensor, matrix-function,
randomized and strategic-composition roadmap obligations remain separate work.
No fixed exercise ID or sampled vector is a mathematical proof.

### Fused arithmetic and exact quadratic scalar proofs

Inside `\operatorname{fl}_{\mathrm{binary64},\mathrm{RN-even}}(...)`,
`\operatorname{fma}(a,b,c)` evaluates its three operands in source order and
rounds the exact value `a*b+c` once. The spelling `a*b+c` retains two separate
rounding operations. The exact product may exceed the finite binary64 range
when the final fused value is finite. Subnormal results, midpoint ties and
signed zero are checked using exact rational rounding cells. Nonfinite inputs
or results remain outside this finite arithmetic contract. In a `value` scope,
the same ternary operator is ordinary exact multiplication and addition.

Exact scalar arithmetic also retains forms `a+b*sqrt(d)` for rational
`a,b,d`, `d>=0`. Sums, products, quotients and integer powers in one quadratic
field, and comparisons between compatible forms, use exact sign calculations.
For example `\operatorname{value}_{\mathbb{Q}}((\sqrt{2})^2)=2` and
`\operatorname{value}_{\mathbb{R}}(1/(\sqrt{2}-1))=\operatorname{value}_{\mathbb{R}}(1+\sqrt{2})`
are certified without inferring equality from overlapping intervals.
Every operand is checked first: neither multiplication by zero nor exponent
zero discards an undefined divisor or a negative real square root. Frobenius
norms and spectral norms with a certified rational squared value can participate
in these exact comparisons. Rounded expressions retain every written primitive.

When interval separation is insufficient, exact scalar evaluation retries at
128, 256, 512 and 1024 bits under the same cumulative work and allocation limits.
The checker verifies every final endpoint algebraically; it does not trust a
precision label. An undecided comparison remains undecided at the budget limit.
General multiquadratic normalization and transcendental scalar arithmetic are
not introduced by this extension. Legacy `numerical-v1` certificates remain
accepted; the optional `quadratic` node marker requests an independently
reconstructed algebraic enclosure, and `round f` denotes the fused primitive.

### Sparse and structured matrices (chapter 148; checker 113)

Sparse data use the same exact scalar domains and typed matrix expression
reader as the other linear-algebra operations. Storage conversions preserve
shape, scalar domain and every matrix coefficient. `CanonicalCOO`, `CSR`,
`CSC`, `Banded` and `SymmetricSparse` take one matrix argument. The last
constructor verifies transpose symmetry, including over complex scalars.
The domain annotation uses the existing form `_{\mathbb{R}}`, and may be
`Z`, `Q`, `R`, `C` or a checked prime field for the ring operations.

A coordinate source records one-based row and column positions:

```latex
\operatorname{CanonicalCOO}_{\mathbb{Q}}(
  \operatorname{COO}^{3\times4}((1,1,2),(1,1,-1),(2,4,0),(3,2,5)))
```

Repeated coordinates are added exactly and explicit zeros are eliminated.
The canonical answer retains the original shape. CSR/CSC answers contain
three arrays: pointers, minor indices and values. Pointers are **zero-based
offsets** into the value array; displayed minor indices are **one-based**
row or column positions. Empty dimensions and an empty support are distinct
from a missing matrix. The explicit empty form remains `0_{m\times n}`.

The existing matrix operators `+`, `-`, multiplication, transpose `^T`,
adjoint `^*` and nonnegative powers compose with the storage constructors.
`support(A)` returns the actual nonzero coordinate set. `Kronecker(A,B)`
and the infix `A\otimes B` construct the exact Kronecker product.

Structured constructors have these arguments:

- `Tridiagonal(a,b,c,n)`: constant lower, diagonal and upper coefficients,
  followed by a nonnegative finite order.
- `Diagonal(v)`: a diagonal matrix from a coordinate column.
- `Circulant(v)`: the first column is `v`; entry `(i,j)` uses its cyclic
  offset `i-j`.
- `Toeplitz(c,r)`: first column `c` and first row `r`, both supplied as
  coordinate columns; their initial coefficients must agree.
- `HBlock(A,B)`, `VBlock(A,B)` and `BlockDiagonal(A,B)` compose exact blocks.
  `Block((A,B),(C,D))` and `BlockSparse((A,B),(C,D))` accept arbitrary finite
  rectangular block layouts with compatible row and column dimensions.
- `Slice(A,row,rows,column,columns)`: one-based starting positions followed
  by the requested lengths; empty slices preserve their declared shape.

Finite indexed matrices retain the shared arithmetic expression grammar
and one or two distinct bound index letters. A Kronecker index atom is
`\delta_{ij}` or `\delta_{i,j+1}`. Each written index is an integer before
any reduction in a prime field. Constant sums and products of diagonal
indicators are normalized through exact affine identities, so only their
proved support is visited. Other finite indexed bodies are evaluated over
the entire declared finite shape within the common budgets. A cancelled
or zero-multiplied term never removes an original division-by-zero check.
For example:

```latex
\{x\in\mathbb{R}^{1000}\mid
 (\left(2\delta_{ij}-\delta_{i,j+1}-\delta_{i+1,j}\right)_{i,j=1}^{1000})x
 =\left(\delta_{i,1}\right)_{i=1}^{1000}\}
```

`SparseLU(A)` returns a complete row permutation and factors with
`A[p,:]=L U`, square unit lower `L` and upper trapezoidal `U`.
`SparseSolve(A,B)` and the existing finite vector solution-set syntax
require a square invertible operator: a complete LU witness and `AX=B`
prove the unique answer. `LowerSolve(A,B)` and `UpperSolve(A,B)` check the
stated triangular shape and every nonzero diagonal entry. Singular systems
outside an available complete solution rule remain unresolved.

`SparseCholesky(A)` and `BandedCholesky(A)` use the contract of chapter 146:
a **square lower factor with strictly positive diagonal**. The positive
answer is `C=L diag(sqrt(d_j))`, with lower unit `L`, strictly positive `d_j`
and the independently checked identity `A=L D L*`. A nonpositive result
returns `NoPositiveDiagonalCholesky` with either a nonzero vector `v` for
which `v* A v <= 0`, or an explicit Hermitian mismatch. This result excludes
the stated positive-diagonal factor; it does not assert that a singular
positive-semidefinite matrix has no factorization of the form `A=CC*`.
`PositiveDefinite(A)` uses the same complete positive or obstruction
witness. Division-based factorizations require a field.

`Graph(A)` takes a square symmetric adjacency matrix with zero diagonal
and strictly positive real edge weights. `PathGraph(n)`, `CycleGraph(n)`
(the latter requires `n>=3`) and disjoint union `G\sqcup H` create graph
values. `Adjacency(G)`, `Laplacian(G)` and `components(G)` compose with them.
For Laplacians, complete component forests and positive edge energy prove
the entire kernel and rank, including isolated vertices and the empty
path. `Spec(Laplacian(G))` reuses the existing exact spectral kernel and
complete algebraic-root certificates. Spectral and general kernel queries
may use an explicit dense conversion within their existing resource
budgets; sparse storage, products and direct solves do not require it.

`EliminationFill(A,(p_1,...,p_n))` and `EliminationTree(A,(p_1,...,p_n))`
use an explicit complete ordering, or the identity ordering if omitted.
The structural graph is the union of the supports of `A` and `A^T`, not
the numerical sum. Every active front is completed to a clique. Fill is
counted once per new undirected edge, and each elimination-tree parent is
the first later neighbor in the completed front. The complete reordered
numeric factorization is checked as well. When that factorization has no
additional row pivots, every nonzero of `L` is checked against the symbolic
lower pattern and every nonzero of `U` against its transpose. Additional
numeric row pivots are recorded separately and do not inherit that support
bound. `RCM(A)` reverses a complete
breadth-first traversal whose roots and newly reached neighbors are ordered
by degree and then index. `AMD(A)` chooses the smallest quotient-graph
upper-degree bound, with index tie breaks and absorbed incident elements.
These are deterministic heuristics; no minimum-fill guarantee is claimed.

A natural dimension may be bound separately from the row and column
indices. Constant tridiagonal families support a scoped continuant proof:

```latex
\forall n\in\mathbb{N}\
 (\det(\left(2\delta_{ij}-\delta_{i,j+1}-\delta_{i+1,j}\right)_{i,j=1}^{n})=n+1)
```

Cofactor expansion gives `D_0=1`, `D_1=b` and
`D_n=b D_(n-1)-a c D_(n-2)`. Both bases and the formal polynomial identity
are checked, then the arbitrary-dimension induction scope is closed.
For a right side `r e_1`, a verified positive affine continuant yields the
complete family `x_i=r(-a)^(i-1)D_(n-i)/D_n`. Positivity is proved for every
natural dimension by its coefficients; empty, singleton, first, arbitrary
interior and last rows are all covered. No division by `a` or finite sample
stands in for these universal identities.

Public results carry `linear-algebra/sparse-v1` or
`linear-algebra/sparse-induction-v1` certificates and complete semantic graph
records. The checker rereads the original source, preserves all bound
indices and scalar domains, and verifies all displayed values and factors.
Exhausted arithmetic, storage, nesting or output budgets leave the request
unresolved; an incomplete witness is never reported as a successful result.

Shared notation such as `\delta`, `\otimes` and `Diagonal` selects this
backend only after the complete source has been read as its typed matrix
or dimension-family language. Other declared operations, Greek variables,
tensor-index identities and symbolic matrix theorems keep their own readers.

### Stationary iterative methods (chapter 149; checker 114)

The stationary methods read the same typed matrix expressions as the sparse
requests (literals, finite indexed generators, sparse constructors). The
method is written `\mathrm{Jacobi}` or `\mathrm{GaussSeidel}`; the scalar
domain must be `\mathbb{Q}` or `\mathbb{R}`.

```latex
\operatorname{IterationMatrix}_{\mathbb{R}}(A,\mathrm{Jacobi})
\operatorname{Jacobi}_{\mathbb{R}}(A,b,x_0,k,\varepsilon)
\operatorname{GaussSeidel}_{\mathbb{R}}(A,b,x_0,k,\varepsilon)
\operatorname{SpectralRadius}_{\mathbb{R}}(B)<c
\operatorname{DivergenceWitness}_{\mathbb{R}}(B)
\operatorname{IterationErrorBound}_{\mathbb{R}}(A,b,x_0,\mathrm{Jacobi},\mathrm{GaussSeidel},k,\infty)
```

Here `A` is square with every diagonal entry nonzero, `b` and `x_0` are
columns of its dimension, `k` is a natural iteration limit (at most 100000)
and the tolerance `\varepsilon` and threshold `c` are positive rational
expressions such as `2^{-80}` or `\frac{1}{4}`.

With `A=D+L+U` (diagonal, strictly lower, strictly upper), Jacobi uses
`M=D` and Gauss-Seidel `M=D+L`; `IterationMatrix` returns `B=M^{-1}N`,
`N=M-A`, checked column by column.

`Jacobi` and `GaussSeidel` run the method in exact rational arithmetic
from `x_0`. For strictly row diagonally dominant `A`,
`\delta=\min_i(|a_{ii}|-\sum_{j\ne i}|a_{ij}|)>0` gives
`\|A^{-1}\|_\infty\le1/\delta`. Otherwise an exact inverse witness
`AR=RA=I` gives `\delta=1/\|R\|_\infty>0`; its products and row sums
are independently checked. Thus every iterate satisfies
`\|x_m-x^*\|_\infty\le\|b-Ax_m\|_\infty/\delta` with the exact residual.
The answer `\operatorname{Iterate}(m,x_m,2^{-e})` is the first iterate,
`m\le k`, whose bound is at most `\varepsilon`, and `2^{-e}` is an upper
bound for it. If the limit is reached first, `A` is singular, or the exact
witness exceeds a resource budget, the request stays unresolved. The
residual bound proves the accuracy of the returned iterate; it does not
assert convergence of every stationary method on every invertible matrix.

`SpectralRadius(B)<c` is decided, not sampled: the characteristic
polynomial `p` of `B` (Newton's trace identities) and the Schur-Cohn
recursion on `p(cz)` decide whether every eigenvalue has modulus below `c`.
Both outcomes are certified, so a false claim is refuted.

`DivergenceWitness(B)` returns `(\lambda,v)` with `v\ne0`, `Bv=\lambda v` and
`|\lambda|\ge1`: the error `B^kv=\lambda^kv` never tends to zero. The
rational eigenpair path remains unchanged. When it cannot find one, a
second path searches canonical starting columns for an invariant cyclic
Krylov space `V` of `B` with `BV=VH` and `rho(H)>=1`. It answers
`CyclicWitness(v)`: if `B^k v` tended to zero, all columns of `B^k V`
would tend to zero and independence of `V` would imply `H^k -> 0`, a
contradiction. The checker verifies the exact Arnoldi recurrence, the
characteristic polynomial of `H` and Schur--Cohn at threshold 1. This
works even for irrational or nonreal eigenvalues without isolating them.
The canonical-column search is mathematically sufficient for every finite
real matrix of spectral radius at least one, within supported exact
arithmetic and resource budgets. It does not construct an algebraic
eigenpair or a complete algebraic spectrum.

`IterationErrorBound` runs both methods for exactly `k` steps and returns
the two certified bounds `(2^{-e_1},2^{-e_2})` of
`\|x_k-x^*\|_\infty` for the first and the second written method.

`ConjugateGradient_{\mathbb{R}}(A,b,x_0,k,\mathrm{exact})` runs conjugate
gradients in exact rational arithmetic (domain `\mathbb{R}` only, because the
premise uses the sparse Cholesky factorization of chapter 148) and answers `\operatorname{CG}(m,x_m,\mathrm{s})`
with the status `converged` (exactly zero residual: `x_m` solves the
system), `limit` (`m=k` steps, nonzero residual), `breakdown` or `formal`.
Symmetric positive definiteness is proved first by `A=LDL^T` with positive
diagonal `D`; then every residual is recomputed as `b-Ax_k` and residual
orthogonality and `A`-conjugacy are checked pair by pair. Without that
premise only the first formal step is analysed: `p_0^TAp_0=0` is a verified
breakdown (no division is attempted), otherwise one step is reported as
`formal`, with no convergence statement. A tolerance in place of
`\mathrm{exact}` asks for the rounded run described below.

Certificates use the `linear-algebra/sparse-v1` step format with the
witnesses `iteration-matrix`, `stationary`, `schur-cohn`, `eigenpair`,
`error-comparison` and `conjugate-gradient`; checker 114 replays every
iterate, residual, margin and bound, the first-iterate stopping rule, the
Schur-Cohn recursion and the conjugate-gradient recurrence.

### Krylov methods: Arnoldi, Lanczos and GMRES (chapter 149; checker 135)

```latex
\operatorname{Arnoldi}_{\mathbb{R}}(A,v,k,\mathrm{exact})
\operatorname{Lanczos}_{\mathbb{R}}(A,v,k,\mathrm{exact})
\operatorname{GMRES}_{\mathbb{R}}(A,b,x_0,k,\mathrm{exact})
\operatorname{RestartedGMRES}_{\mathbb{R}}(A,b,x_0,m,k,\mathrm{exact})
```

The domain is `\mathbb{Q}` or `\mathbb{R}` (real dot products); `A` is square,
`v`, `b`, `x_0` are columns of its dimension, `k` is a step limit (at most
100000) and `m\ge1` a restart length. `Arnoldi` and `Lanczos` use the exact
mode `\mathrm{exact}`; `GMRES` and `RestartedGMRES` also accept a positive
tolerance instead of `\mathrm{exact}` (the mixed-precision mode below).

`Arnoldi` builds the Krylov space `K_j(A,v)=\operatorname{span}\{v,Av,\dots,A^{j-1}v\}`
by Gram-Schmidt with an **unnormalized** orthogonal basis, so that every
number stays rational: `v_1=v`, `h_{ij}=(v_i\cdot Av_j)/(v_i\cdot v_i)`,
`v_{j+1}=Av_j-\sum_{i\le j}h_{ij}v_i`. The answer
`\operatorname{Arnoldi}(m,V_m,H_m,w_m,\mathrm{s})` satisfies
`AV_m=V_mH_m+w_me_m^T` with `h_{j+1,j}=1`; with `N=\operatorname{diag}(v_i\cdot v_i)`
the orthonormal basis is `Q=VN^{-1/2}` and the usual Hessenberg matrix is
`N^{1/2}HN^{-1/2}`. The status is `invariant` when `w_m` is exactly the zero
vector (then `K_m` is invariant under `A`: an exact rational identity, not a
numerical residual near zero) and `limit` when `m=k` with `w_m\ne0`.
`Lanczos` requires a symmetric `A` and uses the three-term recurrence; its
`H_m` is tridiagonal, and `Q^TAQ` has diagonal `h_{jj}` and off-diagonal
`\sqrt{h_{j-1,j}}`. A zero start vector or a nonsymmetric matrix for Lanczos
is refused.

`GMRES` answers `\operatorname{GMRES}(m,x_m,\mathrm{s})`: every iterate is
`x_j=x_0+V_jy_j` on the Arnoldi basis of `K_j(A,r_0)`, `r_0=b-Ax_0`, and its
exact residual `r_j=b-Ax_j` is orthogonal to `AK_j`, which proves
`\|b-Ax_j\|_2=\min_{x\in x_0+K_j(A,r_0)}\|b-Ax\|_2` for every `j\le m`. The
status is `converged` (exactly zero residual), `limit` (`m=k`), or
`invariant` (the Krylov space is invariant under `A` but its minimal
residual is nonzero). Rank factorization solves the consistent normal
equations even when `AV_j` has dependent columns. An `invariant` result
only describes the obstruction in that Krylov space; it does not assert
that `Ax=b` is inconsistent or that the iterate minimizes over all of space.

`RestartedGMRES` runs cycles of at most `m` GMRES steps, each from the last
iterate, until `k` steps are spent, the residual is exactly zero, or a cycle
certifies `invariant` with a nonzero residual, and
answers `\operatorname{RestartedGMRES}(c,s,x,\mathrm{s})` with `c` cycles
and `s` steps. Each cycle is minimal only over its own space
`x_c+K_m(A,r_c)`; residual norms are nonincreasing, and the global
optimality of unrestarted GMRES is not claimed. Exact restarted iterates can grow rapidly. When their computation exhausts its resource allowance, the verdict identifies the cycle and the resource.

### Mixed-precision GMRES (chapter 149k; checker 136c)

```latex
\operatorname{GMRES}_{\mathbb{R}}(A,b,x_0,k,\varepsilon)
\operatorname{RestartedGMRES}_{\mathbb{Q}}(A,b,x_0,m,k,\varepsilon)
```

The square system must be invertible and have exact rational coordinates
in the declared real field. A positive row-dominance margin, or an exact
inverse with two verified inverse products, establishes
`||A^{-1}||_infty <= 1/delta`. Let `P=max(64,e+48)`, where `2^{-e}` is the
smallest dyadic power not below the positive tolerance. At each cycle the
rounded true residual starts a search basis. Two modified Gram--Schmidt
passes generate each next vector, with downward rounding to `P` significant
bits after each vector operation and projection quotient. The basis need
not be exactly orthogonal. The small projected residual problem is solved
in exact rational arithmetic; for its supplied coordinates `y` the checker
verifies `(AV)^T(AVy-r)=0`. The new iterate `x_c+Vy` is then rounded.
The exact true residual establishes `||x-x*||_infty <= ||b-Ax||_infty/delta`.
The answer `Iterate(j,x,2^{-e'})` certifies the first iterate whose true
residual bound is at most the requested tolerance. The inverse, coordinates,
residual, margin, and bound are independently checked and exported in the
result graph. Resource exhaustion, a lost direction, a singular matrix or
an unmet tolerance produces no checked solution. This is a mixed exact /
dyadic algorithm, not a fully floating-point Givens or Householder GMRES
implementation; no backward-stability or performance claim is made.

### Rounded and preconditioned conjugate gradients (chapter 149; checker 136)

```latex
\operatorname{ConjugateGradient}_{\mathbb{R}}(A,b,x_0,k,\varepsilon)
\operatorname{PreconditionedConjugateGradient}_{\mathbb{R}}(A,b,M,x_0,k,\varepsilon)
```

The domain is `\mathbb{Q}` or `\mathbb{R}`. `A` must be symmetric positive
definite. Positive row dominance proves this directly when available;
otherwise the certificate carries an exact positive `LDL^T` factorization
and a verified inverse `AR=RA=I`, with `\delta=1/\|R\|_\infty`.
The preconditioner `M` must be symmetric positive definite. The diagonal fast path needs positive diagonal entries; a general SPD preconditioner carries a positive exact `LDL^T` factorization and an inverse witness `MR=RM=I`. This path stores the inverse explicitly and is therefore limited by the exact arithmetic, memory and work budgets; it is not an incomplete-factorization or matrix-free solver. In the vector arguments of an iterative request, `0_{n}` is the zero
column of length `n` (elsewhere a zero matrix is written `0_{m\times n}`).

The run uses a declared arithmetic: `P=\max(64,e+48)` bits, where `2^{-e}`
is the smallest power of two not below `\varepsilon`, and every result of a
vector kernel (a component of `Ap`, `x+\alpha p`, `r-\alpha q`, `r/m_{ii}`,
`z+\beta p`, or a component of the exact `M^{-1}r` for general SPD `M`; a dot product; a quotient) is its exact value rounded downward
to `P` significant bits. The stopping rule does not trust the recursive
residual: each iterate `x_k` is a dyadic rational, its exact residual
`b-Ax_k` gives `\|x_k-x^*\|_\infty\le\|b-Ax_k\|_\infty/\delta`, and the answer
`\operatorname{Iterate}(m,x_m,2^{-e})` is the first iterate whose bound is at
most `\varepsilon`. The certificate also carries spectral bounds `0<L\le U`.
Gershgorin gives the upper bound and, for the dominant fast path, the lower
bound. With an inverse witness the lower bound is strengthened by
`L\ge\delta/\|M\|_\infty` (`M=I` when absent). For a diagonal `M` this is the original maximum diagonal entry bound. The general upper bound comes from Gershgorin applied to the exact `M^{-1}A`. The lower bound follows from `rho(A^{-1}M) <= ||A^{-1}||_infty ||M||_infty` and positive eigenvalues. These bounds imply
`\kappa_2(A)\le U/L` without preconditioning, or
`\kappa_2(M^{-1/2}AM^{-1/2})\le U/L` with it. Similarity preserves the
eigenvalues, but does not generally preserve the singular-value condition
number of `M^{-1}A`. If `k` iterations do not reach the tolerance, the request
stays unresolved. Checker 136 replays the whole rounded run with its own
rounding and requires the same iteration count, iterate, exact residual,
bound and spectral bounds; the count `m` is therefore the certified work
of the declared model.

### Moore-Penrose pseudoinverse (chapter 150; checker 137)

```latex
\operatorname{pinv}_{\mathbb{R}}(A)
```

The domain is `\mathbb{Q}`, `\mathbb{R}` or `\mathbb{C}`; `A` is any typed matrix
expression of the sparse requests (literals, indexed generators, products).
The answer is the matrix `X=A^+` (`n\times m` for an `m\times n` matrix),
built from an exact rank factorization `A=CF` as
`X=F^*(FF^*)^{-1}(C^*C)^{-1}C^*` (`X=0` when `A=0`). The certificate is the
matrix itself with the witness `penrose`: checker 137 verifies `AXA=A`,
`XAX=X`, `(AX)^*=AX` and `(XA)^*=XA`, which by Penrose's theorem single out
`A^+`. Finite fields are refused: there the Moore-Penrose inverse need not
exist.

### Exact least squares and numerical rank (chapter 151; checker 138)

```latex
\operatorname{argmin}_{x\in\mathbb{R}^{n}}\left\|Ax-b\right\|_{2}^{2}
\operatorname{argmin}_{x\in\mathbb{R}^{n}}((Ax-b)^{T}W(Ax-b))
\operatorname{argmin}_{y\in\operatorname{argmin}_{x\in\mathbb{R}^{n}}\left\|Ax-b\right\|_{2}}\left\|y\right\|_{2}
\operatorname{argmin}_{y\in\{x\in\mathbb{R}^{n}\mid Ax=b\}}\left\|y\right\|_{2}
\forall x\in\operatorname{argmin}_{x\in\mathbb{R}^{n}}\left\|Ax-b\right\|_{2}\ (Px=c)
\operatorname{NumericalRank}_{\mathbb{R}}(A,\tau)
```

The field is `\mathbb{R}` or `\mathbb{C}` (over `\mathbb{C}` the weighted form
uses `^{*}`, also written `^{\ast}`; over `\mathbb{R}` `^{T}` and `^{*}` are the
same). The norm is written `\left\|\dots\right\|_{2}`, squared or not, and its
body may stand in parentheses; `A`, `b`, `W`, `P` and `c` are read from the
written affine expressions in the bound letter, so any product, sum or
transpose of explicit matrices is accepted. The weighted form needs the same
residual on both sides and a constant metric `W`, which must be Hermitian
positive semidefinite. For positive definite `W` the original `LDL^*`
witness is used. A singular positive semidefinite metric carries a verified
invertible congruence `S^*WS=D>=0`; the checker forms `H=A^*WA` and checks
the complete kernel of `H` instead of `A`. Indefinite or non-Hermitian
weights are refused.

The answer is the complete set of minimizers, `\{x_0+Kz\mid z\in\mathbb{R}^{k}\}`,
or `\{x_0\}` when the relevant kernel is zero; `x_0` is the unique minimizer of
least Euclidean norm, and the nested request returns it as a singleton. The
certificate holds `AK=0`, `TK=I`, `GA+KT=I`, `r=Ax_0-b`, `A^*Wr=0` and
`K^*x_0=0` (for a singular weight use `HK=0`, `GH+KT=I`): then `\|A(x_0+h)-b\|_W^2=\|r\|_W^2+\|Ah\|_W^2` for every `h`, so
the minimizers are exactly `x_0+Kz`, and `\|x_0+Kz\|^2=\|x_0\|^2+\|Kz\|^2`
makes `x_0` the unique one of least norm. The feasible-set request returns the
unique feasible vector of least norm, or `\varnothing` when `Ax=b` has no
solution (a residual `r\ne0` with `r^*A=0` and `r^*b=-\|r\|^2` proves it). A
universal affine claim over the minimizers is PROVED when `Px_0=c` and `PK=0`,
and FALSE otherwise, with an exact minimizer where it fails. Checker 138
rereads the source with its own affine reader and never searches for `x_0`.

`\operatorname{NumericalRank}_{K}(A,\tau)`, with `\tau\ge0` an exact real
scalar, is the number of singular values of `A` strictly greater than `\tau`
(`\tau=0` gives the exact rank). It equals the number of positive eigenvalues
of `A^*A-\tau^2I`, decided by an exact invertible congruence
`S^*(A^*A-\tau^2I)S=D` and Sylvester's law of inertia: a singular value equal
to `\tau` is a zero entry of `D`, decided exactly, never rounded. A negative
threshold is refused.

Tikhonov regularization is written with a real parameter, a letter or a
Greek letter, and its hypothesis:

```latex
\forall\lambda\in\mathbb{R}\ (\lambda>0\implies(\operatorname{argmin}_{x\in\mathbb{R}^{n}}(\left\|Ax-b\right\|_{2}^{2}+\lambda\left\|x\right\|_{2}^{2})))
\lim_{\lambda\to0^+}\operatorname{UniqueElement}_{\mathbb{R}}(\operatorname{argmin}_{x\in\mathbb{R}^{n}}(\left\|Ax-b\right\|_{2}^{2}+\lambda\left\|x\right\|_{2}^{2}))
\lim_{\lambda\to+\infty}\operatorname{UniqueElement}_{\mathbb{R}}(\operatorname{argmin}_{x\in\mathbb{R}^{n}}(\left\|Ax-b\right\|_{2}^{2}+\lambda\left\|x\right\|_{2}^{2}))
```

The hypothesis must be exactly `\lambda>0` (or `0<\lambda`), both norms must
be squared, and the parameter needs a letter different from the minimized
vector. For every `\lambda>0` the minimizer is unique, because
`A^*A+\lambda I` is positive definite, and it is the solution of
`(A^*A+\lambda I)x=A^*b`. The answer gives its entries as reduced rational
functions of the parameter, each polynomial written as
`((c_0)+(c_1)\lambda^{1}+\dots)`. Checker 138 verifies the polynomial identity
after clearing the denominators, and that every denominator has nonnegative
coefficients and a positive leading one, hence is positive for `\lambda>0`.
The limit at `0^+` (by continuity, the denominators do not vanish at `0`) is
the minimum-norm least-squares solution `A^+b`; the limit at `+\infty` (by
degrees) is `0`.

Certificates use the witnesses `krylov`, `gmres` and `restarted-gmres`;
checker 135 rebuilds every basis by full Gram-Schmidt, checks pairwise
orthogonality, the zero coefficients outside the Lanczos band, every GMRES
iterate, residual and orthogonality `(Av_i)\cdot r_j=0`, and the cycle
counts of restarted GMRES.


## Complete arithmetic solution sets

Requests such as `\{x\in\mathbb{Z}\mid x^2\le 10\}` now produce the complete
integer solution condition, including both unbounded tails when present. The
method accepts Boolean combinations of one-variable polynomial comparisons
with integer coefficients, degree at most 16. It computes a Cauchy root
bound and checks every integer in the resulting finite window; beyond the
bound every comparison has constant sign. Natural-number domains, strict
lower bounds, and excluded domain points are preserved. `\mathbb{N}` starts
at one; `\mathbb{N}_0` includes zero. A bound above 100,000 or an exact
arithmetic/representation limit yields an explicit unresolved result.

Every solution condition is read back. A `numbers` certificate states its
universal equivalence to the original condition in the original domain.
The standalone checker independently repeats a complete count; a finite
sample is never accepted as a completeness argument. Expressions with
variable denominators are outside this integer polynomial method, so it
cannot erase undefined points through cancellation.

Rational solution requests use the same exact sign-table construction as
real requests. A `signs` certificate with `domain rationals` now permits
`claim solve`. The checker checks all interval rows and rational point
rows, and discards an isolated algebraic root only after proving that it
is irrational. Thus `3x=2` has its rational solution and `x^2=2` has none
over the rationals. Bounds and excluded points remain part of the
condition. Empty and universal results name the requested domain.

Regression coverage: `integers/test_arithmetic_solution_sets`,
`integers/test_integer_guard_cases`, and `checker/test_signs`.


### Affine congruences, integer bounds, and complements

A conjunction of integer affine congruences now uses the generalized
Chinese remainder theorem with explicit Bezout witnesses. Noncoprime
moduli are supported: inconsistent residues give the empty set. The
solver reduces affine coefficients before combining classes, retains
natural-number bounds and excluded points, and intersects the resulting
progression with affine equality and order constraints. It rounds open
and closed bounds exactly and detects a bounded interval containing no
member. For example,
`\{x\in\mathbb{Z}\mid x\equiv2\pmod{5}\land x>0\}` returns
`x\equiv2\pmod{5}\land x\ge2`.

The `integer-classes` certificate contains the original condition and the
read-back solution as a universally quantified equivalence. The standalone
checker independently expands affine expressions, verifies the Bezout
identities, combines the congruences, and compares bounds and excluded
points. The producer uses overflow-safe repeated doubling for modular
products; the checker uses its separate exact integer arithmetic.

There is no period-enumeration limit for this affine family. Coefficients,
endpoints, and the combined modulus must fit signed machine integers;
the producer also requires extracted affine coefficients, including the
read-back modulus, to fit its small exact-integer form (absolute value
strictly below 2^62). `LLONG_MIN`, an overflowing combined modulus, more than 256 distinct
Bezout witnesses, or more than 64 excluded points leave the specialized
method. A single complemented residue class may also be combined with
order constraints, and is written compactly as `\neg(x\equiv r\pmod m)`.
Intersections of multiple complemented classes remain with the older
periodic method. That method no longer rejects a set merely because it
contains more than sixteen residue classes: it chooses a compact
complement when useful and enforces the actual output-size budget. Its
polynomial residue-set equivalences also receive `numbers` certificates
when the independent complete-count budget and grammar permit them.

The affine method handles conjunctions, not arbitrary Boolean formulas or
nonlinear Diophantine systems. Nonlinear one-variable polynomial
comparisons retain the complete root-bound method above. Regression tests
`integers/test_affine_integer_classes` and
`checker/test_integer_class_certificates` include large periods,
noncoprime incompatibility, signed coefficients, strict bounds, domain
holes, malformed certificates, missing Bezout witnesses, and deliberately
incorrect solution sets.

## Public exact polynomial operations (chapter 197; checker 230–239)

The following requests compute over the rational coefficient field. The default
indeterminate is `x`; the explicit field and binder are recommended when another
letter is needed. A binder scopes every argument of the operation.

```latex
\operatorname{Expand}_{\mathbb{Q}}(t\mapsto(t+1)^3)
\operatorname{Factor}_{\mathbb{Q}}(x\mapsto x^4-5x^2+4)
\operatorname{Simplify}_{\mathbb{Q}}(x\mapsto\frac{x^2-1}{x-1})
\operatorname{PolynomialDivRem}_{\mathbb{Q}}(x\mapsto x^3-2x+4,x^2-1)
\operatorname{PolynomialGCD}_{\mathbb{Q}}(x\mapsto x^3-x,x^2-1)
\operatorname{PolynomialBezout}_{\mathbb{Q}}(x\mapsto x^2+1,x+1)
```

The shorter forms `Expand((x+1)^3)`, `Factor(x^4-5x^2+4)` and
`Simplify((x^2-1)/(x-1))`, all with `\operatorname{...}`, use the same
rational coefficient field and the indeterminate `x`. `DivRem` is an alias
for `PolynomialDivRem`; its arguments are polynomials, including constant
polynomials. `\operatorname{div}` is not an alias: written between two
integers it stays the integer quotient of section 4.4. A standalone `\gcd(A,B)` or `\operatorname{gcd}(A,B)` request also uses
`Q[x]` when the indeterminate `x` occurs in an operand. Purely numerical gcd
requests keep integer gcd semantics. Quantified identities are unaffected.
No extra free parameters are inferred. An explicitly
written field other than `\mathbb{Q}` is refused, except for the real factorization request below.

| Request | Complete result and convention |
| --- | --- |
| `Expand(P)` | The expanded polynomial, with exact rational coefficients. |
| `Factor(P)` | A rational unit times primitive integer factors with positive leading coefficients, independently checked irreducible over `Q`. Multiplicities are explicit. `Factor(0)` returns `0`; a constant is a unit of `Q[x]`, so this does not request integer prime factorization. |
| `Simplify(F)` | `\operatorname{OnDomain}(N/D,G\ne0)`, where `N,D` are coprime, `D` is monic, and `G\ne0` describes exactly the original domain. A constant denominator is absorbed into the coefficients. |
| `PolynomialDivRem(A,B)` | `(q,r)` with `A=Bq+r`, nonzero `B`, and `deg(r)<deg(B)`; the zero remainder has degree `-1`. |
| `PolynomialGCD(A,B)` | The monic gcd; `gcd(0,0)=0`. |
| `PolynomialBezout(A,B)` | `(g,s,t)` with monic `g=gcd(A,B)` and `sA+tB=g`; two zero arguments give `(0,0,0)`. |

`OnDomain` is an output constructor. Its first argument is the simplified value;
its second is a condition that must continue to hold when that value is used.
For example,

```latex
\operatorname{Simplify}(\frac{x^2-1}{x-1})
```

returns `\operatorname{OnDomain}(x+1,x-1\ne0)`. The excluded point `x=1`
is retained. `Simplify(0/x)` returns `OnDomain(0,x\ne0)`, and both
`Simplify((1/x)^0)` and `Simplify(1/(1/x))` retain the exclusion `x=0`.
The guard is a monic polynomial without repeated factors, built from all
original divisors and bases of negative powers before cancellation. It is not
replaced by the denominator that happens to remain in the final answer.
These conditions are valid in every characteristic-zero extension of `Q`.
A guard factor with no real zero may remain when the expression is evaluated
over the reals; the interface does not claim a minimal real-only condition.

The expression grammar has rational literals, the bound variable, parentheses,
addition, subtraction, multiplication, division and literal integer powers.
Zero powers use the multiplicative-unit convention of the polynomial/rational
function algebra, while preserving all domain obligations inside their base.
`Expand`, `Factor`, `PolynomialDivRem`, `PolynomialGCD` and `PolynomialBezout`
require polynomial arguments with no excluded points. Use `Simplify` for
rational expressions and partial domains. Identically zero divisors, unbound
variables and trailing input produce an explicit refusal.

The public operations use dynamic exact coefficient vectors. There is no fixed
maximum polynomial degree, exponent magnitude, factor count or primitive
coefficient magnitude. Literal integer exponents fit the reader's integer type;
coefficient indices fit the dynamic vector's index type. Allocations, exact-number
storage, parser stack and output storage remain physical resources. With an
explicit `--search-work`, the method receives the remaining shared work budget
rather than the smaller legacy matrix budget. Every charged operation is debited
before a positive result; an in-flight exact operation can overshoot atomically.

Complete rational factorization uses primitive normalization, Eisenstein's
criterion (also after translations), and complete finite Mignotte enumeration.
The coefficient bound for a candidate factor of degree k is
`binomial(k,j) * sum(abs(input_coefficients))`; exact divisibility checks every
candidate. The enumeration is allowed to spend the supplied budget rather than
rejecting a large search in advance. The checker verifies each irreducibility
witness independently. Exhaustion cannot produce a partial factorization marked
`SOLVED`. This public interface does not change the separate quantified divisor
language of chapter 73.

An explicit tuple binder also supports multivariate expansion:

```latex
\operatorname{Expand}_{\mathbb{Q}}((x,y)\mapsto(x+y)^3)
\operatorname{Expand}_{\mathbb{Q}}((a,b,c)\mapsto(a+b+c)^2)
```

All names in the tuple are distinct and bound in the argument. Coefficients
remain rational; free parameters are refused. The semantic encoding chooses a
radix larger than every relevant partial degree and performs exact coefficient
arithmetic. The independent checker chooses its radix after reading both the
source and the displayed answer, preventing a false substitution of one variable
by a high power of another. Dense encoding can require substantial memory when
many variables occur. The tuple notation supports `Expand`, `Factor` and `Simplify`. Multivariate factorization
fully factors the injective univariate encoding, then groups its irreducible
factors. A grouping is valid exactly when the componentwise degree sums produce
no radix carry. Every genuine multivariate factor maps to an encoded divisor;
exhausting all proper subsets therefore proves irreducibility. Neither the number
of factors nor the number of subsets has a fixed machine-word mask limit.
The `polynomial-multifactor` certificate includes the complete encoded
factorization and its groups; the checker independently verifies both.

### Multivariate rational simplification

```latex
\operatorname{Simplify}_{\mathbb{Q}}((x,y)\mapsto\frac{x^2-y^2}{x-y})
\operatorname{Simplify}_{\mathbb{Q}}((x,y)\mapsto x/y)
```

The first result is `OnDomain(x+y,x-y\ne0)`; the second remains `x/y`
with the guard `y\ne0`. Cancellation is performed only after the full
multivariate factorization of the original numerator and denominator. An
ordinary gcd of their univariate encodings is insufficient: the encoding of
`x/y` has a spurious common factor which is not a common multivariate factor.
The certificate carries both complete factorizations and their grouping proofs;
the checker cancels equal primitive factors and verifies coprimality independently.
It does not demand a Bezout identity equal to one, since multivariate coprime
polynomials need not generate the unit ideal.

The domain is the monic product of the original divisor polynomials before
cancellation. Repeated factors may remain in a multivariate guard, without
changing its nonzero set. A zero numerator or an outer zero exponent never
erases an inner divisor. Bounds track numerator, denominator, accumulated guard
and intermediate degrees separately, including nested reciprocals. The written
`OnDomain` value is read back as a total polynomial numerator divided by a total
polynomial denominator, excluding hidden extra holes in a supposedly equivalent
answer.

### Prime factors of closed integers

```latex
\operatorname{Factor}_{\mathbb{Z}}(-360)
100003\ne1\land\forall d\in\mathbb{N}\ (d\mid100003\implies(d=1\lor d=100003))
\forall q\in\mathbb{N}\ (q\mid6\implies(q=1\lor q=2\lor q=3\lor q=6))
```

The first query returns `-2^{3}\cdot 3^{2}\cdot 5`. Units return their own sign and value. Zero has no finite prime factorization. The other queries ask whether a stated list contains every positive divisor of a positive integer. The optional closed inequality distinguishes one from a prime. Repeated entries and additional nondivisors in a list preserve its meaning.

The method accepts signed integer literals whose magnitude fits the native signed integer reader. Small trial factors, Miller–Rabin filtering and deterministic Pollard rho search produce candidates within the work budget. The independent `integer-factors` checker verifies each factor with a recursive multiplicative-order certificate, checks the complete product and compares the written result with the original request. A divisor omitted from a list certifies a false claim by exact division. An exhausted budget leaves the query unresolved.

### Factorization over the reals

```latex
\operatorname{Factor}_{\mathbb{R}}(x\mapsto x^2-2)
\operatorname{Factor}_{\mathbb{R}}(t\mapsto 2t^2-3)
```

The explicit real field requests factors irreducible over `R`. The current
certified method completely factors the rational polynomial first, retains real
linear factors and quadratics with negative discriminant, and splits every
quadratic with positive discriminant into its two exact radical linear factors.
The scalar unit includes every leading coefficient removed by this refinement.
The independent checker reads every displayed radicand, numerator, denominator
and scalar unit, and verifies that both branches occur.

When a compact rational or quadratic decomposition is unavailable, the engine
isolates the real roots and the required complex roots. A real root gives a
linear factor. A root `z` isolated in the upper half-plane represents its
conjugate pair by `(x-Re(z))^2+Im(z)^2`. A `RootDisc` supplies the exact
defining polynomial, centre and radius. Verification checks the original
leading coefficient, each multiplicity and complete coverage of the degree.
This interface takes a univariate polynomial with rational coefficients.

### Linear solution sets with real parameters

```latex
\forall a,b\in\mathbb{R}\ \{x\in\mathbb{R}\mid ax+b=0\}
\forall a,b\in\mathbb{R}\ \{t\in\mathbb{R}\mid (a^2-b^2)t+2ab=0\}
```

All parameters and the solution variable have explicit distinct binders. Exact
normalization extracts polynomial parameter coefficients `A` and `B` from the
whole equation `A*x+B=0`; no specific spelling or coefficient pattern is
required. The complete result displays three disjoint cases: `{-B/A}` when
`A\ne0`, all of `R` when `A=B=0`, and the empty set when `A=0` and `B\ne0`.
The division is scoped to the first case. Cases that become impossible after
normalization may remain written; they cannot contribute a spurious solution.
The independent checker rereads the source and every occurrence of `A`, `B`
and each branch condition. Polynomial degrees and the parameter count use
dynamic storage and the shared work budget.

### Quadratic solution sets with real parameters

```latex
\forall a,b,c\in\mathbb{R}\ \{x\in\mathbb{R}\mid ax^2+bx+c=0\}
\forall p\in\mathbb{R}\ \forall q\in\mathbb{R}\ \{t\in\mathbb{R}\mid(p-q)(t+1)^2=qt-p\}
```

The same real binders apply to equations of degree two in the solution
variable. Exact normalization extracts $A,B,C$ from $Ax^2+Bx+C=0$.
The coefficient polynomials may be nonlinear in the parameters. Both
original sides must be defined on every real assignment.

Write $D=B^2-4AC$. The solution consists of six disjoint cases.

| Condition | Solution set |
|---|---|
| $A\ne0$ and $D>0$ | $\left\{\frac{-B\pm\sqrt D}{2A}\right\}$, with both signs |
| $A\ne0$ and $D=0$ | $\left\{-\frac{B}{2A}\right\}$ |
| $A\ne0$ and $D<0$ | $\varnothing$ |
| $A=0$ and $B\ne0$ | $\left\{-\frac{C}{B}\right\}$ |
| $A=B=C=0$ | $\mathbb R$ |
| $A=B=0$ and $C\ne0$ | $\varnothing$ |

The output may include unreachable branches. Each quotient or radical is
evaluated only in its own branch. The standalone `parameter-quadratic`
certificate reads the original equality and the entire displayed solution,
checks every occurrence of each coefficient, and checks the completeness of
the branch conditions. Both `parameter-quadratic` and `parameter-linear`
support comparing the embedded source and answer with the standalone
checker's expected request. An equation that normalizes to degree one or
zero uses the existing linear form. Parameter-dependent poles and degrees
above two are outside this method.

### Quadratic existential elimination and sign composition

```latex
\forall a,b,c\in\mathbb{R}\
(a\ne0\implies((\exists x\in\mathbb{R}\ ax^2+bx+c=0)
               \iff b^2-4ac\ge0))
```

The method normalizes each existential real polynomial equation in its bound
variable. If its degree in that variable is at most two, with polynomial
parameter coefficients `A,B,C`, existence is replaced by the exact condition

```latex
(A\ne0\land B^2-4AC\ge0)\lor
(A=0\land(B\ne0\lor(B=0\land C=0)))
```

This also covers linear and constant equations, with their degenerate cases.
An equation of the form $A x^{2n}+B x^n+C=0$ can use the same elimination
after setting $t=x^n$. Odd positive $n$ gives every real $t$. Even positive
$n$ requires $t\geq0$. For a genuine quadratic the latter condition adds
$AC\leq0$ or $AB\leq0$ to the discriminant test. A nonconstant linear
equation in $t$ requires $BC\leq0$. For example, the following equivalence
includes the double-root endpoint and has a standalone certificate.

```latex
\forall a\in\mathbb{R}\ ((\exists x\in\mathbb{R}\ x^4+a x^2+1=0)\iff a\le-2)
```

The normalized condition composes with conjunction, disjunction, negation,
implication and equivalence in the original statement. Exact parameter
polynomials differing by a nonzero rational scalar share one sign atom, with
the relation reversed when necessary. Complete ternary sign enumeration proves
a formula only if it holds for every negative, zero and positive assignment to
these atoms. There is no fixed atom-count or enumeration ceiling; the supplied
work budget controls the search.

This is a sound proof procedure, not full quantifier elimination for arbitrary
real polynomial formulas. Dependencies between different parameter polynomials
are not inferred by treating their signs as independent. A failed sign test is
therefore inconclusive and cannot become a real counterexample. Quantifiers in
this interface use explicit full real domains and distinct binder names; the
existential body is a single polynomial equality. The independent checker
reconstructs the original Boolean syntax, parameter coefficients, discriminant
and all degenerate cases. No proof relies on a producer-supplied normalized
formula being correct.

For `semantic-quadratic` certificates, `checker --expect SOURCE true FILE`
also checks that the proof is for the caller's exact LaTeX source. This
applies to direct quadratic elimination and to elimination after a power
substitution.

### Two real quantifiers with affine or quadratic power fibers

```latex
\forall x\in\mathbb{R}\ (\exists y\in\mathbb{R}\ y>x)
\exists x\in\mathbb{R}\ (\forall y\in\mathbb{R}\ (x^2-2)y=0)
\forall x\in\mathbb{R}\
  ((\exists y\in\mathbb{R}\ ((y-x)^2\le2\land (y+x)^2\le3))
   \iff(4x^2\le5\lor(4x^2-5)^2\le24))
```

This cylindrical decomposition decides a closed statement with two distinct
real binders. The outer body can combine the inner quantified formula with
Boolean conditions on the outer variable. All arithmetic comparisons must
normalize to polynomials with rational coefficients. For a common positive
integer $k$, each inner comparison has the form $A(x)t^2+B(x)t+C(x)$ after
setting $t=y^k$. The image of the power is $\mathbb{R}$ for odd $k$ and
$[0,\infty)$ for even $k$. When the quadratic coefficient vanishes, the
linear or constant fiber applies. The original domain remains part of the
contract. A division by a polynomial that may vanish remains outside this rule.

The projection contains the real zeros of the coefficient polynomials and
discriminants and of the polynomials used to order the fiber cuts. For two
quadratic cuts the comparison reduces to the sign of a sum of two radicals.
Signs and squared magnitudes are compared exactly under the verified branch
conditions. On each cell the inner quantifier ranges over the full fiber,
including coincident cuts, double roots, degree drops and the endpoint zero of
the even-power image.

The standalone `affine-power-cad` checker independently reads the original
statement. It verifies the complete projection by Sturm counts, checks the
ordered rational points and open isolators, and reconstructs the fiber truth.
Version 1 accepts affine fibers. Version 2 also accepts quadratic fibers.
The result token is `true` for a proof and `false` for a refutation. Other
semialgebraic forms continue through the existing methods.

### Logarithmic identities with proved domains

```latex
\forall x,y\in\mathbb{R}\
(x>0\land y>0\implies\ln(xy)=\ln(x)+\ln(y))
\forall x,y\in\mathbb{R}\
(x>0\land y>0\implies\ln(x^3/y^2)=3\ln(x)-2\ln(y))
\forall x\in\mathbb{R}\ (x>0\implies\ln(4x^2)/2=\ln(2x))
```

Rational linear combinations of logarithms of multiplicative monomials are
normalized symbolically. Arguments use a positive rational scalar, explicitly
bound real variables, multiplication, division and literal integer powers.
Every used variable contributes a positivity obligation, retained even if its
formal logarithmic coefficient cancels or is multiplied by zero. The original
hypotheses must prove these obligations through the same sign-composition
service. Merely assuming nonnegativity does not justify a logarithm at zero.

Constant logarithmic terms are checked exactly: after multiplying their
rational weights by a positive common denominator, the resulting product of
positive rational powers must equal one. This handles rearranged rational
constants without numerical equality tests or a table of special logarithms.
Closed rational subexpressions, including coefficients and integer powers in
logarithmic arguments, compose the dynamic rational normalization service.
Their multiplication and power work uses the same explicit search budget;
the legacy matrix-reader exponent ceiling is not applied. For example,
`ln(2^{1024}x)=1024 ln(2)+ln(x)` is handled under `x>0`, while an undefined
constant divisor remains undefined before any cancellation.
The method uses the logarithm laws only as sufficient conditions in positive
monotone positions. The positivity obligations need not describe the entire
actual domain: `ln(x^2)` is also defined for negative nonzero `x`. Consequently
these sufficient conditions are not substituted under negation, in an
implication's antecedent, or inside an equivalence. The language's existing
convention remains unchanged: a comparison with an undefined operand is false,
and its external negation can therefore be true. Missing domains, unbound
variables and altered coefficients cannot establish a positive log identity.

### Real equations with two cube roots

```latex
\{x\in\mathbb{R}\mid \sqrt[3]{x+1}+\sqrt[3]{x-1}=2\}
\{t\in\mathbb{R}\mid 0=\sqrt[3]{t^{2}-4}-\sqrt[3]{t}\}
\{x\in\mathbb{R}\mid \sqrt[3]{\frac{x^{2}-1}{x-1}}+\sqrt[3]{-x-1}=0\}
```

The two radicands and the other side are rational functions of the
single bound real variable. Either side may contain the sum. A minus
on either cube root is read using $-\sqrt[3]{P}=\sqrt[3]{-P}$ over the
reals. Every original divisor must be nonzero at the point, including
divisors inside terms that cancel or are raised to the zeroth power.
An identically zero divisor leaves the computation undecided.

Let $P,Q$ be the signed radicands and $K$ the other side. The $K=0$
case requires $P+Q=0$. Otherwise put $W=(K^{3}-P-Q)/(3K)$. The
equation holds exactly where $W^3=PQ$ and $K^2-4W\ge0$. The second
test excludes candidates introduced by cubing. After clearing
denominators with the correct signs, exact real root isolation
and sign cells give the complete union. A `Root` entry denotes
the unique real root of its written polynomial in the given open
interval. The standalone `real-cube-root-sum` certificate rereads
the original equation and the displayed set and verifies every
candidate, interval and endpoint.

### Univariate complex polynomial solution sets

```latex
\{z\in\mathbb{C}\mid z^{2}+1=0\}
\{w\in\mathbb{C}\mid w^{3}=1\}
\{w\in\mathbb{C}\mid (1+\mathrm{i})w=2\}
\{z\in\mathbb{C}\mid (z^{2}+1)^{3}=0\}
```

The binder names a single complex variable. Both sides must be polynomials
with Gaussian rational coefficients $a+bi$, where $a,b\in\mathbb{Q}$.
Write the imaginary unit as `i` or `\mathrm{i}`. The bare letter `i` is
reserved in these requests. A defined constant denominator is allowed.
A variable denominator with a zero in the plane stays outside this
method even when the fraction cancels. Functions of the variable such
as its modulus or conjugate, and comparisons other than equality, are
outside this polynomial method.

An identically zero difference gives `\mathbb{C}`. A nonzero constant
gives `\varnothing`. For positive degree the answer lists each distinct
root once. An entry `\operatorname{RootDisc}_{(c,r)}P(x)` denotes the
unique root of the written polynomial in the open complex disc with
center `c` and radius `r`. A `Root` entry with real bounds denotes the
unique real root in the indicated open interval. Exact Gaussian rational
roots can be written directly. The `complex-polynomial-solutions`
certificate rereads the source and the whole answer, checks the root
regions and multiplicities, and checks that their total is the degree
of the polynomial difference. An incomplete isolation yields
`NOT PROVED`.

### Plane polynomial systems over the reals and integers

```latex
\{(x,y)\in\mathbb{R}^2\mid x+y=5\land xy=6\}
\{(x,y)\in\mathbb{R}^2\mid x+y=5\land xy=6\land x=2\}
\{(u,v)\in\mathbb{R}\times\mathbb{R}\mid u-v=0\land(u^2-2)^3=0\}
```

A finite conjunction of total rational-coefficient polynomial equations in two
explicitly bound real coordinates is normalized first. A nonconstant affine
equation parametrizes its line bijectively by one coordinate. Substituting into
every equation produces univariate polynomials; their exact monic gcd describes
the intersection completely. A constant nonzero gcd gives the empty set; zero
gives the whole line, displayed with a bound real parameter. Otherwise the engine computes every real root of the gcd, using compact
quadratic expressions or certified isolating intervals. Repeated factors
produce one point per distinct root. Every additional conjunct affects the
gcd. The checker repeats substitution, verifies coverage, and reads back both
coordinates of every point. A nonlinear equation $D(t)y=N(t)$ with coprime rational polynomials gives a rational parametrization. The other equations produce a univariate gcd after clearing denominators. The engine isolates its real roots, removes poles and evaluates the other coordinate in each root field. Either coordinate may serve as the parameter.

If all substituted equations vanish identically, the solution is the whole
rational graph. For example, \(\{(x,y)\in\mathbb{R}^2\mid xy=1\}\) returns the
graph of \(1/x\) with \(x\ne0\). The answer binds the parameter over the reals
and gives the nonzero condition for any nonconstant denominator. Coprimality
of numerator and denominator excludes a vertical fiber at a pole. The
`polynomial-plane-system` version 8 checker reconstructs both polynomials,
verifies the substituted identities and reads the coordinates and the entire
parameter domain back from the answer. A nonzero substituted gcd still uses
the finite graph path in version 4.

A nonconstant common factor $G$ of $D$ and $N$ introduces a separate branch.
On $D(x)\ne0$ the engine uses the reduced quotient $(N/G)/(D/G)$, while keeping
the original $D(x)\ne0$ guard. Where $D=0$ and $G\ne0$, the graph equation has
no solution. At every real zero of $G$, the engine specializes the remaining
original equations and returns the resulting points or whole line. The final
set is the union of the regular and exceptional branches. For example,
the solution of $xy=0$ consists of the line $x=0$ and the regular part of
$y=0$ with $x\ne0$.

The independent checker for version 9 recomputes the original denominator and
common factor, checks the complete real-root lists and verifies every fiber
and its displayed coordinates. A rational exceptional coordinate allows
direct substitution. For an isolated algebraic coordinate, this method
requires each specialized equation to vanish identically or to become a
monic rational polynomial after division by its nonzero leading coefficient.
The checker verifies every coefficient identity at the isolated root. An
exceptional fiber outside this fragment leaves the request undecided.
Original variable divisor obligations also remain outside the method.

Without an affine or coprime rational graph equation, a rational linear
combination of the equations can eliminate one coordinate. The combination
must give a nonzero polynomial in the other coordinate, with all its real
roots available as exact rationals. The solver specializes every original
equation at each of those roots. A fiber contributes a whole line if all its
specializations are zero, no point if their gcd is a nonzero constant or
has no real roots, and one point per distinct real root otherwise. The
reported set can therefore combine exact points, including isolated algebraic
coordinates, with whole lines. For example:

```latex
\{(x,y)\in\mathbb{R}^2\mid x^2+y^2=5\land x^2-y^2=3\}
\{(x,y)\in\mathbb{R}^2\mid y(y-1)=0\land xy^2=0\}
```

The checker reads the original request, verifies the projection combination
coefficient by coefficient, checks complete coverage of the projection roots
and verifies the gcd and root coverage in every fiber. It parses the complete
union in the displayed answer. The format is `polynomial-plane-system`
version 7. Equations with original variable divisor obligations do not
enter this method. If neither candidate projection yields all its real
roots in rational form, this method leaves the request undecided.

Over $\mathbb Z^2$, any definite quadratic equation bounds the solution set of a polynomial conjunction. The engine completes the square and tests the lattice points inside its bounding rectangle. The checker derives the discriminant of the fibers and verifies the entire list independently.

A single normalized equation $u^2-Dv^2=\pm1$ with nonnegative integral $D$ is
also supported. Either coordinate can serve as $u$, and global nonzero
rational scaling preserves the solution set. For positive nonsquare $D$,
norm one uses all integer powers of the least norm-one unit above one and
both overall signs. A norm-minus-one request uses the least unit above one
among both norms. When it has norm minus one, precisely the odd integer
powers, with both overall signs, describe the full solution set. When its
norm is one, the set is empty. The certificate identifies the candidate by
its integral coordinates, and the checker verifies minimality from the
finite prefix of continued-fraction convergents. An obstruction can instead
give a divisor of $D$ for which $-1$ is absent from the square residues.

For square $D>0$, the integral factors $u-\sqrt{D}v$ and $u+\sqrt{D}v$ must
both lie in $\{-1,1\}$. This gives $v=0,\ u=\pm1$ for norm one and
$u=0,\ \sqrt{D}v=\pm1$ for norm minus one. For $D=0$, norm one leaves $v$
free with $u=\pm1$, and norm minus one gives the empty set. Versions 5 and 6
of the `polynomial-plane-system` certificate cover these quadratic norm
requests. The checker reads the original equality and the entire displayed
solution set, including the sign and integer index domains.

A `polynomial-plane-system` certificate can be bound to the caller's exact
LaTeX source and complete displayed set with `checker --expect SOURCE RESULT FILE`.
The checker verifies every point or the entire parametrization against the
original equations and declared domains before comparing the source and result.

For a single bilinear equation over $\mathbb Z^2$, the engine can complete the
product whenever division by the nonzero mixed coefficient gives integral
translations. The resulting equation is $(x+a)(y+b)=N$. A noninteger $N$ gives
the empty set and $N=0$ gives the union of the two translated integer axes. For
a nonzero integer $N$ with $|N|\le 2^{63}-1$, certified prime factorization
generates all positive and negative divisors. The first translated coordinate
is the divisor and the second is $N$ divided by it. The standalone
`integer-product-set` certificate verifies the original equation and the
complete answer. For a finite set it checks every point, strict ordering by
first coordinate and the count $2\prod (e+1)$ for the verified prime
exponents $e$.

The same request can use any single polynomial equality whose exact
difference of sides has the form $c(F(x)G(y)-N)$ for $c\ne0$ and two
nonconstant integer-coefficient polynomials. Factored and expanded forms
are accepted. For example:

```latex
\{(x,y)\in\mathbb{Z}^2\mid (x^2-1)(y^2-4)=15\}
\{(x,y)\in\mathbb{Z}^2\mid (x^2-1)(y^3-y)=0\}
```

Version 2 of `integer-product-set` verifies the polynomial identity
against the original source. For each signed divisor $d$ of a nonzero
integer $N$ in the same factorization range, it verifies the complete real
Sturm spectra of $F-d$ and $G-N/d$. Open isolating intervals of width at
most one leave at most one integer to test exactly. The Cartesian products
of the integer roots are the complete finite set. For $N=0$, each integer
root of one factor gives a line with the other coordinate free over
$\mathbb Z$. Division by a variable and nonseparable polynomials stay
outside this rule. A noninteger $N$ gives no solutions.

### Affine absolute-value solution sets

A real solution request containing a rational affine combination of any finite
number of absolute values with affine rational arguments uses an exact dynamic
breakpoint partition. For example:

```latex
\{x\in\mathbb{R}\mid |x|+|x-1|+|x-2|+|x-3|+|x-4|\le7\}
```

returns `[1,3]`. The argument zeros divide the real line into cells on which the
comparison is affine. Its possible local zero refines each cell. The method
checks every open cell and every boundary point, then writes a canonical union
of rational intervals and points. Strict inequalities keep their open endpoints.
No fixed absolute-value count or `2^k` sign table is used. Work, allocation and
physical exact-number resources remain explicit limits. The `affine-absolute`
certificate binds the original request and the displayed union; its checker
rebuilds the whole partition and parses every endpoint. Parentheses may wrap
the entire comparison, including nested `\left(...\right)` groups, or only
an arithmetic member. The independent reader distinguishes those scopes and
requires every delimiter and the complete original request; extra conditions
cannot be discarded as grouping. Non-affine arguments,
nonconstant divisors and nested absolute-value arguments fall back to other
methods; they never receive an approximate complete solution set.

Every positive answer carries a `polynomial-dynamic` or
`polynomial-multivariate`, version 1 certificate. Existing
`polynomial-operations` certificates remain accepted for compatibility.
It contains the complete original request, the displayed answer and, for gcd,
Bezout and simplification, two exact coefficient witnesses. The independent
checker rereads both texts, checks the original divisors, verifies all coefficient
identities and, for factorization, verifies irreducibility. Bezout identities are
checked through their full convolution degree, including leading terms that
cancel. The checker refuses a rewritten answer that silently drops a hole or
introduces a new excluded point.

## Exact arithmetic foundations

Closed rational expressions may be submitted directly, without inventing
an equality, or as `\operatorname{value}_{\mathbb{Q}}(expression)` and
`\operatorname{value}_{\mathbb{R}}(expression)`. For example,
`\frac34+\frac56`, `\gcd(84,30)` and `10!` return `SOLVED` with the exact
values `\frac{19}{12}`, `6` and `3628800`. The arithmetic adapter accepts
only complete scalar expressions without free variables; polynomial,
matrix and radical requests remain with their corresponding methods.
Every rational value delivered by this adapter has an independently accepted `induction`
certificate for the equality between the parsed arithmetic expression and
the displayed rational number, including `defined`. This certificate
certifies that semantic equality; it does not bind the original request's
LaTeX bytes or the optional `value` wrapper. Undefined operands cannot be
removed by multiplying by zero or taking a zeroth power. Regression group
`arithmetic/test_closed_values` checks exact output, certificates, domains
and dispatch to other methods.

Arithmetic expressions now share the multiprecision rational representation
with their independently checked certificates. GCD and LCM accept signed
integer constants beyond machine word size. They are nonnegative,
`gcd(0,0)=0`, and `lcm(a,0)=0`. A certificate supplies integer coefficients
`bezout a b u v`; the checker establishes that `|u*a+v*b|` divides both
arguments, using its own arithmetic. A missing, malformed or incorrect
witness is never accepted.

```latex
\gcd(10^{40},3\cdot10^{40})=10^{40}
\operatorname{lcm}(2^{80},3\cdot2^{70})=3\cdot2^{80}
(-10^{80}-3)\bmod10^{40}=10^{40}-3
\lfloor-10^{80}-\frac23\rfloor=-10^{80}-1
```

For exact rational arguments, the following operators are available:

| Input | Meaning |
| --- | --- |
| `\lfloor x\rfloor`, `\operatorname{floor}(x)` | Greatest integer at most `x` |
| `\lceil x\rceil`, `\operatorname{ceil}(x)` | Least integer at least `x` |
| `\operatorname{frac}(x)` | `x-floor(x)`, always in `[0,1)` |
| `\min(a,b,...)`, `\operatorname{min}(a,b,...)` | Minimum of one or more arguments |
| `\max(a,b,...)`, `\operatorname{max}(a,b,...)` | Maximum of one or more arguments |
| `\operatorname{sgn}(x)` | `-1`, `0`, or `1` according to the sign |
| `\operatorname{round}(x,p)` | Round to `p` decimal places, ties away from zero |

`round(x)` uses `p=0`; `p` must be a written integer that fits the
reader's integer index. There is no separate bound on the number of
decimal places or on minimum/maximum arity: supplied work and available
representation determine which computations complete. Negative `p` rounds
to tens, hundreds, and so forth. For example,
`round(-1.25,1)=-1.3` and `round(150,-2)=200`. These are exact operations.
The notation does not infer a tie rule from the host C library or binary
floating point. Every supplied argument must be defined, even when it
cannot change the selected minimum or maximum.

For comparisons of rational affine floor expressions over one real
variable, `floor-cells` version 2 records a period and its interior
rational cuts. At each cut the checker evaluates the point separately
from its adjacent open intervals. The endpoints zero and the period are
implicit. The checker verifies each floor's change under translation and
the signs for every integer shift. The integer-residue format remains
`floor-cells` version 1.

An existential integer can be eliminated from a conjunction of rational
affine bounds under one universal real or integer parameter. For example,
`\forall x \in \mathbb{R}\ \exists n \in \mathbb{Z}\ (3n > 2x-1/3 \land 3n \le 2x+8/3)`
has an integer at every real `x`. The closed lower and upper endpoints
round to a ceiling and a floor. Strict endpoints use the next or previous
integer. An equality supplies both bounds, and a comparison independent
of the integer remains a condition on the parameter. Each resulting lower
bound must be at most each upper bound. An interval unbounded on one side
always admits an integer if the independent conditions hold.

`floor-cells` version 3 binds this projection to the two original domains
and affine comparisons. The checker derives the bounds from the source
and checks the real partition or integer residues. To refute the claim,
the certificate instead gives a parameter value for which no integer can
satisfy the source.

For an unrestricted integer parameter and parallel lower and upper
bounds, `floor-cells` version 4 checks coverage by congruence. If the
common slope is the reduced fraction `p/d`, the interval for
`d*n-p*x` must contain at least `d` consecutive integers, after
applying the original endpoint inclusions. This covers every residue
of `-p*x` modulo `d` without enumerating the period, even when it
exceeds a machine integer. The checker derives the endpoints and
verifies the guards directly from the source. Bounds of different slopes
cross, so a parameter beyond their crossing on the infeasible side refutes
the universal statement. A refutation supplies an integer parameter and
checks the rounded bounds or guards there.
Version 4 has no `period`, `grid`, or `cuts` fields.

For `\forall x\in\mathbb{Z}\ (a x+b\equiv c\pmod{m}\implies
\exists n\in\mathbb{Z}\ (\ldots))`, the projection also accepts a
positive constant integer modulus and an affine integer congruence.
Divisibility notation `m\mid(a x+b-c)` expresses the same guard.
If the guard is satisfiable, the parameter ranges over an exact class
`r + (m/g)t`, with `g=\gcd(a,m)` and integer `t`. Otherwise the guard
has no satisfying parameter. `floor-cells` version 5 verifies the class
from the original guard, then checks the affine endpoint coverage on
the entire class. A refutation supplies a parameter in the original
class where the consequent fails. The `class` line records either
the canonical representative and step or `empty`.

Comparisons with variable divisors, nonlinear terms, or a disequality
depending on the eliminated integer are outside this fragment.

Decimal periods contain one or more digits. Leading zeros are significant:
`0.\overline{09}=1/11`, `12.00\overline{45}=12+1/220`, and
`0.\overline{9}=1`. Empty periods, symbolic periods and ambiguous adjacent
numeric literals are rejected. For `I.A\overline{B}`, let `m` and `n` be the
numbers of digits in `A` and `B`. Its exact value is
`I + A/10^m + B/(10^m (10^n-1))`. The minus sign applies to the whole literal.
Spacing before the period preserves its meaning. Use an explicit product
to multiply a decimal by a conjugate, as in `0.5\cdot\overline{1+2i}`.
The exact algebraic reader uses these literals in arithmetic and rational
multiples of pi. Each calculation is subject to the input, working memory
and computation budgets.

Exact power values use budgeted repeated squaring. A closed comparison of
integer powers can also use their signs, the parity of the exponents and
monotonicity in the positive bases and exponents. For example,
`2^{1000000000}>0` and `(\frac{2}{3})^{1000000001}=(\frac{3}{2})^{-1000000001}`
have short certificates. The checker reads both powers and their relation
from the original statement. If base and exponent comparisons give
opposite directions, a `by-common-exponent` certificate gives an integer
divisor greater than one. The checker verifies both exponent divisions,
compares the reduced powers exactly and accounts for signs and
reciprocals. For example, `4^{1000000000}=2^{2000000000}` reduces to
`4=2^2`. When that reduction leaves large powers to compare, `by-logarithms`
certifies a strict order by separating interval enclosures of the scaled
logarithms. Overlapping bounds give no order. An equality can be refuted
by a strict order, and it can be proved by an exact power comparison.
Requests for the full digits require enough work and memory to construct
the result. The existing
empty-product convention `a^0=1`, including `0^0=1`, is retained; negative
powers of zero are undefined. A modular power with an integer base,
nonnegative integer exponent and nonzero integer modulus reduces after
every multiplication. For example, `2^{1000000}\bmod7=2` does not construct
the million-bit power. Negative moduli use a nonnegative remainder below
the modulus's absolute value. Closed `\bmod` comparisons can carry a
`by-modular-evaluation` proof. The checker rereads the full comparison and
checks the integer operands, the reduced power or remainder and its
order. Existing total integer-operation conventions
`a div 0=0` and `a mod 0=a` are unchanged; ordinary fractional division by
zero remains undefined.

A finite sum whose upper bound is below its lower bound,
`\sum_{k=a}^{b}` with `b < a`, is the empty sum `0`, and the product is `1`:
the empty-range convention, fixed by the owner on 10 December 2026, also when
`b < a - 1` (Karr's convention, `\sum_{k=a}^{b} = -\sum_{k=b+1}^{a-1}`, is not
used). So `\sum_{k=5}^{1} k = 0` and `\prod_{k=5}^{1} k = 1` are proved, and
`\sum_{k=5}^{1} k = -9` is false. A sum with a symbolic upper bound
`a n + c` has the relation `S(n + 1) = S(n) + `(the new terms) only from the
`n` where `a n + c \ge` the lower bound minus one: an induction starts its step
there and checks the values before one by one, with the empty sums (11a-1 of
`main.c`). Named functions keep their own domains: the factorial `n!` is
defined for `n \ge 0` and the harmonic number `H_{n}` for `n \ge 0` (with
`H_{0} = 0`, the exactly empty sum, as before), so `(-1)!` and `H_{-3}` have no
value and no statement about them is proved.
Factorials have their own domain check: the factorial of a negative
integer is undefined. Double
factorials accept integer indices from `-1` upwards, with `(-1)!!=0!!=1`.
Their `doublefact` certificates are checked independently. Balanced
multiplication reduces intermediate work for large factorial identities
such as `500!=500\cdot499!`, without raising the numeric capacity.

Regression coverage is in `arithmetic/test_foundations` and
`checker/test_arithmetic_foundations`: successful public syntax, false
claims, undefined arguments, malformed periods, and altered or missing
Bézout witnesses. Checker syntax adds unary `(floor expression)`, `(doublefact expression)`,
and binary `(min a b)` and `(max a b)`. The other new surface operators
expand to existing arithmetic, floor and absolute-value nodes.


### General and affine absolute-value comparisons

The older general sign-table path accepts up to four distinct
absolute values per comparison, including nested absolute values. All
sixteen sign choices are checked; original denominator exclusions remain
in force. For example, `|x-1|+|x-2|+|x-3|+|x-4|=6` has exactly the real
solutions `1` and `4`. A fifth distinct absolute value exceeds this
method's explicit capacity; it is not truncated or silently discarded.
The newer affine-partition method (chapter 232) separately handles an
arbitrary finite sum of rational multiples of affine absolute terms. It
constructs every source-derived breakpoint and interval under the supplied
work budget, so a fifth affine term is not a boundary of that family.

The partition includes all formal sign branches even for a constant absolute
value. For example, the artificial branch `|1|=-1` can introduce a partition
point required by the certificate's coverage check; only the branch matching
the actual argument sign contributes to the answer. Thus
`|1|x+|x-3|=x+|x-3|` is certified on the entire real line without discarding a
candidate certificate or omitting any original denominator exclusion.


### Certification boundary for new solution sets

New rational solution requests and quantifier-free periodic integer
solution requests return `SOLVED` only with an accepted independent
certificate covering the complete written set. An unreadable endpoint,
a formula outside the certificate grammar or an exhausted verification
budget leaves `NOT PROVED` with the reason and no claimed solution.
For example, the degree-17 residue complement and rational inequalities
with unnamed cubic endpoints remain beyond this certification boundary.
Existing certified rational and integer solution families are unchanged.

## Closed exact algebraic values (chapter 198; checker 201)

Closed expressions with radicals can now return independently certified
equalities, inequalities, membership in `\mathbb{Q}`, `\mathbb{R}` or
`\mathbb{C}`, and exact values. Examples are
`\sqrt{3+2\sqrt{2}}=1+\sqrt{2}`,
`\sqrt[3]{26+15\sqrt{3}}=2+\sqrt{3}` and
`\sqrt{2}+\sqrt{3}\notin\mathbb{Q}`. All numbers are exact rationals in a
multiquadratic field; no floating-point comparison is used to prove an
identity or irrationality.

Use `\operatorname{AlgebraicValue}_{\mathbb{R}}(expression)` for an exact
real value. The existing `\operatorname{value}` notation also accepts this
closed algebraic family. `\mathrm{i}` is the explicit imaginary unit;
bare `i` retains the existing closed complex-identity convention. Complex
division, integer powers, `\overline{expression}`, `|expression|`, and
`\operatorname{Re}`, `\operatorname{Im}`, `\operatorname{conj}` are supported.
For example, `|3+4\mathrm{i}|=5` has a checked certificate.
The field annotation constrains the final value; explicitly written complex
intermediate values are allowed when the final value belongs to that field.

An unannotated even radical is real and requires a nonnegative argument.
Within `\operatorname{value}_{\mathbb{C}}(...)`, a square root uses the
principal complex branch: its real part is positive, or its real part is
zero and its imaginary part is nonnegative. Thus
`\operatorname{value}_{\mathbb{C}}(\sqrt{-4})=2\mathrm{i}` is certified.
Odd radicals retain their real-root meaning; general complex roots of
higher index are outside this method. Fractional powers of negative bases
keep the existing convention; write `\sqrt[3]{-8}`, not `(-8)^{1/3}`, when
the real odd root is intended.

Floor, ceiling, fractional part, binary `min` and `max`, and `sgn` accept
representable real algebraic arguments. Their order tests are exact.
When both operands evaluate to integers, the product-level operators
`\operatorname{div}` and `\bmod` use the Euclidean quotient and
nonnegative remainder. At divisor zero they give zero and the dividend,
respectively. Parenthesize a negative divisor. A leading minus applies
to the whole product, so `-\lfloor\sqrt{101}\rfloor\bmod3` gives
`-1` and `(-\lfloor\sqrt{101}\rfloor)\bmod3` gives `2`.
Every operand is evaluated before cancellation or a zero power; divisions
by zero remain undefined. As in the existing integer-power convention,
the zeroth power of a defined base is one, including `0^0`.

This method has explicit resource and representation limits: six
independent positive rational square classes, 128 source radical
witnesses, root indices 1 through 32 and bounded expression depth.
Square-root denesting is implemented for rational and quadratic radicands;
cubic denesting is implemented when the quadratic-field norm and trace
give rational candidates within the existing rational-root search budget.
Not every algebraic number belongs to this family. A missing witness is
not a proof of nonexistence: other methods may decide the statement, or
the result remains unsupported or not proved. Universal formulas with
free real variables are handled by the existing symbolic methods.

The `exact-algebraic` certificate contains the complete source, a rational
square-class basis, one value for every source radical, and the complete
written answer. The standalone checker proves independence of the basis,
checks every defining power identity and branch, evaluates the source
with its own arithmetic, and reads the answer back. It does not repeat
the engine's denesting search.


### Isolated real algebraic fields (chapter 251)

When a real radical is outside the earlier multiquadratic representation,
Quaerens can construct an isolated generator `alpha` satisfying an exact
polynomial `P(alpha)=0`. A rational isolating interval selects the real
embedding. The defining polynomial need not be irreducible: zero tests use
polynomial GCDs and Sturm isolation in that embedding, and denominators are
checked there before simplification.

The general generator constructions currently cover a rational radical
and affine towers of such radicals. If `t^m=a+b*u` and `Q(u)=0`, the new
relation is `Q((t^m-a)/b)=0`. Other rational radicals that are scaled powers
of that generator can join the same calculation. Arithmetic, integer
powers, comparisons and closed exact-value requests then compose in
`Q(alpha)`. Examples include

```latex
\sqrt[3]{2}\notin\mathbb{Q}
\frac{1}{1+\sqrt[3]{2}}=\frac{1-\sqrt[3]{2}+\sqrt[3]{4}}{3}
\operatorname{value}_{\mathbb{R}}(\sqrt{2+\sqrt{2}})
```

The answer can use an exact `Root` definition and a rational function of
that root. It is not a decimal approximation. Pure rational-radical
membership in `Q` is decided by the exact perfect-power criterion for the
reduced numerator and denominator. Failure to find a representation for
a general mixed radical is never used to conclude irrationality.

There is no new fixed maximum mathematical degree, root index, root count
or bisection count in this method. Storage grows from the input; machine
index representability, available memory, the native stack and the common
work budget remain resources. A larger budget permits more exact search.
This does not make the generator constructor a complete algorithm for
arbitrary algebraic composita: independent radical extensions not reached
by these constructions can remain unknown.

The `radical-field` certificate binds the complete source, defining
polynomial, real embedding, every radical witness and the complete printed
answer. Its independent checker parses the source separately and verifies
`r^m=a`, the nonnegative branch of even roots, all original divisions,
field annotations and the claimed comparison. It only checks the submitted
isolating interval; it does not search for a suitable one.

### Exact trigonometric values and rational logarithm compositions

Closed `sin`, `cos`, `tan` and `cot` requests accept an explicitly grouped
argument, for example `\sin(\pi/12)`. Rational arithmetic in an angle is
normalized as `a+b*pi` without approximating `pi`. Multiples of `pi/2` or
`pi/3`, their repeated half-angles and integer multiples are evaluated by
positive half-angle roots and De Moivre's formula whenever the resulting
radicals are representable in the available algebraic field. The checked
root witnesses include these intermediate half-angle calculations. This
supports a family of angle identities and value requests, rather than a
lookup for individual exercises. A tangent or cotangent at a pole remains
undefined. General cyclotomic-field construction is not claimed.

Closed `ln` and `log` expressions can compose into rational values. The
checker first verifies positive logarithm arguments and nonzero divisors.
A nonzero rational linear combination of logarithms of distinct primes
cannot vanish, by unique prime factorization after clearing denominators
and exponentiating. This rule certifies denominators such as `ln(4)` or
`ln(2/3)` without presuming algebraic independence of logarithms. It applies
only to the justified linear combination, not arbitrary polynomials in
logarithms. Examples include `log_4(8)=3/2` and
`ln(4/9)/ln(2/3)=2`; a base of one or a nonpositive argument is rejected.

## Exact numerical calculus (chapter 196; checker 151)

These operators solve numerical-method exercises with exact rational data and
polynomial functions. Every request has the explicit subscript `\mathbb{Q}`.
The subscript declares exact execution: it does not simulate binary floating
point or assign uncertainty to input measurements. The independent certificate
contains the complete original request and the complete written answer.

### Interpolation and Hermite conditions

```latex
\operatorname{Interpolate}_{\mathbb{Q}}(x,((0,1),(1,3),(2,9)))
\operatorname{HermiteInterpolate}_{\mathbb{Q}}(x,((0,0,1),(0,1,2),(1,0,4),(1,1,6)))
```

`Interpolate(x,((x_0,y_0),...))` returns the unique polynomial of degree less
than the number of nodes with the prescribed values. Nodes must be distinct.
`HermiteInterpolate` uses triples `(node, derivative_order, derivative_value)`.
All conditions for a node form one consecutive group, with derivative orders
`0,1,...` and no gaps. Different groups have distinct nodes. Values are actual
derivatives, without division by a factorial. The two examples return
`2x^2+1` and `2x^3-x^2+2x+1` respectively.

Uniqueness is certified from the degree bound and all original value/derivative
conditions. It is not inferred from agreement on an unrelated sample grid.
There must be at least one condition and at most 40 conditions in this version.

### Root brackets and prescribed root iterations

```latex
\operatorname{Bisection}_{\mathbb{Q}}(x\mapsto x^{2}-2,1,2,\frac{1}{100},16)
\operatorname{NewtonSteps}_{\mathbb{Q}}(x\mapsto x^{2}-2,1,3)
\operatorname{SecantSteps}_{\mathbb{Q}}(x\mapsto x^{2}-2,1,2,2)
```

`Bisection(x\mapsto p,a,b,tolerance,max_steps)` requires `a<=b`, a positive
absolute tolerance, and opposite endpoint signs or an exact endpoint root.
It returns the closed interval `[L,U]`. The midpoint approximates at least one
root with absolute error at most `(U-L)/2`. The method stops as soon as this
bound meets the tolerance, or an exact root is found. An exact endpoint root
is returned first, choosing the left endpoint when both are roots. If the
iteration limit is reached before the tolerance is met, the verdict is
`NOT PROVED`; the certificate still verifies the partial interval and its
incomplete status. A bracket is an existence certificate and does not assert
root uniqueness or identify all roots. In particular, an even-multiplicity
root without a sign change may require another method.

`NewtonSteps(x\mapsto p,x_0,n)` returns `(x_0,...,x_n)` and
`SecantSteps(x\mapsto p,x_0,x_1,n)` returns `(x_0,x_1,...,x_{n+1})`.
Every requested step must have a nonzero divisor. The certificate proves the
finite recurrence, including all initial values and the exact iteration
count. It makes no claim that the sequence converges or that its final value
is a root. A zero iteration count requests the initial tuple only.

### Composite quadrature and its absolute error

```latex
\operatorname{CompositeTrapezoid}_{\mathbb{Q}}(x\mapsto x^{2},0,1,2)
\operatorname{CompositeMidpoint}_{\mathbb{Q}}(x\mapsto x^{2},0,1,2)
\operatorname{CompositeSimpson}_{\mathbb{Q}}(x\mapsto x^{4},0,1,2)
```

Arguments are `(function,a,b,panels)`. The panels have equal signed width
`h=(b-a)/panels`. The panel count is positive and is even for Simpson's rule.
Reversed integration endpoints preserve the integral's sign. Each answer is
`\operatorname{Approximation}(A,E)`, where `A` is the specified composite rule
and `E` is the **exact absolute difference** between `A` and the integral of
the original polynomial. The examples return `(3/8,1/24)`, `(5/16,1/48)` and
`(5/24,1/120)` inside `Approximation`. Exact termwise integration and an
independent panel sum validate both components; zero residual is not inferred
from numerical closeness. This certifies the truncation error for the supplied
polynomial, not measurement error or floating-point rounding error.

### Arbitrary finite-difference stencils

```latex
\operatorname{FiniteDifference}_{\mathbb{Q}}(x\mapsto x^{3},1,\frac{1}{10},1,(-1,1))
\operatorname{FiniteDifference}_{\mathbb{Q}}(x\mapsto x^{2},2,\frac{1}{3},1,(-2,0,3))
```

Arguments are `(function,x_0,h,m,(s_0,...,s_{N-1}))`. The step `h` is nonzero,
the rational offsets are distinct, and `0<=m<N<=40`. The method differentiates
the unique interpolating polynomial through the samples at `x_0+h*s_i`.
The answer is `Approximation(A,E)`: `A` approximates the `m`th derivative at
`x_0`, and `E` is its exact absolute error for the supplied polynomial.
Negative steps and asymmetric or nonuniform stencils are supported. The
first example gives `Approximation(301/100,1/100)`; the second gives
`Approximation(4,0)`.

The certificate includes the stencil weights. The checker verifies every
centered monomial moment up to degree `N-1`, then recomputes the weighted
samples and the original polynomial's derivative. Consequently, a wrong
weight cannot pass merely because it happens to give the right answer on one
function.

### Supported domain and resource limits

The function is written `x\mapsto p(x)`, with a single bound letter and a
rational polynomial of degree at most 39. Integer powers, sums, products and
nonzero constant divisors are allowed. A variable denominator is rejected,
including a removable-looking expression such as `x/x`; continuity is not
assumed across an undefined point. Free coefficients, transcendental functions
and unspecified uncertainty are outside this frontend. Root iteration and
quadrature counts are at most 512, in addition to the engine's exact-arithmetic,
text and work budgets. Exhausting a budget never proves an answer. These
operators do not add validated general ODE/PDE integration, adaptive
transcendental quadrature, or a convergence theorem for Newton or secants.

Regression groups are `numerical_calculus/test_numerical_calculus` and
`checker/test_numerical_calculus_certificates`. They include exact errors,
nonuniform stencils, higher derivatives, incomplete bisection, invalid data,
zero divisors, altered source functions, altered answers and forged weights.

### Weighted-square positivity (18p-28b-1)

The bounded polynomial positivity search now tries `p T^2 <= 0` and `-p q T^2 <= 0` for original nonpositive rows `p,q` and real linear squares `T^2`, up to total degree four. These derived rows are never strict. The independent checker reconstructs each product from its original premises and verifies the nonnegative combination. This includes some convexity inequalities, not a decision procedure for arbitrary convex functions.

### Exact convex quadratic programming (chapter 151g; checker 138d)

`\operatorname{ConvexQP}_{\mathbb{R}}(H,c,G,h)` minimizes
`x^T H x/2 + c^T x` subject to `Gx <= h`, with finite exact rational
coordinate matrices, `H` symmetric positive semidefinite, `c` and `h`
columns. `H=0` is a linear program. Encode equality constraints as two
opposite inequalities; unconstrained problems use `G=0_{0\times n}` and
`h=0_{0\times 1}`.

- `Optimal(x,lambda,v)` certifies one global minimizer, a nonnegative KKT
  multiplier and the exact minimum value. It does not claim the entire
  argmin set or uniqueness.
- `Infeasible(lambda)` certifies `lambda>=0`, `G^T lambda=0`,
  `h^T lambda=-1`.
- `Unbounded(x,d)` certifies a feasible point and a ray with `Hd=0`,
  `Gd<=0`, `c^T d=-1`.

The producer uses the existing exact phase-I simplex on free/slack
variables. For LP it searches directly for a feasible primal-dual pair
with zero duality gap: `Gx+s=h`, `G^T lambda=-c`,
`c^T x+h^T lambda=0`, with `s,lambda>=0`. No active-set enumeration
is needed. For a nonzero Hessian, the active-set search enumerates the
supports of KKT multipliers of size at most `min(n,m)`. This suffices
because a conic combination of active row normals in `R^n` can be
represented using at most `n` of them. The old 12-inequality bitmask
and 128-variable restriction are removed. Dense simplex table capacity,
work (including every pivot), memory, arithmetic and text budgets still
apply. The quadratic search can still be combinatorial; this is not a
large-scale interior-point implementation. The independent certificate
contains a verified Hessian congruence, original typed matrix expressions,
and the primal/dual or alternative witness. The checker verifies the
identities and rereads the full answer, without repeating the search.
The graph exports the objective, constraints, congruence and witnesses.
A failed search is unresolved, not infeasible. This is not a general
nonlinear, conic or semidefinite program solver.


### Exact linear matrix equations (chapter 152; checker 139)

```latex
\operatorname{MatrixEquation}_{\mathbb{R}}(C,A_1,B_1,\ldots,A_k,B_k)
\operatorname{Sylvester}_{\mathbb{Q}}(A,B,C)
\operatorname{Lyapunov}_{\mathbb{C}}(A,C)
\operatorname{Stein}_{\mathbb{R}}(A,C)
```

The first spelling denotes `sum_i A_i X B_i=C` with the products written
as consecutive actual matrix arguments, not symbolic ellipses. Their
shapes must agree on the same positive dimensions for the unknown `X`.
The other operators denote `AX+XB=C`, `AX+XA*=C`, and `AXA*-X=C`,
respectively. The field is `Q`, `R`, or `C`, with supported exact rational
or Gaussian-rational coordinates and typed matrix expressions.

`AffineMatrix(X,V)` certifies the entire solution set
`X+reshape(Vz)` for arbitrary column `z` in the declared field, using
row-major reshaping. The checker rebuilds the vectorized coefficient
matrix `L` from the source, checks the particular solution and kernel
identities `LV=0`, `TV=I`, `GL+VT=I`. This proves completeness and column
independence, including zero nullity. `Inconsistent(y)` certifies `yL=0`
and `y vec(C) != 0`. Both are valid solved requests, not claims about a
preselected answer. Incompatible dimensions and exhausted budgets remain
unresolved. The graph exports the original typed arguments, the complete
linearized operator and the witnesses. The producer uses dense
vectorization, not a large-scale Schur-based Sylvester solver.


### Additional exact Krylov solvers (chapter 149i-7/8)

```latex
\operatorname{MINRES}_{\mathbb{R}}(A,b,x_0,k,\mathrm{exact})
\operatorname{BiCGSTAB}_{\mathbb{Q}}(A,b,x_0,k,\mathrm{exact})
\operatorname{LSQR}_{\mathbb{R}}(A,b,x_0,k,\mathrm{exact})
\operatorname{LSMR}_{\mathbb{R}}(A,b,x_0,k,\mathrm{exact})
```

The supported fields are Q and R with finite exact rational entries and
compatible typed coordinate columns. MINRES requires a symmetric square
matrix, not positive definiteness; BiCGSTAB needs a square matrix. LSQR
and LSMR accept rectangular and rank-deficient matrices. With `r0=b-Ax0`,
MINRES minimizes the data residual on `x0+K_j(A,r0)`. LSQR minimizes the
data residual on `x0+K_j(A^T A,A^T r0)`, and LSMR minimizes the normal
residual on that same affine subspace. The producer uses exact Lanczos
bases and exact projected normal equations. The checker verifies the
basis, the affine iterate and projected residual orthogonality using its
own matrix arithmetic. These are exact projection characterizations, not
floating-point short-recurrence implementations; there is no numerical
stability, scalability, memory-complexity or tolerance claim.

BiCGSTAB uses its own exact recurrence with fixed shadow residual `r0`.
The checker independently replays each completed step, including early
half-step convergence and zero-denominator breakdown. The result
`Method(j,x_j,status)` reports an exact iterate. For the projection methods,
`converged` means zero objective residual, `invariant` means the Krylov
space is exhausted with nonzero objective residual (including least-squares
optima), and `limit` means the supplied step limit. For LSMR the objective
residual is `A^T(b-Ax_j)`, not the original data residual. BiCGSTAB reports
`breakdown` at the last completed iterate, never as proof of inconsistency.
The existing exact GMRES contracts remain unchanged.

### Exact zero-fill incomplete factorizations (chapter 148)

```latex
\operatorname{ILUZero}_{\mathbb{R}}(A)
\operatorname{IncompleteCholesky}_{\mathbb{Q}}(A)
```

Both return the matrix preconditioner `M=LU` as a typed sparse matrix. The
certificate also exposes the complete lower and upper factors. The exact
zero-fill pattern is the original nonzero pattern augmented by the diagonal;
`L` has unit diagonal, `U` has nonzero diagonal, and `LU` agrees with `A`
on that pattern. Entries of `LU` outside the pattern can be nonzero. IC(0)
additionally requires symmetric input and positive pivots and verifies
`U=D L^T` with positive diagonal `D`; hence `M` is SPD. The certificate
checks the support, product, triangularity and pivots, not the factor search.
These operators can be nested directly in existing typed operations, for
example as the SPD preconditioner of PCG. No pivoting, diagonal shifting,
threshold drop rule, ILU(k>0) or floating-point stability guarantee is
included; a breakdown is unresolved. The source and graph retain both
factors.

### Polynomial positivity with rational weighted squares (chapter 18p-28b-2)

For a strict violated row `P<0` and original premises `R_i<=0`, a new
certificate line `positive-sos` derives `-P<=0` using the exact identity
`P=sum_j c_j T_j^2 prod_i(-R_i)` with positive rational `c_j`. The checker
multiplies the polynomials and verifies the identity and the sign of each
referenced original premise. The search uses even monomials, exact square
completion, repeated linear factors, and Bernstein coefficients on an
interval specified by affine premises. No sign is inferred from sampled
points. The current construction searches degree at most 16, at most 64
weighted terms and at most 512 proposals, with at most two premise factors
per term and existing Fourier-Motzkin and arithmetic limits. It proves
additional polynomial convexity statements, including the defining Jensen
inequality for `x^4`, but is not a complete decision procedure for polynomial
positivity, convexity or general multivariate sums of squares. In particular
some valid degree-six inequalities remain unresolved.

### Complex algebraic eigenvalues by exact isolating discs (chapter 143)

A finite `Spec`, multiplicity, eigenspace or Jordan request over C may now
return a root written `RootDisc_(c,r)(p)`, the unique complex zero of the
square-free polynomial `p` in `|z-c|<r`. Center `c` has exact Gaussian-
rational coordinates and radius `r` is positive rational. The producer
proposes centers by deterministic dyadic Durand-Kerner iterations and
checks each disc by a strict rational Rouche inequality on Taylor
coefficients. The independent checker expands Taylor coefficients by
successive derivatives, verifies the same strict dominance, one root of
the square-free polynomial, characteristic multiplicity, pairwise disjoint
open discs, and complete degree coverage. Algebraic values at the selected
root can use polynomial rational functions; equality and nonzero tests use
polynomial gcd and certified root-region separation. The old rational,
Gaussian-rational and real Sturm paths are retained. The candidate search
uses bounded precision attempts (32, 64, 96 bits) and a bounded iteration
budget; if complete certified isolation fails, the request remains
unresolved. This is not a complete arbitrary-precision root isolation
algorithm, and algebraic conjugation across embeddings is still outside the
supported arithmetic. An isolated disc can contain a real root when a
complex spectrum is requested. Real-only requests continue to use Sturm
regions and exact real ordering. No approximation is reported as an exact
eigenvalue.

### Implicit exact real spectra of nontriangular parameter families (143p)

```latex
\forall t\in\mathbb{R}(\operatorname{Spec}_{\mathbb{R}}(\begin{pmatrix}t&1\\1&-t\end{pmatrix}))
```

For a square real coordinate endomorphism with one bound real parameter,
`Spec` no longer requires triangularity. It may return a family of
`RealRoots(c0(t),...,cn(t))`, defined as the complete real zero set of
`sum_j c_j(t) x^j` with `cn=1`. For the example the coefficients are
`(-t^2-1,0,1)`. It is an implicit algebraic representation of the set,
not an explicit list of separated eigenvalue branches. Newton trace
identities construct the coefficients; the checker independently verifies
them by the Faddeev-LeVerrier recurrence and the existing exhaustive rational
exception partition. The original matrix source and all denominator guards
are retained. The graph exports a separate `implicit_spectral_result` node
with the full coefficient relation. The old triangular explicit class method
is preserved, including collisions, multiplicities and eigenspaces. General
parameter-dependent root isolation, nontriangular explicit multiplicity
and eigenspace partitions, multiple parameters, irrational exceptional
point replay and complex parameter spectral families are not supplied.

### Optimal low-rank truncation (146d)

```latex
\operatorname{TruncatedSVD}_{\mathbb{R}}(A,k)
\operatorname{TruncatedSVD}_{\mathbb{C}}(A,k)
```

For an exact coordinate matrix of size m by n and integer
`0 <= k <= min(m,n)`, the result is `(U,Sigma_k,V,e2_squared,eF_squared)`
with the exact root definitions used by `SVD`. The approximation is
`U Sigma_k V*`, of rank at most k. Singular values are in nonincreasing
order; all after k are replaced by zero. The squared spectral-norm error
is the first discarded squared singular value (zero if none), and the
squared Frobenius-norm error is their sum, with multiplicity. The independent
`decompositions-v1` checker verifies the complete original SVD, the ordered
truncation, both error expressions and the requested rank. The
Eckart--Young--Mirsky theorem establishes optimality for rank at most k.
This is not a floating-point or randomized truncated SVD algorithm; the
existing exact SVD representation and resource limits apply.

```latex
\operatorname{Unique}_{\mathbb{R}}(
  \operatorname{argmin}_{B\in\mathbb{R}^{3\times3},\
    \operatorname{rank}_{\mathbb{R}}(B)\le1}
  \left\|(\begin{pmatrix}5&0&0\\0&5&0\\0&0&1\end{pmatrix}-B)\right\|_{F})
```

`Unique` decides whether the rank-constrained minimum has exactly one
minimizer. Use the same field (R or C) in all three annotations. The
carrier dimensions must match the exact coordinate matrix, the bound
must be a nonnegative literal integer, and the residual has the form
`(A-B)` with the bound letter `B`. The letter `i` represents the
imaginary constant. Parenthesize sums and differences
inside `A`. Norm subscript `2` means spectral, and `F` means
Frobenius. For both norms the minimizer is unique if the bound is zero
or at least the rank of the source matrix. At an intermediate bound
`k` the spectral minimum is never unique. The Frobenius minimum is
unique exactly when the singular values at positions `k` and `k+1`
differ, with positions numbered from one. The example is false because
both leading singular values are five. The checker verifies the exact
singular spectrum against the source before deciding the predicate.

The standalone `checker --expect SOURCE RESULT FILE` can bind any
`decompositions-v1` certificate to its source and written result. For
`Unique`, `RESULT` is `true` or `false`.

### Analytic matrix functions (chapter 153)

`MatrixExp`, `MatrixSin`, `MatrixCos`, `MatrixLog`, `MatrixSqrt` use
`\operatorname{Name}_{\mathbb{R}}(A,epsilon)` or the corresponding complex
field. A is a nonempty square exact coordinate matrix and epsilon is a
positive rational absolute tolerance. The result `Approximation(P,e)`
certifies `||f(A)-P||_infinity <= e <= epsilon`, not an exact equality unless
e is zero. Exp, sin and cos are evaluated by entire power series in A.
Log and sqrt denote principal branches and use series in B=A-I, with
`max_i sum_j (abs(Re B_ij)+abs(Im B_ij)) < 1` or an exactly nilpotent B.
The producer selects the degree; the independent `matrix-function-v1`
checker evaluates the polynomial with Horner and proves the tail bound
using exact rational arithmetic (or verifies a vanishing power). The
series norm test is sufficient, not necessary. There is no scaling and
squaring, general Schur-Parlett evaluation, or branch-cut treatment here.
Budget exhaustion and unsupported domains do not establish nonexistence.

### Quadratic proximal maps and consensus ADMM (chapter 154)

```latex
\operatorname{ProximalQP}_{\mathbb{R}}(H,c,G,h,v,\tau)
\operatorname{QuadraticADMM}_{\mathbb{R}}(H_f,c_f,G_f,h_f,H_g,c_g,G_g,h_g,z_0,u_0,\rho,k)
```

Each block denotes `1/2 x^T H x+c^T x` on `Gx<=h`, and positive infinity
elsewhere, with a symmetric positive semidefinite H and rational coordinate
data. ProximalQP computes the unique minimizer of the block objective plus
`||x-v||_2^2/(2 tau)` for positive rational tau. It returns
`ProximalPoint(x,lambda)` with KKT multipliers or `Infeasible(lambda)` with
an exact Farkas witness. The two-block ADMM request uses the scaled consensus
updates for f(x)+g(z), x=z, with positive rational rho and a positive integer
iteration limit k. Each update is the exact unique proximal subproblem
solution. It returns `ADMMOptimal(j,x,z,u,r,s)` only when both
`r=x-z` and `s=rho(z-z_previous)` vanish; otherwise `ADMMIterate` denotes
a finite exact computation, not a proof of convergence or of near-optimality.
The independent `proximal-v1` checker verifies original PSD congruences,
all KKT witnesses and updates, both residuals, the stopping rule and the
written answer. Unsupported or infeasible ADMM subproblems do not produce
a global infeasibility claim. These are quadratic polyhedral objectives,
not general nonsmooth or nonquadratic proximal operators. Work and memory
budgets of the exact quadratic search still apply.

### Rational primal-dual conic certificates (chapter 155)

```latex
\operatorname{ConvexSDP}_{\mathbb{R}}(c,F_0,F_1,...,F_n)
\operatorname{ConvexSOCP}_{\mathbb{R}}(c,b,A)
```

The ellipsis above is notation for the argument list, not literal input.
The SDP is `min c^T x` with `F_0+sum_i x_i F_i >= 0` in the positive
semidefinite order. All matrices F_i are real symmetric with the same
size, and c is an n-dimensional column. SOCP is `min c^T x` with
`b+Ax=(t,u)` in the Lorentz cone `t>=||u||_2`, with the scalar coordinate
first. The equivalent symmetric arrow pencil has diagonal t and
first row/column off-diagonal u. Both return `Optimal(x,Z,value)` with
Z the dual matrix of the pencil. The checker independently reconstructs
the pencil, verifies primal and dual PSD by invertible congruences,
`trace(F_i Z)=c_i`, and exact zero gap `c^T x+trace(F_0 Z)=0`.
The producer searches rational witnesses with exact LP relaxations and
valid rank-one cuts, using rational Lorentz directions and kernel-based
dual recovery when applicable. It is not a complete conic solver and
requires finding an attained rational zero-gap pair within resource
budgets. Infeasibility, unboundedness, irrational optima, multiple cones
as public input, interior-point iterations and general convergence
certificates are not supplied. Failure of the search remains unresolved.

For a certified enclosure of the optimal value, use a positive rational absolute tolerance as the first argument.

```latex
\operatorname{ConvexSOCPBounds}_{\mathbb{R}}(\epsilon,c,b,A)
\operatorname{ConvexSDPBounds}_{\mathbb{R}}(\epsilon,c,F_0,F_1,...,F_n)
```

Replace `\epsilon` with its exact rational value. The answer `Bounds(L,U)` means that the infimum of the source objective lies in the closed interval, with `U-L <= epsilon`. The point and dual matrix in the certificate establish both ends by weak duality. A positive gap answers only the enclosure request. Constant spatial coordinates in a Lorentz cone permit dyadic refinement even when the norm is irrational. General pencils use the rational feasibility and cut search.

Wide rational arithmetic grows components automatically within the default memory and work allowances. The `--memory-budget` and `--search-work` options configure these allowances. For example,
`2^{16000}+3>2^{16000}+2` and
`\operatorname{value}_{\mathbb{Q}}((2^{10000}+1)/(2^{10000}-1))` are checked
exactly. A wide component passed to a legacy method that requires a short
integer leaves that method inconclusive. The standalone checker consumes its
own work with `--checker-work`.

A closed real algebraic value or comparison may contain several distinct pure real radicals, for example `\operatorname{value}_{\mathbb{R}}(\sqrt{2}+\sqrt[3]{3})`. If the existing single-generator attempts fail, the engine can search for a separating primitive element. Its real embedding, the root powers and branch signs, and the final expression are checked against the original request.

## Certified lemma reuse within an input file (chapter 218)

The compositional search can import a theorem independently certified by an
earlier ordinary item in the same input file. A cached entry is a closed
statement, with its quantified domains, local hypotheses and certificate.
Only certificate families that the existing composition kernel can bind are
imported. Failed searches, refutations and uncertified results never become
assumptions. Renaming and weakening use the existing checked composition
rules; an implication never loses its premise and an integer theorem never
becomes a real theorem by changing a label.

A closed algebraic certificate proving a comparison of rational expressions
can also serve as a lemma. The cache checks the certificate against the
original source before storing it. The standalone composition checker
rereads both operands, checks their domains, and reduces each operand to
an exact rational in the composition language. For example, a certified
`0.1\overline{6}=\frac16` supplies the equality between two copies of
`1/6`. Changing an operand or the comparison invalidates the binding.

Every delivered certificate includes the needed child certificates, so the
standalone checker needs no session cache or earlier input file. The cache
is cleared at each file boundary. Storage grows with certified lemmas and
importing them consumes the current item's shared search budget. This is
proof reuse, not an external theorem database or an assertion mechanism.


## Exact polynomial extrema and absolute integrals (chapters 252–253)

Finite rational interval endpoints and a rational polynomial can use these
public forms. The bound variable is explicit, and the complete source is
reparsed by the independent checker.

```latex
\sup_{x\in[0,2]}(x^3-3x)=2
\inf_{x\in[0,2]}(x^3-3x)=-2
\sup_{x\in[-2,2]}(1-(x^2-2)^2)=1
\int_{0}^{1}|x^2-1/2|\,dx=(2\sqrt{2}-1)/6
\int_{0}^{1}|x^3-1/2|\,dx=(3\sqrt[3]{4}-2)/8
\int_{0}^{2}|(x^2-2)(x^2-3)|\,dx
```

For extrema, `sup`/`max` and `inf`/`min` agree on the nonempty closed
interval. The engine isolates the complete real zero set of the derivative,
checks both endpoints and every interior critical point, and verifies
attainment. Equal endpoints are permitted. Empty intervals, free coefficients,
and original variable divisors are outside this frontend. A cancellation
such as `(x^3/x)` cannot turn a partial expression into a globally defined
polynomial. A claim can compare with an exact rational value. A bare value request can
return a rational or an isolated algebraic value, including when several
critical points share the same extremum. For example,
`\min_{x\in[0,1]}(x^3-x)` returns the negative real root of
`t^3-4t/27` in a certified interval. The checker establishes attainment
and compares every eligible critical value and endpoint against that root.

For absolute integrals, the frontend normalizes a single `|P(x)|`, with
`P` any rational polynomial admitted by the dynamic polynomial kernel. It
isolates **all** real roots and chooses an exact rational point in every
nonempty interval between consecutive roots and the integration bounds.
A complete Sturm count proves that the polynomial's sign cannot change
within that cell. The checker reconstructs the rational polynomial
antiderivative and its signed endpoint sum. Reversed integration bounds
change the sign; equal bounds give zero for the admitted total integrand.

A value request returns a reusable scalar term. Its rational contributions
are reduced to one exact rational number. Other contributions use
`\operatorname{Root}_{(a,b)}(P(x))`, where `x` is bound in the polynomial and
the rational open interval contains exactly one real root. Every occurrence
carries its full defining polynomial and interval; root aliases and their
narrative definitions appear only in the proof. The returned term can be
inserted into the original integral equality and verified independently.
The scoped integral reader accepts sums of these field values, rational
scaling, and arithmetic within one root field, checking all original
divisors and root domains before cancellation. It does not infer a false
claim from a nonzero formal difference across unrelated fields.
The sum is an exact algebraic expression, not a decimal estimate.
An equality claim can additionally use
rational arithmetic and real radicals when its roots and the necessary cut
values can be embedded and verified in a common isolated real field.
Identity and reflected root embeddings are proposed by the engine and
validated by exact polynomial vanishing and branch membership. When such a
common representation is not obtained, the equality remains undecided;
the exact root-sum value request remains available.

The `polynomial-extremum` and `absolute-polynomial-integral` certificates
bind the full original source, the normalized polynomial, a complete real
root cover, and the displayed result. They reject omitted roots, incorrect
multiplicities, altered signs, samples outside their cells, wrong embedded
root branches, and mismatched answers. There is no method-specific degree,
root-count, or subdivision-count cutoff in these kernels. Work, allocation,
exact-number capacity, index representation and native stack storage still
bound a finite computation; exhaustion never establishes a mathematical
claim.

### Semantic arithmetic results in method composition

The shared composition language now binds `semantic-arithmetic` to its
original real theorem and `integer-gcd` to its original integer theorem,
including symbolic integer powers with their original quantified domains.
The auxiliary polynomial variables used inside these proofs are not exposed
as assumptions. A `semantic-solutions` child contributes the equivalence
between its original condition and its independently checked solution set;
it never contributes the condition as an unconditional theorem. These
bindings are independently implemented in the checker and can be embedded
in standalone `composed` certificates. Only proved theorems are retained in
the per-document lemma cache.
## Composed elementary analysis (chapters 240–249)

These methods use the original expression and its domain throughout. A
normalization supplies a candidate computation; a result is reported as
certified only after the independent checker reconstructs the relevant
identity or theorem. The public examples and their negative variants are in
the `analysis_composed_*`, `analysis_integral_recurrence_*` and
`analysis_semantic_*` blocks of `quaerens/tests/all.tex`.

### Bounded remainders, sums, products and Stirling

The limit calculus propagates bounded remainders through arithmetic, so a
floor term can be written as its argument plus a bounded error. Finite power
and logarithmic sums, small factors in products, factorials and binomial
coefficients feed the same asymptotic calculus. These rules retain the
integer domain of a factorial or a summation index before simplifying a
quotient. A factor whose denominator vanishes at an original index is not
made valid by cancellation.

A factorial or binomial term may also supply the comparison for a numerical
series. For example,

```latex
\sum_{n=1}^{\infty}\frac{\binom{2n}{n}}{4^n n}\in\mathbb{R}
\sum_{n=1}^{\infty}\frac{\sin n}{\sqrt n}\in\mathbb{R}
```

The first uses Stirling with a remainder and the power criterion. The second
uses Dirichlet with a decreasing weight tending to zero. A square root and
the corresponding rational power have the same weight normalization. The
checker independently verifies the term's domain and convergence criterion;
it does not accept a guessed convergence label.

### Recurrences and transformations of their terms

For a positive autonomous update, the checker can certify a proposed limit
by bounding the logarithmic derivative. For example, the recurrence
`a_0=2\land\forall n\in\mathbb{N}_0\ (a_{n+1}=(a_n+2/a_n)/2)\implies\lim_{n\to+\infty}a_n=\sqrt2`
has a source-bound proof. The checker verifies the initial index, positivity,
the update at the proposed fixed point and strict derivative bounds in
logarithmic coordinates. A positive nonfixed claim or a negative proposed
limit can also be refuted. A bound equal to one, as for the update
`a_{n+1}=1/a_n`, requires another argument.


A declared recurrence can be followed by a limit of an expression containing
its terms. The methods include first- and second-order linear recurrences
with constant coefficients and a polynomial forcing term, including resonant
forcing. The degree of the polynomial particular solution follows the input,
and the characteristic roots and initial values are checked independently.
A rule independent of previous states, such as `a_{n+1}=P(n)`, is the
same linear model with zero state coefficient when exactly one initial value
is declared. The source rule, initial index and first rule index are retained;
the declared rule must begin immediately after that initial value. Constant
and polynomial forcing therefore support the same certified transformed
limits and refutations, including renamed indices and shifted initial data.
No logarithm of the zero characteristic root is introduced.

The current real-root model does not assert a result for a recurrence that
needs a nonreal characteristic-root analysis.

For a positive initial value, the family
`a_(n+1)=a_n+c a_n^q`, with `c>0` and `q<1`, supplies the quantitative model
`a_n^(1-q)=(1-q)c n+O(1+ln n)`. It can therefore be used inside further limit
arithmetic, including ratios and cancellations justified by that remainder.
A positive monomial recurrence `a_(n+1)=c a_n^q`, `q>1`, has a certified
increasing divergent branch when its initial ratio is greater than one.
The starting index and all required initial values remain part of the
certificate.

### Parameter sets of convergence

The series solver accepts geometric factors with a total polynomial base
and rational weights of a provably fixed degree in the index. Positivity and
nonvanishing of the original weight are checked for every real parameter,
from the declared first index. Examples:

```latex
\{x\in\mathbb{R}\mid\sum_{n=1}^{\infty}x^n/(n^2+x^2)\in\mathbb{R}\}
\{x\in\mathbb{R}\mid\sum_{n=1}^{\infty}x^n/(n+x^2)\in\mathbb{R}\}
\{x\in\mathbb{R}\mid\sum_{n=1}^{\infty}(2x-1)^n/(n^2+x^2)\in\mathbb{R}\}
```

The answers are respectively `[-1,1]`, `[-1,1)` and `[0,1]`, written as
conditions. The root criterion handles the open geometric region. The two
boundary series are checked separately: the positive boundary uses the
power criterion, and the negative boundary uses eventual monotonicity of a
rational weight and Leibniz. Changing a boundary from `<` to `<=` invalidates
the certificate when that endpoint diverges.

### Piecewise derivatives and local parameter limits

Minimum and maximum normalize to sums and absolute values. Two polynomial
branches on complementary half-lines can also normalize when they agree at
the joining point. Exact polynomial division removes the factor `x-c` before
constructing the absolute-value formula, so it does not introduce a hole at
a continuous joining point.

```latex
\frac{d}{dx}\begin{cases}x^2&x\ge0\\-x^2&x<0\end{cases}
\frac{d}{dx}\max(x^2,x)
\forall a\in\mathbb{R}(\lim_{x\to0}(e^{a x}-1)/x=a)
\forall a\in\mathbb{R}(\lim_{x\to0}\ln(1+a x)/x=a)
```

The first derivative is `2|x|` on all of the real line. The second can be
returned as one formula containing division by `|x^2-x|`; its domain excludes
`0` and `1`, where that maximum has unequal one-sided derivatives.

A universal local limit of `U(x)/V(x)` is proved by differentiable increments
when both functions vanish at the approach point and the denominator's
slope is nonzero for every declared parameter. The checker recomputes both
derivatives and verifies strict local domain conditions. For instance,
replacing the denominator `x` by `a x` in the exponential example does not
allow the method to ignore the undefined case `a=0`.

### Power-logarithm parameter limits at zero

The pointwise limit test in chapter 248b handles one real parameter, with
domain \(\mathbb R\) or \(\mathbb R^+\) and an optional comparison of
affine expressions with rational coefficients. The approach is
\(x\to 0^+\). The expression may multiply or divide rational constants,
\(x\) to affine real powers, and \(\ln x\) to integer powers. Finite claims
are rational values. Signed infinities and an unsigned infinity claim are
also supported.

```latex
\forall a\in\mathbb{R}^{+}(\lim_{x\to0^+}x^a\ln x=0)
\forall a\in\mathbb{R}(a\le0\implies\lim_{x\to0^+}x^a\ln x=-\infty)
\forall a\in\mathbb{R}(a\ge0\implies\lim_{t\to0^+}t^a/(\ln t)^3=0)
```

Every original factor must be defined on \(0<x<1\) and every divisor
must be nonzero there. With \(t=-\ln x\), the collected expression is
\(c(-1)^k e^{-p t}t^k\). The sign of the affine exponent \(p\) controls
the growth when it is nonzero. When \(p=0\), the integer \(k\) determines
the limit, including the constant case \(k=0\). The parameter cut points
and the intervals between them are checked separately. For instance,
changing the first example to allow \(a=0\) gives a counterexample at
\(a=0\), where the limit is \(-\infty\).

The `parameter-power-log-limit` version 1 certificate contains the exact
source and the claim polarity. A refutation also carries a rational
parameter. The independent checker rereads the source and recomputes
the sign cells for a proof or checks that the parameter meets the guard and
gives a different limit for a refutation. It supports
`checker --expect SOURCE true CERTIFICATE` and the corresponding `false`
check. The theorem is pointwise in the declared parameter.

### Oscillation as a composed obstruction

A continuous phase tending to infinity yields sequences of level sets by
the intermediate value theorem. The engine enumerates rational phases,
substitutes their sine and cosine values in the complete expression, and
looks for two distinct resulting limits. This proves, for example,

```latex
\nexists\lim_{x\to0^+}\ln(1+x\sin(1/x))/x
```

There is no fixed list of allowed phases or maximum number of attempts.
With an explicit `--search-work N`, phase enumeration uses that global work
budget. In the legacy configuration without that option, it uses the
existing configurable `--model-steps N` allowance, counting phase visits and
allocations. Thus an unsuccessful phase search remains finite by default.
Each discarded phase trial releases its temporary syntax and symbolic data.
This rollback does not refund work units. The first usable limit remains
owned until a comparison is complete, and an allocation failure ends the
attempt before evaluating an invalid temporary tree. A later method rereads
the original statement and retains the statement's remaining work budget.
Exhaustion is inconclusive. Opposite signed infinities alone do not refute an
unsigned infinite limit.

### Integral limits, reciprocal symmetry and binomial denominators

Integral limits combine exact logarithmic or arctangent primitives with
bounds for the remaining tail. The supported positive-denominator family
includes coefficients depending on the outer variable and nonnegative
powers of the integration variable. Examples include

```latex
\lim_{n\to+\infty}\int_0^1 x/(1+x^{2n})\,dx=1/2
\lim_{n\to+\infty}\int_0^1 n/(1+n^2x^2)\,dx=\pi/2
\lim_{n\to+\infty}\int_0^1 1/(1+nx)\,dx=0
\forall a\in\mathbb{R}^{+}(\int_0^{+\infty}1/(x^2+a^2)\,dx=\pi/(2a))
\int_0^{+\infty}\ln(x)/(1+x^2)\,dx=0
\int_0^1 1/(1+x^5)\,dx
```

For diagonal quadratic denominators, the primitive uses a shared square
root of the product of the two coefficients. Positive-parameter assumptions
justify its branch, and the checker still verifies the derivative of the
primitive against the original integrand. A tail is removed only when every
occurrence of its moving endpoint is inside an arctangent whose argument
has the required infinite limit. Products that magnify an omitted remainder
require a further estimate and are not simplified by this rule.

Reciprocal antisymmetry `f(1/x)/x^2=-f(x)` gives integral zero only after
continuity on the whole positive axis and ordinary absolute convergence
have been established. A divergent integral or an interior pole is not
interpreted as a principal value.

For `P(x)/(C(1+x^m))` on `[0,1]`, with rational polynomial `P`, nonzero
rational `C` and integer `m>=2`, polynomial division and conjugate roots of
`1+x^m` give a finite real expression in logarithms, sines and cosines. Its
size follows the input degree and the available work budget; there is no
catalogue limited to denominators of degree five. A proposed equality is a
candidate until the independent checker accepts it. Its expression comparison
can be conservative: a mathematically equivalent simplified value may be left
to the other integral methods. Rejecting that candidate does not publish a
false conclusion or count as a rejected proof that the engine had established.
The answer is read back,
and a separate polynomial implementation in the checker reconstructs it.

The regression groups are `analysis1/test_composed_remainders`,
`analysis1/test_series_independent_certificates`, `analysis1/test_integral_recurrence_composition`,
`analysis1/test_semantic_methods` and
`checker/test_analysis_semantic_certificates`. They cover public requests,
false conclusions, original-domain failures, and mutations of source
functions, endpoints, recurrence origins, signs and parameter assumptions.


### Ordinary homology of an explicit finite simplicial complex

Chapter 258 reads an abstract complex from a set of generating simplices.
Each generator contains distinct vertex labels. A label is an alphanumeric
ASCII identifier beginning with a letter, or a nonnegative decimal integer
in canonical notation. Labels are
compared as text, so a long numeric label consumes space proportional to
its digits. The complex contains every subset of every generator. Generators
may be repeated, contained in one another or written in any vertex order.
The empty simplex contributes no generator to the ordinary chain groups. A simplicial edge has one basis element per unordered
vertex pair. Parallel one-cells can instead be supplied with distinct
columns in a ChainComplex. Weighted graph Laplacians keep their separate
operator semantics.

```latex
\operatorname{Betti}_{\mathbb{F}_{2}}(\{\{1,2\},\{2,3\},\{1,3\}\})=(1,1)
\operatorname{Betti}_{\mathbb{Q}}(1,\{\{1,2,3\}\})=0
\operatorname{EulerCharacteristic}(\{\{1,2,3\}\})=1
```

With a complex as its only argument, Betti returns the tuple from degree zero
through the largest simplex dimension, including trailing zeros. With arguments
`k,K` it returns the single Betti number in nonnegative degree k. A degree
outside the complex has value zero. The empty complex has Betti tuple `()`
and Euler characteristic zero. The available fields are the rationals and
prime fields supported by exact matrix arithmetic. Euler characteristic is
the alternating sum of the numbers of nonempty simplices in each dimension.
An optional equality after either operator compares the complete result.

The wrapper `\operatorname{ClosedSimplices}(K)` declares that `K`
explicitly lists all nonempty simplices. A missing face makes the request
invalid, even when it lies above the requested degree.

```latex
\operatorname{BoundaryRank}_{\mathbb{F}_{2}}(1,\{\{0,1,2\}\})=2
\operatorname{Boundary}_{\mathbb{Z}}(2,\{\{0,1,2\}\})
\operatorname{EulerCharacteristic}(\operatorname{ClosedSimplices}(\{\{a\},\{b\},\{a,b\}\}))
```

The following expressions construct abstract complexes and can be nested.
Union and intersection identify exactly equal vertex labels. The
subcomplex operator returns its first operand after checking that every
one of its simplices belongs to the second. Skeleton takes a nonnegative
dimension. Star denotes the closed star of a specified face: a simplex
belongs when its union with that face belongs to the input. Link also
requires disjoint vertex sets. A nonempty center must belong to the
input. An empty center gives the original complex for either operation.

```latex
\operatorname{SimplicialUnion}(K,L)
\operatorname{SimplicialIntersection}(K,L)
\operatorname{Subcomplex}(L,K)
\operatorname{Skeleton}(k,K)
\operatorname{Star}(\{a,b\},K)
\operatorname{Link}(\{a,b\},K)
```

Here K and L stand for complex expressions. Operand bases and operation
results are checked against the source in postorder. For a degree-limited
query, star and link request additional operand degrees for their centers.
A subcomplex declaration checks inclusion in every dimension.

BoundaryRank returns the rank of the requested differential over a field.
Boundary returns its matrix over the integers, rationals or a prime field.
Rows correspond to degree k−1, columns to degree k. A zero-sized matrix
is rendered with explicit dimensions. The figure marks nonzero boundary
coefficients and labels simplicial coordinates with their oriented vertex
lists. For a generating list, both queries require only simplices through
dimension k.

CycleBasis, BoundaryBasis and HomologyBasis use the same subscript field and
arguments `(k,K)`. They return matrices whose columns, in the oriented
simplex basis of degree k, are a basis of cycles, a basis of boundaries,
or representatives of a basis of homology classes. The checker verifies
that the columns of the boundary basis followed by the representatives
form a complete basis of the cycles. For example, on the three-edge
triangle over the rationals the column `(1,-1,1)` represents a generator
of H1. Adding its two-dimensional face makes that cycle a boundary and
leaves a three-row matrix with zero representative columns.

The predicate `\operatorname{Homologous}_{F}(k,K,X,Y)` takes two column
matrices in the degree-k simplex basis. Both must be cycles. Equality of
their classes has a certificate carrying a chain whose boundary is X−Y.
For distinct classes the certificate carries a linear functional which
vanishes on the next boundary matrix and takes a nonzero value on X−Y.

The same operators accept an explicitly presented finite free chain
complex. In `\operatorname{ChainComplex}(n,D_1,\ldots,D_m)`, n gives the
dimension in degree zero and each successive differential is a matrix
literal. Its columns give the dimension in its degree. Consecutive maps
must have matching dimensions and zero product in the query's coefficient
domain. EulerCharacteristic reads a direct presentation over the integers.
For this presentation the full Betti tuple includes all declared degrees,
even if the top group has dimension zero. No geometric space is implicit.

```latex
\operatorname{Betti}_{\mathbb{F}_{2}}(\operatorname{ChainComplex}(1,0_{1\times 1},\begin{pmatrix}2\end{pmatrix}))=(1,1,1)
\operatorname{Betti}_{\mathbb{F}_{3}}(\operatorname{ChainComplex}(1,0_{1\times 1},\begin{pmatrix}2\end{pmatrix}))=(1,0,0)
```

The relative presentation `\operatorname{RelativeComplex}(K,L)` accepts
two simplicial complex expressions. It verifies the inclusion of L in K
in all degrees. The degree-k basis consists of the ordered simplices of K
outside L. Boundary columns use the signed faces remaining in this quotient.
The full Betti tuple extends through the largest dimension of K. For a
filled triangle relative to its three boundary edges, integral homology
is infinite cyclic in degree two and zero in degree zero.

Integral homology is requested in a nonnegative degree with the following
operators.

```latex
\operatorname{Homology}_{\mathbb{Z}}(1,\operatorname{ChainComplex}(1,0_{1\times 1},\begin{pmatrix}2\end{pmatrix}))
\operatorname{HomologyGenerators}_{\mathbb{Z}}(k,K)
\operatorname{HomologyRelations}_{\mathbb{Z}}(k,K)
```

Homology returns the free summand followed by the cyclic torsion summands
in divisibility order. The first example gives `\mathbb{Z}/2\mathbb{Z}`.
A group of rank zero without torsion is written `\{0\}`.
HomologyGenerators returns one column in the degree-k basis for each
free generator, followed by one for each torsion factor. HomologyRelations
returns one column in the degree-(k+1) basis for each torsion factor.
Its boundary is that factor times the corresponding generator.
Betti with integer coefficients returns the rank of the free summand.

The certificate carries both unimodular Smith transformations and their
inverses for the differential in degree k. They put the next differential
in coordinates where the last columns span the integral cycle lattice.
The checker verifies that the preceding coordinates vanish and checks a
second Smith transformation on the remaining rows. The reported group,
representatives and relations are read from these linked transformations.

Chapter 259 reads typed graded maps. Write the matrix for each degree,
starting at zero and extending through the highest degree of either
operand. A degree-zero matrix maps source chain coordinates to target chain
coordinates. A homotopy matrix sends degree k to degree k+1. Use
dimensioned zero matrices for empty spaces. K and L can be simplicial,
relative or direct algebraic presentations.

```latex
\operatorname{IsChainMap}_{F}(K,L,\operatorname{GradedMap}(F_0,\ldots,F_m))
\operatorname{InducedMap}_{F}(k,K,L,\operatorname{Inclusion})
\operatorname{IsChainHomotopy}_{F}(K,L,Fmap,Gmap,\operatorname{GradedMap}(H_0,\ldots,H_m))
```

CoordinateIdentity supplies the identity matrices when the graded dimensions
match. Inclusion requires inclusion of each source simplex in the target.
For a simplicial map on vertices, supply every source vertex exactly once.
The image set of every simplex must belong to the target, including images
of lower dimension. A repeated target vertex gives a zero column in the
original degree. In equal dimension the column carries the sign of the
vertex permutation. The composition below maps K to M by f and M to L by
g. Both component maps must commute with the differentials.

```latex
\operatorname{VertexMap}(\{(a,u),(b,v),(c,u)\})
\operatorname{ComposeMaps}(M,f,g)
```

IsChainMap compares the two compositions with the differentials in every
degree. IsChainHomotopy tests the two supplied maps and the specified
identity `F−G=d'H+Hd` in all degrees. These predicates accept integer,
rational and prime-field coefficients. InducedMap is available over the
rationals and prime fields. Its columns give the quotient coordinates of
the images of the source homology representatives.

For a simplicial pair with L contained in K, the following field-valued
maps use certified absolute and relative homology bases.

```latex
\operatorname{PairProjection}_{F}(k,K,L)
\operatorname{ConnectingMap}_{F}(k,K,L)
\operatorname{MayerVietorisBetti}_{F}(k,A,B)
```

PairProjection maps from degree k of K to degree k of (K,L). ConnectingMap
maps a relative cycle to the boundary of its lift, in degree k−1 of L.
Ordinary homology in degree −1 is zero. MayerVietorisBetti gives the Betti
number of the simplicial union of A and B. It constructs their
intersection, verifies its two inclusions, and uses the ranks of the joint
maps on homology in degrees k and k−1. For example, two triangulated disks
sharing their boundary give a one-dimensional second homology group.

For a sequence of vector spaces with consecutive matrices written from
left to right, use `\operatorname{ExactSequence}_{F}(A,B,\ldots)`.
Each interior space is checked by computing the consecutive product and
certifying both ranks. Include the arrow from the zero space to check
injectivity at the first displayed space and the arrow to zero to check
surjectivity at the last. A dimension mismatch is an invalid presentation.

The basis in each degree is the lexicographic list of the sorted vertex tuples.
For each oriented tuple, deleting vertex i contributes the opposite face with
sign `(-1)^i`, counting from zero. The checker verifies the coverage of the
listed faces against the generators and checks the oriented incidences. For a
degree-specific Betti number it needs only faces through degree k+1. Over the
chosen field, consecutive boundaries compose to zero and the dimensions of
cycles modulo boundaries follow from the two adjacent ranks. For a full
tuple the checker also compares the alternating sum of the Betti
numbers with the alternating simplex count. A spanning forest of the
one-skeleton certifies the number of connected components for degree zero.
In dimension one this gives the additional check `β₁ = E − V + c`.

Each field rank carries explicit matrices satisfying `A=CF` and `GAH=I`. An unsupported prime, an
exhausted work or storage allowance, or an incomplete certificate cannot
establish an invariant. The result refers to the abstract complex given in
the request. Chapter 258 gives no geometric identification of that complex.

### Fundamental groups from a cover

Pass `\operatorname{VanKampenCover}(K,M)` to `FundamentalGroup`,
`FundamentalAbelianization` or `FundamentalPresentation` to apply
Seifert–van Kampen to a simplicial, cubical or polygonal CW complex K.
M is a single integer column with one entry per cell in the graded
basis. Entry 1 assigns the cell to the first piece, 2 to the second,
and 3 to both. The pieces must contain all the attaching images of
their cells. For polygonal CW inputs this includes traversals cancelled
by abelianization. Both pieces and their intersection must be nonempty
and path connected. The certificate gives a spanning tree whose restriction
to each of the three graphs is a spanning tree. The common non-tree edges
then name the same generators in the two presentations. Taking all relators
and identifying these generators constructs their group pushout, including
covers whose induced maps have a kernel.

### Polygonal CW complexes

`\operatorname{PolygonCW}(n,E,W)` constructs a two-dimensional CW complex
with n numbered vertices. Each row of the integer matrix E lists the initial
and terminal vertices of one oriented edge, using labels from 1 to n. A loop
has equal endpoints. Each row of W lists a base vertex followed by the signed,
one-based edge numbers along the attaching path of a disk. A negative value
traverses the edge backwards. Zero pads the end of a word. A row containing
only the base vertex attaches a disk along a constant map. The empty edge
and face tables can be written as `0_{0\times 2}` and `0_{0\times 1}`.

Every path must start and finish at the given base vertex and successive
edges must meet. The cellular differential counts the signed traversals of
each edge before reducing the coefficients to the requested ring. This
constructor supplies the spatial realization for the homology, chain-map,
additive cohomology and fundamental-group requests. Its graded chain basis
has three entries, in degrees 0, 1 and 2, including dimensions equal to zero.
For example, one vertex, one loop and the attaching row (1,1,1) give
integral first homology of order two. The fundamental group uses the full
attaching words, including commutators with zero exponent sum.

### Planar domains in quadratic radial coordinates

`\operatorname{QuadraticRegion}(Q,c,\operatorname{PolynomialFiber}(P,y\le0))`
describes the points x in the real plane satisfying the displayed comparison
with y = P((x−c)ᵀQ(x−c)). Q is a rational symmetric positive definite 2 by 2
matrix and c is a rational column of length two. P is a rational column of
coefficients in ascending degree. The six comparisons are `=`, `\ne`, `<`,
`\le`, `>` and `\ge`. The complex form
`\operatorname{ComplexRadialRegion}(B,\operatorname{PolynomialFiber}(P,y=0))`
uses a one-entry Gaussian rational matrix B as the center. Its radial coordinate
is the squared modulus of z−B, with real center (Re B, Im B).

For either domain D, `\operatorname{RegionModel}(D)` returns a pair giving the
number of point components and square-boundary components in a deformation
retract. A component containing the center contracts to it. Every other
component retracts radially to one of its ellipses, which is homeomorphic
to the boundary of a square. The checker verifies the exact radial coordinate,
all positive roots, signs and endpoint inclusions, and the complete list of
components before transferring the invariants. Strict inequalities, isolated
levels, repeated roots, and the unbounded final interval retain their own
membership. On an empty domain compactness and connectedness both return 1.

`\operatorname{RegionCompactness}(D)` and
`\operatorname{RegionConnectedness}(D)` return 1 or 0.
`\operatorname{RegionHomology}_{\mathbb{Z}}(k,D)` gives the ordinary integral
homology of the point and square model in degree k.
`\operatorname{RegionBetti}_{F}(k,D)` gives its dimension over the rationals
or a prime field. The model's chain calculation has its own checked witnesses.

`\operatorname{RegionLevelDiagram}(D)` takes an equality fiber and describes
the whole family P(t) = λ in the same coordinates. Its matrix columns are
(event flag, representative λ, point components, square-boundary components).
A flag of 1 denotes the single displayed parameter. A flag of 0 denotes the
open interval between successive events, including the two unbounded
intervals. Each event is a distinct value among P(0) and P(r) at positive
critical radii r. The checker verifies all positive roots of the derivative
and counts intersections on the intervening monotone arcs. The current
level-table notation requires the positive critical radii to be recognized
as rationals. A single fixed domain can have irrational radii.

### Triangulated surfaces and edge presentations

`\operatorname{SurfaceSignature}(K)` returns (orientable, genus, boundary
components, Euler characteristic) for a compact connected triangulated
surface, with orientable coded as 1 or 0. For a nonorientable surface
the genus is the number of crosscaps. Every vertex link must be a single
cycle or path. The orientation certificate connects the triangles through
shared edges and checks the signs on every interior edge.

`\operatorname{FundamentalCycle}_{R}(K)` returns the top-dimensional
cycle of a closed surface orientable over R. The first triangle has
coefficient 1. In characteristic two every triangle has coefficient 1.
For a rational or prime field, `\operatorname{PoincarePairing}_{F}(p,K)`
returns the matrix obtained by evaluating H^p cup H^(2−p) on that cycle.
The checker verifies its full rank and the closed-surface hypotheses.

On any nonempty connected simplicial or unit-grid cubical complex,
`\operatorname{FundamentalPresentation}(K)` returns
`\operatorname{Presentation}(r,((a_1,\ldots),\ldots))`. The r generators
are numbered from 1. A negative letter is the inverse of that generator,
and each listed word is equated to the identity.
`\operatorname{FundamentalAbelianization}(K)` returns the integral group
of signed exponent-sum relations. `\operatorname{FundamentalGroup}(K)`
also recognizes free groups and presentations with explicit relations
showing all generators commute after Tietze elimination. Abelian answers
use additive notation, including `\{0\}` for the trivial group. Unresolved
group forms still have a separately verifiable presentation.

### Discrete Morse matching and elementary collapses

Chapter 262 accepts finite simplicial or unit-grid cubical complexes over
the integers, rationals or a prime field. Cells are numbered from zero in
the order of the graded basis (increasing dimension, then the documented
basis order). A pair lists its lower cell first. For example, on a single
edge the endpoints have indices 0 and 1, and the edge has index 2.

```latex
\operatorname{MorseCellCount}_{R}(k,K,\operatorname{Matching}((a,b),(c,d)))
\operatorname{MorseBoundary}_{R}(k,K,\operatorname{FindMatching})
\operatorname{MorseProjection}_{R}(k,K,\operatorname{FindCollapses})
\operatorname{MorseInclusion}_{R}(k,K,\operatorname{FreeFaces}((a,b),(c,d)))
\operatorname{MorseHomotopy}_{R}(k,K,\operatorname{Matching}())
\operatorname{MorseBarcode}_{F}(k,K,\operatorname{FilteredMatching}(\operatorname{CellValues}(t_0,\ldots,t_{n-1}),M))
```

Matching checks directed acyclicity after reversing its incidences.
FreeFaces additionally requires each pair to be an elementary collapse
at the time of its removal. FindMatching constructs an acyclic matching,
allowing critical cells. FindCollapses carries out elementary collapses
until no permissible free pair remains. The certificate identifies every
pair. The number of critical cells is a property of that reduction.
Inclusion maps critical cells to original chains, projection goes the
other way, and homotopy maps the original degree k to degree k+1.
The checker verifies PI=1, IP+dH+Hd=1, both chain-map equations,
grading and critical coordinates. These maps reconstruct representatives.

FilteredMatching specifies one exact scale per original cell in basis
order. It checks every incidence, pairs only equal scales and checks
filtration preservation of all three maps. MorseBarcode reduces the
resulting critical boundary over the indicated field. For a triangle
with scales (0,0,0,0,0,1,2), pairing vertices 1,2 with edges 3,4
preserves the interval [1,2) in degree one.

### Cohomology and cup products

Chapter 261 accepts the same finite chain objects as homology.
`\operatorname{Coboundary}_{R}(k,K)` returns the transpose of the
boundary in degree k+1, in the original bases. Over a rational or prime
field F, CocycleBasis, CoboundaryBasis and CohomologyBasis return
column representatives. Over the integers, `\operatorname{Cohomology}_{\mathbb{Z}}(k,K)`
returns the group, including torsion, by two integral Smith reductions.

`\operatorname{CohomologyUCT}_{\mathbb{Z}}(k,K)` gives the three
groups between the zero endpoints of the integral universal-coefficient
sequence for the finite free chain complex of K. The order is
`(Ext^1(H_{k-1},Z),H^k,Hom(H_k,Z))`, with the trivial group written
as `\{0\}`. The degree is nonnegative, with ordinary homology
zero below degree zero.

```latex
\operatorname{CohomologyUCT}_{\mathbb{Z}}(2,\operatorname{ChainComplex}(1,0_{1\times 1},\begin{pmatrix}2\end{pmatrix}))
```

In this example the three groups are
`(\mathbb{Z}/2\mathbb{Z},\mathbb{Z}/2\mathbb{Z},\{0\})`.
The left map composes a form on boundaries with the degree-k boundary.
The right map restricts cocycles to cycles and passes to homology. The
checker verifies the complexes and the two linked integral Smith
reductions. The torsion factors in the first reduction give the left
term, and the rank of the free part of homology gives the right term.
The middle group splits after choosing lifts of a basis of the right
term. The sequence uses its natural maps, and the displayed direct
sum is a statement of the middle group's isomorphism type.

For an ordered simplicial complex the following operations use
Alexander–Whitney's front and back faces. Input columns use the sorted
simplices of the corresponding degree, as for Boundary.

```latex
\operatorname{CupCochain}_{R}(p,q,K,a,b)
\operatorname{CupProduct}_{F}(p,q,K,a,b)
\operatorname{CupTable}_{F}(p,q,K)
```

CupCochain works over the integers and the supported fields and verifies
the signed cochain Leibniz identity. CupProduct requires two cocycles and
returns their coordinates in a certified quotient basis in degree p+q.
CupTable takes the certified bases of both factor groups, uses the same
basis when p=q, and places the product of columns i,j in column
`i * dim(H^q) + j` (zero-based). The certificate includes the actual bases
and the checker also verifies graded commutativity in the quotient.
For the triangulations in the test corpus, the rational torus table in
bidegree (1,1) is (0,−1,1,0), the wedge table vanishes, and the table for
the real projective plane over the field of two elements is (1).

For a graded chain map f from K to L,
`\operatorname{CohomologyPullback}_{F}(k,K,L,f)` gives the matrix from
the cohomology of L to that of K. The map uses the same notation as
IsChainMap. On ordered simplicial complexes,
`\operatorname{CupNaturalityDefect}_{F}(p,q,K,L,f)` computes the
coordinates of f*(a cup b) − f*(a) cup f*(b) on all pairs of factor
basis classes. Zero verifies naturality in that bidegree. For example
the chain map multiplying a point by 2 has defect −2 on its rational
degree-zero unit.

### Cubical homology on an integer grid

`\operatorname{CubicalComplex}(\{([0,1],[0,1]),([1,2],0)\})` generates
a square and an attached unit edge, together with all faces. A factor is
an integer point or a closed interval with consecutive integer endpoints.
All generators have the same number of factors. A list can use angle
brackets for the product tuple, including `\langle\rangle` for the
unique zero-factor product. The empty generator list gives the empty
complex. Repeated cells have one basis element.

Betti, EulerCharacteristic, Boundary, the homology and basis queries,
and typed graded maps all accept cubical presentations. Each cell has the
product orientation in axis order. The boundary of an interval is its
upper endpoint minus its lower endpoint. An interval's contribution is
multiplied by −1 for each preceding interval factor. Bases are ordered by
degree, then lexicographically by factors, with point a preceding [a,a+1],
which precedes point a+1. A version-1 cubical-chain certificate binds the
grid cells and the complete generated closure to these differentials.

For a scalar field on grid vertices, use
`\operatorname{CubicalLowerStar}(C,\operatorname{VertexValues}(t_0,\ldots,t_{n-1}))`
in any persistence query. Here C is a CubicalComplex and the values list
has exactly one scale per vertex, in lexicographic grid-coordinate order.
Each cell enters at the maximum of its vertex values. The persistence
calculation uses the oriented cubical boundary. For a two-by-two patch
of squares with central vertex 1 and all boundary vertices 0, the
degree-one barcode is `([0,1))`.

### Persistent homology of finite filtrations

Chapter 260 accepts an ordinary homology degree and a rational or prime
coefficient field. A filtration lists pairs of entry scale and simplicial
complex. Each stage contains the previous stage. Scales may repeat. They
are integers, rational fractions or signed square roots of nonnegative
rational fractions. Their reduced numerator and denominator must fit the
scale index. Every comparison uses integer arithmetic.

```latex
\operatorname{Persistence}_{F}(k,\operatorname{Filtration}((r_0,K_0),(r_1,K_1)))
\operatorname{PersistenceDiagram}_{F}(k,\operatorname{TruncatedFiltration}((r_0,K_0),(r_1,K_1)))
\operatorname{PersistentBetti}_{F}(k,t,\operatorname{RipsFiltration}(P))
\operatorname{PersistenceCycles}_{F}(k,\operatorname{RipsFiltration}(P))
```

For RipsFiltration, P is a matrix whose rows are distinct points in rational
Euclidean coordinates. At radius r, a simplex enters as soon as every
pairwise distance is at most r. All cliques through dimension k+1 are
included. For degree 1, the square with rows (0,0), (1,0), (1,1), (0,1)
has barcode `([1,\sqrt{2}))`. Its degree-zero barcode has three copies
of `[0,1)` and one copy of `[0,+\infty)`.

MetricRipsFiltration(D) accepts a rational square distance matrix. The
checker verifies separation, symmetry and all triangle inequalities before
constructing its cliques. CechFiltration(P) uses the radius of closed
Euclidean balls. The threshold of a simplex is the radius of a smallest
enclosing ball of its points. Its certificate gives the center and
nonnegative barycentric weights on boundary points. Pairwise intersection
alone is insufficient to certify a simplex.

AlphaFiltration(P) uses the nerve of balls restricted to their **closed**
Voronoi cells. Each reported event carries the nearest common Voronoi
center and its affine optimality witness. An empty intersection carries
a nonnegative linear combination of its inequalities yielding a
contradiction. Ties retain all simplices sharing a center. The resulting
nerve can have higher-dimensional simplices at cospherical events. For
unit equilateral points, the Čech H1 interval is
`[\frac{1}{2},\sqrt{\frac{1}{3}})`. The Rips edges and triangle enter
together at 1. The calculated objects refer to the supplied point set,
metric and radius convention.

For homology of the union of closed Euclidean balls, use
`\operatorname{BallUnionBetti}_{F}(k,r,\operatorname{ClosedBalls}(P))`
or replace `ClosedBalls` with `VoronoiBalls`. P lists pairwise distinct
rational centers in a common Euclidean space and r is a nonnegative rational
radius or square root of a rational. F is the rational field or a prime field.
The finite convex nerve theorem applies because every ball is compact convex
and every nonempty intersection is convex. In the second cover each ball is
intersected with its closed Voronoi cell. Every covered point lies in the
restricted ball of a nearest center, so this cover has the same union.
The checker reconstructs all nonempty intersections through k+2 members,
which determine the kernel and image for degree k. The reported Betti number
belongs to that union at exactly the displayed closed radius.

Persistence returns the complete tuple of half-open intervals in
birth/death order, omitting intervals of duration zero. PersistenceDiagram
gives the corresponding pairs of endpoints. An untruncated filtration
continues constantly after its final stage. Its surviving classes have
infinite death time. In a TruncatedFiltration, a surviving class appears
as `\operatorname{Alive}(b,t)` with last observed scale t. PersistentBetti
counts the active intervals at the requested scale, including births and
excluding deaths. It accepts a truncated observation through its last scale.

PersistenceCycles gives one representative per reported interval. The
matrix rows are the degree-k simplices in their filtration order. The
columns follow barcode order, with equal intervals ordered by birth-column
index. A finite bar uses the reduced boundary which kills its class.
A surviving class uses the transformed cycle column at its birth.

Every version-1 persistence certificate binds the source, complete simplex
lists, filtered column indices and lowest pivots. A column operation
`cancel h` eliminates the current pivot using the indicated earlier column
of the same degree. Replaying these operations verifies an invertible,
upper-triangular change of basis and the reduced boundary. The `pairs`
list links the output intervals to their birth and death columns. A death
index of −1 means the class remains alive at the last stage. The
standalone checker verifies completeness of the barcode, representatives
and the Rips clique complexes from the original point coordinates.

The default uses sparse boundary reduction. To choose another strategy,
wrap the filtration operand in `\operatorname{Clearing}(F)`,
`\operatorname{Compression}(F)` or `\operatorname{ImplicitCohomology}(F)`.
Clearing visits degrees in descending order and uses an already verified
death pivot to skip its birth column. Compression works on positive
coordinates and the checker replays its cancellations on the full
boundary. ImplicitCohomology generates a simplicial coboundary column
from the cofaces when required, reduces the reverse-ordered transpose
and translates its pairs back to the original filtration. If cycle
representatives are requested, an additional primal change of basis is
checked against the chosen strategy's pairs.

### Independent alternating powers and rational weights

Integer affine phases have a shared semantic form:
`(-1)^(a n+b)=cos(pi(a n+b))` for integer `a,b`, including negative exponents.
The original power remains in the certificate. Even slopes produce a constant
sign, odd slopes alternate, and noninteger phases are not silently extended.

The numerical criteria also compose positive rational weights with logarithmic
monomials. A rational factor of degree `d` is `C n^d(1+O(1/n))`, with
logarithmic derivative `d/n+O(1/n^2)`. This establishes eventual monotonicity
when the combined weight tends to zero, so Leibniz and Dirichlet apply without
assuming monotonicity of an arbitrary bounded perturbation. Every original
polynomial denominator is checked from the first declared index. Before
collecting powers or passing to an asymptotic or partial-fraction criterion,
the original term retains a nonzero obligation for each division. The inner
divisor of `0/(1/(n-h))` excludes the integer `h`, including when that
index occurs after the first term. An open divisor obligation leaves the
criterion inconclusive.

```latex
\sum_{n=1}^{\infty}(-1)^n/\sqrt n\in\mathbb{R}
\sum_{k=2}^{\infty}(-1)^{5k-1}/\ln k\in\mathbb{R}
\sum_{n=1}^{\infty}(-1)^n n/(n^2+1)\in\mathbb{R}
```

All three now receive independent `series-criterion` certificates, as do
corresponding false conclusions and even-phase divergences. The regression
groups are `analysis1/test_alternating_series_certificates` and
`checker/test_alternating_series_certificates`: 26 public positive/false/domain
cases, three independent fixtures and nine mutations.

Version 2 of `series-criterion` stores the complete LaTeX request in
`source` as a byte count and hexadecimal data. The checker independently
parses the bound variable, the first integer, the full original summand
and the asserted relation. It checks the integer domains of factorials
and binomials at every index, including factors multiplied by zero.
For an assertion, `answer 0 -` accompanies the verified truth value.
For a bare series, `answer` contains the complete printed formula,
which the checker reads as a true assertion about the same series.
The unversioned format certifies its encoded term, index and claim only.
The expected-request interface also covers `rational-order` and
`radical-field`. For an algebraic evaluation, the expected result is the
exact displayed answer. For a comparison, it is the independently verified
Boolean result.

A caller can bind one certificate to its own request and result with
`checker --expect SOURCE RESULT FILE`. Boolean results use `true` or
`false`. A solved request uses the full printed answer.

A `series-conjunction` version 1 certificate contains the complete
source, the number of parts and the one-based `falsified` position.
A position of zero requires a source-bound child proving every fact in
order. A positive position requires a source-bound refutation of that
fact and independently established domains for the other series.
A child answers the exact portion of the source assigned to it.
The regression groups `analysis1/test_series_source_binding`,
`checker/test_series_source_binding`, `analysis1/test_series_combinatorial_domains`
and `checker/test_series_combinatorial_domains` exercise these contracts.

The regression groups `analysis1/test_state_independent_recurrences` and
`analysis1/test_phase_scratch` cover zero-coefficient recurrence forcing,
certified false conclusions, source mutations, invalid initial domains,
phase-trial memory rollback and work that remains charged after rollback.
