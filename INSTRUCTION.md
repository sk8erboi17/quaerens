# Instructions: how to write the input and how to use the engine

This document specifies the input of mathresearcher (Quaerens): what to
write, in which notation, and what to expect back.

One principle governs it: **the statement is given already formalized**.
Every letter is quantified (`\forall`, `\exists`) or declared by a
hypothesis. The set each letter ranges over is written (`\mathbb{N}`,
`\mathbb{Z}`, `\mathbb{R}`, ...). What is asked is inside the formula, not in
the words around it. The reader still accepts some prose (section 6), so
that textbook statements can be read. New input should use the formal form,
which the program reads without guessing.

The verdict next to each example is the one the program gives today. Several
thousand more statements, true and false, are in `tests/all.tex`, one
section per field. They are the most complete reference.

The program's messages are in Italian. This document quotes them as printed
and translates them.

---

## 1. Building

You need a C compiler (GCC or Clang) and nothing else.

```sh
cc -std=c11 -O2 -o mathresearcher main.c   # the program (main.c includes the other four files)
cc -std=c11 -O2 -o checker checker.c       # the independent checker, on its own
```

Only the PDF document needs a LaTeX compiler (`tectonic` or `pdflatex`).
Without one, the `.tex` file is still written.

## 2. Using the program

```sh
./mathresearcher exercises.tex                                   # one verdict per statement
./mathresearcher --proofs results.pdf exercises.tex              # also the document with proofs and plots
./mathresearcher --full-proofs results.pdf exercises.tex         # the document with the full record of steps
./mathresearcher --plain-proofs results.pdf exercises.tex        # the document with the proofs only, no explanations
./mathresearcher --certificates certificates.cert exercises.tex  # also writes the accepted certificates
./mathresearcher                                                 # a single statement, read from stdin
./checker certificates.cert                                      # re-checks the certificates without the engine
```

- **Options** go **before** the files, each followed by its value. Give
  only one kind of document (`--proofs`, `--full-proofs` or
  `--plain-proofs`). Several files can follow, and each one gets its own
  summary line.
- **From stdin** you type only the formula, on one line, without `\item` or
  `$...$`. For example: `\forall n \in \mathbb{N}\ (2^{n} \ge n + 1)`. The
  program prints the verdict and the proof.
- **The document**: if the name ends in `.pdf`, the program writes the
  `.tex` with the same name and compiles it. The plots are in a second PDF,
  `<name>-plots.pdf`, which the document includes.
- **Exit code**: 0 only if every statement is `DIMOSTRATO` (proved) or
  `RISOLTO` (solved), otherwise 1. A false statement also gives 1. `checker`
  exits with 0 only if it accepts every certificate in the file.
- **Budgets**: options that take a positive number. They are rarely needed.

  | Option | What it controls | Default |
  |---|---|---|
  | `--model-work N` | work of the finite-model search (SAT) | 20,000,000 operations |
  | `--model-memory BYTES` | memory of that search | 128 MiB |
  | `--model-steps N` | re-evaluating a statement on a model that was found | 40,000,000 elements |
  | `--verification-work N` | numerical re-check of the proofs | 20,000,000 visits |
  | `--saturation-work N`, `--saturation-memory BYTES` | proofs by saturation | |
  | `--stack-budget BYTES` | reading depth (nested parentheses) | 4 MiB |

  When a budget runs out the verdict is `NON DIMOSTRATO` (not proved), never
  a wrong one. A larger budget only lets the computation finish. It never
  makes anything else accepted.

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
   `$...$` without `\displaystyle`, is prose. The answer is then
   `NON SUPPORTATO` (not supported), except in the cases of section 6.
2. **Nothing after the formula** in the formal form. Conditions go inside
   the formula, as the premise of an `\implies` or as the set of a
   quantifier.
3. **No `\item` outside the list.** The reader takes everything after an
   `\item` as a statement. `%` comments are ignored.
