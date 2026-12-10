---
name: formal-reasoning
description: Proofs, exact computation, correctness and complexity of algorithms, optima, counterexamples, with quaerens; how to write its notation.
python: numpy, scipy, sympy, mpmath
---
# Formal reasoning with quaerens

quaerens is mandatory for formal work: proofs, non-trivial exact computation, correctness, algorithmic and complexity analysis, optima, counterexamples. Your own reasoning may guide what to ask; only its verdicts establish.

## The modes
| mode | use |
|---|---|
| decide (default) | prove, refute or solve each statement, with the proof |
| explain | the same, with the worked solution step by step: to explain it to the user |
| at | a statement (with its quantifier) decided at given values: `values` = `x = 1/2, y = 3` |
| program | Quaerens CS: a Hoare triple about an algorithm; with `values`, the triple is run from that input |
| notation | the guide: no section for its contents, or `section` = 5.12 (programs), 5.3 (equations and inequalities), words of a heading |

## Writing a statement
- LaTeX commands, not Unicode: `\forall x \in \mathbb{R}\ (x^{2} + 1 > 0)`; the body of a quantifier in parentheses.
- `\mathbb{N}` starts at 1, `\mathbb{N}_{0}` at 0.
- A formula alone: no words, no `\text{}`. Numbers as integers or fractions (`1/2`, `\frac{1}{2}`), never decimals. Multiplication `\cdot` or side by side (`2x`, `n(n+1)`), never `*`. Euler's number `e`.
- A quantified letter is one letter without subscript: `\forall a, b \in \mathbb{R}`, not `a_1`.
- A solution set: `\{x \in \mathbb{R} \mid x^{2} - 5x + 6 < 0\}`; with a parameter: `\forall a \in \mathbb{R}\ \{x \in \mathbb{R} \mid a x = 1\}`.
- A computation: `\lim_{x \to 0} \frac{\sin x}{x}`, `\int x e^{x} \, dx`, `\sum_{k=1}^{n} k^{2}` inside an equation to prove.
- One value: write the number itself (`\ln 2 > \frac{1}{2}`), or mode at; not `\forall x\ (x = 2 \implies ...)`.
- A matrix computation is sent as such: `\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}^{2} - ...`.
- An arbitrary function is declared in the premise: `f \colon \mathbb{R} \to \mathbb{R}`; a division by a letter is written as a product.
- Structures given by axioms (groups and others), permutations, arbitrary sequences with epsilon-N: see the guide's contents (5.8, 5.13, 5.19).

## Algorithms: correctness, termination, complexity
Write the algorithm in Quaerens CS's small language (mode program, guide 5.12):
`\forall n, i, s \in \mathbb{Z}\ [n \ge 0]\ i := 0;\ s := 0;\ \mathbf{while}\ i < n\ \mathbf{invariant}\ 0 \le i \le n \land 2 s = i (i - 1)\ \mathbf{decreases}\ n - i\ \mathbf{do}\ s := s + i;\ i := i + 1\ \mathbf{od}\ [2 s = n (n - 1)]`
- `[P] C [Q]` is total correctness (it ends), `\{P\} C \{Q\}` partial. Each loop needs an invariant, and in brackets a measure (`\mathbf{decreases}`).
- Complexity: add a step counter `c` (a ghost letter: `c := c + 1` at the step you count) and prove the bound in the postcondition, `[c = n]`, `[c \le n^{2}]`, `[2 c = n (n - 1)]`; the invariant carries the count so far. A bound proved this way is exact for the program written; say which operation was counted.
- Every keyword of the language in `\mathbf{}` (`\mathbf{while}`, `\mathbf{if}`, `\mathbf{then}`, `\mathbf{else}`, `\mathbf{fi}`, `\mathbf{function}`, `\mathbf{ensures}`), every function's name in `\operatorname{}`, and a `\ ` between words: a bare `while` or `function` is read as letters multiplied ("the letter w is not declared").
- A power with a letter as exponent (`2^{k}`, a logarithm, a floor) is beyond the integer methods; define it as a function in the program and prove with it. This one is PROVED (the number of doublings of 1 before n is passed, i.e. the floor of the base-2 logarithm):
  `\forall n, i, p, k \in \mathbb{N}_{0}\ \mathbf{function}\ \operatorname{P}(k) = \mathbf{if}\ k \le 0\ \mathbf{then}\ 1\ \mathbf{else}\ 2 \operatorname{P}(k - 1)\ \mathbf{fi}\ \mathbf{decreases}\ k\ \mathbf{ensures}\ 1 \le \operatorname{P}(k);\ [n \ge 1]\ i := 0;\ p := 1;\ \mathbf{while}\ 2 p \le n\ \mathbf{invariant}\ 1 \le p \land p \le n \land p = \operatorname{P}(i)\ \mathbf{decreases}\ n - p\ \mathbf{do}\ p := 2 p;\ i := i + 1\ \mathbf{od}\ [\operatorname{P}(i) \le n \land n < 2 \operatorname{P}(i)]`
- Arrays (`\mathbb{Z}^{*}`), functions and methods with contracts: guide 5.12.
- A triple that is FALSE comes with an input that breaks it: that is a counterexample to report.

## When it is not decided
- NOT PROVED / UNSUPPORTED is unknown, never an answer. UNSUPPORTED says why: fix the writing (the guide's section), up to three tries.
- Split into lemmas and special cases, the combining step included (lemmas A and B: also `A \land B \implies C`), all in one call, one per line.
- Beyond the notation: write the proof yourself, then check each computation and lemma; say which steps are yours.
- Numbers for intuition (python3 in the shell) are fine after the statement was sent; they never establish anything.

## The answer
Write it from the worked solution, as a mathematician would, without naming the tool or citing [Qn]; q4 prints the verdicts after it. Say what is not established.
