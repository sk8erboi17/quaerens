# Adaptive physical trajectories

Chapter P16 of `quaerens/main.c` estimates a state at a requested time or a detected event. Every estimate has verdict **NOT PROVED**. A simulation emits no certificate, and a document containing a simulation exits with status 1. The independent physical flow checker has no rule for accepting a simulation as evidence.

## A request

Save the following as a document and run `./mathresearcher --physics flow.tex`.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x,y\colon 1;\ \mathbf{laws}\ \dot{x}=y\,\mathrm{Hz}, \dot{y}=-x\,\mathrm{Hz};\ \mathbf{initially}\ y=0,x=1;\ \mathbf{simulate}\ 2.5\,\mathrm{s}\le t \le 3.5\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-10}$
\end{enumerate}
```

This yields estimates near 0.54030231 and −0.84147098 at 3.5 seconds. The output also gives the numbers of accepted and rejected steps and the largest scaled local estimate among accepted steps. The initial state applies at the left endpoint. To stop at a moving surface, append e.g. `\ \mathbf{until}\ x=2(t\,\mathrm{Hz}-2.5)` inside the formula.

## From equations to a vector field

P4 and P15 check physical dimensions, convert to coherent SI units and require one rational initial value for each of 1–32 declared coordinates. Use a strictly increasing finite rational time span. Express higher derivatives through extra coordinates and equations. The flow reader accepts explicit laws without component declarations. Write time or state dependent parameters and inputs as expressions in the laws.

The two sides of each equation can contain first derivatives affinely. P16a represents each side at a given time and state as a scalar plus a linear form in all derivatives. Addition and subtraction combine forms. Multiplication requires at least one derivative-free operand and division requires a nonzero derivative-free denominator. Integer powers and elementary functions apply to derivative-free expressions. This is a structural restriction even if some factors happen to vanish at the current point.

Subtracting the linear coefficients and the scalar terms gives a square system

```text
M(t,y) k = b(t,y).
```

Each stage rebuilds the system in the same SI coordinates. This permits coupled derivatives, nonlinear forcing, and time or state dependent mass matrices. A rank deficiency, an unresolved pivot or a change in the sampled determinant sign stops the computation. A continuous invertible matrix along a continuous path must keep its determinant sign. Stage samples can depart from the true path and miss singularities between samples, including even multiplicity zeros. The test only detects a numerical warning. No conditioning bound is computed.

### Domain checks at each sample

P16a keeps exact rational values when possible. For the other values it propagates the intervals and exact factors of Quaerens Math chapters 61 and 321b through the complete expression, including composite function arguments, divisors, derivative coefficients and the two sides of an event. Premature rounding can hide a pole such as the tangent at π/2 or make a positive exponential appear zero. Every operand is evaluated, including operands multiplied by zero. The real domain must cover the entire argument enclosure. Exact reductions use rational multiples of π, even powers of square roots, and inverse compositions of the logarithm and exponential after checking the domain.

The all-rational case uses the existing elimination routine `wn_eliminate`. If an entry of the augmented matrix remains enclosed, interval row operations select only pivots whose ranges exclude zero. Row exchanges and pivot signs determine the determinant sign. A slope is usable when its enclosing endpoints round to the same finite binary64 value using the Quaerens CS routine. A nonzero value rounding to zero is refused for both slopes and stage states. Unresolved evaluations involving elementary functions are retried at 192 and 384 bits after a 96-bit first pass. Persistent ambiguity, excessive exponent range and exhausted budgets stop the calculation.

This checks the expressions at the supplied or numerically computed point only. Earlier truncation and rounding errors in that state are outside the enclosure. The resulting trajectory remains uncertified. Time and tableau entries use exact rational arithmetic. Chapter 321c formats estimates to at most 15 significant decimal digits.

## Method and source

Page references use the 1987 Springer edition of E. Hairer, S. P. Nørsett and G. Wanner, *Solving Ordinary Differential Equations I, Nonstiff Problems*.

| Reference | Use in P16 and tests |
|---|---|
| II.1, Definition 1.1 and (1.8)–(1.9), p. 132 | The stage time uses the sum of its tableau row. Each stage evaluates the full vector at one common time and state. |
| II.2, Theorem 2.13 and Table 2.3, p. 153 | Exact rational tests enumerate rooted trees and check the order conditions on the stored tableau. |
| II.3, Lemma 3.5 and Theorem 3.6, pp. 162–163 | Conditional global convergence of the ideal fifth order method. |
| II.4, p. 167 and Table 4.6, p. 171 | Dormand–Prince 5(4), shared stages, mixed scaling, and step size selection adapted from (4.7′). |
| II.4, (4.4) and (4.6), pp. 166–167 | Compare a step with two half steps before accepting a very small indicator. |
| II.5, pp. 182–183 | The initial slope informs the starting step. The dyadic displacement limit below is a Quaerens adaptation. |
| II.5, Algorithm 5.4 and discussion, pp. 180–181 | Detect a change of sign of a function of time and state. P16c uses bisection and new Runge–Kutta evaluations for refinement. |

P16b advances with the fifth order state. The seventh stage gives the derivative for the start of the next accepted step. The embedded fourth order weights use the same seven slopes. Write `z` for the rounded fifth order endpoint and `w` for the fourth order combination. The indicator in P16d uses the SI numerical values

```text
E = max_i |z_i − w_i| / max(1, |y_i|, |z_i|).
```

For sufficiently smooth data the leading difference is typically of order h⁵. It may vanish or be dominated by rounding. The dimensionless accuracy controls this local indicator. It supplies no bound on global error, on the number of correct digits, or on event time.

When E is at most 1/64 of the requested accuracy, P16b-1 also computes two consecutive half steps from the same start. It takes the maximum of E, both embedded indicators, and the difference between the two final states scaled like E. The full step is retained on acceptance, so the comparison uses the unextrapolated difference. This check can detect sampling of the same phase of an oscillation by all seven stages. A forcing can still vanish on both grids.

If the endpoint equals the starting state and the slopes at both ends are zero, P16b-2 reevaluates the mass and force expressions at that fixed state over the whole time interval. All components of the resulting rate enclosure must round to zero. Otherwise the solver halves the proposed step. This applies the inclusion principle from Moore, Kearfott and Cloud, §5.4, (5.24), pp. 45–47, to the time argument. The extra rejection criterion is a Quaerens adaptation. Interval dependency or a poorly resolved pivot can prevent an estimate even for a stationary solution. A moving trajectory may still alias a periodic input. For validated endpoint bounds use [interval integration](PHYSICS_BOX.md).

The following are implementation choices. To keep step changes rational, the controller halves a rejected step (combined indicator above the requested accuracy), keeps its starting state and slope, and retries. It may double a step when the combined indicator is at most 1/64 of the accuracy and there was no rejection on that step. Doubling scales the leading difference by 32, leaving a factor of two in reserve. The starting proposal is one quarter of the horizon. With an event the proposal and maximum step are one sixteenth of the horizon. Halve the proposal until the absolute Euler displacement in each coordinate is at most half the larger of one and the initial absolute coordinate, or until reaching the minimum step. This adapts the initial slope idea without the book's Euler reevaluation. Steps end no later than the final time. Accuracy below 10⁻¹⁵, a proposed step below 2⁻⁵² of the span, 20,000 exhausted trials, an undefined sample, or an arithmetic or work limit can cause refusal. A failed stage can stop a run even when a smaller step might have succeeded. The method is intended for nonstiff problems.

For an exact arithmetic convergence argument let the one-step error on the exact solution be at most C h⁶ and the increment function be Lipschitz with constant Λ near the solution. With exact initial data the error after a step is at most `(1 + Λh)` times the preceding error plus `C h⁶`. Iteration over duration T gives the bound `C h_max⁵ (exp(ΛT) − 1) / Λ`, with multiplier T when Λ is zero. This argument assumes the steps stay in the required neighborhood. P16 does not establish these hypotheses, bound rounding effects or compute C and Λ.

## Event limitations

A single optional equality defines the residual left side minus right side, with time and state but no derivatives. A sampled zero requires exact evaluation or a singleton zero interval. For a strict sign the midpoint is retained as a rational for the residual decrease test. If the sign remains unresolved after refinement, the simulation stops without an event estimate. The initial point and accepted endpoints are tested for a sampled zero. A sign change brackets a potential event. The book refines with Newton iterations. P16c uses up to 48 bisections, each recomputing the shorter step from the original left endpoint and checking its indicator. This avoids a derivative of the event expression. For a sign change the retained residual must shrink to at most 2⁻¹⁶ times the larger original absolute endpoint residual. This heuristic catches ordinary poles and can reject poorly resolved roots.

For two endpoint residuals of the same strict sign, P16c-1 also tries the midpoint. With samples a, g and b at normalized times 0, 1/2 and 1, the quadratic interpolant has vertex at 1/2 + (a − b)/(4(a − 2g + b)) when its quadratic coefficient is nonzero. An interior vertex bending toward zero is a second candidate. Each candidate gets a fresh integration from the start of the step. The guard uses the fifth order combination before its final binary64 rounding. The stages are still approximate. A sampled zero or a bracket must be found on this reevaluation. The interpolant alone supplies no event. This extra search is a Quaerens adaptation.

A detected event can be spurious. Tangencies, multiple crossings in a step and discontinuities can escape detection. Neither the first crossing nor the absence of crossings is guaranteed. There is no reset or continuation after the reported event.

## Regression evidence

Run `physics/test_flow_rk` in the native test driver. The test enumerates every parent-before-child labelling through the declared orders, checking all 17 and 8 distinct rooted-tree conditions for orders five and four, respectively, and requiring a failed condition at each next order. The test also measures convergence on the exponential field with 4, 8 and 16 uniform steps. It checks 52 requests from `flow_rk` in `quaerens/tests/all.tex`, including a rotation, logistic flow, time and state dependent masses, variable initial times, event location, singular samples, composite inputs, irrational mass matrices, underflow, cancellation and guards with poles. The last six controls cover a steep initial slope near a square root, two forcings that vanish at the original stage times, a tangent contact, two crossings in a single step and a near miss. Forged affirmative certificates for simulated trajectories must be rejected.

For a separate analytic comparison use new empty work directories outside the source tree.

```sh
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 1024 76177 "$(mktemp -d)"
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 1024 267036 "$(mktemp -d)" --domains
```

The default run covers eight families compared against analytic values or expected refusals. The `--domains` run adds eight families covering composite inputs, uncertain pivots, singular matrices, underflow and regular trajectories. The comparison uses absolute and relative tolerances of 2 × 10⁻⁷ as regression thresholds. It also checks event status and an empty certificate file. The two seeds above yielded zero discrepancies in 2,048 cases in the development build.