4. **LaTeX syntax only.** Do not use Unicode characters such as `ℕ`, `≤`
   or `∀`.
5. **Function studies** label each item with its section, for example
   `\item[Positività] $\displaystyle \{x \in \mathbb{R} \mid x^{2} - 1 > 0\}$`.
   The labels are Italian words. The document puts them in this order:
   `Dominio` (domain), `Simmetrie` (symmetries), `Intersezioni con gli assi`
   (axis intercepts), `Positività` (positivity), `Negatività` (negativity),
   `Zeri` (zeros), `Limiti e continuità` (limits and continuity),
   `Asintoti` (asymptotes), `Derivata prima` (first derivative),
   `Derivata seconda` (second derivative). The program adds the
   `Grafico finale` (final graph) itself.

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

- integers and fractions (`\frac{a}{b}`), letters, `+` and `-`;
- products, by juxtaposition (`2x`) or with `\cdot` or `\times`;
- powers `a^{b}`, roots `\sqrt{x}` and `\sqrt[n]{x}`, and absolute value
  `|x|` or `\left|x\right|`;
- factorials `n!`, binomials `\binom{n}{k}`, Fibonacci numbers `F_{n}` and
  harmonic numbers `H_{n}`;
- sums `\sum_{k=1}^{n}` and products `\prod_{k=1}^{n}`;
- the constants `\pi` and `e`;
- the functions `\sin`, `\cos`, `\tan`, `\cot`, `\arcsin`, `\arccos`,
  `\arctan`, `\arccot`, `\ln` (natural logarithm) and `\log_{b}` (base `b`).

Note: `\log` without a base is base 10.

Parentheses `( )`, `\left( \right)` and `\{ \}` can be used freely for
grouping.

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
```

Some statements are proved by induction, with the same method as the prose
form (rule 18n-2). They have this shape:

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

Inequalities carry a certificate when the inductive step is made of
polynomials in `n` (rule 25d, section 15b of `checker.c`): `n! \ge 2^{n-1}`,
`2^{n} \ge n^{3}` from `n = 10`, `\sum_{k=1}^{n} \frac{1}{k^{2}} \le 2 - \frac{1}{n}`.
With a square root in the step, as in
`\sum_{k=1}^{n} \frac{1}{\sqrt{k}} \ge \sqrt{n}`, the statement is proved and
the verdict says why the certificate is missing.

A false statement gets `FALSO` (false) with a counterexample:
`\forall n \in \mathbb{N}\ (2^{n} > n^{2})` gives "controesempio n = 2"
(counterexample n = 2).

These are not taken as inductions. Other rules decide them, or the answer is
`NON SUPPORTATO`.

- A set with no smallest element and no premise:
  `\forall n \in \mathbb{Z}\ (2^{n} \ge -n)`.
- A premise whose integer solutions leave a hole or stop:
  `n^{2} \ne 4`, `n \le 10`.
- A set with an integer removed at or after the base case:
  `\mathbb{N} \setminus \{2, 3, 4\}`.
- One quantifier over two claims joined by `\land`:
  `\forall n \in \mathbb{N}\ (2^{n} \ge n + 1 \land n! \ge 1)`. Write one
  quantifier per claim, as in the last line of the example above.

Two or more statements joined by `\land`, each with its own quantifiers, are
proved one part at a time (rule 20a), when no rule reads them all together.
The verdict lists the parts,
`DIMOSTRATO una parte alla volta: [1: ...] [2: ...]`, and the certificate is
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
```

Rule 18p-18 decides statements with one integer variable, also after a
`\lnot`, when the comparisons are between polynomials with integer
coefficients. It tries every integer up to the bound where the roots lie,
and the checker repeats the count.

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
is `RISOLTO`, and the solutions are written as a textbook would write them.

To check a textbook's answer, write the equivalence
`\forall x \in \mathbb{R}\ (C \iff \text{solutions})`.

