# Work budgets, removed cutoffs and remaining boundaries

## Supplying a budget

```sh
./mathresearcher --search-work 50000000 --search-measures work.jsonl --certificates answers.cert exercises.tex
```

`--search-work` supplies a deterministic cooperative allowance for each statement. It counts arena work together with explicitly charged search visits and finite arithmetic work. It is not a wall-clock timeout or an estimate of seconds. The JSONL report records the allowance, used work and exhaustion state.

Nested attempts share the active allowance. New finite loops charge work and preserve integer-overflow checks. Partial results may have their own accepted certificates, but they are never promoted to a complete proof or solution of an unfinished goal. Exhaustion alone never proves falsity or nonexistence: an unfinished goal remains undecided, while a previously established conclusion is preserved.

The quantified arithmetic search checks the shared allowance before entering a recursive proposition or region. Clause expansion, combination attempts and substitutions also check it at their search boundaries, before starting another exact calculation. An interrupted branch restores the enclosing hypotheses and proof state.

After an inconclusive compositional attempt, the engine replays the direct dispatch once to restore the transient state needed by explanations and plots. Recursive composition is disabled during that replay. Only replay of a previously conclusive direct result temporarily bypasses cooperative stop checks. Replay of a previously inconclusive result remains subject to the same allowance and exhaustion state. Both paths preserve the original exhaustion flag and work already recorded; additional arena allocations remain counted. Consequently the reported work can exceed the requested allowance by reconstruction of an already established result as well as by source preparation and indivisible operations. The allowance is not a hard instruction-count cap.

An explicit common allowance also sets `--model-work`, `--saturation-work`, `--instance-work`, `--verification-work`, `--telescoping-work` and `--composition-work`. Later command-line options can deliberately change one of those specific allowances; the common allowance remains active. It does not set `--model-steps`, memory or stack limits. Without `--search-work`, legacy defaults remain in effect. The new unbounded phase-candidate search inherits the configurable `--model-steps` allowance in that mode, so omitting the common option does not introduce an endless default fallback.

Configuration `B` retains its older two-round depth-first search only when no common work allowance is supplied. With explicit `--search-work`, it uses the AND-OR scheduler under that allowance. This routing does not depend on the relative order of `--composition B` and `--search-work`.

The standalone checker has its own verification resources and does not inherit the producer's allowance. Its existing optional `--model-steps N` argument supplies the `ck_check` budget: it controls model re-evaluation and is also consumed by the new certificate handlers that charge verification work, including complete polynomial cells. It is separate from the producer's common `--search-work` option.

Both Math and CS accept `--memory-budget BYTES` and `--checker-work N`. The byte allowance applies to the term arena and individually to each producer algebra workspace. An answer found while memory was refused is not an answer: the statement is `NOT PROVED` with the reason `working memory exhausted`, unless the search that was refused memory is abandoned with everything it built and another method decides. To stop in order, a reader or a method can take up to 8 MiB more for the nodes of its trees after the first refusal. Other storage, including the independent checker, has its own bounds. The process can therefore use more memory than the configured byte count. The standalone checker accepts `--checker-work N` as an alias for its existing `--model-steps N`.

## Removed operation cutoffs in the affected paths

| Path | Previous practical boundary | Current mechanism |
| --- | --- | --- |
| Public polynomial operations | Small fixed degree and factor limits | Dynamic polynomial storage and budgeted exact algorithms |
| Multivariate factor grouping | A fixed subset/degree boundary would lose valid factors | Complete finite grouping with checked encoding and work accounting |
| Affine absolute values | A small number of written absolute terms | All source-derived breakpoints and cells |
| Polynomial sums | Range unrolling threshold | Degree-driven antidifference and independent Newton verification |
| Numeric factorials | Index cutoff at 4096 | Budgeted balanced products |
| Numeric constant powers | Exponent cutoff at 4096 | Exact repeated squaring with charged exponent bits |
| Ordering closed powers | Constructing the power could exhaust the arithmetic budget even to establish its sign | A short source-bound certificate checks parity, sign and compatible orders of bases and exponents symbolically |
| Number-certificate power serialization | Absolute exponent 100000 and short local text buffers | Representable signed exponents, safe unsigned magnitudes and dynamic text storage |
| Constant divisors | Recognition as powers of only a small base catalog | Direct exact positive-integer encoding |
| Shared rational-polynomial powers | Exponent cutoff at 512 | Budgeted repeated squaring |
| Minimum/maximum parsing | 32 arguments | Growing argument storage and balanced trees |
| Rounding precision | A separate plus/minus 512 index cutoff | A written integer index, subject to exact representation and work |
| Real-root isolation in the affected polynomial paths | Fixed recursion depth | Stack-resource checks and cooperative work |
| Integer witness planner | Twelve candidates and a lower-bound filter at 1000 | One candidate per visit, fair signed enumeration and scheduling with existing obligations |
| Integer linear counterexamples | A large-coordinate refusal and an overriding 4096-try ceiling | Exact rational/integer bounds and the full explicit remaining work allowance |
| Phase witnesses for oscillation | A fixed list of angles | Source-derived rational phase candidates, searched under the allowance |

