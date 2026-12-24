# Validation evidence

## 24 December 2026, projected observables and verified events

The engine, independent checker and test executable at `069df12`
built with Apple Clang 21.0.0 on arm64 using
`-std=c11 -O2 -Wall -Wextra -Werror`. All **1,990 of 1,990 groups** passed
in 20 minutes and 2 seconds with nine workers, including
96 Physics and 664 checker groups. The standalone checker build
passed. The two sources and the two fixtures had the same hashes
before and after the unfiltered run.

### Existing diagnostic in a passing group

The group `compositional_search/test_and_or_covers_b` reports zero
lost decisions across 72 inputs. Its helper also prints 63 failed
checks that the group does not include in its exit status. It applies
the expected certificate type for three integrals and a proof-only
condition to other input families, including solution requests.
The complete group output up to the timing line matches `c9c2010`
byte for byte. The helper is unchanged. The group count above follows
the runner's exit statuses. These 63 diagnostics remain unresolved.

### Integrated results

The paired component test used `fuzz_physical_systems.py` with seed
2412713 and the natural profile. Of 750 networks, the oracle found
answers for 688. The preceding implementation at `c9c2010` returned
628 checked answers. The reviewed implementation returned **653**.
The other 35 answerable cases remain open. Both implementations
declined all 62 cases that the oracle also declined. This is coverage
on a fixed sample. A numerical comparison alone cannot establish
a theorem.

