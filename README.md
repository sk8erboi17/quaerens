# Quaerens

Quaerens is an offline C11 engine for mathematics, program verification and physical modelling. It reads [formal LaTeX](INSTRUCTION.md) and can export certificates for an [independent checker](quaerens/checker.c).

## Build and run

```sh
cc -std=c11 -O2 -o mathresearcher quaerens/main.c
cc -std=c11 -O2 -o checker quaerens/checker.c

printf '%s\n' '\item $\displaystyle \{x \in \mathbb{R} \mid x^2-5x+6=0\}$' > equation.tex
./mathresearcher --certificates roots.cert equation.tex
./checker roots.cert
```

- **Math** finds both roots, $x=2$ and $x=3$. The checker prints `ACCEPTED`. Add `--proofs proof.pdf` to the solver command for a [worked solution](examples/) with [figures](docs/FIGURE_COVERAGE.md). PDF compilation requires Tectonic or pdfLaTeX.
- **CS** verifies [Hoare triples](INSTRUCTION.md#512-programs-and-hoare-triples) with `--cs` and derives [equivalent algorithms](INSTRUCTION.md#deriving-equivalent-algorithms-over-finite-index-sets) with `--cs --derive`.
- **Physics** checks [units and physical systems](INSTRUCTION.md#quaerens-physics) with `--physics`. The [dynamics guide](docs/PHYSICS_DYNAMICS.md) shows how to request a numerical trajectory, check initial constraints, validate an endpoint or prove a hybrid invariant.

On Apple silicon, [q4](qwen4/README.md#choosing-a-model) lets you ask questions in plain language with Qwen4 or Mistral 5 Nano. In `--quaerens` mode, check that the certified formula matches your question.

## Regression tests

**1,974 of 1,974 groups passed** on 24 December 2026, including 661 compiled with the checker alone. [Results and scope](docs/VALIDATION.md#24-december-2026-physical-dynamics-and-mathematical-scope)

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror -o /tmp/quaerens-tests quaerens/tests/all_tests.c
/tmp/quaerens-tests --jobs 9
```

![Quaerens Math, 601 test groups by field](assets/quaerens_math.png)

![Quaerens CS and hardware, 155 test groups by field](assets/quaerens_cs.png)

[Architecture](docs/ARCHITECTURE.md) · [Limits](docs/BUDGET_AND_LIMITS.md) · [Roadmap](docs/RESIDUAL_PLAN.md) · [History](docs/VALIDATION.md#project-history)