The five shared elementary series (atan, ln 2, exp, ln, sin/cos) now consume work until a certified tail bound closes the enclosure, with no fixed 200000-term cutoff. Dyadic integer powers use repeated squaring without the previous 4096 exponent cutoff. The old 6000-bit trigonometric reduction gate is replaced by a checked capacity calculation from the actual working mantissa. Closed rational subexpressions in logarithmic normalization use the same dynamic polynomial arithmetic, removing the inherited exponent-512 gate.

The pi and ln 2 caches in `checker.c` are thread local and scoped to one checker generation. Earlier certificates cannot reduce the work required by a later check. The inherited producer caches in `main.c` remain static and persistent. Regression tests compare exact measured checker work with one unit less and verify both a successful complete enclosure and rejection of an unfinished one. The work allowance is cooperative: source preparation and indivisible charged steps may exceed the numeric allowance before a stop is observed. It is not a hard instruction-count cap.

## Boundaries that are still real

Removing an iteration cutoff does not remove every resource or mathematical boundary in this large existing engine.

| Boundary | Meaning |
| --- | --- |
| Stored exact integers | Exact scalar arithmetic grows numerator and denominator records automatically in the existing number pool. Its byte allowance defaults to 256 MiB and follows the configured memory budget. Limb multiplication and division consume deterministic work. The independent checker grows its own scalar records within its verification resources. Legacy consumers requesting short parts still have 4096-bit and 8192-bit limits respectively. |
| Dyadic working arithmetic | Matrix norm and conic square-root enclosures can use a dynamic dyadic grid with the common integer square root. The historical transcendental interval kernels and several rounded matrix algorithms still use short mantissas and checked precision indices. |
| Existing polynomial atoms | Some older shared polynomial/Fourier–Motzkin paths retain bounded atom, monomial-factor, variable and row representations. Dynamic public polynomial operations do not make those other representations dynamic. |
| Planner witness indices | The lazy integer stream currently enumerates signed machine integers. Reaching that representation boundary leaves the existence open; exact linear counterexample coordinates use the separate multiprecision rational backend. |
| Dense polynomial indices | Dynamic degree is still represented by checked machine indices and must fit allocated storage. |
| Algebra memory accounting | Each producer algebra workspace defaults to 128 MiB. An explicit memory allowance overrides that quota. Historical consumers and the checker have additional storage limits. |
| Common temporary arena | The term arena defaults to 256 MiB. Its byte allowance is configurable and temporary arithmetic storage counts against it. Work spent on discarded candidates stays charged. |
| Reader and stack resources | Existing readers retain source/depth representations; physical stack protection remains. The common stack allowance is configurable separately. |
| Method coverage | General nonlinear quantifier elimination, arbitrary transcendental identities, unrestricted symbolic GCD powers and arbitrary elementary integrals are not complete decision procedures here. |

## Exact scope of the main new fragments

- Symbolic power GCD normalization requires positive integer constant bases and affine integer exponents of positive slope on an explicit lower-bounded integer domain.
- The lazy witness stream is enabled in the default composition configuration D and handles closed existential goals over all integers or supported lower-bounded integer domains, without excluded points. Other quantified domains remain available to their own methods; the stream is not a universal enumerator for arbitrary logical structures.
- Floor solution normalization uses rational comparison thresholds and exhaustive supported piecewise conditions; arbitrary nested symbolic floors remain a different integer-reasoning problem.
- Univariate real factorization uses rational factors and quadratic discriminants when economical. The general output uses isolated real roots and conjugate pairs, with the original leading coefficient and multiplicities. Successful results cover the full degree. A plane system with a nonconstant affine equation reduces to a univariate gcd whose entire real zero set can be isolated by Sturm's theorem. Neither route imposes a quadratic bound on the remaining rational factors. Both depend on available resources and on constructing a complete witness.
- Closed-field arithmetic handles pure radicals, affine radical towers and separating-element joins of independent pure real radicals within available work and representation. Exact trigonometric angle reduction still has the algebraic-field limits of its inherited multiquadratic representation.
- On a nonempty closed interval with finite rational endpoints, bare extrema of rational polynomials can return rational or isolated algebraic values. Every candidate comes from an endpoint or a derivative root, including ties. An equality claim still uses a rational proposed value. Open intervals, unbounded domains and multivariate optimization need their own arguments.
- Absolute-polynomial integration covers one absolute value of a rational polynomial on finite rational bounds. A bare exact root-sum answer can cross fields and can be read back through the scoped integral-result grammar. Componentwise identities are checked exactly; a nonzero difference across several fields remains open without a common-field argument. Checking a proposed simplified radical answer additionally needs supported common-field embeddings.
- The typed real-analysis theorem interface requires formal predicates and explicit hypotheses. It is not a prose reader or an automatic bridge for every older equivalent spelling of a theorem.

These distinctions are part of the delivery contract. The code must report the reason a computation remains open instead of presenting a representation limit, a budget stop or a missing method as a mathematical conclusion.
