# General engine follow-up

This record follows the 23 December integration at `77f418e`. It covers the general mathematics engine independently of the Physics methods.

## Scope of indexed extrema (P0-18, P0-19, N25)

Nederpelt and Geuvers, *Type Theory and Formal Proof*, sections 1.3–1.5, printed pages 8–9 (PDF pages 37–38), explain how grouping determines the binder of a variable occurrence. Definitions 1.4.1 and 1.4.3 distinguish free occurrences and closed terms. The product convention for extrema is a Quaerens syntax choice in section 4.4. No rule about the notation of extrema is attributed to the book.

| Property | Engine | Independent check | Controls |
| --- | --- | --- | --- |
| The objective occupies the entire signed product and ends before the next binary addition or subtraction. A sum inside a factor belongs to it. | 9o, `parse_signed_term` and `parse_polynomial_extremum` | 252, `ck_pc_source` binds a symbolic letter only while reading one signed polynomial term. | `extremum_operand`, `test_polynomial_real_cells_certificates` |
| A claim about a point consumes the full objective. A following factor can reverse the optimum or move it. | 560d, `cvx_about` records the claim boundary and `cvx_open_problem` checks both ends of a membership. | 560d, `ck_cvx_open_problem` reconstructs a product tree from the original source and checks both positions. | `optimizer_operand`, `test_curvature_certificates_cv` |

Both certificate formats retain their source. A proof for a shorter objective cannot certify a different one by ignoring its tail. An equality or a summand after a point membership is outside this fragment. The polynomial reader still declines an outer addition involving an extremum. This change does not compose arithmetic over separately certified extrema.

The focused run covered 13 groups, including the independent checker. The two new blocks include 22 requests with 12 proofs, four refutations and six refusals. The standalone checker accepted the 16 certificates and rejected both previously accepted certificates for the extra equality and the escaping variable.

## Definedness in finite probability (P0-51, N39)

Harrison, *Handbook of Practical Logic and Automated Reasoning*, section 2.2, printed pages 32–33 (PDF pages 51–52), defines recursive truth evaluation of the propositional connectives. The treatment of an undefined comparison as a false atom is Quaerens' convention in sections 4 and 5.39. The reduction of partial terms to guarded polynomials below is a project-specific extension to the existing joint-law method.

For a nonnumeric divisor `D`, chapter 126 introduces an auxiliary letter `w` satisfying `D = 0 or w D = 1`. Every law on the simplex extends to such letters by evaluating divisors from the inside out. At a zero divisor one may choose 1, including where a sign constraint requires a positive letter. Each comparison also requires all the divisors in its original terms to be nonzero. Its first undefined subterm makes the comparison false independently of the auxiliary values, even after algebraic cancellation. This leaves every law in the scope of the quantifier. In particular the negation of an equality and the relation of disequality can differ on a boundary.

Checker chapter 85 reconstructs each guard independently from the probability statement in a version 3 certificate before checking the real-number proof or rational witness. Version 1 with nonnumeric divisors is accepted only for a universal implication whose antecedent explicitly excludes zero for each divisor by a strict comparison with zero or a disequality, possibly in a conjunction. Other old certificates with such divisors need regeneration. Version 2 on finite supports is unchanged. Written numerical zero divisors are outside the grammar of accepted terms. Case expansion can reach the existing proof budget, which yields an unproved result.

The independence blocks cover 22 proofs and 20 refutations, including both formerly accepted unguarded claims, nested quotients, cancellation, conditional expectation and the difference between negation and disequality. The standalone checker rejects both old proofs and changes to their version tags. The 14 probability groups passed. The independent set oracle in `tools/fuzz/fuzz_conditional_probability.py` with seed 23122026 produced 1,622 existential examples and 1,378 universal counterexamples. The checker accepted the 3,000 certificates and rejected all 3,000 negative-mass mutations.

## Differentials and fixed names (P0-65)

