# Coverage of the 72 audited gaps

This matrix records the requested arithmetic, algebra and Analysis I gaps and the reusable mathematical fragments implemented for them. The numbering follows the audit carried forward in this conversation. The examples identify a family; they are test data, not dispatch keys or stored answers in the engine.

Each row must be read with its domain and representation boundary. A method for one complete mathematical fragment is not a decision procedure for all expressions containing the same function. The observed final build and regression results belong in [VALIDATION.md](VALIDATION.md). Resource policies and remaining representations are documented separately in [BUDGET_AND_LIMITS.md](BUDGET_AND_LIMITS.md).

## Arithmetic: 1–15

| ID | Audited gap | Implemented family and justification | Permanent verification |
| --- | --- | --- | --- |
| 1 | Translation identities for floor | A shared semantic value for each total argument, the defining floor bounds, and exact literal integer translations are composed with polynomial and linear reasoning. | `arithmetic/test_semantic`; `checker/test_arithmetic_semantic` |
| 2 | Ceiling identities and bounds | Ceiling is lowered to its exact floor definition; its original argument remains part of the domain. The same proof machinery applies after normalization. | Same semantic groups |
| 3 | Fractional-part bounds | Fractional part is normalized as the argument minus its floor. Repeated occurrences refer to the same semantic application. | Same semantic groups |
| 4 | Combining minimum and maximum | Shared, exhaustive piecewise definitions support identities such as min(x,y)+max(x,y)=x+y and comparisons of their compositions. | Semantic and piecewise solution groups |
| 5 | Sign and absolute value | The three sign cases are recognized from the complete parsed definition, allowing products and absolute-value consequences. The value at zero is retained. | Semantic groups and altered-source checker cases |
| 6 | Rounding error and exact ties | Rounding composes with floor and absolute value; dyadic nearest-integer rounding inspects exact bits rather than adding one half at insufficient precision. | Semantic groups; `checker/test_dyadic_budget_checker` |
| 7 | Floor of closed constants, including pi | A closed constant is enclosed in one integer cell; the checker independently refines dyadic enclosures. The producer still needs its own enclosure to identify the cell. | `arithmetic/test_discrete_extensions`; standalone discrete fixtures |
| 8 | XOR versus sums | Explicit nonnegative integer guards justify the upper bound for complete XOR chains. The unsigned argument is not applied to arbitrary signed integers. | Semantic groups and negative-domain fixtures |
| 9 | gcd(a,b)=gcd(a,b+a) and polynomial analogues | Integer polynomial generator subtraction preserves common divisors in both directions. An independently replayed Euclidean trace establishes the identity. | `arithmetic/test_integer_gcd_semantic`; checker composition fixtures |
| 10 | gcd(n,n+1)=1 | The same integer ideal transformations reduce the pair to a unit. There is no separate consecutive-number answer rule. | Integer-GCD semantic group |
| 11 | GCD identities containing symbolic powers | Positive constant integer bases and affine exponents on an explicit integer lower-bounded domain are rewritten using a shared integer generator, then reduced polynomially. | Discrete extension groups; semantic lemma composition |
| 12 | GCDs of an integer and a polynomial in it | Polynomial multiples are subtracted before comparing the remaining generators. Coefficients and substitutions are checked as integers. | Integer-GCD semantic group |
| 13 | Integer existential witnesses | Polynomial witnesses are derived from source boundaries and composed recursively; the checker establishes that the proposed witness is integer-valued and satisfies the original quantified statement. In the default composition configuration D, a lazy signed witness stream also extends the planner beyond its former twelve candidates for closed existential goals over all integers or supported lower-bounded integer domains without excluded points. Candidate failure is not refutation. | Semantic arithmetic groups; `compositional_search/test_planner_witness_stream`; `compositional_search/test_planner_witness_budget`; `checker/test_budget_integer_witness_certificates` |
| 14 | Double-factorial families | Even and odd fixed-parity arguments reduce to factorial identities with the required nonnegative half-index proved over the declared integer domain. | Discrete extension groups |
| 15 | Long polynomial sums | A dynamic exact antidifference in the producer is verified through independent Newton finite differences. The work depends on the polynomial, not on unrolling every summand. | Semantic arithmetic groups; budgeted operation groups |

