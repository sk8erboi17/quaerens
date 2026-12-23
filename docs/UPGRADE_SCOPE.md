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
