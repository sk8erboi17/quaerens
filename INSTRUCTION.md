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
thousand more statements, true and false, are in `tests/all.tex`, one
section per field. They are the most complete reference.

The program's messages are in English, and this document quotes them as
printed.

---

## 1. Building

You need a C compiler (GCC or Clang) and nothing else.

```sh
cc -std=c11 -O2 -o mathresearcher main.c   # Quaerens Math (main.c includes core.c, parser.c, output.c, plot.c, checker.c)
cc -std=c11 -O2 -o quaerens-cs cs.c        # Quaerens CS, the engine of programs (cs.c includes main.c)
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
./quaerens-cs programs.tex                                       # one verdict per Hoare triple (section 5.12)
./quaerens-cs --certificates programs.cert programs.tex          # also the certificates of the verification conditions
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
  `<name>-plots.pdf`, which the document includes. None of these files, and
  not the certificate file, may be one of the input files: the program
  refuses before writing anything (`--plain-proofs exercises.pdf
  exercises.tex` would overwrite the input). Only the name is compared, up to
  a leading `./`; the same file reached by another path is not recognised.
- **Exit code**: 0 only if every statement is `PROVED` or `SOLVED`,
  otherwise 1. A false statement also gives 1. `checker`
  exits with 0 only if it accepts every certificate in the file.
- **Budgets**: options that take a positive number. They are rarely needed.

  | Option | What it controls | Default |
  |---|---|---|
  | `--model-work N` | work of the finite-model search (SAT) | 20,000,000 operations |
  | `--model-memory BYTES` | memory of that search | 128 MiB |
  | `--model-steps N` | re-evaluating a statement on a model that was found | 40,000,000 elements |
  | `--verification-work N` | numerical re-check of the proofs | 20,000,000 visits |
  | `--saturation-work N`, `--saturation-memory BYTES` | proofs by saturation | |
  | `--telescoping-work N` | search for a creative telescoping relation (sums whose term depends on `n`) | 4,000,000,000 operations |
  | `--stack-budget BYTES` | reading depth (nested parentheses) | 4 MiB |

  When a budget runs out the verdict is `NOT PROVED`, never a wrong one. A larger budget only lets the computation finish. It never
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
   or `∀`.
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
  `checker`. Beyond them the verdict is `UNSUPPORTED: numbers too large for
  exact computation`, never a rounded result. Where a small integer is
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
numbers) is left `NOT PROVED`.

```latex
\forall x \in \mathbb{Z}\ (0 \le x \bmod 3 \land x \bmod 3 < 3)                  % proved by 18p-23
\forall x, y \in \mathbb{Z}\ (y \ne 0 \implies x = y(x \operatorname{div} y) + x \bmod y)
\forall x, y \in \mathbb{Z}\ ((x \operatorname{xor} y) \operatorname{xor} y = x)
```

`\gcd(a, b)` is never negative, and `\gcd(0, 0) = 0`;
`\operatorname{lcm}(a, b)` is never negative, and is `0` when `a` or `b`
is `0`. Their arguments must be integers given as numbers, or computations
that give one (`\gcd(2^{10}, 6!)`): the extended Euclidean algorithm finds
`u` and `v` with `g = u a + v b`, the proof writes them, and the
certificate carries them, so the checker only has to see that `g` divides
`a` and `b`.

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

To check a textbook's answer, write the equivalence
`\forall x \in \mathbb{R}\ (C \iff \text{solutions})`.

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

### 5.4 Trigonometry

```latex
\{x \in \mathbb{R} \mid \sin x = \frac{1}{2}\}                             % solved, with an integer k
\forall x \in \mathbb{R}\ \left(\sin^{2} x + 4\sqrt{3}\sin x \cos x + \cos^{2} x + 2 = 0 \iff
    \exists k \in \mathbb{Z}\ \left(x = \frac{2}{3}\pi + k\pi \lor x = \frac{5}{6}\pi + k\pi\right)\right)
```

Periodic solutions are written with `\exists k \in \mathbb{Z}`.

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

An integral can have **real parameters**: letters other than the variable
of integration, written with `\forall` in front, over `\mathbb{R}` or
`\mathbb{R}^{+}`, and with the hypotheses `a \neq 0` or `a > 0` (joined by
`\land`) before `\implies`. A letter left free in an integral is a real
parameter too, with no hypothesis.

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
parabolas and cubics through the point; it gives its value when the function
is continuous at the point. A limit that exists at a point where the
function is not defined, such as that of `\frac{x^{2} y}{x^{2} + y^{2}}` at
`(0, 0)`, is `NOT PROVED`: curves never show that a limit exists.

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
`NOT PROVED`, never a proof.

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
- at most 12 different letters in one side, and inside one side no inverse,
  no rank and no division by a letter.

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
`tests/all.tex`. The law of `\operatorname{Mean}_{X\sim L}(g)` is
`\operatorname{Bin}(n,p)`, `\operatorname{Poisson}(m)`,
`\operatorname{Gamma}(a,s)` (shape, scale), `\operatorname{Beta}(a,b)`,
`\operatorname{N}(m,v)` (mean, variance) or `\operatorname{Pareto}(c,k)`
(scale, shape):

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

### 5.12 Programs and Hoare triples

Quaerens CS (`quaerens-cs`) reads Hoare triples about programs written in a
small language of its own, which does not depend on any real programming
language. A triple is one `\item`, in display style like every statement:

```latex
\forall x, n \in \mathbb{Z}\ \{n \ge 0\}\ x := 0;\ \mathbf{while}\ x < n\
  \mathbf{invariant}\ x \le n\ \mathbf{do}\ x := x + 1\ \mathbf{od}\ \{x = n\}