### 5.4 Trigonometry

```latex
\{x \in \mathbb{R} \mid \sin x = \frac{1}{2}\}                             % solved, with an integer k
\forall x \in \mathbb{R}\ \left(\sin^{2} x + 4\sqrt{3}\sin x \cos x + \cos^{2} x + 2 = 0 \iff
    \exists k \in \mathbb{Z}\ \left(x = \frac{2}{3}\pi + k\pi \lor x = \frac{5}{6}\pi + k\pi\right)\right)
```

Periodic solutions are written with `\exists k \in \mathbb{Z}`.

### 5.5 Derivatives, limits, integrals

With a right-hand side the program checks the result. Without one it
computes it (`RISOLTO`).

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

### 5.6 Functions of several variables

```latex
f(x, y) = x^{2} y + (3x + 5y)^{2} \implies f_{x} = 2xy + 18x + 30y \land f_{y} = x^{2} + 30x + 50y
f(x, y) = x^{3} + y^{3} + xy \implies \nabla f(0, 0) = (0, 0) \land \det H_{f}(0, 0) < 0
```

The function is defined in the premise. The claims are about partial
derivatives, the gradient (`\nabla`) and the Hessian (`H_{f}`).

### 5.7 Sets

```latex
(S \setminus T) \setminus V = S \setminus (T \cup V)                       % proved for every choice of the sets
(S \cup T) \cap S = S
\exists V \left( S \cup V = S \right)                                      % "there is a set": no certificate
```

Capital letters without a subscript are sets. The operations are `\cup`,
`\cap`, `\setminus`, `\subseteq`, `\mathcal{P}(S)` and `\times`.

### 5.8 Maps, relations, structures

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

### 5.9 Matrices and linear systems

```latex
\det \begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix} = -2
\begin{pmatrix} 1 & 1 & 2 \\ 1 & 0 & 1 \\ -2 & 4 & 0 \end{pmatrix}^{-1} =
    \begin{pmatrix} -2 & 4 & \frac{1}{2} \\ -1 & 2 & \frac{1}{2} \\ 2 & -3 & -\frac{1}{2} \end{pmatrix}
\{(x, y, z) \in \mathbb{R}^{3} \mid \begin{cases} x + y + z = 1 \\ 3x + 3y - 2z - 2 = 0 \\ z = 1 \end{cases}\} = \emptyset
\{x \in \mathbb{R}^{3} \mid \begin{pmatrix} 1 & 1 & 1 \\ 2 & 0 & 1 \\ 3 & -1 & 1 \\ 2 & 4 & 3 \end{pmatrix} x = 0\}
    = \{t (1, 1, -2) \mid t \in \mathbb{R}\}
```

### 5.10 Indices and tensors

```latex
\varepsilon_{ijk}\varepsilon_{ijk} = 6
g_{ij} = \operatorname{diag}(1, 1) \land A^{i} = (1, 2) \land B_{i} = (3, 5) \implies A^{i} B_{i} = 13
```

The Einstein convention applies: a repeated index is summed. The metric and
the components are given in the premise.

### 5.11 Probability and statistics

Statements in this field use named operators, such as
`\operatorname{Mean}` and `\mathbb{E}[X \mid \mathcal{G}]`. The accepted
forms are those of the `mathematical_statistics` section of
`tests/all.tex`.

## 6. Prose the reader still accepts

Only two forms are accepted, and they exist for textbook statements. For new
input, prefer the formal form of section 5.1.

```latex
\item \[ \sum_{k=1}^{n} (2k-1) = n^{2} \] per ogni intero $n \ge 1$.
\item Let $a_0=1$ and $a_{n+1}=2a_n+1$. Then $a_n=2^{n+1}-1$ for every integer $n\ge0$.
```

**A formula followed by words.** "per ogni intero `$n \ge b$`" (for every
integer) gives the variable and the base case. Without it, the variable is
`n`.

