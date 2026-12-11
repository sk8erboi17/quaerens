# Architecture and mathematical contracts

## 1. A source, its meaning and a proof are different objects

The public input remains formal LaTeX. Reading identifies expressions, bound variables, domains and hypotheses. It does not infer a theorem. The new scalar algebraic/extremum readers belong to chapter 9o; parameter-limit and transformed-recurrence readers belong to the quantified reading chapters. Polynomial-operation and plane-system readers retain their ASTs before a separate normalizer performs algebra.

The common shape gate also recognizes these productions. A method-specific parser alone is insufficient if an earlier generic gate rejects the request. The extremum integration tests explicitly exercise the complete public route, so the new syntax cannot work only through an internal helper.

Normalization then constructs mathematical objects appropriate to a family: rational functions, shared integer generators, real algebraic field elements, sign cells or asymptotic terms. A normalized object remains accompanied by its original domain obligations. The checker independently reconstructs the obligations and verifies the formal statement encoded in each certificate. Families carrying the original LaTeX also reread that source; the inherited typed and S-expression formats certify their encoded statement. Source-binding wrappers and composition adapters add the corresponding link where supported.

## 2. Shared semantic arithmetic

Repeated occurrences of the same total real application share an auxiliary value. Definitions and piecewise cases for floor, ceiling, fractional part, minimum, maximum, sign and rounding feed the existing polynomial/Fourier–Motzkin reasoning. This supports combinations such as `min(x,y)+max(x,y)=x+y`; it is not a list of recognized final answers.

The real relaxation of an integer-valued floor is useful for proving consequences. It does not make arbitrary floor arithmetic a complete decision procedure. The separate solution normalizer uses exact integer thresholds for comparisons of a floor with a rational value, and composes exhaustive cases for minimum, maximum and absolute value.

Symbolic GCD identities use a different exact invariant. Replacing a pair `(P,Q)` by `(P-HQ,Q)`, for an integer polynomial `H`, preserves the common integer divisors in both directions. The checker replays the reduction trace. When a positive integer base occurs with affine exponents on an explicit integer lower-bounded domain, a shared generator rewrites all powers consistently. Nonnegative exponent conditions are checked before using the generator.

Long finite polynomial sums use an exact antidifference; the independent checker uses Newton differences. Fixed-parity double factorials reduce to ordinary factorials with checked half-index domains. Numeric powers use repeated squaring, and factorial products use balanced multiplication with work accounting.

## 3. Dynamic polynomial objects and complete finite decompositions

The new public polynomial operations reuse dynamically sized exact polynomial representations. They do not inherit the previous public-operation degree gates. Multivariate operations use an injective monomial encoding whose degree bounds are checked; a univariate factorization is grouped and decoded only when it represents factors in the original polynomial ring.

For rational simplification, the numerator, denominator and original excluded-zero guard are separate. A common factor may disappear from the reduced fraction but not from the source domain. Polynomial-only methods require both the remaining denominator and the original guard to be nonzero constants.

Affine absolute-value solving computes every breakpoint and all sign intervals. Parameter-linear solving treats the three algebraic cases `A != 0`, `A = B = 0`, and `A = 0 != B` explicitly. Quadratic existential elimination includes the linear and constant degeneracies, not only the nonzero-leading-coefficient discriminant case.

The quadratic abstraction treats the signs of distinct parameter polynomials conservatively. If that abstraction alone is inconclusive, later real case-analysis methods remain available: relations among expressions such as a-1, a+1 and a^2-1 must not be lost by turning a failed abstract proof into a terminal verdict.

The new nonlinear plane-system composition first parameterizes a nonconstant affine equation. It substitutes that parameterization into every remaining polynomial equation and intersects the resulting zero sets through their exact GCD. Repeated factors, more than two equations and empty intersections are covered. Entirely affine systems retain the existing linear method, including a whole line, a whole plane or an empty solution set from constant conditions. The isolated output uses a complete real Sturm spectrum of the gcd. The checker verifies each displayed coordinate against the same affine parametrization. The method requires a nonconstant affine equation.

## 4. Real algebraic fields and complete real cells