The solution form of floor is a separate exact component: a comparison with a rational threshold is converted to the correct integer boundary, including noninteger and negative thresholds. Integer-valued-floor reasoning as a whole remains incomplete; the sound real relaxation used by universal proofs does not decide every nested floor formula.

## Closed constants and algebra: 16–33

| ID | Audited gap | Implemented family and justification | Permanent verification |
| --- | --- | --- | --- |
| 16 | Irrationality beyond quadratic surds | Pure real radicals use an isolated real field generator. Rational membership is decided only by a supported exact argument, including exact integer-root checks; a failed reduction is never called irrationality. | `arithmetic/test_closed_semantic_composition`; `checker/test_radical_field_certificates` |
| 17 | Cubic radical rationalization | Arithmetic, reciprocals and comparisons take place in the selected real polynomial quotient, with original denominators checked before cancellation. | Same closed-semantic groups |
| 18 | Nested radicals and towers | Affine radical towers share a defining polynomial and verified real embedding. Every radical witness checks its index, radicand and branch. | Same groups, including altered-branch certificates |
| 19 | Further exact trigonometric angles | Rational multiples of pi are reduced by periodicity; half-angle and De Moivre identities compose in the existing exact field. The supported field still has a finite multiquadratic representation. | Closed-semantic group and existing exact-angle groups |
| 20 | Rational logarithm ratios | Exact multiplicative relations among positive rational arguments give linear relations between prime logarithms. A nonzero-denominator argument is verified independently. | Closed-semantic group and logarithmic fixtures |
| 21 | Multivariate expansion | Explicit variable binders and checked injective monomial encoding feed dynamic exact polynomial arithmetic. | `algebraic_structures/test_dynamic_polynomial_operations` |
| 22 | Multivariate factorization | Complete rational univariate factorization is followed by complete finite grouping and decoding into the original polynomial ring. Source degrees and coefficient bounds determine the complete finite search. | `algebraic_structures/test_multivariate_factorization`; standalone factor certificates |
| 23 | Multivariate rational simplification with holes | Numerator and denominator factors are cancelled while the original excluded-zero guard remains attached to the answer. | `algebraic_structures/test_multivariate_rational_simplification`; composed algebra checker |
| 24 | Real factorization such as x^2-2 | Complete rational factorization is refined into real irreducible factors when each rational irreducible factor has degree at most two: positive-discriminant quadratics split, and negative-discriminant quadratics remain. Leading units and multiplicities are retained. | `algebraic_structures/test_real_polynomial_factorization` |
| 25 | Rational factorization above the old degree gate | Complete finite rational factor search uses coefficient bounds and exact division; optional irreducibility shortcuts do not replace the exhaustive fallback. | Dynamic polynomial operation and certificate groups |
| 26 | High-degree polynomial simplification | Dynamic storage, exponentiation and cancellation replace the public operation's small-degree representation. Original divisors remain obligations. | Same dynamic groups and budgeted powers |
| 27 | Solving floor(x)=c over the reals | Rational floor thresholds are converted to exact intervals with the correct open/closed endpoints; the solution is checked as an equivalence with the source condition. | `arithmetic/test_piecewise_semantic_solutions` |
| 28 | Solving minimum/maximum conditions | Complete supported piecewise conditions compose with the existing sign-table solver; every branch and endpoint is accounted for. | Same piecewise solution group |
| 29 | More than a small fixed number of absolute values | All affine breakpoints and the resulting intervals are generated from the source; an arbitrary finite sum of rational multiples of affine absolute terms is treated exactly. | `algebraic_structures/test_affine_absolute_partition`; standalone partition fixtures |
| 30 | Parameter-dependent linear equations | A(p)x+B(p)=0, with A and B polynomials over the rationals in explicitly quantified real parameters, is solved in all three cases: nonzero A, both A and B zero, or A zero and B nonzero. | `algebraic_structures/test_parameter_linear_equations` |
| 31 | Plane systems such as x+y=5, xy=6 | An affine equation parameterizes the plane constraint. Every remaining polynomial is substituted, their exact GCD gives the common zero set. The complete real zero set is returned when every remaining rational irreducible factor has degree at most two; otherwise the isolated-point method remains inconclusive. | `algebraic_structures/test_plane_polynomial_systems`; independent system certificates |
| 32 | Quadratic existence with parameter degeneracies | Existential elimination of one polynomial equation of degree at most two in the eliminated variable includes quadratic, linear and constant cases and composes their exact coefficient-sign conditions. Coefficients are rational polynomials in the parameters. | `algebraic_structures/test_semantic_quadratic_elimination` |
| 33 | Logarithmic identities with domain hypotheses | Linear rational combinations of logarithms of positive monomials are normalized through integer exponents and exact constant arithmetic. Required positivity is established from the original hypotheses. | `algebraic_structures/test_semantic_logarithmic_identities`; semantic formula checker |

