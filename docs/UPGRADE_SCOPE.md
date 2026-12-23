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
