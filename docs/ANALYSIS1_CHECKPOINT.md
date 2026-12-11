# Analysis 1 checkpoint

The implementation starts from `3197125`. The plan is preserved at
`local/QUAERENS_ANALISI_1_FAMIGLIE_DI_RAGIONAMENTO.md` in the primary
workspace. The checkpoint uses the isolated worktree
`local/work/quaerens-analysis1.Fz1hwd/checkout`. Baseline sources and
execution receipts are in its sibling `evidence` directory. The working
branch is `checkpoint/quaerens-analysis1`.

## Verified increment

- **T04.** The germ calculus derives an eventual upper comparison by
  reducing the difference to a positive scalar limit. Its certificate
  checks the exact reduction, the scalar margin and the scope of the
  neighborhood. A comparison that includes the center also requires the
  corresponding point fact.
- **T06.** The calculus derives products of finite limits, including a
  one-sided product, a sum of squares and a product of three factors.
  The search records two earlier zero errors for each product. The checker
  recomputes the identity and the available sides. The readable proof
  gives the tolerance `1` for the local bound and the two tolerances used
  in the product estimate. A further regression derives a local comparison
  from the product limit.
- **Source binding.** `function-germs-latex-v1` embeds the original LaTeX.
  An independent reader rebuilds the declarations, expressions and claims
  and ties them to the child proof. `real-analysis` v1 now also checks the
  requested source and result via `--expect`. The mathematical inference
  rules in §250 count as theorem applications at this checkpoint.

The official corpus covers six positive cases and five obstructions.
The latter give four exact piecewise-affine refutations via the inherited
model format and one unsupported expression with an undefined denominator.
The new source-binding gate is used for the six positive proofs. The
inherited refutations lack an equivalent `--expect` adapter. Independent
tests also alter a premise reference, quantifier, center, result, domain
and adapter reference, and exercise an exhausted checker budget. The
engine test exercises an exhausted unified search budget.

## Validation receipts

- The strict native builds use C11, `-Wall -Wextra -Werror` and no runtime
  dependency. The focused `-O2` run recorded 15 passing groups, including
  the independently built checker-only part. The full repository suite
  remains pending for this checkpoint.
- The standalone checker accepted all ten certificates from the corpus
  stream. The six new proofs also passed the source-and-result gate. A
  valid statement exceeding the 16-primitive capacity returned
  `NOT PROVED`, recorded separately from unsupported syntax.
- The independent product oracle, seeds 47731 and 95261, generated 52
  true statements and 52 false variants. All 52 true statements were
  certified against the source, eight false variants were refuted and 44
  were left open. The checker rejected each of 52 changed-center
  certificates. There were no oracle disagreements.
- Existing fuzz runs found no reported bug on 99 concrete limit and
  solution-set cases (seed 75263), 12 denominator cases and 185 mutations
  of their certificates (seed 66469).

The focused runner logs, corpus stream, capacity probe and fuzz outputs
are saved in the sibling `evidence` directory.

## Baseline

The 27 baseline receipts store the original input, run command,
elapsed execution time, diagnostic, search measures, certificate family,
and the standalone checker response where a certificate exists. The
shared build commands are in `../evidence/baseline-build.md`. The
baseline has 11 proofs, one refutation, five `NOT PROVED` and ten
`UNSUPPORTED` results. The tested `main.c` SHA-256 is
`f7a3240a22ec387e44f7b582998531be10d7bc5835eb73674b164864d9f9a128`.
The `checker.c` SHA-256 is
`12c1f53b29b4935653cee41e2eaf8a6737aa5275cf8931b5ec0eac2fa3645167`.

| Targets | Baseline evidence |
| --- | --- |
| T01, T02, T03 epsilon-N | Unsupported mixed quantifiers. The separate concrete `1/n` limit was proved by truncated series. |
| T04, T06, T10 | Read and left `NOT PROVED`. |
| T05, T12 | Proved by the prior epsilon-delta germ rules. No expected-source adapter in the baseline. |
| T07–T09 | Unsupported nonzero comparison, nested function application, or eventual exclusion condition. |
| T13–T16, T28 | The tested abbreviated cases were proved by real-analysis fact rules at application level. The baseline did not exhibit derivations from the definitions. |
| T17 | The prior function-case rules proved both explicit examples with extrema stated as hypotheses. |
| T11, T18–T27, T29–T32 | Individual acceptance statements remain to be formalized and run against the baseline. |

