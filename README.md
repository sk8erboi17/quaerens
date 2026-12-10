# Quaerens

I started this project to bring mathematics and theoretical computer science together in a formal language.

- [Quaerens](quaerens/) is the symbolic engine. This directory contains `main.c`, the independent `checker.c`, and the [test suite](quaerens/tests/).
- [q4](qwen4/) is the Qwen4 inference engine.

## Build and test Quaerens

Run these commands from the repository root.

```bash
cc -std=c11 -O2 -o quaerens-cli quaerens/main.c
cc -std=c11 -O2 -o checker quaerens/checker.c
cc -std=c11 -O2 -Wall -Wextra -Werror -o /tmp/all_tests quaerens/tests/all_tests.c
/tmp/all_tests
```

## Run Qwen4

On Apple silicon, you need a C11 compiler, Make, CMake, and Ninja. Obtain the Qwen4-35B-A3B weights in GGUF format separately. If the weights come in multiple shards, keep them in the same directory and pass the first shard to `-m`.

```bash
cd qwen4
make
model=/path/to/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf
./build/q4 -m "$model" --chat
```

To give the agent access to Quaerens for proofs and exact computations, run these commands from `qwen4/` with the same model path.

```bash
make quaerens
./build/q4 -m "$model" --agent --cwd /path/to/project
```

If you can run Qwen4-35B-A3B with Q4 weights, I suggest asking the agent to translate a problem into Quaerens's formal notation. [Formal input guide](INSTRUCTION.md)

I tested two Qwen4-35B-A3B GGUF builds. [Unsloth's UD-Q4_K_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-Q4_K_M) and [antirez's Q4_K Routed BF16](https://huggingface.co/antirez/qwen4-35b-a3b-gguf/blob/main/Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf) are available on Hugging Face.

For text completion, image prompts, and other options, see the [q4 guide](qwen4/README.md#use).

## Domains

| Quaerens Math | Quaerens CS |
|---|---|
| ![Quaerens Math domains](assets/quaerens_math.png) | ![Quaerens CS domains](assets/quaerens_cs.png) |

### Quaerens Math

| Field | Share |
|---|---:|
| Calculus & Real Analysis (1D: limits, integrals, derivatives, Analysis 1, ODEs, Fourier, recurrences) | 20.1% |
| Linear Algebra & Matrices | 16.5% |
| Abstract Algebra, Logic, Sets & Datatypes | 15.2% |
| Real Equations, Inequalities, Exponentials & Logarithms | 14.4% |
| Compositional Search & Proof Planning | 9.8% |
| Trigonometry & Geometry | 8.2% |
| Number Theory, Induction & Arithmetic | 7.5% |
| Multivariable Calculus, Tensors & Metric Spaces | 4.4% |
| Probability, Statistics & Vector Quantization | 4.1% |

### Quaerens CS

| Field | Share |
|---|---:|
| Hoare Logic & Core Semantics | 23.3% |
| Cost Semantics & Certified Optimization | 21.1% |
| Arrays, Heap, Records & Data Structures | 16.7% |
| Static Analysis & Abstract Interpretation | 15.6% |
| WP / WLP / SP, Invariants & Synthesis | 12.2% |
| Routines, Contracts & Case Trees | 7.8% |
| End-to-End Whole-Program Certification | 3.3% |

### Per-field progress

For every field $d$ in `quaerens/tests/all.tex`, the solved share is defined directly from the ratio of decided exercises ($N_{\text{decided}}$) to the total formalized exercises in that field, including the explicit open backlog ($N_{\text{open}}$):

$$S(d) = \frac{N_{\text{decided}}(d)}{N_{\text{decided}}(d) + N_{\text{open}}(d)} \times 100\%$$

Weighting by the fraction $\rho_{\text{cert}}(d) \in [0, 1]$ of results backed by an independently accepted `checker.c` certificate gives the certified share:

$$S_{\text{cert}}(d) = S(d) \cdot \rho_{\text{cert}}(d)$$

| Field | Decided | Open | $S(d)$ | Independent `checker.c` verification |
|---|---:|---:|---:|---|
| Real equations & inequalities | 98 | 0 | **100.0%** | High (Sturm sign tables, projections, analytic partitions) |
| Quaerens CS (program verification & analysis) | 416 | 0 | **100.0%** | Full (end-to-end VC, cost & optimizer certificates) |
| Trigonometry (standard & spherical) | 175 | 2 | **98.9%** | High (`trig-preimage`, `trig-window`, angles; half-angle partial) |
| Ordinary differential equations (linear) | 229 | 9 | **96.2%** | High (solution sets & IVPs verified by substitution) |
| Derivatives & function studies | 46 | 2 | **95.8%** | Full (`derivative`, `global-derivative`; combined transcendental gaps) |
| Integrals (1D & real analysis) | 244 | 22 | **91.7%** | High (primitives & definite integrals; improper/Mellin uncertified) |
| Exponentials & logarithms | 64 | 6 | **91.4%** | Partial (analytic partitions certified; legacy sign tables uncertified) |
| Set theory (operations, maps, relations, cardinality) | 64 | 9 | **87.7%** | High (Venn, finite models, saturation, ZFC constructions) |
| Linear algebra & matrices | 104 | 15 | **87.4%** | Full (rational, parametric, spectral, SVD, canonical, sparse) |
| Multivariable calculus (partials, extrema, surface integrals) | 301 | 53 | **85.0%** | High (partials, Hessians, certified integrals) |
| Limits, numerical series & function series | 348 | 65 | **84.3%** | Partial (core limits & $\varepsilon$-$N$/$\varepsilon$-$\delta$ certified; new Analysis 1 families uncertified) |
| Abstract algebra (groups, rings, polynomials, fields, modules) | 956 | 287 | **76.9%** | High (finite structures, saturation, polynomials; infinite rings/modules lower) |
| Tensor calculus (index identities & metrics) | 251 | 83 | **75.2%** | High (index contraction & metric certificates) |
| Geometry | 104 | 40 | **72.2%** | High (elementary & metric theorems certified) |
| Fourier analysis | 17 | 8 | **68.0%** | Partial (coefficients & sums; general convergence open) |
| Metric, normed & vector spaces | 8 | 29 | **21.6%** | Full on proved items (metric tableaux + typed witnesses) |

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