Closed radical expressions can be represented in a real embedding of a rational polynomial quotient. The certificate includes a defining polynomial, an isolating interval or exact scalar root, and witnesses for each radical encountered. A polynomial relation by itself is insufficient: even-root nonnegativity and the selected real branch are checked too. Every original divisor must remain nonzero at the selected embedding.

The field layer composes with existing exact scalar arithmetic. It supports pure radicals and affine radical towers and can express exact results using isolated `Root` values. Rational-membership claims require a positive algebraic argument; failure to express an element as a rational is never treated as proof of irrationality.

Polynomial extrema and absolute-polynomial integrals reuse the exact real-root infrastructure:

- For an extremum of a rational polynomial on a nonempty closed interval with finite rational endpoints, both endpoints and the complete real zero set of the derivative are checked. For a rational claim the bound must hold at every candidate and be attained. For a bare query, multiplication by the objective in the quotient by the square-free derivative gives an annihilating polynomial for the critical values. The checker identifies the reported value by isolation, attainment and order against every candidate. This also covers ties at distinct critical points.
- For the integral of `|P|`, all real roots of `P` are certified. The roots inside the interval form the cuts. Each open cell has a rational sample strictly inside its verified root-free region, so the sign is constant there. Integrating the signed primitive on every cell gives the exact answer; reversed bounds reverse the sign.

The checker verifies square-free decomposition, polynomial identities, root isolation, multiplicity and complete real-root counts. A list of convenient samples or selected roots cannot establish completeness. For an answer involving roots from several fields, the engine can return a formal exact finite root sum. Equality to a proposed radical expression additionally needs valid common-field embeddings.

Absolute-polynomial integral answers are reusable terms: a rational result is reduced to one scalar, and a nonrational result explicitly names each root by its polynomial and open isolating interval. The scoped integral reader can read that term back as the proposed value of the original integral. The checker independently validates every root, its branch and the complete sum. Distinct algebraic components are not assumed independent; a nonzero formal difference across several fields does not suffice for a refutation. This reader is scoped to the integral-result grammar and does not add unrestricted Root arithmetic to every older evaluator.

## 5. Composition in analysis

Asymptotic information contains an error estimate and domain conditions, not just a leading term. A floor contributes a bounded error; Stirling contributes a controlled factorial estimate; power/logarithmic sums and small products feed the same limit calculus. Original summation and factorial domains are checked before any cancellation.

Recurrence methods use either checked closed-form identities or justified growth/remainder models. Initial values and the starting index are part of the certificate. First- and second-order linear recurrences with constant coefficients, polynomial forcing and real characteristic roots, together with suitable positive power-increment recurrences, can then be followed by a limit of a transformed term.

A state-independent rule a[n+1]=P(n) is the same linear family with a zero state coefficient. Its original forcing rule and index origin remain in the certificate. The recurrence method handles the zero characteristic root directly; it does not introduce a logarithm of zero.

Phase-search attempts own their temporary syntax trees, exact values and symbolic tables. A discarded candidate releases that storage without refunding work units. A first usable candidate remains alive until the comparison is complete, while the selected phase witnesses are retained as owned integer pairs. Allocation failure is checked before evaluating a transformed tree. After an unsuccessful method, the limit fallback rereads the original source instead of retaining a borrowed tree across an arena reset.

Series methods independently check the source term and the applicable comparison, power/logarithmic criterion, Dirichlet or alternating-series conditions. The new parameter-series fragment has a total polynomial base raised to the index and a nonzero rational weight whose degree in the index is uniform over the parameter domain. It verifies the interior and both endpoints separately. The new piecewise gluing fragment has two polynomial branches on complementary half-lines with a rational joining point; continuity is checked before differentiating. Derivatives of minima/maxima retain the domain proved for their formulas. Exceptional switching points are included only after an independently checked continuous-extension argument; otherwise their qualification remains explicit.