The distinction between bound and free occurrences in Nederpelt and Geuvers, sections 1.3–1.5, also applies to the integration variable. Chapter 59j checks the scope identified in 59k before any Greek variable is renamed. A function or sequence with a fixed spelling cannot stand for the local integration variable in the same integrand. Arguments in the endpoints and result lie outside that scope. Parenthesized products and fractions with a differential in the numerator retain their scope.

The placeholder for a differential in chapter 9j can represent the unit in a numerator or an integral of one. After binary addition or subtraction the final summand must contain its own operand. The block `integral_bound_names` exercises both rules with 24 refusals and nine checked positive neighbors. The existing integral certificate authenticates the normalized integrand, bounds, primitive and result. It contains no copy of the input spelling. The new refusals therefore happen before certificate generation. Old certificates alone cannot identify malformed source text.

## A group adjacent to a numeric domain (P0-68)

Nederpelt and Geuvers, sections 1.3–1.5, provide the distinction between the binder and its body. The visible separator rule in section 4 is specific to Quaerens. The common written-form check in 59a uses the declared name list, the numeric domain and the matching closing parenthesis. An attached group cannot supply just the first factor of an ungrouped formula. An explicit mathematical space can introduce that factor. Dedicated expressions for field extensions are unaffected.

The `quantified_number_group` controls include all five numeric domains, universal and existential prefixes, ordinary source blanks, complete parenthesized bodies, a following logical connective and an algebraic extension. The same ambiguity is exercised through the method, relation, direct and Physics entry points. This check occurs before a quantified-number proof is built. A certificate for the already parsed formula cannot resolve an ambiguity in the original spelling.

## Real powers before simplification (P0-29, P0-61, P0-66)

Harrison, *Handbook of Practical Logic and Automated Reasoning*, section 1.6, printed page 15 (PDF page 34), presents bottom-up simplification of expressions. A rewrite such as multiplication by zero can erase a variable from the syntax. Nederpelt and Geuvers, sections 1.3–1.5, distinguish free and bound occurrences. The restriction on powers and the interpretation of a real variable under an integer hypothesis are Quaerens conventions in section 4.4.

Chapter 59a-6 examines a power or root index in its original scope. It detects repeated free real variables, several ways of making a factor vanish, and real parameters subject to an integer membership hypothesis. The check looks inside expectations. Sum, limit and integration variables have local scope, and integer parts do not introduce a free real exponent. A positive base resolves the ambiguity. Within a restricted scalar fragment, disjoint enclosures of the exponent at rational points can establish variation. This check can refuse a statement. Every successful proof still needs the ordinary method and its original proof obligations.

Checker chapter 434e separately reads source tokens, number domains and binders in source-bearing certificates and in explicit requests. Its scalar reader and point enclosures use checker chapters 434d and 40. An ambiguous source or exhausted reading budget gives CANNOT CHECK. An old certificate without a source only attests its own encoded formula. It cannot certify the reading of a separate request.

The scope is deliberately incomplete. A single occurrence inside an arbitrary function can still conceal a constant. General piecewise constancy, implicit positivity and all ways of writing a zero factor remain open. The checker can decline a wider class of expressions than the engine. Non-scalar set operations have their own interpretation of superscripts.

The 43 requests in the power_operand_domain block cover 31 refusals, 10 true controls and two false controls. The independent source tests replay old certificates for lie-exponentials, exponential-calculus, angle-cells, recursive-bound and mean-inequality. The generative run with seed 241218 covered 2,400 statements, including 200 certified identities, 200 false controls and 2,000 refusals. The stricter reading changed four complex_real_terms items from NOT PROVED to UNSUPPORTED.

## Real powers at a substituted point (P0-56, N41)

Harrison, section 3.4, Lemma 3.5, printed page 132 (PDF page 151), relates substitution to evaluating a term under a modified valuation. The lemma assumes interpreted operations. Quaerens extends this reasoning to its partial real powers by keeping the original domain condition as a separate obligation.

