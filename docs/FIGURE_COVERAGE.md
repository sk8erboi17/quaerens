# Figure coverage

Quaerens writes vector pages for proof PDFs with its native C plot library.
The coverage below tracks the figures Quaerens draws from mathematical
results or executions. New proof figures are included by `--proofs`.
The proof text refers to each figure and explains what it shows. Figure
numbers use the input section and the figure's position in that section,
for example Figure 1.2.

| Subject | Figures available and evidence used | Coverage still open |
| --- | --- | --- |
| Abstract algebra | Generator action tables for certified finite permutation orbits. A certified `PermutationGroupOrder` request can also show the Cayley graph, built by right multiplication with each original generator. The graph shows complete groups with up to 24 elements, six input generators and degree 32. | Larger group figures, other group constructions, lattices, rings and fields. |
| Real equations and inequalities | Comparison curves, exact solution bands and number lines from checked sign tables. Some parameter cases have separate slices. | Coupled systems and general parameter families. |
| Exponentials, logarithms, powers, roots and trigonometry | Supported univariate comparisons use the same sign plots. Checked periodic solutions can use the unit circle and exact angular bounds. | Explicit domain and transformation figures beyond the existing plots. |
| Calculus and real analysis | Function studies show the checked curve, critical points and sign intervals. | Illustrations specific to limits, derivatives of general expressions, integration, and convergence for series. |
| Induction and recurrences | Initial values appear in some worked induction figures. | Recurrence transitions, bounds and long-term behavior. |
| Number theory and arithmetic | Residue classes on a number line for supported verified congruence solutions. Small positive divisor lattices use Hasse diagrams computed from the independently certified prime exponents of the input magnitude. | Larger divisor lattices, Diophantine equations and integer projections. |
| Linear algebra and matrices | The verified rank and scalar domain, independent columns of the original matrix, and coefficients reconstructing the original columns. The figure uses the accepted rank factors. | Exact elimination steps, kernels, maps and other decompositions. |
| Fourier analysis | — | Certified coefficient and frequency relationships. |
| Differential equations and fixed points | A checked concrete ODE solution can show its trajectory and phase projection with time direction and the prescribed initial point. Both panels sample the same certified branch. | General phase fields, free-constant families, fixed-point iterations and stability diagrams. |
| Multivariable calculus and tensors | — | Certified regions, point and direction witnesses, and tensor components. |
| Geometry and metric spaces | — | Incidence and distance diagrams from checked constructions or finite models. |
| Computational topology | Certified triangulated surfaces show matching sides, boundary edges and orientation conflicts. Checked boundary matrices show oriented simplicial bases or the given chain basis indices. Dots identify the nonzero coefficients. | Larger surfaces, geometric embeddings, chain maps, cycles and filtrations. |
| Mathematical statistics and vector quantization | — | Verified supports, mass functions, distributions, inferential quantities and assignments. |
| Set theory, first-order logic and inductive datatypes | — | Finite sets and models, relations, derivations and constructor witness graphs. |
| Compositional proof search | — | The verified dependencies of a selected derivation. |
| Hoare logic, execution and routines | A refuted triple can show its exact execution from input to failure, with recorded assignments, branch choices, loop steps and the terminal event. | Proof structure and execution evidence for proved triples and routines. |
| Arrays, data structures and heap | The same counterexample trace shows recorded array values where the executor supplies them. | Alias, heap and ownership diagrams with explicit references. |
| Static analysis and synthesis | — | Abstract states, transfer edges, candidate acceptance and rejected obligations with valid witnesses. |
| Cost and optimization | — | Certified cost formulas and values, plus verified optimization steps. |
| Hardware architecture | — | Checked timing and logic traces, circuit graphs, and memory access data. |

The subjects are grouped from the mathematics, computer science and hardware
coverage in [the repository overview](../README.md) and the domain sections
of [the regression corpus](../quaerens/tests/all.tex). Engine and output
tests verify shared infrastructure across these subjects.

The matrix figures retain zero dimensions and paginate with the original
indices. For a boundary, column j describes the image of the j-th source
basis cell in the ordered boundary basis. Simplicial axes also show the
oriented vertex lists. See the [rank notation](../INSTRUCTION.md#rank-with-an-explicit-scalar-domain)
and [regression examples](../quaerens/tests/all.tex).