The current real-factor and isolated-point plane-system outputs require the remaining rational factors to have degree at most two. The total polynomial degree is not capped at two. The new nonlinear plane-system composition requires a nonconstant affine equation. Entirely affine systems, including constant conditions describing the whole plane or the empty set, retain the existing linear method. The quadratic-elimination method is not full real quantifier elimination: treating separate coefficient polynomials conservatively can leave a true claim open. Logarithms of arbitrary sums and nonlinear products of logarithms are outside the new monomial identity fragment. The new logarithmic normalization is used in positive formula positions, including supported implication consequents. It declines logarithmic identities under negation, in antecedents or inside equivalences: its positivity conditions are sufficient conditions, not an exact characterization under the project's total comparison semantics.

## Limits, sums, products and recurrences: 34–46

| ID | Audited gap | Implemented family and justification | Permanent verification |
| --- | --- | --- | --- |
| 34 | floor(x)/x at infinity | Floor contributes a uniformly bounded remainder; the composed limit calculus propagates its order. | `analysis1/test_composed_remainders` |
| 35 | x floor(1/x) near zero | The reciprocal substitution and bounded floor error are composed while preserving the original punctured domain and one-sided information. | Same remainder group |
| 36 | Harmonic sums divided by log n | Power/logarithmic sum estimates supply a leading term and a justified remainder. The implemented input writes the sum explicitly. | Same remainder group |
| 37 | Sum log(k) divided by n log(n) | Logarithmic sum/Stirling estimates compose with the requested normalization. | Same remainder group |
| 38 | Average of log(k/n) | The logarithmic term is separated with its positive summation domain, then the sum estimate and normalization are combined. | Same remainder group |
| 39 | Sums of inverse square roots and related powers | General rational power-sum estimates carry the leading coefficient and error term into the surrounding limit. | Same remainder group |
| 40 | Small-factor products | A product is handled through a controlled logarithmic expansion; the sum of errors is bounded before exponentiating the result. | Same remainder group |
| 41 | Central-binomial and factorial normalizations | A checked Stirling expansion composes factorial ratios, powers and square-root normalizations. | Remainder and series groups |
| 42 | Oscillation hidden by logarithmic composition | Two source-derived phase subsequences are searched under the work allowance and their distinct limits are checked. Opposite infinite values alone do not refute an unsigned infinite limit. | `analysis1/test_semantic_methods`; independent phase mutations |
| 43 | Positive power-increment recurrences | Initial positivity, the recurrence identity and its asymptotic increment model justify a transformed growth limit. | `analysis1/test_integral_recurrence_composition` |
| 44 | Linear recurrences with forcing | Constant-coefficient first-order recurrences with polynomial forcing use exact closed-form identities and a checked limiting transform. A state-independent forcing rule is handled by the same model with zero state coefficient, retaining the initial index and rule origin. | Same recurrence group; `analysis1/test_state_independent_recurrences` |
| 45 | Second-order linear recurrences | Initial data and the recurrence are verified against the closed form, including repeated-root cases in the supported real-root fragment. | Same recurrence group |
| 46 | Positive squaring-growth recurrences | For a positive monomial recurrence with exponent greater than one, a checked initial growth ratio establishes divergence of the sequence, including supported increasing index substitutions. The starting index and initial value are checked. General transformed expressions use the separate linear or power-increment models when applicable. | Same recurrence group |