In chapter 35b a defining expression with a coordinate in an exponent requires a positive base before evaluating the function or its derivatives. The coordinates are substituted into the base for that check. The original classification of the exponent survives a coordinate value such as 0 or 2. Chapter 18 of the checker independently reads the original power tree in a partial certificate and records positivity before simplifying an evaluated exponent to an integer. A literal integer exponent still permits a negative base.

The power_point_substitution block covers eight out-of-domain requests, five certified positive controls and two false equalities inside the domain. Six old invalid partial certificates are rejected. The generated run with seed 241257 produced 300 checked proofs, 300 counterexamples and 600 unproved requests. Symbolic points where positivity cannot be established remain outside the method. These checks cover point evaluation in the partial calculus. They do not establish that every substitution in an unrelated proof method preserves all partial operations.

## Scope of real parameters in probability laws (P0-67)

Nederpelt and Geuvers, sections 1.3–1.5, and Harrison, section 3.4, Lemma 3.5, justify fresh names and substitution without capture. Quaerens assigns the imaginary unit to an undeclared i. A local observation is bound only inside its function or event. The real-law readers of law-mean, moment-mean, composition and distribution now exclude free i from their real parameter tables, including the coordinates offered as witnesses.

When chapter 432 separates a law from a statement that explicitly quantifies i, the engine renames that parameter in the child certificate. Version 3 of letter-regions carries the original source, requests and answers. The checker verifies the declaration, chooses the first fresh lowercase parameter independently, checks that the original answer contains no such name and checks the child against the renamed request and result. The subsequent checks on the full regions still use the original names. A locally bound observation named i needs no renaming. Older version 2 certificates that gave an isolated child a free i require regeneration.

The standalone checker declined eight unsafe certificates from the earlier handoff and accepted their ordinary real control. Seven newly generated certificates passed. The law_parameter_scope block and the checker tests include a second declared parameter occupying the first available alias, a forged child result, missing declarations and invalid version changes. The independent law-means generator matched 3,344 values on 512 requests with seed 241267. It recorded 58 refusals and no suspect results.

## A common domain for composed expectations (P0-49)

Harrison, section 3.4, Lemma 3.5, printed page 132 (PDF page 151), justifies evaluating a substituted term by assigning values to its free variables. The nonempty common domain and the guards on partial operations come from Quaerens' own interpretation of chapter 419. The identity is a separate proof obligation over every point of that domain.

Chapter 419 collects the free parameters of each request before replacing its expectation by the certified value. An observation can bind a letter in one request while the same letter remains free in another. The engine includes affine zeros and rational representatives of the intervals between them in the candidates for a joint witness. This also covers narrow intervals and domains consisting of a single rational boundary. Candidate generation is bounded to four parameters, eight cuts including zero, 2,048 enumeration steps and 40 candidate certificates. Missing a witness leaves the statement unproved.

The independent checker reads each law, function or event again, then visits each original member after replacing expectations by verified child answers. All parameter-only subterms must be defined under the same assignment, including operands of a product by zero. The child proves the remaining computation over its bound observation. The checker verifies a proposed result expression at that assignment as well. If the radicand is exactly zero at a rational point, the value zero is used in the point calculation even when a dyadic enclosure could extend below zero.

Version 2 of the composition certificate carries an admission point in the admit entry. A true comparison or a requested value still has to pass symbolic verification. A counterexample instead uses the version 1 point entry and must fail at the given coordinates. Version 1 conditional answers retain their point check, and closed requests still work without coordinates. Parameterized version 1 proofs without evidence of a common domain need regeneration. This check covers chapter 419 and leaves the separate rules for quantified probability statements unchanged.

The expectation_admission block contains eight proofs, five counterexamples and ten unproved statements. The checker accepted the 13 new certificates and declined the four old certificates that lacked witnesses, including the two valid claims now regenerated. Eleven targeted groups passed. The independent generator in tools/fuzz/fuzz_expectation_admission.py, seeds 241351 and 241353 with 1,200 statements each, produced 784 proofs, 452 counterexamples and 1,164 unproved statements. The standalone checker accepted all 1,236 witnesses and rejected all 1,236 mutations above the upper bound.

## Positive logarithmic bases and the power reader

