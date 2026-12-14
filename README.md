# Quaerens

I started this project to bring mathematics and theoretical computer science together in a formal language.

- [Quaerens](quaerens/) contains Math, CS and Physics. This directory contains `main.c`, the independent `checker.c`, and the [test suite](quaerens/tests/).
- [q4](qwen4/) is the Qwen4 inference engine.

## Build and test Quaerens

Run these commands from the repository root.

```bash
cc -std=c11 -O2 -o quaerens-cli quaerens/main.c
cc -std=c11 -O2 -o checker quaerens/checker.c
cc -std=c11 -O2 -Wall -Wextra -Werror -o /tmp/all_tests quaerens/tests/all_tests.c
/tmp/all_tests
```

Quaerens Math and Quaerens CS use the same mathematical kernel. A proof or a computed enclosure can be replayed with the standalone checker. The formal input and CLI are described in [INSTRUCTION.md](INSTRUCTION.md). See the [architecture](docs/ARCHITECTURE.md) and [work budgets and remaining limits](docs/BUDGET_AND_LIMITS.md) for the scope of each method.

## Generate a proof PDF

```bash
./quaerens-cli --proofs proof.pdf statements.tex
./quaerens-cli --cs --proofs program-proof.pdf triples.tex
```

Quaerens writes the proof source and draws its figures as vector PDF pages in C. Tectonic or pdfLaTeX compiles the final document. Use a `.tex` output name to write the source and its figure pages without running a LaTeX compiler.

Figures are numbered within each input section. The proof uses those numbers to explain, for example, a product in a Cayley graph, a divisibility path in a Hasse diagram, or the basis columns that determine a matrix rank. The current coverage also includes solution plots, phase projections of verified ODE solutions, face identifications on triangulated surfaces, signed boundary matrices, and exact Quaerens CS counterexample executions. [Figure coverage](docs/FIGURE_COVERAGE.md)

## Run Qwen4

On Apple silicon, you need a C11 compiler, Make, CMake, and Ninja. Obtain the Qwen4-35B-A3B weights in GGUF format separately. If the weights come in multiple shards, keep them in the same directory and pass the first shard to `-m`.

```bash
cd qwen4
make
model=/path/to/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf
./build/q4 -m "$model" --chat
```

For a conversation with Quaerens as the only tool, run these commands from `qwen4/` with the same model path.

```bash
make quaerens
./build/q4 -m "$model" --quaerens --effort low --temp 0
```

The verdict table identifies the [formal statement](INSTRUCTION.md) submitted to Quaerens. A checked certificate applies only to that statement. Use `--agent` for the separate development workflow with project files and shell access.