The external generated cases and checker mutations are reproducible from
`../evidence/fuzz_function_germ_products.py`. The oracle evaluates a
polynomial over exact Python fractions and assigns constant functions as
explicit counterexamples to perturbed claims. This script runs outside
Quaerens and the native test suite.

## Open work by family

| Family | First unresolved work |
| --- | --- |
| RA01 | Give the checker an elementary derivation of natural cofinality from order completeness. Reuse the main branch's §254b-1 affine integer witness representation after integration. Then derive the integer part and rational density, and combine a natural witness with the epsilon-N estimate. Check the rational completeness counterexample. |
| RA02 | Preserve explicit quantified errors in the new source-bound format. Reuse the same tolerance and radius or threshold operations in the sequence calculus. Extend the new path to relative domains and left/right explicit guards. Cover the remaining accumulation and center cases. |
| RA03 | Track nonzero denominators as existence obligations, including the original domain before cancellation. Implement quotients and nested application through finite-limit and continuity dependencies. Replay T07–T09 and their domain counterexamples. |
| RA04 | Project explicit epsilon-delta derivative definitions to the same germ proof. Reuse the identity between `h` times a difference quotient and the original increment on a punctured side. Derive continuity before building product, chain and inverse derivative rules. |
| RA05 | Derive the monotone sequence limit, Cauchy completeness, intermediate values and extrema from the elementary contracts. Existing theorem applications in §250 supply baseline cases. |
| RA06 | Restrict derivative facts to certified subintervals. Construct the secant and two-function auxiliary expressions for Rolle, Lagrange and Cauchy, then derive sign and Lipschitz consequences. |
| RA07 | Use the affine shift by a derivative value, endpoint exclusion, an attained extremum and Fermat to derive intermediate derivative values. |
| RA08 | Represent the partial sums of arbitrary sequences and certify finite sum identities and general tail comparisons. |
| RA09 | Use finite summation by parts and absolute tail bounds for the general criteria and Leibniz remainder. |
| RA10 | Represent the variable-endpoint integral and prove the oriented increment estimate at a continuity point. Compose it with constant-derivative and integration rules. |
| RA11 | Add checked Taylor remainder and improper-integral tail facts. Keep separated limits at a singularity. |
| RA12 | Extend request binding to countermodels and older explicit germs. Join these intermediate facts to the planner contracts and add a proof across three families. Increase the capacities with checked dynamic storage and test the resource boundary. |

The product and comparison search still uses the fixed chapter 57 limits.
Its source-bound proof route supports functions on all of `\mathbb{R}`,
the narrow abbreviated limit language described in `INSTRUCTION.md`, and
division by nonzero rational constants. It tries proof steps before passing
an unresolved statement to the inherited model search. A unified
interleaved search and the complete milestone gates remain open.

## Pointwise power-logarithm parameter limits

This R02 increment starts from the integrated baseline `56e4386`, which
already includes the finite function germ work. The original CLI left all 18
inputs in the new power-logarithm and obstruction blocks unsupported at
`--search-work 100000`. The new path proves nine, refutes four with exact
parameters, and leaves the five domain and scope obstructions unsupported.
The standalone checker accepts all 13 emitted certificates.

Chapter 248b proves both regimes of \(x^a\ln x\) at \(0^+\).
For positive \(a\) it gives zero. For nonpositive \(a\) it gives negative
infinity, including \(a=0\). The same procedure handles products and quotients
with affine exponents and integer logarithm powers. It checks the original
divisors on the punctured neighborhood before cancellation. The producer
uses rational representatives of affine sign cells. The checker reads the
original LaTeX and recomputes the signs at each affine zero and immediately
on both sides. A certificate of falsity must carry a rational parameter at
which the hypotheses hold and the asserted limit fails.

The focused engine groups cover the new limit statements and the earlier
germ algebra. The independently built checker group checks weakened guards,
changed sides, quantifiers and results, unbound letters, undefined factors,
invalid counterexamples, and a one-unit verification budget. The six baseline
probes produce only inconclusive results at `--search-work 2` or
`--checker-work 1`.

The exact-rational external oracle checked 380 generated statements in
seeds 482617, 620309, and 821749. It verified 137 proofs and 243
refutations against the original sources and rejected all 380 inverted
polarity certificates. The last two seeds used the standalone checker under
AddressSanitizer and UndefinedBehaviorSanitizer. The legacy limits oracle
(seed 340189) recorded 110 comparisons with no oracle disagreement.
The work directory `local/work/quaerens-roadmap.7qDSTR/analysis1-evidence`
contains the inputs, source hashes and logs.