The structural sign analysis of section 4.4 uses the same traversal before simplification as P0-29 above, following Harrison section 1.6. For a written integer c at least one, ln(c+u) is positive when u is positive. For a nonnegative u the test also requires c greater than one. This follows from the strict increase of ln and its zero at one. A power with a genuinely varying real exponent is positive on its original domain. The independent reader tracks an interval binder as a real declaration and verifies these signs on its own tree. The sign analysis resolves a reading only. The actual solver must still exclude every point where a nested operation is undefined.

The nested analytic partition again has a checked solution. Its certificate contains the expression graph and partition, so the source reading still requires separate tests. The logarithmic_power_base block exercises the zero boundary and two refutations. Items 94 and 102 in mean_existence now explicitly require UNSUPPORTED without a certificate for a real exponent that cancels at a potentially nonpositive base. The checker independently refuses both source readings. Eight distinct focused groups passed across two runs. The new --log-bases campaign in fuzz_power_reading.py used seed 241455 for 1,000 cases, followed by 1,200 general power cases with seed 241456. Both matched the oracle.

## Free imaginary units and principal roots (P0-64)

Nederpelt and Geuvers, section 1.4, definitions 1.4.1 and 1.4.3 on printed pages 8–9, distinguish free occurrences from bound ones. Harrison, section 3.4, Lemma 3.5 on printed page 132, explains why substitution must respect that distinction. The complex notation and branch convention belong to INSTRUCTION.md. The mathematical books provide the scope rules.

The engine determines the reading of the whole statement in chapters 59k–59l before splitting it into questions. An index can bind one occurrence of i while another occurrence in the same statement denotes the imaginary unit. The declaration table covers quantifiers, sums, products, maps, indexed families, limits, integrals and locally bound observations. A coordinate declaration can also introduce a coordinate index. An imaginary unit in a different operand still counts. Empty occurrence sets, names inside literal commands, segment bars and decimal repetition do not introduce a complex value.

For a real witness w < 0 and odd n > 1, the principal argument of w is pi and that of the principal nth root of w^n is pi/n. A correct power identity alone therefore cannot establish a principal root. Chapters 9r, 198 and the reader of matrices with certified constants now apply the branch condition to the original notation, even across a conjunction, a product by zero or two different matrix entries. In the complex reading an ambiguous odd root of a negative real remains open. The change supplies no new algorithm for evaluating a complex nth root.

Chapters 201, 201f and 300 of the checker track complex notation and witness signs during their own parsing of the source. They decide whether the two are compatible after the entire source has been consumed. An imaginary unit in the answer cannot choose a branch in the source. The existing version 1 certificates keep their syntax. An old certificate relying on a negative real root in complex notation fails the independent check.

The free_imaginary_branch block adds 33 statements. The old handoff certificate containing the upright imaginary unit is rejected. Of 23 certificates produced by d6c2a55 on additional scalar and matrix probes, the standalone checker rejects all 14 with a branch conflict and accepts the nine controls. The 1,128 tensor inputs and 277 comparison inputs retain their classifications and byte-identical certificate streams. The independent checker accepts all 928 tensor certificates.

Across 1,851 historical A3 probes and spelling variants, the change removes two incorrect proofs and one incorrect refutation. All 48 surviving certificates pass independent checks. A fourth undecided formula changes from NOT PROVED to UNSUPPORTED. Both runs discard 19 intermediate steps. The historical label of integers-2 j07 assumes a real variable, but the manual classifies the varying exponent of a negative base in a limit at positive infinity as a sequence index. The checked limit is zero because the absolute values are 1/n. Neither program changed that verdict.

The campaign in tools/fuzz/fuzz_imaginary_scope.py uses exact integer powers and independent source certificates. Seeds 241674 and 241675 with 2,400 inputs each yielded 720 proofs, 240 refutations and 1,440 open statements per run. In each run the standalone checker accepted all 960 reported certificates and rejected all 1,440 witnesses on the wrong branch. All 15 focused regression groups passed, including the independent checker build.