These are composable asymptotic methods, not an unrestricted asymptotic expansion algorithm. Unsupported phases, characteristic roots or singular summation domains remain undecided. The oscillation search uses the explicit common work budget or the configured default model-step allowance; omitting the common option does not start an unbounded default loop.

## Series, derivatives, extrema and integrals: 47–61

| ID | Audited gap | Implemented family and justification | Permanent verification |
| --- | --- | --- | --- |
| 47 | Series with binomial/factorial coefficients | Stirling-derived comparison exponents and independently checked coefficient domains feed the series criteria. | `analysis1/test_series_independent_certificates`; semantic method group |
| 48 | Sets of parameters for convergence | For a total polynomial base raised to n with a suitable rational weight, the root criterion handles the interior and separate comparisons handle both boundary points. | `analysis1/test_semantic_methods`; independent parameter-series fixtures |
| 49 | sin(n)/sqrt(n) and oscillatory series | A checked bounded-partial-sum argument and eventual monotonic decay justify Dirichlet convergence; absolute convergence is tested separately. | Independent series groups |
| 50 | Independent checking of convergence criteria | The checker reconstructs supported log-power, rational-root, Dirichlet and alternating-series comparisons from the source term and checks the certificate's conditions. | `analysis1/test_series_independent_certificates`; alternating-series engine/checker groups |
| 51 | Derivatives of continuous piecewise definitions | Two polynomial branches on complementary half-lines with a rational joining point are checked for continuity, then differentiated with the joining behavior preserved. | Semantic method group and derivative checker regressions |
| 52 | Derivatives of minima and maxima | Semantic absolute-value decomposition gives a derivative on the independently verified domain. Switching points are restored only when the continuous-extension rule is checked; other excluded points retain their explicit qualification. The audited polynomial maximum retains its nondifferentiable points at zero and one. | Same derivative and semantic groups |
| 53 | Polynomial supremum/infimum on a closed interval | For a polynomial over the rationals on a nonempty interval with finite rational endpoints, continuity, both endpoints and the complete isolated real roots of the derivative establish the bound and attainment exactly. Claimed values currently use rational constants. | `analysis1/test_polynomial_real_cells`; `checker/test_polynomial_real_cells_certificates` |
| 54 | Limits with universally quantified real parameters | At a finite rational approach point, a quotient-of-increments rule checks that numerator and denominator vanish and that the denominator derivative is nonzero, while retaining all parameter domains. | Semantic method group; altered parameter/source certificates |
| 55 | Integral limits with x raised to an index-dependent power | Exact remainder bounds on the supported x^p/(B+D x^q) family justify passage to the limit under the proved integrability conditions. | `analysis1/test_integral_recurrence_composition` |
| 56 | Concentrating arctangent integral limits | Primitive identities, endpoint substitution and tail estimates are composed with the outer limit. | Same integral-limit group |
| 57 | Logarithmic primitive integral limits | The appropriate exponent relation yields a logarithmic primitive; its endpoint behavior and coefficient domains are checked. | Same integral-limit group |
| 58 | Rational binomial integrals beyond low degrees | P(x)/(C(1+x^m)) on [0,1], m >= 2, is integrated through exact polynomial division and a finite roots-of-unity decomposition, with independent identity/endpoint verification. | Semantic method group; binomial integral checker fixtures |
| 59 | Integrals of absolute polynomials | Complete real-root cells determine the sign of a rational polynomial on every subinterval; a signed primitive and exact endpoint/root sum determine the integral. | Polynomial-cell engine and standalone checker groups |
| 60 | Reciprocal improper integrals | Absolute integrability and the x -> 1/x substitution are proved before a reciprocal antisymmetry cancellation is used. Odd logarithmic powers are included. | Semantic method group and improper-integral checker regressions |
| 61 | Improper arctangent integrals with positive parameters | A shared radical generator and a differentiated primitive support a diagonal quadratic denominator A x^2+C under the required positive-parameter assumptions; endpoint limits are checked independently. | Semantic method group and parameter-integral certificates |