R02 still needs the nonpolynomial recurrence certificates, broader growth
scales, mixed or multiple parameters, and uniform limit statements. This
increment does not replace the RA01–RA12 work above. The full regression of
the new source snapshot is tracked with the integration run.

## Convergence domains for affine logarithmic orders

This R03 increment starts from `c80417e`. Chapter 47i uses its existing
structural reduction for logarithmic orders. The power comparison in
chapter 245b also supplies the reduction for a universal convergence
equivalence about the arctangent tail. The new checker in chapter 245c
rebuilds the original product and its affine exponents. At the starting
index it checks the positive bases of every logarithmic factor and the
nonzero divisors, before collecting any exponents.

For fixed parameter values the first order different from \(-1\)
controls convergence. The checker verifies proportional affine
comparisons over all sign assignments. A false equivalence carries a
rational tuple, which the checker substitutes into the original-domain
criterion and the asserted condition. The supported cases include the
p-series, the arctangent tail from index zero, the two-parameter
iterated-logarithm convergence condition and its harmonic boundary, mixed
affine exponents, and single-parameter set requests for both convergence
and nonconvergence.

The 15 public cases give six proofs, two solutions and three refutations.
Both solution conditions and every exact counterexample replay with
`--expect`. Four original-domain obstructions are unsupported. At
`--search-work 100000`, the baseline with the same 15 inputs produced
five proofs without this certificate, two false results, two solutions
and six unsupported inputs. A two-unit search leaves the nine baseline
probes undecided. The standalone fixture also tests a one-unit checker
budget, wrong boundaries, invalid witness tuples and lost divisors.

Eight focused engine groups and five independent checker groups pass.
Seeds 468217, 631509 and 841263 check 168 generated formulas, with 84
proofs and 84 refutations. All 336 polarity and starting-index mutations
are refused. The last two seeds use the standalone checker under
AddressSanitizer and UndefinedBehaviorSanitizer. Five formulas in the
first batch exceeded 200,000 search units and were decided with the
declared 5,000,000-unit budget. The legacy oracle at seed 587321 passed
23 further comparisons. Logs and scripts are under
`local/work/quaerens-roadmap.7qDSTR/analysis1-evidence/series`.

The increment still relies on the existing integral comparison theorem
for concrete terms. It leaves open equivalences that need sign
compatibility of nonproportional forms, the general Cauchy and absolute
convergence derivations for arbitrary series, and source-bound tail and
rearrangement proofs. The full joined regression is tracked by integration.

## Explicit Cauchy tails and absolute comparison for arbitrary sequences

This RA08 increment starts from `e5252a3`. Chapter 59h reads
convergence of a declared real sequence's series and the quantified
epsilon condition on finite tails. It checks every local binder
and both tail endpoints. The starting index of an infinite series must
belong to the sequence's declared natural domain. Eventual comparisons
retain their written thresholds.

Chapter 250b transfers convergence of partial sums to Cauchy tails and
back using the finite difference identity and completeness of the reals.
The finite triangle inequality passes from absolute to ordinary tails.
An eventual pointwise bound transfers absolute tails using the maximum
of the comparison threshold and the majorant threshold. The proof
can chain these steps through multiple majorants, with distinct lower
limits and explicit Cauchy-tail premises. The existing `real-analysis`
certificate independently reads the original source and checks each
dependency.

All 14 public inputs were unsupported at baseline. The new path gives
seven proofs, three undecided false implications, and four unsupported
syntax or domain controls. All seven certificates passed standalone
source-and-result replay. Six focused engine groups and four independent
checker groups pass in strict native builds. The adversarial checker
test changes the lower index, predecessor, subject, goal, and the order
of the two tail endpoints. Two search units and one checker unit leave
the tested cases inconclusive.

Seeds 914521, 350827 and 876203 verified 144 generated proofs against
the source, left 144 independent harmonic or alternating-harmonic
countermodels open, and rejected all 288 mutation certificates.
The external oracle and standalone ASan and UBSan receipts are in
`local/work/quaerens-roadmap.7qDSTR/analysis1-evidence/abstract`.

Remaining RA08 work includes the term test for arbitrary series,
general finite-sum algebra and asymptotic comparison against arbitrary
majorants. RA09 still needs abstract summation by parts, Dirichlet and
Abel, and certified remainder bounds. The joined regression belongs to
the integration snapshot.
