# Quaerens CS and program analysis handoff

## Integration on 23 December 2026

The programs history through `51c98e1` adds recursive calls, closed forms, array verification and a bounded search for datatype lemmas. The integrated engine uses precondition equalities to propose initial array cells for counterexamples. A refutation still requires a concrete execution and replay. In `programs/test_program_synthesis_books`, all 49 positive inputs require the expected completion and checked certificates for every verification condition. Leino 12.1 retains the lower bound on `k` and checks eleven conditions. The additional input whose invariant is beyond the search must remain undecided.

Whole-program certificates cover a restricted language. Records, references, floating-point operations and several collection operations still require separate work. The datatype search can stop without finding a necessary lemma. Rebuild the exercise inventory with datatype blocks included before reporting new book coverage.

## Earlier checkpoint

The integration base for this checkpoint is `3197125`. The PPA change introduces source-bound integer-set widening for Exercise 4.23. Its grammar, mathematical formula, stabilization proof and numeric scope are in `INSTRUCTION.md` under **Induced widening on integer sets**. The question is evaluated by exact hulls and outward threshold rounding. The checker reads the original question independently and validates the displayed answer and the polarity of an equality.

## Verification books

The source maps count exercise parts. They split some questions across multiple rows. The `after_E` snapshot counted 155 rows in scope. Its successor `after_F` contains 258 rows in total, including 160 in scope. Leino 5.11, 5.12, 5.13, 5.14 and 7.9 entered the scope when structural-induction proofs were added. The following table reproduces the latter map, before subsequent work.

| Book | Rows | Engine | Transcriber supplied a construction, engine checked it | Waiting | Excluded by that map |
|---|---:|---:|---:|---:|---:|
| Leino, *Program Proofs* | 224 | 83 | 37 | 20 | 84 |
| Nipkow and Klein, *Concrete Semantics*, chapter 12 | 24 | 9 | 2 | 0 | 13 |
| Zhang and Zhang, *Logic in Computer Science*, chapter 9 | 10 | 4 | 1 | 4 | 1 |
| Total | 258 | 96 | 40 | 24 | 98 |

Of the 24 historically waiting rows, 17 had dedicated data in the integration base. This continuation adds checked evidence for Leino 13.2, 13.9 and 13.11. The data include independently checked proof obligations, exact refutations or signed execution oracles, depending on the exercise. Several use invariants or program bodies supplied by the transcriber. The following list identifies their current evidence without reclassifying those constructions as automatic synthesis.

| Leino | Evidence in `quaerens/tests/all.tex` |
|---|---|
| 5.8 | `book_routine_false_triples` |
| 12.0 | `book_fast_fibonacci` |
| 12.3, 12.4, 12.5 | `book_natural_power` |
| 13.2, 13.9, 13.11 | `book_negative_sentinel_and_minimum`, with false claims and invalid annotations in companion blocks |
| 13.13 | `book_intersection_advance` |
| 13.15 | `book_minimum_perimeter` |
| 13.16 | `book_count_lemmas` |
| 13.17 | `book_plateau` |
| 14.5, 14.6, 14.8 | `leino_array_objects` |
| 15.7 | `book_merge_fresh_array` |
| 16.8 | `book_grinder_release` |
| 16.10 | `book_validity_membership` |
| 16.11 | `book_nested_grinders` |
| 17.2 | `book_extensible_array` |

Four historically waiting rows have these specific open or partial requirements.

| Book and row | Remaining verification |
|---|---|
| Zhang 9.1(d,e) | Part (d) is in book_routine_requests. Part (e), including the exact middle conditions for both branches and the signed domains of its division, lacks a matching book fixture. |
| Zhang 9.4 | The first power program is in book_synthesis_triples. book_synthesis_not_proved retains the second program with holes. Recheck the requested invariant and measure synthesis on the original program. |
| Zhang 9.5(ex.4) | The preceding two power programs need their generated verification conditions matched to the exercise. Existing fixtures named 9.5(ex.3) concern the two different counting programs. |
| Zhang 9.8 | Transcribe Example 9.4.2 and check selection sort obtained by the requested change of inner invariant and exit guard. Other sorting programs provide arithmetic and multiset regressions. |