Any other text may only **restrict** the statement. It must be a premise
opened by "per", "con", "se", "dove" or by "for", "with", "if", "where".

- Text that would widen the statement or add a claim gives
  `NON SUPPORTATO`. Examples: "oppure" (or), "e inoltre" (and also), a
  second equality.
- A condition the reader does not understand leaves the statement provable,
  but never `FALSO`.

**A sequence defined by a recurrence.** The text reads "Sia/Let ... e/and
... . Allora/Then ... per ogni intero/for every integer $n \ge q$", with the
formulas between dollar signs.

The equivalent formal form gets the same verdict, the same base case and the
same certificate. The tests check this statement by statement.

## 7. The answers

The program prints one line per statement, then a summary.

| Verdict | Meaning |
|---|---|
| `DIMOSTRATO` (proved) | the proof was built and re-checked |
| `RISOLTO` (solved) | the answer was found and re-read: solutions, derivative, antiderivative or limit |
| `FALSO` (false) | the statement is false, with a counterexample when there is one to show |
| `NON DIMOSTRATO` (not proved) | the method applies but does not close, or a check did not pass |
| `NON SUPPORTATO` (not supported) | the statement uses notation or reasoning out of reach; the reason follows |

The verdict also says **which method** was used and **whether there is a
certificate**:

```
DIMOSTRATO per induzione su n >= 1; certificato verificato: definiti e uguali per ogni n
DIMOSTRATO con il conto completo sugli interi; certificato verificato
DIMOSTRATO con le regole sui quantificatori; senza certificato
FALSO: controesempio n = 2; certificato verificato
```

In English: proved by induction on n ≥ 1, certificate checked, both sides
defined and equal for every n (for an inequality, "nel verso
dell'enunciato": in the direction the statement says); proved by a complete count over the integers,
certificate checked; proved with the quantifier rules, without a
certificate; false, counterexample n = 2, certificate checked.

- **"certificato verificato"** (certificate checked) means the result was
  re-checked by the independent checker `checker.c`, which shares no code
  with the engine. The comment at the top of `checker.c` states exactly
  what an accepted certificate proves, including its hypotheses (for
  example "equal where both sides are defined").
- **"senza certificato (...)"** (without a certificate) means the engine
  re-checked the result by a second method, but the certificate notation
  does not cover it. The reason follows in parentheses.
- **`NON SUPPORTATO`** says nothing about whether the statement is true. It
  says what the reader or the engine cannot handle. Rewriting the statement
  in one of the forms of section 5 is often enough.
- **"ATTENZIONE: ... passi ... scartati"** (warning: ... steps ...
  discarded) may appear at the end. It means an engine step failed its
  independent check. The verdict of that statement has already been lowered
  to `NON DIMOSTRATO`.

## 8. Known limits of the formal notation

Written this way, the following statements are not yet handled as one would
expect. The answer is `NON SUPPORTATO` or `NON DIMOSTRATO`, never a wrong
verdict.

- **One quantifier over claims joined by `\land`**:
  `\forall n \in \mathbb{N}\ (2^{n} \ge n + 1 \land n! \ge 1)`. Write
  `\forall n \in \mathbb{N}\ (2^{n} \ge n + 1) \land \forall n \in \mathbb{N}\ (n! \ge 1)`
  instead (section 5.1).
- **Order relations with more than one variable**, or over the integers with
  expressions that are not polynomials (outside the induction of section
  5.1).
- **Inequalities by induction with a square root, a logarithm or `\pi` in
  the inductive step** are proved, but without a certificate: the
  certificates of inequalities need polynomials in `n` there. Inequalities
  by induction with a parameter, such as Bernoulli's inequality with a
  letter, are not handled yet.
- `README2.md`, section "Cosa non fa ancora" (what it does not do yet),
  lists the other limits, field by field.