The parameter-series fragment requires a nonzero rational weight with uniform degree in n over the relevant parameter interval; it does not decide every parameter-dependent series. The absolute-polynomial integral accepts one absolute value of a rational polynomial with finite rational bounds. It can return an exact finite root sum; verifying a proposed simplified radical answer additionally needs supported common-field embeddings. For extrema, a bare request succeeds when a rational extremal candidate can be checked against every critical point. General comparisons between unrelated algebraic extremal values are outside that answer interface.

## Abstract real analysis and cross-method reuse: 62–72

| ID | Audited gap | Implemented family and required hypotheses | Permanent verification |
| --- | --- | --- | --- |
| 62 | Completeness and supremum/infimum | Typed predicates describe nonempty bounded real sets and their upper/lower bounds. Completeness rules derive the requested bound object or property. | `limits/test_real_analysis_composition`; `checker/test_real_analysis_certificates` |
| 63 | Bounded monotone sequence convergence | A real sequence, monotonicity and the appropriate bound combine into convergence; missing hypotheses cannot be dropped. | Same typed theorem groups |
| 64 | Cauchy sequences | Cauchy, convergence and boundedness facts compose using completeness over the reals. The scalar field is checked. | Same groups and field mutations |
| 65 | Bolzano–Weierstrass | A bounded real sequence yields the supported convergent-subsequence fact; subsequence relations are explicit typed objects. | Same groups |
| 66 | Intermediate-value theorems | Continuity, interval/domain conditions and the required endpoint order establish the supported existence conclusion. | Same groups and missing-hypothesis fixtures |
| 67 | Weierstrass extrema | Continuity on the required compact, nonempty domain yields attained bounds. Compactness and nonemptiness are proof obligations. | Same groups |
| 68 | Heine–Cantor | Continuity and compactness imply uniform continuity in the typed theorem interface. | Same groups |
| 69 | Rolle and mean-value theorems | Differentiability, continuity and interval hypotheses are represented and checked before deriving the corresponding conclusion. | Same groups |
| 70 | Riemann integrability consequences | The typed calculus composes continuity or the documented sufficient hypotheses with integrability and integral facts. | Same groups |
| 71 | Convergence of integrals | Dominated/monotone convergence rules require their explicit family, limit, domination/monotonicity and integrability predicates. Riemann variants do not silently assume limit integrability. | Same groups and removed-integrability mutations |
| 72 | Reusing checked results across methods/items | Only proved, accepted theorems enter a document-local lemma cache. Imports preserve domains and hypotheses; complete child certificates are embedded, and solved conditions enter as equivalences with solution sets. | `compositional_search/test_certified_lemma_reuse`; `compositional_search/test_semantic_lemma_composition`; composed checker groups |

Entries 62–71 use the documented formal typed-predicate interface. They do not claim a prose reader, automatic formalization of arbitrary textbook statements, or an equivalence bridge for every older epsilon/delta spelling. This is a general theorem calculus whose instances are created from typed declarations and explicit hypotheses.

The cross-method cache has no external database or trusted session oracle. Its scope is one input file; a standalone checker receives the full proof tree. It never imports an unknown result, a candidate rejected by the checker, or a solved equation as though it were a universally true equation.

## Architectural acceptance criteria

- Every new public syntax has a reading-stage entry, a formal-notation description and an end-to-end public test.
- Original denominator, root, logarithm, summation and parameter domains survive simplification.
- Complete finite decompositions use source-derived degrees, roots or breakpoints, not a catalog of exercise answers.
- New proof families are accompanied by independent certificate reconstruction and wrong-certificate tests.
- The search allowance controls work. Exhaustion and representation failure remain inconclusive outcomes.
- The runtime remains the original two C files. The permanent suite remains the original two test files.
- The supplied project's undefined-comparison semantics is retained: an undefined comparison is false, and its negation can therefore be true.