Nipkow–Klein has eleven historical in-scope rows, including the split 12.17 and 12.20. The remaining thirteen rows concern substitution, rules for logics, soundness, completeness and metatheory. They need a representation of IMP syntax, states and derivations before a proof about arbitrary programs can be checked. The notation for individual Hoare triples already covers individual programs. Other historically excluded rows include items outside the original verification scope, such as a request for a Prolog implementation, and independently testable datatype lemmas. Local transcripts preserve the original reason for each row.

Current capability gaps include symbolic sequence-order implications, strongest postconditions that need indices depending on the previous sequence or read its cells in the precondition, general ghost representation sets stored per receiver and sharper binary64 verification conditions. Existing tests cover sequence order on literal data, old lengths, affine-index previous-cell reads in the right-hand side of a whole replacement, entry-state dynamic frames and the finite characteristic-vector representation used in the heap exercises.

### Row index at the historical mapping revision

The row IDs preserve the original split parts. The evidence and remaining work above supersede the corresponding historical waiting status.

| Book | Historical category | Row IDs |
|---|---|---|
| Leino | engine | `1.0`, `1.1`, `1.3`, `1.4`, `1.11`, `2.0`, `2.1`, `2.2`, `2.3`, `2.4`, `2.5`, `2.6`, `2.7`, `2.8(b,c)`, `2.9`, `2.10`, `2.11`, `2.12`, `2.13`, `2.14`, `2.15`, `2.16`, `2.17`, `2.18(b,c)`, `2.19`, `2.20`, `2.21`, `2.22`, `2.23`, `2.24`, `2.25`, `2.26`, `2.27`, `2.28`, `2.29`, `2.30`, `2.31`, `2.32`, `2.33`, `2.37`, `2.38`, `2.39(a,b)`, `2.39(c)`, `2.39(d)`, `2.40(b)`, `2.40(c)`, `2.40(d)`, `3.0`, `3.1`, `3.2`, `3.3`, `3.4`, `3.5`, `3.6`, `3.7`, `3.10`, `3.12`, `3.13`, `3.14`, `3.15`, `3.16`, `3.17`, `5.0`, `5.2`, `5.4`, `5.11`, `5.13`, `5.14`, `11.0`, `11.1`, `11.2`, `11.3`, `11.4`, `11.5`, `11.6`, `11.7`, `12.2`, `12.6`, `13.0`, `13.1`, `13.10`, `13.19`, `14.0` |
| Leino | checked | `1.2`, `1.5`, `1.6`, `1.7(a,c)`, `1.7(b)`, `1.8(a)`, `1.8(b)`, `1.9`, `5.1`, `5.6`, `5.9`, `5.12`, `7.9`, `12.1`, `12.7`, `12.8`, `12.9`, `13.3`, `13.4`, `13.5`, `13.6`, `13.7`, `13.8`, `13.12`, `13.14`, `13.18`, `14.1`, `14.2`, `14.3`, `14.9`, `14.11`, `14.12`, `15.4`, `15.5`, `15.8`, `15.9`, `15.10` |
| Leino | waiting | `5.8`, `12.0`, `12.3`, `12.4`, `12.5`, `13.2`, `13.9`, `13.11`, `13.13`, `13.15`, `13.16`, `13.17`, `14.5`, `14.6`, `14.8`, `15.7`, `16.8`, `16.10`, `16.11`, `17.2` |
| Leino | out | `1.10`, `2.8(a)`, `2.18(a)`, `2.34`, `2.35`, `2.36`, `2.40(a)`, `2.41`, `2.42`, `3.8`, `3.9`, `3.11`, `3.18`, `4.5`, `4.8`, `4.10`, `5.3`, `5.5`, `5.7`, `5.10`, `5.15`, `5.16`, `5.17`, `5.18`, `5.19`, `5.20`, `5.21`, `6.14`, `6.24`, `6.25`, `8.6`, `9.0`, `9.1`, `9.2`, `9.3`, `9.4`, `9.5`, `9.6`, `9.7`, `9.8`, `10.0`, `10.1`, `10.2`, `10.3`, `10.4`, `10.5`, `11.8`, `11.9`, `14.4`, `14.7`, `14.10`, `14.13`, `14.14`, `14.15`, `14.16`, `15.0`, `15.1`, `15.2`, `15.3`, `15.6`, `16.0`, `16.1`, `16.2`, `16.3`, `16.4`, `16.5`, `16.6`, `16.7`, `16.9`, `16.12`, `17.0`, `17.1`, `17.3`, `17.4`, `17.5`, `17.6`, `17.7`, `17.8`, `17.9`, `17.10`, `17.11`, `17.12`, `17.13`, `17.14` |
| Nipkow–Klein | engine | `12.1`, `12.4`, `12.5`, `12.7`, `12.16`, `12.17(12.4)`, `12.17(12.5-12.7)`, `12.20(12.4)`, `12.20(12.5-12.7)` |
| Nipkow–Klein | checked | `12.3`, `12.6` |
| Nipkow–Klein | out | `12.2`, `12.8`, `12.9`, `12.10`, `12.11`, `12.12`, `12.13`, `12.14`, `12.15`, `12.18`, `12.19`, `12.21`, `12.22` |
| Zhang | engine | `9.1(a-c)`, `9.2`, `9.3`, `9.5(ex.3)` |
| Zhang | checked | `9.6` |
| Zhang | waiting | `9.1(d,e)`, `9.4`, `9.5(ex.4)`, `9.8` |
| Zhang | out | `9.7` |