```

- **The prefix** declares every letter of the program and its set:
  `\mathbb{Z}`, `\mathbb{N}_{0}` or `\mathbb{N}` (from 1). A letter is one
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
  | `\mathbf{assert}\ B` | the run fails if `B` is false |
  | `\mathbf{assume}\ B` | the run stops, promising nothing, if `B` is false |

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
  `\operatorname{xor}` of 4.4.
- **Conditions** are comparisons (`=`, `\ne`, `<`, `\le`, `>`, `\ge`, also
  chained: `0 \le i \le n`), joined by `\lnot`, `\land`, `\lor`,
  `\implies`, with `\mathbf{true}` and `\mathbf{false}`.
- **Division by zero.** In a program, a quotient or a remainder by zero has
  no value: the run that computes one fails, like an assertion, and every
  quotient and remainder adds to the verification conditions that its
  divisor is not zero where it is evaluated (its *well-definedness*). The
  connectives are evaluated from the left and stop as soon as the value is
  known: in `y \ne 0 \land x \operatorname{div} y > 1` the quotient is
  computed only where `y \ne 0`, and the condition asks nothing more. A loop
  asks that its condition be defined wherever its invariant holds. In the
  annotations (pre- and postconditions, invariants, measures), which are
  proved and never run, the convention of 4.4 holds: `a \operatorname{div}
  0 = 0`.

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
  condition as precise as possible"). The values that an assignment or a
  declaration overwrites are eliminated.
- `\operatorname{Def}(E)` asks where the expression or condition `E` is
  defined, with the left-to-right evaluation above:
  `\operatorname{Def}(a \operatorname{div} b < 10 \lor d \ne 0)` is
  `b \ne 0 \land (a \operatorname{div} b < 10 \lor d \ne 0)`.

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
answer. A request about a program with a loop is `UNSUPPORTED`: the
condition of a loop is a fixed point, which the books ask to find as an
invariant; with the invariant, the question is a triple.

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
  fails an assertion or takes a letter out of its set.
- `NOT PROVED`: a verification condition is not proved and no run breaks
  the triple. Usually the invariant or the measure is too weak: the reason
  names the condition and, if Quaerens Math finds it false, the state that
  the invariant lets through, checked by evaluating the condition with
  exact integers:

  ```
     1. NOT PROVED: verification condition 3 (loop 1: the invariant and the exit of the loop give what follows) is not proved: the invariant of loop 1 allows i = 101 where the loop ends: $0 \le i$ and $i \ge 100$ hold, and $i = 100$ is false
  ```

The section `programs` of `tests/all.tex` has valid triples
(`hoare_triples`, `division_triples`), false ones (`false_hoare_triples`,
`false_division_triples`), wrong annotations (`wrong_annotations`,
`weak_invariants`), requests with their answers (`requests`, and as
statements `request_answers` and the wrong `false_request_answers`), and
the exercises of three program-verification books (Leino, *Program
Proofs*; Zhang and Zhang, *Logic in Computer Science*, chapter 9; Nipkow
and Klein, *Concrete Semantics*, chapter 12) in the blocks whose names
begin with `book_`.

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
  `\mathbb{N}_{0}`. A letter over the integers stands only in an exponent:
  `f^{k}` depends only on the remainder of `k` modulo a multiple of every
  period, so its values are finitely many. `3 \mid k` is refused.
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
and `book_finite_groups` of `tests/all.tex`, with their false companions,
use every construct.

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
| `NOT PROVED` | the method applies but does not close, or a check did not pass |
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
- **"WARNING: ... proof steps ... were discarded"** may appear at the end.
  It means an engine step failed its independent check. The verdict of that
  statement has already been lowered to `NOT PROVED`.

## 8. Known limits of the formal notation

Written this way, the following statements are not yet handled as one would
expect. The answer is `UNSUPPORTED` or `NOT PROVED`, never a wrong
verdict.

- **Order relations with more than one variable**, except a parameter and
  a variable (rule 18t), comparisons of degree at most two or of degree one
  with every letter under `\forall`, and what can be rewritten into one or
  two letters (section 5.3); or over the integers with
  expressions that are not polynomials (outside the induction of section
  5.1).
- **`\gcd` and `\operatorname{lcm}` with a letter**, such as
  `\forall n \in \mathbb{N}\ (\gcd(n, n + 1) = 1)`: they are computed
  only between numbers. A false statement of this kind can still be
  refuted by a counterexample.
- **Inequalities by induction with a square root, a logarithm or `\pi` in
  the inductive step** are proved, but without a certificate: the
  certificates of inequalities need polynomials in `n` there.
- **Inequalities by induction with a letter** are handled when the letter
  has its own `\forall` over `\mathbb{R}` or `\mathbb{Q}` and its
  hypotheses are bounds by a number (section 5.1). A free letter, a letter
  over the integers, or a hypothesis such as `x^{2} \le 1` is not used; a
  step whose signs need more than the bounds (`x^{2} - x + 1 > 0` for every
  `x`) gives `NOT PROVED`.
- **Limits of sequences of integrals without a closed form** (section
  5.5) whose limit is not `0`, such as
  `\lim_{n \to +\infty} \int_{0}^{1} \frac{x}{1 + x^{2n}} \, dx = \frac{1}{2}`:
  they need the dominated or the monotone convergence theorem, and the
  answer is `NOT PROVED`. So does an integral whose closed form the
  engine cannot show valid for every `n > 0`, such as
  `\int_{1}^{n} \frac{dx}{x}`. The limit `0` is proved by a bound, without
  a certificate.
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
- `README2.md`, section "What it does not do yet",
  lists the other limits, field by field.