The new integral families use their corresponding mathematical mechanisms: uniform remainder bounds for integral limits, derivatives of primitive candidates, roots-of-unity decompositions for P(x)/(C(1+x^m)) on [0,1] with integer m >= 2, or an absolutely integrable reciprocal substitution. Parameter-limit differentiation is a local quotient-of-increments rule with explicit nonzero denominator slope, not an unrestricted invocation of l'Hôpital's rule.

Sine integral pullbacks reuse the expression tree, differentiation, rational normalization and interval evaluation of real functions. An indefinite `antiderivative` certificate contains the source and the actual proposed primitive. The definite `sine-integral` certificate carries the source integrand, polynomial phase, rational scale, original endpoints and asserted comparison. The checker recomputes the identity between amplitude times phase and scaled phase derivative, checks every source divisor, and evaluates the endpoint difference independently. Polynomial parity and the leading coefficient determine the limits at infinity via the Dirichlet integral. Evaluating two finite arguments or two infinite tails also covers substitutions with turning points. A refutation can use a nonzero monomial in rational constants, pi and sine integrals at nonzero rational arguments.

A proposed value is still a candidate until its complete certificate is accepted. For binomial integrals, a structurally unrecognized equivalent value may be left to an existing integral method without first publishing a conclusive answer. A failed candidate is not counted as a rejected published proof. The independent numerical check of an improper primitive likewise distinguishes a guaranteed contradiction from an unavailable enclosure: the former reports an error, while the latter leaves the method inconclusive.

The abstract real-analysis calculus uses typed predicates for sequences, functions, families and sets. Its rules include completeness, compactness, intermediate values, extrema, uniform continuity, Rolle/mean-value and convergence theorems. All hypotheses must be present or derived. In particular, the Riemann integral convergence rules require the relevant integrability predicates. This is a new formal theorem interface, not a claim to understand arbitrary prose or every equivalent epsilon/delta transcription.

## 6. Certified method composition and document-local reuse

A cached entry contains an owned source, method description and accepted certificate. Only closed proved statements are eligible. The cache is cleared at each input-file boundary. Importing a lemma checks that the theorem extracted from its certificate is one of the source's supported semantic readings.

Semantic arithmetic and integer-GCD certificates bind their original formulas. A semantic solution certificate binds an equivalence between the original condition and the independently checked solution set. It cannot be imported as a proof that every number satisfies the condition.

A common result adapter distinguishes three contracts before closing a goal. A proved result must bind to the whole goal; a refutation must bind to its whole negation; a solved request must bind to a complete solution equivalence with the same variable, domain and condition. A certificate for one conjunct stays a lemma about that conjunct and cannot close the conjunction. This contract is shared by the recursive and AND-OR search configurations.

A composition attempt may reuse expression arenas and replace verdict strings with owned copies even when it calls no mathematical method. Every started but inconclusive attempt therefore requests a direct-dispatch replay before returning. Re-entry into composition is disabled during that replay. Only a direct result that was already conclusive before composition authorizes reconstruction beyond the cooperative work allowance; replay of an open result retains the same budget and exhaustion state. The conclusion-preservation guard retains an established result if reconstruction cannot recover it; when reconstruction recovers the same conclusion without losing an existing certificate, its live sign-table and graphical state remain attached to that result. Copied answer text alone is not evidence that a current table or plot belongs to the answer.

The semantic serializer reconstructs the symbols of a term explicitly. Quantifier nodes retain their domains, and the checker checks scope. This avoids dependence on a stale serializer environment left behind by a previous method. Renaming and weakening use the existing checked composition rules; neither may remove a hypothesis or change an integer theorem into a real theorem.

Every composed result embeds its child certificates. Standalone checking therefore needs no cache, prior item, database or trusted session state. An inconclusive status never becomes a proof of its goal; only independently accepted closed facts are eligible for document-local reuse.

In the default composition configuration D, the integer-witness planner keeps a lazy candidate stream in its AND-OR graph for closed existential goals over all integers or supported lower-bounded integer domains without excluded points. It generates one obligation at a time and alternates generation with work on existing candidates. Over all integers the stream visits both signs fairly. Failed candidate instances never refute an existential claim. The stream and its growing obligations consume the configured search allowance. Configurations B and C do not enable this candidate stream, even when an explicit common allowance selects the AND-OR scheduler.