## Principles of Program Analysis

| Coverage | Executable evidence or outstanding requirement |
|---|---|
| Chapters 1 and 2 | Native data-flow, MFP/MOP, contexts and shape analyses. The chapter 2 positive, negative and unseen blocks are present in `all.tex`. |
| Chapter 3 | 0-CFA, detection of signs, uniform k-CFA and CPA have book blocks. Example 3.29 still needs CFA over a general monotone product structure with constant propagation. |
| Chapter 4 | Interval fixed points, finite extraction and Galois tables, Moore families and labelled interval analysis have executable checks. Examples 4.19 and 4.26 include concrete interval instances. |
| Exercise 4.23 | This checkpoint checks induced widening on finite unions of integer point sets and integer intervals, including unbounded intervals and the empty set. The mathematical formula covers arbitrary subsets via their extended infimum and supremum. The executable grammar accepts a single operation per item. Symbolic set builders and an object-language proof universally quantifying over arbitrary subsets are outside this certificate. |
| Remaining chapter 4 | SS analysis in 4.5.2 and its comparison with constant propagation, Lemma 4.45, the general 4.26 theorem, and the remaining theory in Exercises 4.1–4.12, 4.14–4.20 and 4.24. Existing extraction-function instances of 4.14 should be retained. |
| Chapter 5 | Annotated function types, subeffecting, inference, and the remaining type and effect systems. The existing FUN tree and concrete evaluation provide inputs and regression oracles. |
| Chapter 6 | Compare the worklist, reverse-postorder and strong-component algorithms on the analyses in Examples 6.1–6.15. Some existing analyses already execute a worklist. |
| Appendices | The finite Moore-family criterion has tests. Other appendix results need individual statements and checked evidence. |

## Whole-sequence assignment images

Chapter C10 handles the strongest postcondition of a whole replacement with constant output length when the right-hand side reads previous cells at indices affine in unchanged integer variables. It keeps the original definedness and previous length, substitutes an existential cell value for each index expression, and requires equal evaluated indices to share a value. Given that consistency condition, an old sequence can realize the selected values at the accessed indices. The existing simplifier projects the old length and values and verifies the arithmetic equivalence. A nonlinear index, a dependence on the previous length or cells inside an index, a whole read of the previous sequence or a precondition depending on its cells remains open.

