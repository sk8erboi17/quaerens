12 / 09 / 2026 - Start project

14 / 11 / 2026 - First week completed: sign tables, calculus and abstract set theory, with SAT counterexamples and a saturation prover, all re-checked by the independent checker.

03 / 12 / 2026 - The induction suite now proves all 200 statements on logarithms, trigonometry, powers and roots.

- Added proof rules for finite sums and products, recurrences, higher derivatives and integrals.
- Documented independent derivations for the 52 previously open cases.
- The standalone checker accepts 35 certificates. The tests reject 268 generated false variants and 59 explicit false statements.

A prover and solver for mathematical statements written in LaTeX, in dependency-free C: it reads the statements, proves or solves them with the sign table, and re-checks its results. An independent checker verifies proofs covered by its certificate language.
It produces a `.tex`/PDF document with proofs, solutions and plots (drawn by a small matplotlib rewritten in C), backed by tests and fuzz scripts that keep it from ever proving a falsehood.

## Roadmap

The goal is to turn textbook exercises into worked solutions a reader can follow on paper. We currently estimate that Quaerens covers **about 20% of the exercise types we want to support**. This is a planning estimate. The [test collection](tests/) shows what the solver can do today.

| Direction | Fields to develop further |
| --- | --- |
| Algebra and foundations | Elementary algebra, linear algebra, abstract algebra, number theory, set theory |
| Analysis | Differential calculus, integral calculus, multivariable calculus, real analysis, complex analysis |
| Discrete mathematics and geometry | Combinatorics, graph theory, Euclidean geometry, analytic geometry, trigonometry |
| Applied mathematics | Probability, statistics, ordinary differential equations, numerical analysis, optimization |

Contributors interested in writing C are welcome to shape any of these areas.

Licence: BSD 3-clause, see `LICENCE`.