I tested two Qwen4-35B-A3B GGUF builds. [Unsloth's UD-Q4_K_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-Q4_K_M) and [antirez's Q4_K Routed BF16](https://huggingface.co/antirez/qwen4-35b-a3b-gguf/blob/main/Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf) are available on Hugging Face.

For text completion, image prompts, and other options, see the [q4 guide](qwen4/README.md#use).

## Regression coverage

The suite includes groups compiled with the independent checker alone. Run `/tmp/all_tests --list` to see the registered groups. Each group can cover multiple formulas, programs or certificates. The distribution charts below record the earlier 931-group baseline. [Roadmap progress and regression records](docs/RESIDUAL_PLAN.md#results-from-the-resumed-work)

The current engine checks coverage of parallel affine integer bounds by congruence, including restricted parameter classes and periods larger than a machine integer. It also certifies exceptional fibers in supported rational plane graphs, further real and complex solution sets, exact parameter cases, and program verification conditions. [Formal input and certificate coverage](INSTRUCTION.md)

### Quaerens Math

![Quaerens Math test distribution](assets/quaerens_math.png)

| Field | Test groups | Share |
| --- | ---: | ---: |
| Calculus and real analysis | 101 | 21.5% |
| Linear algebra and matrices | 81 | 17.2% |
| Algebra, logic and sets | 72 | 15.3% |
| Real equations and inequalities | 59 | 12.6% |
| Compositional proof search | 42 | 8.9% |
| Number theory and arithmetic | 39 | 8.3% |
| Trigonometry and geometry | 32 | 6.8% |
| Multivariable calculus and tensors | 17 | 3.6% |
| Statistics and quantization | 16 | 3.4% |
| Computational topology | 11 | 2.3% |

### Quaerens CS and hardware

![Quaerens CS and hardware test distribution](assets/quaerens_cs.png)

| Field | Test groups | Share |
| --- | ---: | ---: |
| Hardware architecture | 36 | 25.0% |
| Arrays, data structures and heap | 30 | 20.8% |
| Hoare logic and execution | 27 | 18.8% |
| Cost and optimization | 16 | 11.1% |
| Static analysis | 14 | 9.7% |
| Invariants and postconditions | 10 | 6.9% |
| Routines and proof witnesses | 8 | 5.6% |
| Whole-program certification | 3 | 2.1% |

## History

**12 September 2026** · Started the project.

**14 November 2026** · Completed the first week of development. Added sign tables, calculus, and abstract set theory, with SAT-based counterexample search, a saturation prover, and an independent checker.

**3 December 2026** · The induction suite proved all 200 statements on logarithms, trigonometry, powers, and roots.

- Added proof rules for finite sums and products, recurrences, higher derivatives, and integrals.
- Documented independent derivations for the 52 previously open cases.
- The standalone checker accepted 35 certificates. The tests rejected 268 generated false variants and 59 explicit false statements.

**4 December 2026** · Specified the formal input in `INSTRUCTION.md` and consolidated the test suite into `tests/all_tests.c` and `tests/all.tex`.

- Induction statements written with `\forall n`, including those with a polynomial premise on `n`, produced the same proofs and certificates as the prose input of the time.
- Added a complete counting method for order relations between integer polynomials, with certificates.
- Proved statements joined by `\land` one part at a time and added support for nth derivatives within quantified statements.
- The standalone checker accepted certificates for 31 of the 42 induction inequalities in the tests.

**6 December 2026** · Introduced Quaerens CS in `cs.c`. It verified Hoare triples for programs written in its own language. Quaerens Math proved the verification conditions with checked certificates, and exact execution produced counterexamples to false triples.

- The engines shared their error handling, memory management, and exact arithmetic in `core.c`. At the time, the build command was `cc -std=c11 -O2 -o quaerens-cs cs.c`.
- Added decision rules for multivariable linear arithmetic, quadratic forms, maps declared without a rule, integer quotient and remainder, and XOR. The checker verified certificates for the rules it supported.
- The PDFs showed independently checked intermediate steps for integrals, limits, derivatives, function studies, linear systems, matrices, exponentials, logarithms, and trigonometry.
- Added exercises on finite and permutation groups, mathematical statistics, and real analysis. The suite passed 190 of 191 tests.

**10 December 2026** · Added end-to-end program certification, extended proof search, and introduced the Qwen4 inference engine.

- Quaerens Math and Quaerens CS now build together from `quaerens/main.c`. Run `./quaerens-cli --cs programs.tex` to verify Hoare triples. The independent checker reconstructs verification conditions from the program, and the native optimizer can certify equivalence and cost improvements.
- Quaerens Math gained certified methods for rational inequalities, radical endpoints, and oscillating limits. Compositional search now defaults to configuration D, which combines proofs using monotonicity and integer witnesses. The suite reached 712 passing tests.
- Added `q4`, a local C11 inference engine for Qwen4-35B-A3B that uses GGML and Metal on Apple silicon. It supports text completion, chat, image prompts, and agent mode.

**11 December 2026** · Extended independently checked mathematics, program verification and hardware models.

- Quaerens Math checks exact decimal periods and original domains, periodic floor comparisons, wide rational and modular arithmetic, and endpoint convergence tests. Its computational topology methods certify finite complexes, homology, persistence, surface invariants and group presentations. The algebra methods include Cauchy and Sylow proofs and Schreier chains. [Implementation and validation](docs/RESIDUAL_PLAN.md)
- Quaerens CS verifies fresh array results, dynamic heap frames and constituent ownership. The regression suite checks that the declaration order of a called method preserves its mutations in program verification and exact execution.
- The hardware exercise corpus includes gates, caches, timing, pipeline cuts, fixed-width arithmetic and codes from MIT 6.004 and 6.823.
- All 931 registered regression groups passed, including the independent checker configuration. [Release validation](docs/VALIDATION.md#11-december-2026-release)