Integer linear counterexamples use exact floor/ceiling bounds and multiprecision coordinates. Their reconstruction no longer rejects a coordinate merely because it exceeds a machine-integer threshold. Every proposed point is checked against the original rows and then against the original quantified statement and domains.

## 7. The trust boundary

`main.c` proposes witnesses and performs search. `checker.c` has its own parser, exact arithmetic and verification code. The only engine-to-checker entry is the existing `ck_check` interface. New certificate handlers reconstruct their encoded formal statement and verify finite proof obligations independently, without calling the engine. For protocols carrying the original LaTeX, they also parse and bind that source independently. Other protocols require a supported source-binding wrapper or composition adapter for that additional link. Some obligations require complete finite enumeration, including exclusion of rational divisors and proper multivariate factor groups. Such verification consumes its own work allowance and may remain inconclusive if resources are exhausted.

New tests include true statements, false statements, domain failures, degenerate cases and independently written certificates with altered roots, branches, coefficients, statements or conclusions. A rejected candidate is corrected in the producer or given a richer witness. The checker is not weakened to accept it.

Optional worked explanations are downstream of mathematical acceptance. Producing a sign table or showing Euclidean arithmetic must preserve the already accepted source certificate and result. Structured diagnostic notes also retain their source location and method identity when the shared budget replaces the display message with an exhaustion explanation.

The existing language convention for undefined comparisons is preserved: a comparison with an undefined operand is false. Negation must therefore be handled with care. A sufficient positivity guard for a logarithmic identity cannot be substituted as an exact equivalent domain under negation.

## 8. Shared symbolic and certified numerical operations

Math and the verification conditions of CS enter the same dispatch. Exact rationals, the dyadic enclosure operations, algebraic root witnesses and proof terms each retain their existing representation. A numerical search may supply a candidate. Its public contract determines what the independent checker must establish.

The real radical method first tries its existing generators. For independent pure radicals it can compute the powers of a separating element in the tensor product of the defining polynomial algebras. Exact matrix rank yields the old generators in the new basis. Root isolation and branch checks select a real embedding. The certificate reuses the radical-field protocol, so verifying a value requires neither replaying this search nor trusting the producer's matrix calculations.

Matrix norm bounds and Lorentz epigraph bounds share the dyadic square-root enclosure. In a bounded conic request a feasible primal point gives an upper bound and a feasible dual matrix gives a lower bound. The checker reconstructs both from the source pencil and checks the requested gap. Exact conic optimum requests continue to require zero gap. Graph export records the tolerance and both endpoints for an enclosure.

The remaining migration proceeds through these same consumers. The exact scalar types use the existing word pool for large numerators and denominators. The producer selects schoolbook or Karatsuba multiplication by operand size and performs normalized long division. The independent checker has its own limb arithmetic. Historical fixed-width consumers, migration of the transcendental dyadic kernel, general operations between isolated complex roots, general multivariate elimination, differential-field integration and resumable search require further implementation. The scope of the currently supported fragments is listed in [the resource and method limits](BUDGET_AND_LIMITS.md).


## 9. Families served by the shared infrastructure

The independent checker distinguishes exact solutions, certified enclosures
and open requests throughout the following routes.