Ten formerly open regression questions now have exact matrix
exponential answers. The standalone checker accepted all ten
`physical-system` version 5 certificates and the independent oracle
confirmed the printed values. The [certificate specification](../INSTRUCTION.md#exact-matrix-exponentials-for-a-reference-model)
describes the hypotheses. The test corpus adds 23 hand-written checks,
including 20 invalid records. These alter the equations, derivative
rows, time, operations, initial data, units and selection of coordinates.

### Focused checks on the component revisions

* [Runge–Kutta](PHYSICS_RK.md) uses dense output and optional grid
  refinement. In the 40-case barrier group, the solver withheld
  estimates for 24 obstructed paths and retained 16 regular paths.
  All simulations remain uncertified.
* [Constrained dynamics](PHYSICS_DAE.md) includes continuation from a
  prescribed regular jet and direct mixed-order enclosures. The
  mixed-order generator verified 2,400 answers and the checker
  rejected 12,000 altered records.
* [Interval propagation](PHYSICS_BOX.md) transports initial differences
  and checks first events. Of 4,608 generated event requests, 3,377
  produced verified enclosures and 1,231 remained open as expected.
  All 16,562 altered certificates failed.
* [Hybrid proofs](PHYSICS_DL.md) include coupled invariants and exact
  algebraic durations. In 4,000 duration cases, 2,956 proofs and 1,044
  exact refutations passed replay. All 6,970 changes to the isolating
  brackets failed.
* Separately, [partial map domains](UPGRADE_SCOPE.md#partial-map-domains-p0-11)
  in Math had 4,096 generated formulas and 4,096 rejected mutations.
  This change uses the Math handoff sources.

## 24 December 2026, connected models and repeated differentiation

The reviewed code at `c9c2010` passed **1,983 of 1,983 groups** in
15 minutes and 58 seconds with nine workers, including 91 Physics groups
and 662 checker-only groups. The standalone checker, the engine and
the full test executable used Apple Clang 21.0.0 on arm64 with
`-std=c11 -O2 -Wall -Wextra -Werror`. The four source and fixture hashes
matched before and after the unfiltered run. Earlier candidates were
withdrawn during review of the scope of derivatives. The counts below
exclude those runs.

### What changed after testing

* The [component projection](PHYSICS_NETWORKS.md) initially emitted tubes
  in discovery order. Independent replay of an electrical and thermal
  model found that this order could differ from the block order of the
  proof. Both representations now use the order of the derivation.
  The observation order remains the one requested by the user.
* A force multiplied by π exposed a cancellation in an event report
  (seed 23980531, request 1739). Substitution into the exact rows before
  evaluation now handles cancellation at a sampled state and time.
  Separate tests cover a vanishing slope and a guard. These are point
  evaluations only. Evaluating a whole tube or a time window still
  requires interval arithmetic. A base raised to zero must be shown
  nonzero in the component language.
* A PDF comparison found three overfull lines. P13a prints the verified
  coordinates on separate lines. The 16 example requests now fit on
  seven pages without overfull lines. All 14 certificates and all 16
  verdicts are byte-identical to their pre-layout counterparts.
* [Math](UPGRADE_SCOPE.md) had selected the real odd root in a principal
  complex expression. The historical false certificate now fails. Two
  false proofs and one false refutation in a historical comparison become
  unsupported. The branch audit kept a tensor index distinct from an
  imaginary unit. The historical batch of 1,851 requests still has 19
  discarded internal steps, as on `d6c2a55`. The standalone checker
  accepted the 48 emitted certificates.
* A function argument could be captured by an index in a finite sum,
  changing 18 into 28. A related derivative should give $12k$. The
  initial correction also lost valid derivative proofs. Fresh local
  names, simultaneous substitution and a separate independence test
  recovered the certified cases. The new `partial` verifier checks
  encoded mathematical terms. It does not certify transcription from
  external notation. Cross-check refutations without certificates stay
  distinct from independently checked proofs.

### Whole-file review and CLI replay

A structural scan of all 493,021 lines in `main.c` and 253,673 in
`checker.c` found 18,028 and 10,115 distinct function names respectively.
It compared calls by name against `edd3da2`. The 54 added producer
functions include the `qsort` callback `phy_dae_lexical`. All 25 new
checker functions occur on potential paths from `ck_check_request`.
The only added call across the boundary was to this entry point.
The scan is a navigation aid. Mathematical review concentrated on the
changed rules, their callers and the replay conditions.

Two CLI runs across 15 formal Physics blocks produced identical reports,
verdicts and certificates. The 735 inputs comprised 235 `SOLVED`, 82
`PROVED`, 38 `FALSE`, 247 `NOT PROVED` and 133 `UNSUPPORTED`. The checker
accepted all 355 original certificates. On 2,840 altered inputs it rejected
1,974 and could not check 866. No altered input passed. A separate
`-O0 -fsanitize=undefined -fno-sanitize-recover=all` build repeated the
runs with matching outputs and no sanitizer diagnostics.

The earlier dispatch comparison covered 8,362 physical inputs, 25
boundary cases, eight examples and one additional edge case.
The command-line verdicts and certificate streams matched `edd3da2`
byte for byte. All 7,855 certificates from the large batch replayed.
A separate experiment used 25 component models selected for their
unresolved characteristic factors. Asking for an endpoint after 50 ms
gave 21 checked enclosures. Three models lacked a determined rational
initial state and one used free parameters. These are new finite-time
questions. They do not resolve the original closed-form requests.

### Generated comparisons

The 40 campaigns below covered **86,744 cases or questions** on the
optimized binaries. For the grouped runs the script uses a model count.
The question multiplier is seven for `fuzz_flow_questions`, thirteen for
`fuzz_flow_coupling`, three for `fuzz_flow_observations` and five for
`fuzz_polynomial_motion`. Other rows count the requested cases. Replays,
network variants, direct domain checks and altered certificates are
additional. Run each [generator](../tools/fuzz/) with `python3 -I`,
the two local executables where applicable and a fresh work directory.
The mode, count and seed in each row correspond by position.

| Script | Modes | Seeds | Cases or questions |
| --- | --- | --- | ---: |
| `fuzz_power_reading` | default, points, log-bases | 1541218, 1541257, 2414027 | 2,400 + 1,200 + 1,200 |
| `fuzz_law_means` | default | 1541267 | 512 |
| `fuzz_expectation_admission` | default, default | 1541351, 1541353 | 1,200 + 1,200 |
| `fuzz_physical_systems` | run (baseline seed), run | 2412713, 2414013 | 750 + 750 |
| `fuzz_flow_rk` | default, domains, directed, events, mixed, orders | 2414001, 2414002, 2414016, 2414017, 2414023, 2414030 | 2,048 + 1,024 + 2,048 + 1,280 + 2,040 + 2,160 |
| `fuzz_physical_dae` | default, cycles, branches, initialize, compose | 2414003, 2414004, 2414005, 2414018, 2414024 | 2,600 + 1,200 + 2,400 + 3,000 + 3,000 |
| `fuzz_flow_box` | default, vector, mass, wide, backward | 2414006, 2414007, 2414019, 2414020, 2414025 | 2,304 + 2,304 + 2,304 + 704 + 2,304 |
| `fuzz_physical_hybrid` | default | 2414008 | 6,000 |
| `fuzz_physical_claims` | default, observations, forced, induction | 2414009, 2414021, 2414022, 2414026 | 2,048 + 2,400 + 1,500 + 2,048 |
| `fuzz_flow_questions` | default | 2414010 | 3,584 |
| `fuzz_conditional_probability` | default | 2414011 | 3,000 |
| `fuzz_optimum` | default | 2414012 | 600 |
| `fuzz_integrals` | fuzz | 2414014 | 600 |
| `fuzz_flow_coupling` | default | 2414015 | 6,656 |
| `fuzz_flow_observations` | default | 2414028 | 3,072 |
| `fuzz_physical_reduction` | default | 2414029 | 3,000 |
| `fuzz_flow_isolation` | default | 2414031 | 2,304 |
| `fuzz_imaginary_scope` | default | 2414032 | 2,400 |
| `fuzz_polynomial_motion` | default | 2414033 | 3,200 |
| `fuzz_indexed_applications` | default | 2414034 | 2,400 |

### Outcomes and unfinished cases

* The [five-question comparison](PHYSICS_DYNAMICS.md#five-views-of-one-trajectory)
  covered 640 curves. All 1,920 certificates passed. Replacing the closed
  boundary with the open boundary invalidated all 640 witnesses.
* The 1,024 component networks covered eight families, with 2,048
  numerical requests and 1,024 checked endpoint enclosures. The checker
  rejected 10,240 alterations. The 3,000 higher-index DAE requests gave
  3,000 verified enclosures and 15,000 rejected mutations.
* Equilibrium isolation certified 1,668 answers including 436 empty sets.
  It declined the 636 expected unresolved cases. All 5,574 altered records
  failed. Hybrid replay accepted 5,152 proofs and 848 refutations.
  It rejected 9,525 altered answers, modes, paths and curves. Another
  12,000 domain checks included interior extrema and irrational contacts.
* The finite-index Math campaign gave 1,200 checked proofs and 1,200
  refutations. All 1,200 altered results failed. The complex-scope
  campaign gave 720 proofs, 240 refutations and 1,440 abstentions.
  A separate comparison of 1,382 historical applications, derivatives
  and abstract function inputs returned the same outputs and certificate
  bytes as the base. The checker accepted all 817 certificates.
* On seed 2412713 the closed-form network oracle again confirmed 628
  of 688 answerable models. On seed 2414013 it confirmed 621 of 688.
  The remaining 60 and 67 cases are open. The optimum generator found
  27 of 355 true and 15 of 245 false statements still open. Neither
  a declined case nor a successful numerical comparison counts as a proof.

See the [method guide and open scope](PHYSICS_DYNAMICS.md#scope-still-open).
The generated tests exercise specific families. They do not prove
a global error tolerance, the existence of solutions beyond the
verified window or the completeness of any proof search.

## 24 December 2026, coupled flows and certificate replay

Revision `edd3da2` passed **1,979 of 1,979 groups** in 19 minutes and 27 seconds with
nine workers. This includes 88 Physics groups and 661 checker-only
groups. The engine, standalone checker and test driver built with Apple
Clang 21.0.0 on arm64 using `-std=c11 -O2 -Wall -Wextra -Werror`.
The four inputs in `quaerens` and `quaerens/tests` had matching SHA-256
digests before and after the unfiltered run. The two translation units
remain independent except for the engine calling the checker entry point.

### From the formal input to the standalone checker

* Two public CLI runs on 578 requests in eleven test blocks produced
  identical verdicts, proof documents and certificates. Counts were 170
  `SOLVED`, 74 `PROVED`, 46 `FALSE`, 193 `NOT PROVED` and 95 `UNSUPPORTED`.
  These blocks include deliberate errors and unsupported cases. All 290
  certificates passed standalone replay. Of 2,320 changes to the source,
  answer, version or record boundary, 1,677 were rejected and 643 could
  not be checked. None was accepted. Repeating the run and both sets of certificate
  checks with undefined behavior instrumentation at `-O0` produced
  the same verdicts, proof documents, certificates and replay results
  without a sanitizer diagnostic.
* A separate 14-question document included an event on a velocity,
  initialization with zero, one or several admissible states, backward
  integration with a hidden constraint, simultaneous resets, six
  successive moves, elimination of inactive modes and a global derivative
  comparison. Thirteen certificates passed. The numerical estimate
  retained `NOT PROVED`. The optimized and debug builds produced
  identical LaTeX, answers and proof data. All seven PDF pages were
  reviewed. The proof of the longer hybrid trace checks all six moves
  and all six jumps.
* Nine further requests used a continuous field where the residual
  $r=y-x^2$ satisfies $\dot r=-xr$ in SI numerical values. The event
  estimate was uncertified. The DAE and ODE enclosures agreed on
  membership of $(3,9)$ at two seconds. An invariant proof used a
  differential ghost. A simultaneous reset with $x^+=x-2$ and
  $y^+=y-4x+4$ preserved the relation. Changing the constant to five
  gave a checked counterexample at the first jump. The standalone
  checker accepted all eight certificates and rejected ten modified
  ones, including a sign change in the ghost and a missing jump.
* Replaying the 20 event and tolerance requests from the earlier
  handoff reproduced the 14 certificates byte for byte. The EV2
  diagnostic identifies the continuity conflict. Its status remains
  `NOT PROVED`. See the [analysis of fixed observations](PHYSICS_DYNAMICS.md).
* All 8,362 scalar and formula requests from the dispatch handoff had
  identical verdicts and proof streams on `4a62908` and `edd3da2`.
  Both standalone checkers accepted their 7,855 certificates. On 25
  scope probes, Math refuted all 25 with checked certificates.
  Physics kept its narrower input grammar. No general fallback was
  introduced.

### Findings that changed the revision

The first candidate, `94aac06`, passed 1,975 of 1,977 groups. The
real-power reader blocked a nested analytic partition. Both readers
now recognize further strictly positive logarithmic bases, and the
original solution again checks. Two expectation controls that used to
stay undecided now require `UNSUPPORTED` at the input boundary for
real exponents whose variable cancels. Tests check the reason and the
absence of a certificate. Both formerly accepted Poisson identities
containing a zero multiple of a square root with no real common domain
stay `NOT PROVED`. The checker rejected four legacy records without the
required parameter assignment. The two valid inputs still have checked
proofs after regeneration. See [the Math scope](UPGRADE_SCOPE.md).

The optimization oracle initially treated only the first lower bound
after a mutation turned an upper bound into a second lower bound.
On $x>3/2$ and $x>2$, the point $2$ cannot maximize $-(3/x+3x/4)$
because it is excluded. On $x>3/2$ and $x\ge 2$ it is the unique
maximizer since $3/x+3x/4-3=3(x-2)^2/(4x)$. The standalone checker
distinguished the two. The oracle now intersects every bound, handles
open endpoints and returns failure on a discrepancy.

The next candidate `f6bfbb1` passed all 1,979 groups. An independent
dispatch experiment then lowered the internal work limit to 32. In a
comparison with multiple exponentials, an interrupted multiplication
could return a fraction with no monomial to inspect. A later exponent
lookup then crashed. Patching the factor extraction in chapter 331m
preserves the unanswered result on exhaustion. The new regression
checks all 21 source statements at limits 1 through 128, then runs the
ordinary proofs again. The standard Physics command still certifies the
original comparison. The dispatch experiment is separate from the
normal interface. It also checks the effect of replacing several
specialized calls with a single call to Math. On the preceding candidate
the alternative completed 8,356 of the 8,362 paired comparisons, losing
107 checked answers and gaining 25. Six inverse trigonometric inputs
exceeded the external observation window. These six count as missing
measurements. The public route still processes all 8,362 inputs.

### Generated comparisons

The 33 campaigns on `edd3da2` covered **68,208 cases or questions**.
The total counts one per base network, seven per `fuzz_flow_questions`
model and thirteen per `fuzz_flow_coupling` model. It excludes mutations,
replays, network variants and the earlier candidate. The scripts in
[tools/fuzz](../tools/fuzz/) run with `python3 -I` and fresh working
directories outside the repository. Seeds and counts below follow the
order of the modes in each row.

| Script and modes | Seeds | Cases or questions | Result |
| --- | --- | ---: | --- |
| `fuzz_flow_rk`, default, domains, directed, events, mixed | 2413001, 2413002, 2413016, 2413017, 2413023 | 2,048 + 1,024 + 2,048 + 1,280 + 2,040 | Zero discrepancies, empty certificate streams |
| `fuzz_physical_dae`, default, cycles, branches, initialize, compose | 2413003, 2413004, 2413005, 2413018, 2413024 | 2,600 + 1,200 + 2,400 + 3,000 + 3,000 | 12,200 exact matches and replays, 36,400 mutations declined |
| `fuzz_flow_box`, default, vector, mass, wide, backward | 2413006, 2413007, 2413019, 2413020, 2413025 | 2,304 + 2,304 + 2,304 + 704 + 2,304 | 6,173 certified, 3,747 expected refusals, 13,761 mutations |
| `fuzz_physical_hybrid` | 2413008 | 6,000 | 5,135 proofs, 865 refutations, 6,000 flipped answers, 2,435 invalid mode changes and 918 route substitutions rejected |
| `fuzz_physical_claims`, default, observations, forced, induction | 2413009, 2413021, 2413022, 2413026 | 2,048 + 2,400 + 1,500 + 2,048 | 3,965 proofs, 4,031 refutations, 15,992 mutations declined |
| `fuzz_flow_questions` | 2413010 | 3,584 | 512 systems and 3,072 certificates, largest sampled absolute error in SI 5e-15 |
| `fuzz_flow_coupling` | 2413015 | 6,656 | 512 systems, 5,632 certificates, all transfers to a different question rejected, largest sampled absolute error in SI 5.26174e-11 |
| `fuzz_physical_systems run` | 2413013, 2412713 | 750 + 750 | 607 and 628 correct answers, 80 and 62 expected refusals, 63 and 60 open systems |
| `fuzz_conditional_probability` | 2413011 | 3,000 | 1,706 proved, 1,294 refuted, 3,000 mutations rejected |
| `fuzz_optimum` | 2413012 | 600 | 307 of 346 true cases proved, 236 of 254 false cases refuted, 57 open and 1,535 forged certificates tested |
| `fuzz_integrals fuzz` | 2413014 | 600 | 191 proved, 192 refuted, 216 solved and one definite integral open |
| `fuzz_power_reading`, default, points, log-bases | 241218, 241257, 2413027 | 2,400 + 1,200 + 1,200 | Zero mismatches |
| `fuzz_law_means` | 241267 | 512 | 3,344 matching values, 58 refusals and zero suspects |
| `fuzz_expectation_admission` | 241351, 241353 | 1,200 + 1,200 | 784 proofs, 452 refutations, 1,164 open statements and 1,236 rejected mutations |

The hybrid campaign also used 6,000 independent checks of quadratic
evolution domains. The checker accepted the 2,976 valid segments and
rejected the other 3,024. These checks are additional to the 68,208
questions above.

On the 688 answerable networks from seed 2412713 the number of
verified answers rose from 616 to 628. The remaining 60 include 13
with a cubic mode polynomial, five with a quartic and four with a
polynomial of degree six. The separate interval path works on explicit
coordinate declarations. It cannot certify a choice of component model.

Counts include expected refusals. Unresolved cases remain open. No
observed simulation error or sample agreement confers a proof.

## 24 December 2026, physical dynamics and mathematical scope

The optimized regression suite passed **1,974 of 1,974 groups** in 14 minutes and 28 seconds
with nine workers on the source revision `4a62908`. It includes **83 Physics**
groups and **661 groups compiled with the checker alone**. The engine, standalone
checker and unfiltered driver each built with Apple Clang 21.0.0
on arm64 using `-std=c11 -O2 -Wall -Wextra -Werror`. SHA-256 digests of the
four source and test inputs were identical before and after the run. The
results below are for that source revision. They exclude exploratory runs
on earlier revisions.

See [physical dynamics](PHYSICS_DYNAMICS.md) for the architecture,
examples, sources and limits, and [the separate Math changes](UPGRADE_SCOPE.md)
for the scope of the five follow-up issues. An earlier candidate failed the shared
diagnostic comparison for three malformed formulas. The revised reader
lets the common grammar report trailing material after a complete condition.
A focused rerun passed the original assertions. The earlier records below
describe earlier revisions.

### Public inputs and proof checks

* Two runs through `--physics --certificates --proofs` on the six new test
  blocks gave identical verdicts, LaTeX output and certificates byte for byte.
  Of 221 requests, 65 were `SOLVED`, 27 `PROVED`, 17 `FALSE`, 82 `NOT PROVED`
  and 30 `UNSUPPORTED`. The standalone checker accepted all 109 certificates.
  Among 872 changes to source, answer, version and record boundaries,
  585 were rejected and 287 could not be checked. None was accepted.
* The seven questions in the [guide](PHYSICS_DYNAMICS.md) reproduced the
  listed answers and six certificates. A separate eight-item document
  produced seven checked results and one numerical trajectory, with all
  three pages of each resulting PDF reviewed. Numerical estimates always
  retain `NOT PROVED`.
* In SI coordinates, $x'=\sin^2(k\pi t)$, $x(0)=0$ has $x(1)=1/2$ for
  any positive integer $k$. With $k=360$ the first embedded pair sampled
  only zeros. With $k=720$ the half steps did too. Both cases now give
  a numerical estimate of 0.5 at tolerance $10^{-9}$. The separate
  validated calculation for $k=720$ gives the wider enclosure
  $[-0.25,1.25]$. Only the enclosure has a certificate.
* The old example `\sup_{x\in[0,2]}(x)\cdot(-1)=0` is true under the
  [current product convention](../INSTRUCTION.md#44-expressions). It means the
  supremum of $-x$. An extra outer summand or trailing comparison cannot
  be silently incorporated. The checker rejected four legacy records
  involving extrema and conditional probability. Two legacy integral
  certificates still check their normalized expressions. They do not
  carry the original spelling, which the reader now refuses. Other
  [previously reported problems](#known-wrong-verdicts) outside the five
  follow-up issues have no new resolution here.

### Independent oracles

The 15 campaigns below used the standard library scripts in [tools/fuzz](../tools/fuzz/).
They contributed 31,534 generated cases or questions. This counts one
base network per case and excludes mutations, repeated runs and the extra
variants of each network. The scripts use `python3 -I` and separate empty
output folders outside the repository. The tests and the two executables
require no Python.

| Seed | Script and mode | Cases or questions | Observations |
| --- | --- | ---: | --- |
| 2412701 | `fuzz_flow_rk` | 2,048 | Zero discrepancies, empty certificate stream |
| 2412702 | `fuzz_flow_rk --domains` | 1,024 | Zero discrepancies, empty certificate stream |
| 2412703 | `fuzz_physical_dae` | 2,600 | 2,600 exact matches and replays, 5,200 rejected mutations |
| 2412704 | `fuzz_physical_dae --cycles` | 1,200 | 1,200 exact matches and replays, 2,400 rejected mutations |
| 2412705 | `fuzz_physical_dae --branches` | 2,400 | 2,400 exact matches and replays, 4,800 rejected mutations |
| 2412706 | `fuzz_flow_box` | 2,304 | 1,642 certified, 662 expected refusals, 3,284 mutations |
| 2412707 | `fuzz_flow_box vector` | 2,304 | 1,531 certified, 773 expected refusals, 3,062 mutations |
| 2412708 | `fuzz_physical_hybrid` | 4,000 | 3,275 proofs, 725 refutations, 4,000 inverted answers rejected |
| 2412709 | `fuzz_physical_claims` | 2,048 | 1,003 proofs, 1,045 refutations, 4,096 alterations rejected |
| 2412710 | `fuzz_flow_questions` | 3,584 | 512 systems, 3,072 certificates, no discrepancies, largest sampled absolute error in SI 1e-14 |
| 2412711 | `fuzz_conditional_probability` | 3,000 | 1,656 proved, 1,344 refuted, 3,000 mutations rejected |
| 2412712 | `fuzz_optimum` | 600 | 312 of 339 true cases proved, 248 of 261 false cases refuted, 40 open, 1,574 forged certificates tested |
| 2412713 | `fuzz_physical_systems run` | 750 | 616 correct answers, 62 expected refusals, 72 refusals of solvable systems, no oracle finding |
| 2412714 | `fuzz_integrals fuzz` | 600 | 185 proved, 182 refuted, 233 solved |
| 2412715 | `fuzz_flow_coupling` | 3,072 | 512 systems, 2,560 certificates, no discrepancies, largest sampled absolute error in SI 5.57e-11 or less |

Of the 72 open networks, 13 involved a cubic mode polynomial, 11 mixed
free time with a fixed instant and five needed an unresolved sign. These
are cases from the component path. The endpoint and simulation oracles
exercise the separate flat-coordinate interface.

A matching finite sample cannot establish correctness outside that sample.
A refusal for a solvable case is a coverage gap. No estimate or failed
search counts as evidence for a theorem.

## 23 December 2026, second revision: undecided statements asked again, physical systems with tolerances and events

The optimized C11 suite passed **1,965 of 1,965 groups** in 23 minutes and 52 seconds with seven workers, on a machine that was running other work. The engine, standalone checker and test runner compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. The tested source revision is `cf61de0`; it has 23 groups more than `eb4c460`, tested earlier the same day. Its engine and checker are those of `e7b2ea8`, on which the checks below were run: between the two only a test changed.

| Area | Groups |
| --- | ---: |
| Math | 963 |
| CS and hardware | 170 |
| Physics | 77 |
| Checker | 658 |
| Shared engine, core, explanations, output and plots | 97 |
| **Total** | **1,965** |

At `-O0` one checker group, `checker/test_matrices`, ends with a signal: its expression nested up to the limit of the checker needs more than 8 MB of stack without optimization. The previous revisions do the same.

### What changed

- **Asking again.** A statement that no method decides is asked again in forms that say the same: a hypothesis moved into the domain of its letter, an interval in place of inequalities, the sides exchanged. The certificate `statement` version 2 ties the new form to the text as written.
- **Expectations.** Every expectation of a statement must have a value, and the domain of its law counts for each value of the letters. A hypothesis gives only what the existence of its terms implies. Powers with a letter or an expectation in the exponent follow section 4.4 of `INSTRUCTION.md`.
- **Names.** `x_{1}` is read in quantified formulas, and `x_{01}` is another name. A declared letter has only the meaning that the statement gives it: `F_{3}` is not a Fibonacci number where `F` is a number. An undeclared `i` is the imaginary unit in the methods for real numbers too. Beside complex numbers a root or a logarithm is not read as a real one.
- **Writings with two readings.** `P \iff Q \iff R` without parentheses, braces that only group and a letter outside the parentheses of its quantifier are refused.
- **Deep statements.** Each statement has its own count of the stack, and more than 350 nested brackets are `NOT PROVED`. The three statements that ended `eb4c460` with a signal no longer do.
- **Long statements.** The names of a statement are looked up in a table. The check of repeated names compared them in pairs, and the test group with the longest statements took from 32 minutes to more than an hour; it now takes about a minute. The first complete run also showed that one test of that group had no effect in an optimized build, where the compiler removed the stack that the test meant to occupy; it now measures the stack in use.
- **Physics.** Systems with signs, instants, steady values, tolerances and switching events, and a document for each one. The suite holds 479 systems: 331 solved, 113 not proved, 35 unsupported. The checker alone accepts every certificate written for them, and gives the expected answer to 529 certificates written by hand, of which it must accept 102, reject 363 and leave 64 as impossible to check.
- **Checker.** It refuses certificates of false statements that it accepted, among them a law for a letter that nothing declares, `x_{01}` taken for `x_{1}`, a fixed point without a name and an expectation without a value. The program had written some of them.

### Checks outside the suite

The expected answers were written by hand or computed by a separate program. The first five sets were run on `5dc35d3` and again on the tested revision, with the same answers.

| Set | Result | On `eb4c460` |
| --- | --- | --- |
| 325 problems with a known answer, 104 of them never shown to the authors of the engine | no answer contradicted | the same |
| 101 statements that some revision decided wrongly | 23 still wrong, none new | 66 wrong |
| 440 statements on expectations, 220 of them false | no false one proved | 140 false ones proved |
| 119 statements at the edge of the domain of a law, 53 of them false | no false one proved, 49 of the 66 true ones proved | 32 false ones proved, each with an accepted certificate; 45 true ones proved |
| 204 forged certificates on the region of the letters | none accepted | not run |
| 20 physical systems with tolerances or events, not shown to the authors of that part | 14 certified answers, 6 refusals with a reason checked by hand | not run |
| 39,559 rewritings of statements in the notation of the manual | 39,494 answered, 2 wrong, both `\frac{d}{dd}` under a declared `d` | the same 2 |

The physical systems were run on `9488aff`, the branch merged here. The last row was measured on `deb06de`, before the last repair of the expectations with letters. On the 325 problems the engine spends about a third more units of work than `eb4c460`, because it asks undecided statements again.

Two true statements that `eb4c460` proved are no longer decided. `\forall n \in \mathbb{N}\ (\operatorname{Mean}_{X\sim\operatorname{Bin}(3,\frac{1}{n + 1})}(X) = \frac{3}{n + 1})` needs `0 < \frac{1}{n+1} < 1` for every integer `n`, and `\forall m \in \mathbb{R}^{+}\ (\operatorname{Mean}_{X\sim\operatorname{Poisson}(m)}(X) = m \lor \operatorname{Mean}_{X\sim\operatorname{Bin}(2,m)}(X) = 2m)` needs two regions of `m`.

### Known wrong verdicts

These are open. Every example was run on `e7b2ea8` and on `eb4c460`, which gives the same answer. Do not rely on a `PROVED` or `FALSE` of these forms.

| Form | Example |
| --- | --- |
| A power whose exponent has a letter that cancels, where the base may be negative | `\forall x \in \mathbb{R}\ (x^{\sin^{2} x + \cos^{2} x} = x)` is `PROVED` |
| The same with an expectation in the exponent | `\forall a \in \mathbb{R}\ \forall X \in L^{2}\ (\mathbb{E}[X^{\mathbb{E}[2+a-a]}] \ge 0)` is `PROVED` |
| A function given by a rule, used where the rule has no value | `f(x) = x^{x} \implies f(-2) = \frac{1}{4}` is `PROVED` |
| A function given by a rule that binds the letter of its argument | `f(x) = \sum_{k=1}^{2} x \implies \sum_{k=1}^{3} f(k) = 12` is true and comes out `FALSE` |
| A factor after the parentheses of a supremum, an equality after those of an argmin | `\sup_{x\in[0,2]}(x) \cdot (-1) = 0` is `PROVED` |
| Letters without a quantifier for which no value gives both sides a value | `\operatorname{Mean}_{X\sim\operatorname{Poisson}(m)}(X) = m + 0 \cdot \sqrt{-m}` is `PROVED` |
| A probability conditioned on an event of probability 0 | `\forall A \in \mathcal{F}\ (\Pr(A \mid \emptyset) = 2)` is `PROVED` |
| An undeclared `i` beside an odd root of a negative number | `\sqrt[3]{-8} + i = -2 + i` is `PROVED` |
| An extension of the rational numbers before a body without parentheses | `\forall a \in \mathbb{Q}(\sqrt{2})\ a = a` is true and comes out `FALSE` |
| A differential that is not one | `\int_{0}^{1} x + dx = \frac{3}{2}` and `\int_{0}^{1} \Phi(0) \, d\Phi = \frac{1}{2}` are `PROVED` |

Two forms have more than one reading, and the program chooses one without saying so. `\frac{d}{dd}` under a declared `d` is a derivative for one method and a fraction for another. With `\forall b \in \mathbb{R}`, a hypothesis `b \in \mathbb{Z}` gives `(-2)^{b}` a value, although section 4.4 asks for a positive base.

The list for `eb4c460` below has also `\lim_{x \to 0} \frac{1}{x^{2}} + 1 = +\infty`. That verdict is right: at the head of a statement a limit takes everything up to the `=`.

## 23 December 2026: one reading of the notation

The optimized C11 suite passed **1,942 of 1,942 groups** in 40 minutes and 2 seconds with six workers, on a machine that was running other work. The engine, standalone checker and test runner compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. The tested source revision is `eb4c460`; it has 49 groups more than the previous one, `9300ae1`.

| Area | Groups |
| --- | ---: |
| Math | 957 |
| CS and hardware | 170 |
| Physics | 76 |
| Checker | 656 |
| Shared engine, core, explanations, output and plots | 83 |
| **Total** | **1,942** |

Of the 656 groups under `checker/`, 653 run with `-DCHECKER_ALONE`.

### What changed

- **One reading.** Before any method reads a statement, a shared check decides what a repeated name, a quantifier, an operator, an exponent and two adjacent numbers mean, and refuses what `INSTRUCTION.md` gives more than one meaning. Many methods had readers of their own that disagreed with the manual, and some false statements were `PROVED` for this reason alone.
- **Terms without a value.** A comparison holds only when both sides have a value. Metric spaces, statements on arbitrary sequences and functions, complex numbers, limits and expectations now ask for it.
- **The same statement in another form.** The certificate `statement` version 2 proves an item through an equivalent form, and the checker compares the two readings.
- **Memory.** An answer found while memory was refused is `NOT PROVED`, except when the attempt that lacked memory was optional and is thrown away whole.
- **Physics.** Models of physical systems built from their components, with certified answers.

### Checks outside the suite

The following ran on revision `540a3a3`, which differs from the tested one in two repairs, unless it says otherwise. The expected answers were written by hand or computed by a separate program.

- **Public and held-out problems.** On 325 statements written without reading the engine, the previous revision and `eb4c460` give the same verdicts and the same certificates, with at most 0.06% more work.
- **Notation.** 25,849 statements derived from 47 families by changing how they are written: 6,720 answered as expected, 18,999 left undecided, 108 decided although braces that only group are not yet read in one way, 19 stopped by the time limit, and **three wrong**. The previous revision gives the same three. The standalone checker accepted the certificates of all 6,831 decided statements.
- **Statements that some revision decided wrongly.** A list of 52 statements is repeated on every candidate. The previous revision gives 27 wrong verdicts and decides 25 more texts to which the manual gives no single meaning. On `eb4c460` nine wrong verdicts and those 25 texts remain.
- **Crashes.** Two statements that ended the previous revision with a signal, and with it the answers of the whole document, no longer do: `\lim_{x \to 0} \sin(x \operatorname{Mean}_{X \sim \operatorname{N}(6, 1)}(X)) = 0` is `PROVED`, and `\forall n \in \mathbb{N}\ (\operatorname{Mean}_{X\sim\operatorname{Bin}(n,p)}(X)=np)` is `NOT PROVED`.

### Known wrong verdicts

These are open. The previous revision gives them too: every example below was run on both. Do not rely on a `PROVED` or `FALSE` of these forms.

| Form | Example |
| --- | --- |
| An expectation next to a term without a value | `\forall X \in L^2\ (\mathbb{E}[X] = \mathbb{E}[X] + \sqrt{-1})` is `PROVED` |
| A condition on the parameters of a law outside its domain | `\forall p \in \mathbb{R}\ (p < 0 \implies \operatorname{Mean}_{X \sim \operatorname{Poisson}(p)}(X) = 7)` is `PROVED` |
| An undeclared `i` in a real integral or a partial derivative | `\int_{0}^{i} x \, dx = -\frac{1}{2}` is `FALSE` with a real counterexample |
| A power whose exponent has a letter that cancels, where the base is not positive | `\forall x \in \mathbb{R}\ (\sqrt{x^2} = |x| + 0^{1 + x - x})` is `PROVED` |
| An infinite limit used inside a sum | `\lim_{x \to 0} \frac{1}{x^{2}} + 1 = +\infty` is `PROVED` |
| A supremum over an interval whose end moves with the index | `\lim_{N \to +\infty} \sup_{x \in [0, N]} \left|\sum_{n=N}^{\infty} \frac{x^{n}}{n!}\right| = 0` is `PROVED` |
| A complex letter that drops out, next to a real root or logarithm of a negative number | `\forall z \in \mathbb{C}\ (\lnot (\sqrt{-4}^{2} = -4))` is `PROVED` |
| The same in two parts of one statement, which are proved one at a time | `\forall x \in \mathbb{R}\ (\sqrt{x}^{2} = x \iff x \ge 0) \land \forall z \in \mathbb{C}\ (z = z)` is `PROVED` |
| A probability conditioned on an event of probability 0 | `\forall A \in \mathcal{F}\ (\Pr(A \mid \emptyset) = 2)` is `PROVED` |
| A root or a power of a random variable in a hypothesis | `\forall X \in L^{1}\ (\sqrt[3]{X} \ge -2 \implies \mathbb{E}[\sqrt{X}] \ge 0)` is `PROVED` |
| Deep nesting, even in a short statement | 410 nested parentheses over `\mathbb{C}`, a sum of 1,300 terms, 440 nested `\sin`: the program ends with a signal |

## 14 December 2026 release

The optimized C11 suite passed **1,180 of 1,180 groups** in 13 minutes and 28 seconds with nine workers. The engine, standalone checker and test runner compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. The [q4 integration](../qwen4/README.md#use) passed seven additional test groups in both a clean and a local build.

Run `/tmp/quaerens-tests --list` after the [README build](../README.md#regression-tests) to reproduce the inventory. Each group can cover multiple statements, programs or certificate mutations. The charts show the distribution of registered tests within each field. Percentages use the corresponding chart total and are rounded to one decimal place.

| Area | Groups |
| --- | ---: |
| Math | 601 |
| CS and hardware | 155 |
| Physics | 1 |
| Checker | 361 |
| Shared engine, core, explanations, output and plots | 62 |
| **Total** | **1,180** |

Of the 361 groups under `checker/`, 358 run with `-DCHECKER_ALONE`. The other three exercise certificates, certificate streams and scaled radical derivatives alongside the engine. The checker accepted 194 targeted analysis records and 12 normal comparisons. Eight of 60 supplementary changes of coordinates still lack a completeness certificate. [Integration checks and remaining limits](RESIDUAL_PLAN.md#integration-checks-on-14-december-2026)

### Math test distribution

| Field | Groups | Share |
| --- | ---: | ---: |
| Calculus and real analysis | 140 | 23.3% |
| Algebra, logic and sets | 93 | 15.5% |
| Linear algebra and matrices | 92 | 15.3% |
| Real equations and inequalities | 82 | 13.6% |
| Compositional proof search | 43 | 7.2% |
| Number theory and arithmetic | 42 | 7.0% |
| Trigonometry and geometry | 39 | 6.5% |
| Statistics and quantization | 32 | 5.3% |
| Multivariable calculus and tensors | 21 | 3.5% |
| Computational topology | 17 | 2.8% |
| **Total** | **601** | **100%** |

### CS and hardware test distribution

| Field | Groups | Share |
| --- | ---: | ---: |
| Hardware architecture | 38 | 24.5% |
| Arrays, data structures and heap | 31 | 20.0% |
| Hoare logic and execution | 28 | 18.1% |
| Cost and optimization | 17 | 11.0% |
| Static analysis | 15 | 9.7% |
| Invariants and postconditions | 14 | 9.0% |
| Routines and proof witnesses | 8 | 5.2% |
| Whole-program certification | 4 | 2.6% |
| **Total** | **155** | **100%** |

## 11 December 2026 release

The full Quaerens regression passed **931 of 931 registered test groups** in 12 minutes and 1 second. The engine, standalone checker and test runner compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. The runner also built and exercised the checker tests with `-DCHECKER_ALONE`. All four source and fixture hashes matched the tested snapshot before publication.

The source audit in section 13.3 of the residual plan was replayed on the optimized engine and standalone checker. The 93 inputs returned 40 `PROVED`, one `SOLVED`, 34 `NOT PROVED` and 18 `UNSUPPORTED`. The checker accepted 30 certificates. Cauchy's theorem at three, prime-order cyclicity and the existence of an involution in an even-order group now have checked proofs. The oriented-boundary input that exposed overlapping input buffers passed its sanitizer replay.

The [residual plan](RESIDUAL_PLAN.md) records nine interventions that passed individual acceptance out of 61. The README charts count registered groups per domain.

## Earlier integration

The full repository suite on the final source passed **816 of 816 registered test groups** in 14 minutes 12 seconds. The optimized engine, standalone checker and test runner compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. The runner also built and exercised the checker tests independently.

The earlier Claude session counted 118 of 123 tracked tasks. Its last reported planning commit was `05a039b`, which made configuration D available with monotonicity and integer witnesses. That count preceded the broader dynamic-kernel roadmap. The merged code also recovered the interrupted work on resource outcomes. The current scope and outstanding algorithmic work are recorded together in [the architecture](ARCHITECTURE.md#10-scope-of-the-combined-roadmap).

All twelve mathematical requests that lacked an independently checked solution in the comparison were submitted through the public LaTeX interface. The engine solved all twelve and the standalone checker accepted all twelve exported certificates. The four differential-equation requests include the Airy equation, with its complete Taylor family, and a seventh derivative equal to zero. The five primitive requests include an elliptic binomial differential. The three systems include finite real intersections, bounded integer conics and Pell units.

- A single 17-item document also exercises the sine integral and its pullbacks, an improper endpoint, a billionth power and real quantifier elimination. It produced 15 solved requests and two proved statements, with 17 certificates accepted by the standalone checker.
- The standalone checker replayed 431 certificates under AddressSanitizer and UndefinedBehaviorSanitizer. All passed. In separate negative runs it rejected all 154 monotonicity certificates with inverted truth values and all 52 plane-system certificates with incorrect solution sets.
- An engine build with the same sanitizers reproduced the release certificates byte for byte for the 17-item document and the 52 generated systems. It also produced an independently accepted first-order proof for TPTP problem `SWW400-1` using the subterm-head index.
- Independent enumeration recovered the same point sets for 42 generated integer conics. Direct integer search recovered the same least unit for 23 nonsquare Pell parameters. All 65 exported certificates passed standalone replay.
- For 52 rational graphs, prescribed real roots, denominator poles, repeated factors and factors without real zeros provided independent expected sets. Reading the displayed coordinates, including isolating intervals and rational functions of named roots, recovered all 117 expected points across the systems. The checker accepted the 52 certificates.
- Forty-eight generated sine-integral substitutions agreed with independent numerical quadrature checks. The checker accepted the 48 exact certificates. In a separate run, all 32 binomial requests produced accepted certificates, with numerical differentiation of the hypergeometric answers at three real points apiece.
- Twenty-four generated polynomial differential equations agreed with an independently computed exact Picard iteration through degree 39. The standalone checker accepted all 24 full solution certificates. The recurrence tests also cover an interval excluding zero, a denominator with a removable algebraic cancellation, mismatched regularity orders and a tangent with a pole in the declared interval.
- The predicate index preserved all twelve selected TPTP proof outcomes in three alternating baseline and candidate runs. Adding the subterm-head index preserved all 26 TPTP outcomes in an extended comparison. Twenty-four had independently accepted proofs in both versions and two remained open. For the 170 large-set positive-equality selections where the index was used, 5,565 candidate pairs reached the inference loop out of 20,436 possible active pairs. This measures pair selection on the sample. Three monadic oracle runs covered 396 generated statements including 225 saturation proofs, with zero discrepancies.
- Three alternating runs timed the two optimized binaries without instrumentation on those 26 TPTP inputs, including certificate production. Median aggregate CPU time was 23.77 seconds before the subterm-head index and 23.93 seconds after it. The comparison showed fewer candidate pairs and essentially unchanged end-to-end time.
- For a norm epigraph with optimum $\sqrt{2}$, a run with search work 8,000,000,000 and checker work 4,000,000,000 produced a rational enclosure of width at most $2^{-4200}$. Independent fraction arithmetic verified the gap and both squared bounds. The lower endpoint has a 16,383-bit numerator and denominator.
- An exact fraction oracle computed the actual powers in 160 generated comparisons. All 156 conclusive answers agreed, including 74 false comparisons. The checker accepted their certificates, 154 of which used sign and monotonicity. Four comparisons remained open at the supplied budget.
- For 64 generated power substitutions, an independent oracle minimized a quadratic on the image of the power using its vertex and its domain endpoint. All 64 truth values had accepted certificates. The permanent cases exercise symbolic coefficients, even and odd exponents, the discriminant boundary, altered thresholds and a missing projection record.

## Downloaded semantic extension snapshot

The original semantic extension archive passed **779/779 registered groups** and all **30/30 focused integration groups**. The three release binaries and the automatic standalone-checker test configuration compiled with strict optimized C11 flags. Earlier branch observations below remain labelled by snapshot; the figures in this section refer to that archived snapshot.

## Baseline and environment

The comparison baseline is the exact supplied `main(10).c`, `checker(8).c`, `all_tests(5).c` and `all(5).tex`, restored to their project paths, together with the supplied instructions. The manifest contains the input and final hashes.

The local compiler is GCC 14.2.0 on Linux. Builds use C11. The permanent runner uses its existing POSIX process launcher. No external algebra system, Python interpreter or network service is required by the delivered runtime or permanent tests.

The baseline full run completed all 732 registered groups. It reported 535 passes and 197 failures in 102 minutes 21 seconds. These were not 197 separate mathematical regressions: 196 standalone checker groups could not run because their automatic strict build failed on two supplied warnings. The remaining failure was `equations_inequalities/test_big_constant_statements`: two false integer-linear statements with large constants remained unsupported instead of receiving the expected certified counterexamples. No baseline false statement was reported as proved by that failed group.

The integration fixes the supplied uninitialized-bound warning and the undersized composed-certificate test buffer. It also corrects the other strict formatting warnings exposed by the new build. Warning suppression flags are not part of the final integrated build commands.

Optimized compilation additionally exposed an unchecked relation read and an uninitialized zero-argument array in the existing CS code, plus insufficient derived text capacities in recurrence conditions. The relation read now fails explicitly, the array is initialized, and recurrence buffers include their punctuation and reject truncation. These are build/correctness repairs; they do not add a C-program-semantics focus to the mathematical extension.

## Strict builds already observed

The first integrated standalone checker built successfully with:

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror -o semantic_checker_o2 semantic_builds/integrated1/quaerens/checker.c
```

The first integrated standalone test runner built successfully with:

```sh
cc -std=c11 -O0 -Wall -Wextra -Werror -DCHECKER_ALONE -o semantic_checker_tests_integrated1 semantic_builds/integrated1/quaerens/tests/all_tests.c
```

The earlier complete engine test runner also compiled at `-O0 -Wall -Wextra -Werror`. The completed optimized release builds are recorded in the final run section below.

## Independent checker regression

All **211 of 211** registered standalone checker groups in the first integrated snapshot passed. The run took 34.4 seconds. It included the new source-binding, real-field, complete-cell, arithmetic-semantic, parameter-algebra, Analysis I and dyadic-budget groups, as well as every inherited standalone checker group.

The evidence file is `validation/integrated1_checker_full.log`. The snapshot's source hashes are retained so later follow-ups can be distinguished from this observed result.

The dyadic budget group contains 43 focused checks. It measures the complete work for eight operation families, reruns each with one unit less and with the exact complete allowance, checks cold/warm generation behavior, tests signed-exponent boundaries, exact rounding near distant half integers, 6144-bit trigonometric enclosures against independent digits, and a mutated extended-precision certificate.

An intermediate checker snapshot, SHA-256 `08f0e767d6c436ab13bc320759b1e3be30abe3fdd8f0ce0cdf86937b31a0ff2c`, and its complete standalone test runner also compiled with `-std=c11 -O2 -Wall -Wextra -Werror`. All **213 of 213** registered standalone groups then passed in **22.1 seconds**, including the alternating-series and signed/distant-witness additions. The historical filename is `validation/final_checker_full.log`; later grammar, statement-binding and root-answer changes are validated again by the delivered-source complete run.

## Public integration checks and corrections

The public test route is important because an internal parser or checker fixture can work while the general input gate still rejects the same formula. Integration testing found and corrected:

1. The common shape gate did not route the new interval-extremum syntax to its reading chapter.
2. The extremum reader treated raw square brackets as the token kind reserved for `left`/`right` brackets. Both lexical forms now share the interval production.
3. Semantic GCD lemma serialization lacked the term-symbol environment after the original method returned. The serializer now reconstructs the symbols and restores the previous environment; the checker still validates the complete quantified scope and domains.
4. The shared certificate-mutation string helper originally lived only in the checker compilation branch. It now belongs to the common helper chapter.
5. An old negative existential-witness fixture became correctly decidable: zero is an integer witness for a nonnegative-square theorem. It is now an explicit positive case. A noninteger witness and an invalid real-discriminant method for integer witnesses remain negative cases.
6. Newly inserted analysis data had landed inside the introductory verbatim citation of the document end. The blocks were moved to the real document body, and all new public data were checked for unique names, subsections, introductions, enumeration and the prescribed display format.
7. The planner could promote a certificate for one conjunct to a fact about the whole conjunction when semantic binding failed. All four method-result admission sites now use the same whole-goal adapter, including configuration B. A partial fact retains the context of its certified tree and does not close the larger goal.
8. Four inherited composition tests required three limit proofs to remain uncertified in the direct dispatcher and to become composed proofs later. Those limits now have direct certificates. The corrected assertions still require all 17 accepted certificates: 14 composed proofs with at least three facts each, plus three direct proofs. A separate vacuous-quantifier mutation now instantiates -1 outside the actual domain beginning at zero; zero is a valid instance of that domain.
9. The old negative integer-witness block included the true statement that some finite sum of 1/k^3 exceeds 6/5. Its first witness is 16, beyond the removed twelve-candidate limit. That statement is retained as a positive regression. The negative block now uses the genuinely false threshold 5/4.
10. The certificate-preservation regression used the same three limits but required their old method name and absence of certificates under a small composition allowance. It now verifies the preserved conclusion, written proof and independently accepted certificate whenever one is available. The neighboring replay tests still exercise an actual exhausted search through both public entry points.

The integrated semantic GCD lemma, plane-system and semantic-analysis groups passed after their fixes. The absolute-polynomial integral cases passed both the public engine route and independently written complete-cell fixtures. The corrected extremum/absolute-polynomial group passed all 22 positive and 14 false/domain cases. The same integrated run passed the semantic lemma, logarithmic-identity and budgeted-operation groups (4/4 groups). Subsequent full-suite observations are recorded below after completion.

The wider inherited-engine regression run exposed further integration problems. Phase enumeration accumulated temporary trees until arena exhaustion and could evaluate an invalid allocator spare node; candidate-scoped storage and source rereading corrected this. A constant successor rule was rejected by the common declared-sequence reader even though the certified linear-recurrence kernel already supports a zero characteristic root; the reader now admits that general forcing family with its original index obligations. An inconclusive quadratic sign abstraction also blocked the later real case-analysis method; inconclusive abstraction now permits that fallback while retaining resource stops.

The phase/recurrence correction branch compiled under strict C11/O0 and passed all 41 inherited limit cases without a crash, the original six recurrence-dispatch cases plus their public-item route, and 17 new recurrence cases. Eleven new recurrence certificates and 24 mutations were checked. Its first focused log reports 3/4 groups because two newly written assertions compared allocation work alone with an allowance that also counts visits. The corrected assertions keep the already passing exact shared-budget exhaustion check and separately verify that allocation work remains charged. The final integrated run validates that corrected test and the follow-up ownership of serialized phase witnesses.

Two inherited oscillating-power examples now receive certified refutations instead of remaining undecided. Along phase levels zero and 3pi/2, their values approach zero and one, respectively. Both exported certificates were accepted independently. Their permanent expectations now require refutation and an accepted certificate.

The recovered parameter-CAD fallback is an inherited method with worked case explanations; it does not currently emit a complete standalone certificate for those quantified formulas. The new closed-rational results, in contrast, are independently certified. Validation does not equate every inherited conclusive answer with a standalone certificate.

Later integration also corrected candidate accounting in the binomial-integral method and the distinction between an inconclusive interval enclosure and a genuine primitive contradiction. Existing nonlinear-phase cases still require that false convergence claims are never proved. Their regression additionally checks a correct primitive against independent Riemann enclosures and verifies that a deliberately wrong primitive still produces a guaranteed contradiction. Optional absolute-value explanations preserve the original accepted certificate, and budget-stop diagnostics preserve their structured source information.

Five historical integer-existence expectations now have independently checked constructive witnesses, so their assertions require PROVED and an accepted certificate instead of preserving the old undecided outcome. Five witness mutations are rejected. Six integral-limit examples now use one complete `integral-limit-family` certificate; their tests check the original variable, index, integrand, endpoints and claim and reject three mutations each. The ten remaining examples retain the older two-certificate chain and its linking checks.

The absolute-polynomial integral follow-up passed all 22 positive and 14 negative/domain cell cases and 14 returned-answer variants. For each returned value it checked the original equality, refuted a value increased by one, rejected a displayed-answer mutation and retained an undefined-root guard even under multiplication by zero. A further variant with coefficient 100000000000000000003 passed through the existing multiprecision literal reader and is the fifteenth permanent fixture. All 39 standalone cell certificates had their expected outcomes; seven valid fixtures also returned CANNOT CHECK under the deliberately insufficient standalone budget, for 46 successful checks. The corrected budget replay uses the actual `--model-steps` option and checks the result category explicitly.

Parentheses around a complete affine comparison now pass through the independent reader. Six valid grouped sources and nine malformed, altered or domain-invalid cases had their expected standalone results. Historical series solution sets with a different spelling are compared through a universally quantified, independently certified equivalence; altered endpoints and replacing a proper subset by all reals remain negative cases.

The wider diagnostic run on the older v5 snapshot completed 503 selected groups: 477 passed and 26 failed. One failure was the phase-arena crash; replaying the complete composed-remainder group with the memory correction passed in 11 seconds. The other failures led to the routing, source-binding, result-format and explanation corrections described above. That older diagnostic run is not counted as a pass of the final release.

The first optimized release candidate, `final_rc4`, built the main program, checker and complete runner successfully with all strict flags and empty compiler logs. Its focused integration run passed 25 of 27 groups. One remaining assertion inspected the internal refusal reason instead of the public diagnostic accessor; replaying the same budget cases confirmed that the public messages and stop flags were already correct. The corrected test keeps the original quotas and stop assertions and additionally checks the link between the structured refusal and its public message. The other failure exposed a compositional attempt that copied a conclusive result, performed no method calls, then returned without restoring the live state needed by the function-study plot. The final acceptance run below includes the corrections to these two contracts.

A separate diagnostic run on that same RC4 source completed 749 selected groups in 15 minutes 46 seconds: 746 passed, including all 213 independent-checker groups, and three failed. Two failures were additional presentation assertions reading an internal method reason instead of the public budget message. A scan aligned nine affected test functions with the public accessor while preserving their outcomes, allowances, visits and certificate requirements. The third failure compared two equivalent solution sets by spelling alone. The corrected test independently checks the exact source and displayed complete set, then certifies equivalence with the expected textbook condition. Three positive and six false endpoint/missing-piece variants were added, together with nine independent answer fixtures. All nine public certificates and all nine standalone fixture outcomes were verified before integration. This diagnostic run excluded the earlier critical groups and three historically slow groups; the final acceptance run below excludes none.

The subsequent RC7 source passed all three strict optimized builds and 27 of 30 focused groups, including the graph and complete-set readback regressions. Its budget tests exposed an overly broad restoration exception: replay of an originally inconclusive result could bypass the common allowance and finish a new calculation. The correction records whether the direct result was already conclusive before composition. Only reconstruction of such a result may use the restoration exception; open results retain the active allowance and exhaustion state. Both public entry points now have one-unit series and integral regressions. The remaining CLI assertion was corrected to require the actual contract of three already certified direct proofs and fourteen stopped open goals, instead of incorrectly attributing a composition stop to all seventeen items. The final run below validates these corrections together.

The corrected RC8 executable also passed the exact public CLI replay: the integral of |x-1| from 0 to 3 stayed NOT PROVED with no exported certificate under a one-unit allowance in configurations A, B and D. With an allowance of one million in B, it returned 5/2 and the standalone checker accepted its certificate. The recorded cooperative work was 149 in A and 298 in B/D for the exhausted calls, and 245 for the successful call. Those values include preparation and replay work; they are not a hard instruction-count interpretation of the allowance. Commands, input/source/binary hashes and all four outcomes are in `validation/final_budget_replay.json`; the accepted proof is `validation/final_budget_example.cert`.

## Independently verified branch evidence

These are useful supporting checks, not replacements for the final integrated suite:

- Arithmetic checkpoint 5: 22 standalone checker groups and 21 engine groups passed, including all 43 new dyadic checks and the affected transcendental families.
- Algebra checkpoint 4: 68 public cases, 59 positive certified results, 9 false/domain cases and all 60 exported certificates independently accepted. The exported count includes a certified counterexample.
- Algebra checkpoint 5 with final data: all 19 logarithmic cases had their expected verdicts; 12 exported certificates were accepted. New cases exceed the old exponent-512 gate, preserve positivity requirements and reject a zero divisor. A one-unit search allowance remains inconclusive.
- Analysis checkpoint: all 80 public cases had the expected outcome, with 63 certificates accepted independently and 17 domain cases outside proved/solved. This includes positive-parameter improper integrals and odd logarithmic reciprocal integrals.
- The Analysis I checker also passed 30 dedicated certificate/mutation fixtures and the inherited calculus, global derivative and improper-integral groups.

The final alternating-series follow-up passed 26 new public cases and all 20 new produced certificates, then reran the previous 80 public analysis cases and their 63 certificates. The combined observation is 106 expected public outcomes and 83 accepted certificates. Initial poles, noninteger phases and cancelled holes are retained as negative/domain cases.

The exact linear-counterexample follow-up restored the original failing baseline group: eight true statements and all four required false statements received accepted certificates; the one separate nonlinear case remains unsupported as the original test permits. Sixteen new variants (six proved, ten refuted) and ten standalone witness fixtures passed. One variant requires 10946 candidate trials and therefore exercises the old 4096 boundary. The checker accepted all 28 exported certificates from the original and new blocks.

The final planner branch passed all four targeted groups: 21 stream/scheduling/binding checks, six new public witnesses, six inherited positive witnesses and five genuinely false existences under the default local budget. The six new witnesses are 19, 16, 1001, -2, -3 and 3. Their group completed in two seconds with the unchanged common allowance of 100 million work units, including a rejected witness mutation and an inconclusive tiny-budget run. The two independent witness-certificate groups also passed: 13 valid certificates and 11 negative mutations in total.

The broader planner pipeline initially reported 33 of 38 passes. The five remaining failures were the obsolete direct-proof and vacuous-quantifier expectations described above. Their corrected assertions are validated by the final integrated run, not retroactively counted as passes in that earlier log.

Some isolated branch builds used temporary exceptions for supplied formatting warnings. Those branch commands are preserved in their logs. They do not define the final build acceptance criterion, which requires the integrated strict build without such exceptions.

## Data-document check

The final structural check found 53 new public data blocks inside the document body, with no duplicate new block names, no public block after the actual document end, and the required subsection, introduction, enumeration and display format. No duplicate test registrations were found. The checked data hash is retained in `validation/data_structure.json`.

The final registry contains 779 groups: 566 engine groups and 213 standalone checker groups. This adds 47 registered groups to the supplied baseline: 30 engine groups and 17 independent-checker groups, with further cases and certificate mutations added to existing groups. The final data document contains 53 new public blocks. These are registry counts; the observed pass count is reported separately in the final run section.

A PDF compilation was attempted but could not start because this environment has the `pdflatex` executable without its `pdflatex.fmt` format file. No successful PDF compilation is claimed. The mathematical test runner reads the same LaTeX data directly and does not depend on a TeX installation.

## Final run

The final immutable snapshot is `final_rc8`. The strict release builds all completed successfully:

| Target | Flags | Result | Observed build duration |
| --- | --- | --- | --- |
| Main program | C11, O2, Wall, Wextra, Werror | PASS | 696.6 s |
| Independent checker | C11, O2, Wall, Wextra, Werror | PASS | 135.9 s |
| Complete runner | C11, O2, Wall, Wextra, Werror | PASS | 743.4 s |

The focused integration run passed **30/30 groups** in **1 minutes 8 seconds**. It covers the late routing, Root-answer readback, scratch-memory, candidate-accounting, source-binding, explanation and graph-state corrections. See `validation/critical_integration.log`.

The complete native run then passed **779/779 registered groups**, comprising **566 engine groups** and **213 independent-checker groups**, in **24 minutes 17 seconds**, with eight workers. It includes every inherited group and every new group; none was excluded from this release run. The launcher built its `CHECKER_ALONE` executable independently using strict C11/O2 flags. See `validation/final_suite.log` and `validation/build_and_run_receipts.json`.

These are group counts, not counts of individual assertions. Many groups contain multiple public inputs, false companions, domain checks, certificate mutations or budget checks. The baseline and release were not a controlled performance benchmark: build flags and scheduling differed.

The equivalent commands from the extracted project root are:

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror -o mathresearcher quaerens/main.c -lm
cc -std=c11 -O2 -Wall -Wextra -Werror -o checker quaerens/checker.c
cc -std=c11 -O2 -Wall -Wextra -Werror -o all_tests quaerens/tests/all_tests.c -lm
./all_tests --jobs 8
```

The source hashes tested by this final run are:

| Source | SHA-256 |
| --- | --- |
| `quaerens/main.c` | `0ed847060fe023b5550bdb43bf9af1577ffd294e2335255a1605ec33c0500c44` |
| `quaerens/checker.c` | `b15b9fcd3cb9dc6ce00ad8661d54c0a2144a30f3f066563281522e91e34eba55` |
| `quaerens/tests/all_tests.c` | `44f895aba333824fd06ecdcc66986037451654ad627b34af09dfea81f42da551` |
| `quaerens/tests/all.tex` | `8be7314e4a36e1c2d607b05276e4cd89f16f1e2479f417c5eae4aebba2c261b4` |

The final patch is checked against the exact attachment baseline, applied to a fresh temporary copy, and byte-compared with all delivered project files. The archive manifest records that result and the hashes of its contents.

## Meaning of a passing run

A pass establishes the observed behavior for the registered tests and certificate mutations. It is not a completeness theorem for arbitrary mathematics and does not remove the method or representation boundaries described in the coverage matrix. A budget-exhausted or unrepresentable computation must remain inconclusive even when neighboring examples are decidable.

## Project history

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

- Quaerens Math checks exact decimal periods and original domains, periodic floor comparisons, wide rational and modular arithmetic, and endpoint convergence tests. Its computational topology methods certify finite complexes, homology, persistence, surface invariants and group presentations. The algebra methods include Cauchy and Sylow proofs and Schreier chains. [Implementation and validation](RESIDUAL_PLAN.md)
- Quaerens CS verifies fresh array results, dynamic heap frames and constituent ownership. The regression suite checks that the declaration order of a called method preserves its mutations in program verification and exact execution.
- The hardware exercise corpus includes gates, caches, timing, pipeline cuts, fixed-width arithmetic and codes from MIT 6.004 and 6.823.
- All 931 registered regression groups passed, including the independent checker configuration. [Release validation](#11-december-2026-release)

**14 December 2026** · Integrated the shared algebra e-graph, multivariate polynomial arithmetic, critical point and normal distribution checks, CS algorithm derivation and Physics. Added the solver-only q4 conversation mode. [Release validation](#14-december-2026-release)
