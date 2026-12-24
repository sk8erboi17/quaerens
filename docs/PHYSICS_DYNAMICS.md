# Physical dynamics and proof boundaries

Use `--physics` with a [formal system](../INSTRUCTION.md#evolution-from-a-specified-state).
The question determines what the engine must establish. It also determines
what evidence the independent checker will accept.

For a connected model, [finite observations](PHYSICS_NETWORKS.md)
can use the same component equations for numerical estimates and
verified enclosures. For a mixed-order numerical estimate see [P16](PHYSICS_RK.md#mixed-derivative-orders).
Use [P17](PHYSICS_DAE.md#enclose-the-trajectory-from-the-completed-state)
to recover missing initial values and carry a unique state into the
[P18 enclosure](PHYSICS_BOX.md). To check a specific finite program run,
see [P19](PHYSICS_DL.md#suggested-executions). The
[validation record](VALIDATION.md) includes the cross-method comparisons
and the limits reached by the independent oracles.

## One model, different questions

Consider a position with a constant rate of two metres per second. The
initial position is supplied in centimetres. The order of the equations
and initial values deliberately differs from the declaration order.

~~~tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon \mathrm{m},v\colon \mathrm{m/s};\ \mathbf{laws}\ \dot{v}=0,\dot{x}=v;\ \mathbf{initially}\ v=2\,\mathrm{m/s},x=100\,\mathrm{cm};\ \mathbf{enclose}\ 0\le t\le 2\,\mathrm{s}$
\end{enumerate}
~~~

Save the input in `state.tex` and run the two commands below from the
repository root after [building Quaerens](../README.md#build-and-run).

~~~sh
./mathresearcher --physics --certificates state.cert --proofs steps.tex state.tex
./checker state.cert
~~~

Change only the last question in the input to compare the results.

| Question | Result | Evidence |
| --- | --- | --- |
| `\mathbf{simulate}\ 0\le t\le 2\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-7}` | `NOT PROVED`, estimate $(5,2)$ | Local numerical indicator only |
| `\mathbf{tangent}\ t=0` | `SOLVED`, initial rates $(2,0)$ | Local consistency and two regular pivots |
| `\mathbf{enclose}\ 0\le t\le 2\,\mathrm{s}` | `SOLVED`, $[5,5]\times[2,2]$ | Existence throughout the interval, endpoint inclusion |
| `\mathbf{cut}\ v>0;\ \mathbf{invariant}\ x>0` | `PROVED` | Preservation of the cut and then the goal |
| `\mathbf{reachable}\ x=5\,\mathrm{m}` | `PROVED` | One polynomial trajectory of duration two seconds |
| `\mathbf{invariant}\ x<3\,\mathrm{m}` | `FALSE` | One polynomial trajectory of duration one second |
| `\mathbf{prove}\ x(2\,\mathrm{s})=5\,\mathrm{m}` | `PROVED` | Exact observation in the reference solution |

The simulation agrees numerically with the certified result in this example.
That agreement supplies no premise to any other answer.
A document containing a numerical estimate, an open question or a
refutation returns exit status 1. Its certificate file still contains
every independently checked answer. A checker invocation on that file
checks the records actually present. Use the original verdict list to
identify requests without certificates.

## An independent check across methods

The [coupling oracle](../tools/fuzz/fuzz_flow_coupling.py) starts from
two positive coordinates with rates $x'=ktxy$ and $y'=kt y^2$ in
coherent SI coordinates. The ratio $x/y$ is constant and $(1/y)'=-kt$.
Starting from $(a,b)$ at time $s$, both coordinates are divided by
$1-kb(t^2-s^2)/2$ at time $t$. All generated intervals end before the pole.
The oracle evaluates these expressions with exact fractions.

The oracle asks thirteen questions per model. The forward simulator,
backward event search, tangent solver and one interval query see a
time and state dependent linear combination of the two rate equations.
With two competing events the backward search should reach the nearer
one first. A second system squares the second rate equation. Prescribing
one of its regular branches should succeed, and changing its second
initial rate by one should expose an incompatibility.

Two interval queries vary the initial value of $y$ over $[b,b+1]$.
Monotonicity gives two exact endpoint tests covering the entire initial
box, with both explicit laws and a variable mass matrix. A third query
replaces the second law by $ay=bx$ and starts at a point. The same
constraint allows `initialize` to recover $y(s)$ from $x(s)$.
Two more queries pass that recovered state to the enclosure procedure,
one in each direction of time. The oracle checks the recovered pair
and the entire endpoint box against the analytical solution. Changing
the first time from seconds to milliseconds must preserve the state.

The final two questions ask for positivity on every finite execution,
first for one field and then allowing arbitrary switches with its
negative. Both start at time zero. These claims are consistent with
finite escape. The checker replays eleven certificates per model. A second
pass replaces the source of each proof with a different question about
the same physical variables. All such transfers must fail.

~~~sh
python3 -I tools/fuzz/fuzz_flow_coupling.py ./mathresearcher ./checker 512 2412715 "$(mktemp -d)"
~~~

## Five views of one trajectory

In SI coordinates let $u$ be time in seconds and let $x=a+bu^r$,
where $a,b$ are positive integers and $3\le r\le6$. For derivative
order $1\le j<r$ the independent oracle uses
$b r! T^{r-j}/(r-j)!$ at the final time $T$. The experiment varies
names, equation and coordinate order, units and coefficients.

| Request | Independent check |
| --- | --- |
| Simulate the single equation of order $r$ | Compare all $r$ numerical outputs against integer values with a mixed tolerance of $10^{-7}$. Require an uncertified verdict. |
| Initialize and enclose a chain constrained by the polynomial | Require an interval containing each exact endpoint, even for the rates determined only after repeated differentiation. |
| Observe a dependent output $2x$ and the derivative of $x$ | Check both projected intervals and the original source in the component certificate. |
| Evolve to the boundary, test equality, reset $x$ to $-x$ | Check a witness reaching the negative target. |
| Exclude the same boundary | The specified jump cannot occur. Require no positive verdict. The checker must reject the old witness paired with the stricter domain. |

The two transition questions also use a clock coordinate with unit
rate. The open-domain case tests refusal and certificate binding. Its
`NOT PROVED` verdict carries no formal non-reachability conclusion.

~~~sh
python3 -I tools/fuzz/fuzz_polynomial_motion.py ./mathresearcher ./checker 640 2414033 "$(mktemp -d)"
~~~

## A constraint before and after a jump

This document asks whether a reset preserves the algebraic relation
$y=x^2$ along a continuous flow. It also checks a specific finite path.

~~~tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon \mathrm{m}, y\colon \mathrm{m^2};
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{m/s},\dot{y}=2x\,\mathrm{m/s}-\frac{x(y-x^{2})\,\mathrm{Hz}}{1\,\mathrm{m}};
\ \mathbf{initially}\ x=100\,\mathrm{cm},y=1\,\mathrm{m^2};
\ \mathbf{domain}\ x\le 3\,\mathrm{m};
\ \mathbf{guard}\ x=3\,\mathrm{m};
\ \mathbf{reset}\ x=x-2\,\mathrm{m},y=y-4x\,\mathrm{m}+4\,\mathrm{m^2};
\ \mathbf{invariant}\ y=x^{2}$
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon \mathrm{m}, y\colon \mathrm{m^2};
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{m/s},\dot{y}=2x\,\mathrm{m/s}-\frac{x(y-x^{2})\,\mathrm{Hz}}{1\,\mathrm{m}};
\ \mathbf{initially}\ x=100\,\mathrm{cm},y=1\,\mathrm{m^2};
\ \mathbf{domain}\ x\le 3\,\mathrm{m};
\ \mathbf{guard}\ x=3\,\mathrm{m};
\ \mathbf{reset}\ x=x-2\,\mathrm{m},y=y-4x\,\mathrm{m}+4\,\mathrm{m^2};
\ \mathbf{reachable}\ x=2\,\mathrm{m},y=4\,\mathrm{m^2},t=3\,\mathrm{s};
\ \mathbf{via}\ \mathbf{move}(1,2\,\mathrm{s}),\mathbf{jump}(1),\mathbf{move}(1,1\,\mathrm{s})$
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon \mathrm{m}, y\colon \mathrm{m^2};
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{m/s},\dot{y}=2x\,\mathrm{m/s}-\frac{x(y-x^{2})\,\mathrm{Hz}}{1\,\mathrm{m}};
\ \mathbf{initially}\ x=100\,\mathrm{cm},y=1\,\mathrm{m^2};
\ \mathbf{domain}\ x\le 3\,\mathrm{m};
\ \mathbf{guard}\ x=3\,\mathrm{m};
\ \mathbf{reset}\ x=x-2\,\mathrm{m},y=y-4x\,\mathrm{m}+5\,\mathrm{m^2};
\ \mathbf{invariant}\ y=x^{2}$
\end{enumerate}
~~~

Save the document as `bridge.tex` and run the two commands separately.
The third question has a counterexample, so the first command returns 1.

~~~sh
./mathresearcher --physics --certificates bridge.cert bridge.tex
./checker bridge.cert
~~~

In coherent SI numerical values let $r=y-x^2$. The field gives
$\dot r=-xr$. The [ghost rule](PHYSICS_DL.md#rules-and-their-source)
introduces a positive $z$ with $\dot z=xz$, so $rz$ is constant.
Initially $r=0$. On a simultaneous reset with $x^+=x-2$ and
$y^+=y-4x+c$ both right-hand sides use the old $x$, giving $r^+=r+c-4$.

* At $c=4$, every finite execution preserves the relation.
* Two seconds of flow, a jump and a further second reach $(2,4)$ at
  $t=3$. The checker validates both flow segments and the guard.
* At $c=5$, the first jump can take $(3,9)$ to $(1,2)$ at $t=2$.
  One such execution refutes the invariant.

The first continuous segment also admits a constrained description.
Replace the second differential equation by $y=x^2$, supply only the
initial $x$, and keep the separator after the initial data. Replace the rest by
`\mathbf{initialize}\ t=0;\ \mathbf{enclose}\ 0\le t\le 2\,\mathrm{s}\ \mathbf{steps}\ 32`.
The checker recovers the initial $y=1$ and verifies the exact endpoint
box $[3,3]\times[9,9]$. This equivalence relies on the initial relation.
Away from it the original differential equation still has a meaning
while the constrained system excludes the initial state.

## From input to result

The engine and checker remain two independently compilable C11 sources.
A structural scan of both entire translation units at `edd3da2` covered
491,622 lines in `main.c` and 252,876 in `checker.c`. The scan indexed
function definitions and potential call edges by name. It is a navigation
aid. It cannot establish runtime reachability, completeness or soundness.
Review concentrated on the following boundaries and their callers.

1. P14 clears the previous item's display and proof state, rejects ambiguous
   written forms and routes systems to `phy_system`. The existing scalar
   and dimensional quantity readers still handle the other expressions.
2. P4 reads names, units, initial conditions and equations into the physical
   syntax tree. The component route builds the object graph, selects a
   reference model and derives motion and observables. The existing
   `find` question uses that route. P13 also evaluates `prove` on this model.
   P15b can take the explicit field before closed-form solution, compute
   the requested `observe` outputs and use either P16 or P18. The latter
   requires both the original component identities and the trajectory
   proof, checked together under `physical-system` version 4.
3. For explicit coordinate declarations P15 keeps the original syntax tree
   and binds a question to it through `PhyFlow`. A state has declaration
   order, dimensions and rational initial endpoints. A point has identical
   endpoints. Bounds, rates, domains and resets are dimension checked.
   With this interface a time or state dependent mass can appear directly
   as a coefficient in an equation. A constant uncertain parameter can
   appear as a state with zero derivative.
4. Only the requested method runs. A singular mass matrix, an unverified
   tube or a failed induction cannot switch the requested theorem to a
   weaker numerical claim. Every proposed exact result passes
   `ck_check_request` with the original input and expected answer.
5. The standalone checker re-reads both fields. Its `CkFlow` contains its
   own syntax, number representation and unit checks. It determines the
   proof rule from the question. It checks the end of the record and
   rejects an unknown, omitted or misplaced step. Insufficient resources
   cannot give acceptance.
6. P13a prints the submitted question, verified steps and guarantee from
   the current item. For a simulation it prints the numerical status.
   Neither the report nor the plots decide a verdict.

## Reused computation and independent checks

| Engine | Quaerens facilities | Independent rule | Method and source |
| --- | --- | --- | --- |
| P16 | Exact fractions, `wn_eliminate`, bounded expressions, Math interval arithmetic and the CS binary64 rounding routine | No simulation proof rule | [Adaptive Runge–Kutta](PHYSICS_RK.md#method-and-source) |
| P17 | Rational expressions, canonical polynomial terms, substitution, division, differentiation, elimination | 871 reconstructs residuals, missing states, row transformations, differentiated constraints and rate minors | [DAE consistency and local branches](PHYSICS_DAE.md#source-and-adaptation) |
| P18 | Directed dyadic intervals, jets, exact grid conversion, matrix operations | 872 recomputes full tubes, pivot orders, Taylor bounds, scalar brackets, vector contractions and complete equilibrium covers | [Interval analysis](PHYSICS_BOX.md#method-and-source) |
| P19 | Polynomial normal forms and rewriting, sign facts, exact substitution, compositional conditions for continuous and discrete steps | 873 replays the obligations for every mode and reset or verifies a finite execution | [Differential dynamic logic](PHYSICS_DL.md#rules-and-their-source) |

The hybrid formula uses real coordinates. The integer program verifier
retains its own semantics. The engines share arithmetic and the conventions
for proof obligations, work limits and evidence. No external solver or
learned model participates.

## Which modes affect a response

Hairer, Nørsett and Wanner I.11, Theorems 11.1 and 11.2, give uniqueness
for the linear initial value problem and the variation of constants
formula. P9c-0 adapts this principle to the existing rational transforms.
Consider $x'=A x+g$ with constant $A$. Write the resolvent as $N/\chi$
and the sum of the initial state and transformed forcing as $B/D$.
If factoring $\chi$ leaves an unsupported factor, compute

$$
H=\gcd(\chi D,(NB)_1,\ldots,(NB)_n)
$$

in the univariate rational arithmetic of Math chapter 30d. Divide all
numerators and the denominator by $H$. This step can remove modes that
are present in the two separate responses and cancel in their sum. Even
one coordinate exciting a mode prevents its complete removal. The search
uses rational coefficients with $n+\deg D\le 24$. The usual symbolic
route still runs first.

For example, in SI coordinates take $x'=y$, $y'=z$ and $z'=x+y-1$.
At $(1,0,0)$ the constant trajectory satisfies every equation although
the characteristic polynomial is $s^3-s-1$. Changing the forcing to
$-2$ excites the unresolved factor. The checker needs no new rule.
It verifies the initial values and identities for **all** coordinates
against the original equations. The `--forced` campaign of
`tools/fuzz/fuzz_physical_claims.py` generates dense matrices and derives
the forcing by differentiating a prescribed solution, without factoring
a polynomial. The `physical_modes` test data also cover a proper common
factor and a component network with trigonometric forcing.

## Reference-model claims

[Claims](../INSTRUCTION.md#claims-on-a-reference-model) use the existing
component solution machinery. A conjunction needs proof of every member.
For a refutation, one violated relation suffices. The exact solution
is substituted first. A failed sign test alone leaves the claim open.
For general differences the search tries a dyadic grid. Polynomials
of degree at most two also contribute their rational roots. The same candidate-time
routines are used in the hybrid path search. No finite list of samples
is used to establish a universal comparison.

Version 3 of `physical-system` retains the reference model. Rule 852f-1
independently evaluates the solution at the supplied witness time, with
zero as the default. In `x(t)\ne 2` with $x(t)=1+3t$ in SI coordinates,
`witness 1 3` refutes the disequality. Replacing the denominator with
4 makes the certificate fail. An observation such as `x(2\,\mathrm{s})`
always keeps its explicitly specified argument.

P9g stores each fixed observation independently of the running time
before combining it with a trajectory. P13 uses the same representation
to compare a printed solution against the computed one. For example,
the solution of $u'=\sin(5t+8)$ with zero initial value contains
$\cos(8)/5$. This summand must remain constant during differentiation.

When exact cancellation leaves a fixed sum of exponential or trigonometric
terms with rational arguments, P6 and 852f-1a use the two existing
implementations of directed dyadic arithmetic. The engine tries 96, 192
and 384 bits. The checker recomputes from the source at 112, 224 and 448
bits. The inclusion argument is Moore, Kearfott and Cloud §3.2 and
Theorem 5.1 in §5.4. The precision ladders are local work limits.
An enclosure touching zero supplies no strict sign. Equality still needs
an exact identity. The optional observations campaign in
`tools/fuzz/fuzz_physical_claims.py` obtains independent bounds with
alternating rational series and changes both the source and verdict in
separate replays.

P11e uses the same fixed sign test when a change of laws imposes
incompatible continuity conditions. An impulse diagnosis requires a
nonzero residual. A symbolic coefficient of undetermined sign might
cancel another term. In that case the diagnostic leaves the conflict
open. Both diagnoses are `NOT PROVED` without a certificate.

### Repeated comparison by differentiation

P13-2a and checker rule 852f-1b apply Platzer's mean value theorem
(Lemma 10.4), differential induction (§11.4) and the successive use
of a proved fact as a differential cut (§11.8, Lemma 11.6) to the
verified reference solution. The adaptation works on a smooth finite
sum of polynomial, exponential and trigonometric terms. Each
derivative is computed symbolically on the entire nonnegative time axis.

For $u=x-1-t$ in SI coordinates with $x'=x$ and $x(0)=1$, the solution
is $e^t$. Both $u(0)$ and $u'(0)$ vanish. Since $u''=e^t$ is positive,
$u'$ stays nonnegative and therefore $u$ also stays nonnegative.
The record `monotone 1 1 2` selects the comparison, its orientation
and the highest derivative. Changing $t$ to $2t$ in the subtracted
term makes the initial first derivative negative. Replacing $\ge$ by
$>$ fails at zero. Neither mutation is a proof.

The search tests at most 16 derivatives. The checker computes only
the submitted chain, using the existing global sign rule for its top
and an exact sign or outward enclosure for each initial value.
The `--induction` campaign of `tools/fuzz/fuzz_physical_claims.py`
uses the sign of a Taylor remainder as an independent oracle. It changes
the leading coefficient while preserving lower derivatives at the origin.

## Scope still open

* Direct coordinate questions and reference-model proofs have different
  hypotheses. P15b covers a [smooth fixed model](PHYSICS_NETWORKS.md)
  with determined initial data. Joint switching and tolerance queries,
  inverse parameters and the automatic extraction of arbitrary hybrid
  programs from component graphs remain open.
* P16 reduces mixed derivative orders to a system with up to 32 real
  coordinates after expansion. It targets regular nonstiff systems.
  Rapid forcing may vanish at every
  sampled stage. The interval check on stationary samples and the event probes reduce
  this risk. A tangential event or a singularity between samples can
  be missed. Its tolerance does not bound global or event-time error.
* P17 can complete missing rational initial coordinates, check local
  rates and detect incompatibilities. Its reduction has finite work
  limits and can leave singular systems and irrational states open.
* P18 integrates from the first written time in either direction.
  A completed initial state requires the P17 uniqueness check and
  the P18 tubes together. Dependencies and wrapping can cost precision.
  For higher index systems the [reduction](PHYSICS_DAE.md#enclose-after-repeated-differentiation)
  needs square rational equations affine in rates, at most 15 coordinates,
  exact initial compatibility across the whole box and a fixed regular
  pivot order along every tube. A failed pivot does not prove singularity.
  The equilibrium partition can certify up to 128 isolated roots or their
  absence. Overlapping answer boxes, exhausted subdivision and unresolved
  cells preclude a complete count.
* P19 implements a polynomial fragment with up to 32 continuous modes
  and 32 guarded resets. Automatic witness search considers up to three
  polynomial flow segments of degree at most 100. A route supplied
  with `via` can have more segments within the work and input limits.
  The same degree restriction applies to each move. The exact Sturm test
  handles reduced domain polynomials of degree at most 48. A higher
  degree needs a sufficient interval bound. Failed search is
  inconclusive. An invariant applies to all finite executions and does
  not assert termination, time divergence or absence of Zeno behavior.
* The four source notes distinguish results of the books from the proof
  languages, heuristics and engineering limits introduced here. The
  separate [mathematics follow-up](UPGRADE_SCOPE.md) uses its own sources.