The fixed-index group checks twelve solved requests, four proved triples and four exact refutations. It covers distinct and repeated indices, shortening an array after a valid access, guards suppressing an access, and an empty image caused by an out-of-bounds read or a zero divisor. The standalone checker accepted all 84 exported arithmetic certificates and rejected an altered conclusion.

The affine group adds thirteen solved requests, four proved triples and four exact refutations. It checks all equality patterns of three indices on 576 final states and includes a coefficient larger than a signed machine integer. The standalone checker replayed all 598 emitted certificates and rejected an altered index bound and an altered cell equality. A UBSan build produced identical verdicts and certificates. The seven focused groups passed. Seeds 612617 and 612618 compared 160 generated affine requests with direct enumeration of finite arrays and final states. Seeds 612619 and 612620 checked 80 fixed-index and 65 preceding-length requests. Four unrestricted input indices in one replacement still exhaust the case limit. The certificates establish the generated Math verification conditions. The array translation from source to verification conditions remains outside the independent program checker.

## Validation and resume

The new groups are `programs/test_induced_integer_widening` and `checker/test_induced_widening_certificates`. Regression groups cover interval Galois connections, finite Galois tables, labelled interval analysis, interval candidates and fixed-point interval systems. The widening oracle in `tools/fuzz/fuzz_galois_intervals.py` enumerates all admissible intervals and selects the smallest one by containment. Set `FUZZ_GALOIS_WIDENING_ONLY=1` to run it separately.

The focused run covered eight true claims, four false claims and three bare requests. Standalone replay accepted the correct source and answer and rejected altered thresholds, operand order, endpoints, source or polarity. A caller-budget test returned unsupported. Seeds 612411, 612412 and 612413 exercised 512 widenings with zero discrepancies. The mixed seed also exercised 16 older hull and 16 Galois-table cases with zero BUG and zero SUSPECT. All three public CLI verdict types were exported and replayed with matching and altered expected requests. Five standalone checker groups also passed under ASan and UBSan. A UBSan build of the engine reproduced the 15 corpus verdicts and refused an oversized sixteenth input.

The book audit reran 14 groups successfully. They cover routine and synthesis exercises, fast Fibonacci and natural powers, minimum perimeter, intersection, counting, plateau, fresh merge, array aliasing, extensible arrays, nested and detached grinders, and dynamic frames. The merge group checked 110 concrete pairs. The PPA run passed all six integrated groups and all five standalone groups.

The search of 13.2 uses a sequence of the predicate's values, with zero and nonzero representing false and true. It returns an index below the length, a matching element when the index is nonnegative, and a negative sentinel on absence. The proof covers all predicate profiles. An independent direct search confirmed all 31 profiles up to length four.

In 13.9 the original loop guarantees a lower bound for every incoming out-parameter. The instrumented version proves the result is the minimum of the incoming value and the array elements. The original trace on [2, 10, 1] takes three false branches and ends with the original -62081. In 13.11, starting at one allows the scalar bound to become one. Raising only the lower limit of the universal range loses the fact about index zero on exit. Raising the existential range's lower limit fails its entry obligation on a singleton or when the minimum occurs only at index zero. A separate invariant for index zero makes the split universal range sufficient.

The three exercises have five proved triples with 99 certified obligations, three exact refutations and two invalid annotations left unproved at the expected obligations. The standalone checker accepted all 179 arithmetic certificates exported by that batch, including successful conditions from items with a different final verdict. The array triples are outside the whole-program certificate core.

The Zhang rows in the table are the remaining historically waiting verification-book tasks. The PPA table lists the open abstract-domain and type-system work.

The local transcription maps are in `local/work/sandbox/csbooks4_work/maps/` of the main repository. The isolated worktree also has the full row matrix in `local/work/quaerens_cs_resume.md`. It includes the historical status of every row, evidence present in the current data and the next check for each outstanding row.