| Domain | Input family | Why the returned result is complete |
| --- | --- | --- |
| Closed rational comparisons | Integer powers of rational bases, including negative exponents and signed bases | Parity fixes the signs. Ordering magnitudes relative to one and using joint monotonicity can decide a comparison directly from the operands. Other comparisons can still use exact evaluation. |
| Real existential equations | Polynomial parameter coefficients in $Ax^{2n}+Bx^n+C=0$ | The map $x\mapsto x^n$ has image $\mathbb R$ or $[0,\infty)$ according to parity. The checker recomputes the exponent from monomials, verifies the image, the discriminant, the sign of an admissible root and all degenerate cases. |
| Real plane systems | A polynomial equation linear in one coordinate defines a rational graph with coprime numerator and denominator. Further polynomial constraints select finitely many points. | Substitution reduces every constraint to a univariate polynomial. Isolating all real roots of the common polynomial and excluding denominator zeros covers the entire intersection. |
| Integer plane systems | Polynomial constraints in two variables, with at least one definite quadratic level set | Completing the square gives a finite search region. The verifier derives the projection from the discriminant and checks the integer fibers and all other equations. |
| Real quadratic units | Integral coordinate permutations and common scalings of $X^2-DY^2=1$, $D$ a positive integer | The least positive norm-one unit generates the positive units. Its conjugate and the common sign recover every ordered pair. For square $D$, the two integer conjugate factors already determine the finite answer. |
| Polynomial ordinary differential equations | $y^{(n)}=P(x)y+Q(x)$ with rational polynomials on a nonempty open real interval | The Taylor recurrence leaves exactly $n$ free coefficients. The entire linear system extends every local solution uniquely. Zero right sides give finite sums for any written positive order. |
| Equidimensional ordinary differential equations | Homogeneous Euler–Cauchy equations on intervals of fixed nonzero sign, with supported indicial roots and optional initial data | The substitution $E=xD$ reduces the differential operator to an indicial polynomial. Repeated roots give logarithmic factors. The ordinary differential equation checker verifies the residual, initial data and independence. |
| Separable first-order equations | $y'=A(x)(y-h)^2+B(x)$ with $B/A=s^2>0$, a supported exact antiderivative of $B/s$, and initial value $h$ | Separation gives a tangent with a shifted phase. Verification establishes that its denominator stays nonzero throughout the declared interval and checks uniqueness. |
| Special primitives | Sine integral pullbacks, exponential and logarithmic integrals, Fresnel integrals, Gaussian moments and polynomial numerators over even roots of positive binomials | Differentiation verifies the elementary substitutions. For the binomial family, Euler's real integral verifies every parameter of the displayed Gauss hypergeometric function on the natural domain. |
| Conic enclosures | Rational primal and dual witnesses, including norm epigraphs with irrational optima | The rational endpoints satisfy weak duality and the requested gap. Directed square roots can use the existing dynamic integer square root on a dyadic grid when the short mantissa cannot accommodate the operands or requested precision. |

The saturation loop uses the active clause index to find complementary
literals and equality partners. For larger active sets, superposition from
a positive equality into a predicate also uses an index of the function
symbols that occur beneath its arguments. The index visits shared term
nodes once per clause and rebuilds when the search requeues the active set.
Both orientations of the equality contribute candidates. Clauses containing
equalities are still eligible through the literal index. Candidates retain
their original insertion order and undergo the usual unification and
selection checks. Substitution trees, alternative term orderings and broader
combinations with mathematical theories remain open.

## 10. Scope of the combined roadmap

| Work area | Implemented paths | Remaining scope |
| --- | --- | --- |
| Scalar representations and resources | Dynamic exact scalar records in Math and the independent checker, adaptive integer multiplication, directed dyadic square roots for bounds, configurable work and per-workspace memory | Migration of other fixed-mantissa routines and historical bounded containers, precision scheduling across all consumers and cumulative memory accounting |
| Polynomial and algebraic arithmetic | Dynamic polynomial operations, Sturm isolation, conjugate root regions, primitive-element joins, complete univariate real factorizations when a full independent witness is available | A common real and complex algebraic field interface across methods, general modular factorization over extensions and arbitrary multivariate inputs |
| Elimination and optimization | Linear elimination, sign cells, polynomial and rational graphs, selected nonlinear eliminations, exact critical values on univariate polynomial domains, conic bounds | General cylindrical algebraic decomposition with alternating quantifiers, constrained multivariate extrema and general synthesis of positive semidefinite or SOS witnesses |
| Reasoning and rewriting | Typed theorem applications, compositional search, semantic identities, certificate DAGs and Math-to-CS verification conditions | A general formal library and automated planning across its domains, certified conditional equality saturation throughout Math and CS |
| Analysis and persistence | Differential equations with elementary and series solutions, supported differential-field integrals, special-function primitives and document-local proof reuse | General Risch towers and their zero tests, additional certified integrals, serializable work frontiers and resumption across processes |
