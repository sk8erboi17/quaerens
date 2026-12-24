# Adaptive physical trajectories

Chapter P16 of `quaerens/main.c` estimates a state at a requested time or a detected event. Every estimate has verdict **NOT PROVED**. A simulation emits no certificate, and a document containing a simulation exits with status 1. The independent physical flow checker has no rule for accepting a simulation as evidence.

## A request

Save the following as a document and run `./mathresearcher --physics flow.tex`.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x,y\colon 1;\ \mathbf{laws}\ \dot{x}=y\,\mathrm{Hz}, \dot{y}=-x\,\mathrm{Hz};\ \mathbf{initially}\ y=0,x=1;\ \mathbf{simulate}\ 2.5\,\mathrm{s}\le t \le 3.5\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-10}$
\end{enumerate}
```

This yields estimates near 0.54030231 and −0.84147098 at 3.5 seconds. The output also gives the numbers of accepted and rejected steps and the largest scaled local estimate among accepted steps. The initial state applies at the first time written in the request. To stop at a moving surface, append e.g. `\ \mathbf{until}\ x=2(t\,\mathrm{Hz}-2.5)` inside the formula.

For integration backward from 1 second to zero, write the inequalities in decreasing order.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon 1;\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz};\ \mathbf{initially}\ x=1;\ \mathbf{simulate}\ 1\,\mathrm{s}\ge t\ge 0\ \mathbf{accuracy}\ 10^{-9}\ \mathbf{until}\ x=0.96,x=0.98$
\end{enumerate}
```

Both event surfaces fall in the first proposed step. The estimate stops at 0.98 seconds and identifies the second equality with `event index = 2`. Keep the signs of the physical laws unchanged when reversing the direction. The step carries the sign.

## Mixed derivative orders

Use one equation per declared coordinate. Write `x^{(k)}` with a positive decimal integer `k` from 1 to 32 for a time derivative in a `simulate` request. Write the integer without a sign, decimal point or leading zero. The order follows the bare coordinate name, including a possible subscript. A derivative of a compound expression needs an explicit coordinate. The same notation applies to [direct enclose and tangent requests](PHYSICS_DAE.md#mixed-order-data).

| Expression | Meaning |
|---|---|
| `x^{(1)}` or `\dot{x}` | First derivative |
| `x^{(2)}` or `\ddot{x}` | Second derivative |
| `x_2^{(3)}` | Third derivative of `x_2` |
| `x^{3}` | Cube of `x` |
| `(x^{(3)})^2` | Square of the third derivative |

P15a determines each coordinate's order `d` from the largest derivative appearing on either side of any law. Supply `d` rational initial values for that coordinate, starting with the coordinate itself and continuing through derivative `d−1`. Assignments may appear in any order. Giving the same derivative twice, even under different spellings, is an error. Initial values and events never increase the order. The lower derivatives can occur in an event equality, in nonlinear expressions and in coefficients of the highest derivatives.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ z\colon \mathrm{m};\ \mathbf{laws}\ \ddot{z}=-200\,\mathrm{cm/s^2};\ \mathbf{initially}\ \dot{z}=2\,\mathrm{m/s},z=100\,\mathrm{cm};\ \mathbf{simulate}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-10}\ \mathbf{until}\ \dot{z}=100\,\mathrm{cm/s}$
\end{enumerate}
```

The estimated event occurs at 0.5 seconds, with `z` near 1.75 metres and `\dot{z}` near 1 metre per second.

A fourth-order equation can use the second and third derivatives as competing events.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon 1;\ \mathbf{laws}\ x^{(4)}=24\,\mathrm{Hz}^4;\ \mathbf{initially}\ x=0,x^{(1)}=0,x^{(2)}=0,x^{(3)}=0;\ \mathbf{simulate}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-10}\ \mathbf{until}\ x^{(3)}=18\,\mathrm{Hz}^3,3\,\mathrm{Hz}^2=\ddot{x}$
\end{enumerate}
```

The analytic reference in SI coordinates is `x(t) = t⁴`. The second equality is reached at 0.5 seconds and the first at 0.75 seconds. The numerical report gives event index 2 and estimates of `x`, `\dot{x}`, `\ddot{x}` and `x^{(3)}` at the detected time. Their reference values are 0.0625, 0.5, 3 and 12 in the corresponding SI units.

### Reduction to first order

For each coordinate `x` of order `d`, P15a builds a contiguous block `z₀, …, z_{d−1}`. Entry `z_j` represents the derivative of order `j`, with the original dimension divided by time to power `j`. The reader adds `d−1` equations of the form `z_j′ = z_{j+1}`. In each original law it replaces lower derivatives by their block entries and the highest derivative by `z_{d−1}′`. The same mapping applies to the initial data and events, which may use only the block entries. Each transformed equation and each new link passes the dimension check.

Any sufficiently differentiable solution of the original equations extends to this system by taking its successive derivatives. Conversely, the added equations imply by induction that every block entry is the indicated derivative of `z₀`. Substitution recovers the original equations, initial conditions and event values. This correspondence does not establish existence, uniqueness or differentiability for a numerical estimate.

The report and the document follow declaration order, with increasing derivative orders within each block. The sum of the block lengths must be at most 32. For example, orders 3, 1, 2 and 4 need ten state entries. The order is structural even if a coefficient happens to vanish. A coordinate missing every derivative occupies one entry and leaves its rate undetermined. The resulting singular mass matrix prevents an estimate.

## From equations to a vector field

P4 and P15 check physical dimensions and convert to coherent SI units. Use `a \le t \le b` with `a < b` or `a \ge t \ge b` with `a > b`. Both times must be finite rational expressions. The flow reader accepts explicit laws without component declarations. Write time or state dependent parameters and inputs as expressions in the laws.

After reduction, the two sides of each equation can contain first derivatives affinely. P16a represents each side at a given time and state as a scalar plus a linear form in all derivatives. Addition and subtraction combine forms. Multiplication requires at least one derivative-free operand and division requires a nonzero derivative-free denominator. Integer powers and elementary functions apply to derivative-free expressions. This is a structural restriction even if some factors happen to vanish at the current point.

Subtracting the linear coefficients and the scalar terms gives a square system

```text
M(t,y) k = b(t,y).
```

Each stage rebuilds the system in the same SI coordinates. This permits coupled derivatives, nonlinear forcing, and time or state dependent mass matrices. A rank deficiency, an unresolved pivot or a change in the sampled determinant sign invalidates the trial. A smaller trial can resolve a failure caused by the approximate stage states. A continuous invertible matrix along a continuous path must keep its determinant sign. Stage samples can depart from the true path and miss singularities between samples, including even multiplicity zeros. The test only detects a numerical warning. No conditioning bound is computed.

### Domain checks at each sample

P16a keeps exact rational values when possible. For the other values it propagates the intervals and exact factors of Quaerens Math chapters 61 and 321b through the complete expression, including composite function arguments, divisors, derivative coefficients and the two sides of an event. Premature rounding can hide a pole such as the tangent at π/2 or make a positive exponential appear zero. Every operand is evaluated, including operands multiplied by zero. The real domain must cover the entire argument enclosure. Exact reductions use rational multiples of π, even powers of square roots, and inverse compositions of the logarithm and exponential after checking the domain.

The all-rational case uses the existing elimination routine `wn_eliminate`. If an entry of the augmented matrix remains enclosed, interval row operations select only pivots whose ranges exclude zero. Row exchanges and pivot signs determine the determinant sign. A slope is usable when its enclosing endpoints round to the same finite binary64 value using the Quaerens CS routine. A nonzero value rounding to zero is refused for both slopes and stage states. Unresolved evaluations involving elementary functions are retried at 192 and 384 bits after a 96-bit first pass. Persistent ambiguity and excessive exponent range prevent acceptance of the sample. An arithmetic or work limit stops the run. P16a can cancel identical subtrees in a subtraction after evaluating both operands and verifying their domains. This avoids artificial interval width in expressions such as `sin(t) − sin(t)`.

This checks the expressions at the supplied or numerically computed point only. Earlier truncation and rounding errors in that state are outside the enclosure. The resulting trajectory remains uncertified. Time and tableau entries use exact rational arithmetic. Chapter 321c formats estimates to at most 15 significant decimal digits.

### Domain and rank between stages

The fourth-order interpolant from Hairer, Nørsett and Wanner, II.5 (5.7), p. 179, also supports a check for barriers inside an accepted step. Algorithm 5.4 and the discussion of discontinuities on pp. 180–181 explain why endpoint signs and ordinary local control can be insufficient. For instance, multiplying both sides of a regular law by a squared factor can remove the mass rank at an isolated interior time without any sign change. Quaerens keeps the original factors.

P16c-1a activates an additional check for variable coefficients of the rates or for changing arguments of divisors, nonpositive powers, logarithms, square roots and tangents. The reader's original expression trees are evaluated on a time interval and on the continuous state polynomial over the same normalized step. When only time varies in the field this check needs no state polynomial. The interval evaluation includes every operand. It requires a full set of matrix pivots whose ranges exclude zero. For small systems a row update multiplies by a nonzero pivot before subtracting a multiple of the pivot row. This avoids dividing away a polynomial dependence. With more than six coordinates it uses ordinary elimination.

The first pass uses 128-bit intervals and includes the rounded endpoint. If needed, a 256-bit pass retains polynomials in the common interpolation parameter through degree eight, using the rational arithmetic of Math chapter 30d. Degree-one and degree-two ranges use endpoints and any interior vertex. Higher powers retain the interval obtained from the expression. A separate segment at fixed final time then checks the change from the raw endpoint to the rounded state. Up to four local bisections per branch can reduce dependency. If the check still fails, the base controller can retry a shorter step. A fixed substep in a refinement study cannot change its grid. When an event terminates a step, only the selected arc must pass the final check.

This is a numerical diagnostic for the computed path. The interpolant may miss or create a contact with a domain boundary. Interval overestimation, polynomial limits and unresolved pivots may reject a regular path. A refusal does not establish a singularity of the physical solution, and acceptance provides no regularity or conditioning theorem for that solution.

## Method and source

Page references use the 1987 Springer edition of E. Hairer, S. P. Nørsett and G. Wanner, *Solving Ordinary Differential Equations I, Nonstiff Problems*.

| Reference | Use in P15a, P16 and tests |
|---|---|
| I.1, (1.4)–(1.6), p. 2 | Turn a second-order coordinate and its two initial data into a pair of first-order coordinates. |
| I.11, (11.1)–(11.1′), p. 63 | Introduce one chain of derivatives for a higher-order linear equation. P15a adapts this construction to coupled, mixed-order laws by expanding each coordinate separately and retaining the original implicit equations. |
| II.13, (13.1)–(13.3), p. 260 | Advance the augmented state with the same Runge–Kutta method, illustrated in the book on a second-order system. |
| II.1, Definition 1.1 and (1.8)–(1.9), p. 132 | The stage time uses the sum of its tableau row. Each stage evaluates the full vector at one common time and state. |
| II.2, Theorem 2.13 and Table 2.3, p. 153 | Exact rational tests enumerate rooted trees and check the order conditions on the stored tableau. |
| II.3, (3.22)–(3.24), pp. 159–160 | Propagation of successive local errors to the terminal state. |
| II.3, Lemma 3.5 and Theorem 3.6, pp. 162–163 | Conditional global convergence of the ideal fifth order method. |
| II.4, p. 167 and Table 4.6, p. 171 | Dormand–Prince 5(4), shared stages, mixed scaling, and step size selection adapted from (4.7′). |
| II.4, (4.4) and (4.6), pp. 166–167 | Compare a step with two shorter steps before accepting a very small indicator. Unequal lengths are a Quaerens adaptation. |
| II.4, pp. 173–174 | Instability can amplify accepted local errors. |
| II.8, Theorem 8.1 and (8.10)–(8.11), pp. 211–214 | Global asymptotic error expansion. P16e applies a leading-term estimate experimentally to subdivisions of an adaptive mesh. |
| II.5, pp. 182–183 | The initial slope informs the starting step. The dyadic displacement limit below is a Quaerens adaptation. |
| II.5, (5.7), pp. 176–179 | Fourth-order continuous extension of Dormand–Prince using the first six slopes. |
| II.5, Algorithm 5.4 and discussion, pp. 180–181 | Detect a change of sign of a function of time and state. P16c uses bisection and new Runge–Kutta evaluations for refinement. |
| Appendix, DOPRI5, pp. 433–435 | Separate the sign of the time increment from its magnitude, clip the last increment, and suppress immediate growth after a rejection. |

P16b advances with the fifth order state. The seventh stage gives the derivative for the start of the next accepted step. The embedded fourth order weights use the same seven slopes. Write `z` for the rounded fifth order endpoint and `w` for the fourth order combination. The indicator in P16b uses the SI numerical values and a positive scale floor dᵢ for each coordinate, defaulting to one.

```text
E = max_i |z_i − w_i| / max(d_i, |y_i|, |z_i|).
```

For sufficiently smooth data the leading difference is typically of order h⁵. It may vanish or be dominated by rounding. The dimensionless accuracy controls this local indicator. It supplies no bound on global error, on the number of correct digits, or on event time.

For event queries, or when E is at most 1/64 of the requested accuracy, P16b-1 also computes two consecutive substeps of sizes `rh` and `(1−r)h` from the same start. The choice `r = 13860/33461` comes from iterating `r ← 1/(2+r)` from zero toward √2−1. It keeps the lengths comparable while shifting the samples away from the phases repeated by a grid of half steps. The comparison takes the maximum of E, both embedded indicators, and the difference between the two final states scaled like E. The full step is retained on acceptance, so the comparison uses the unextrapolated difference. This check can detect sampling of the same phase of an oscillation by all seven stages. A forcing can still vanish on both grids.

If the endpoint equals the starting state and the slopes at both ends are zero, P16b-2 reevaluates the mass and force expressions at that fixed state over the whole time interval. All components of the resulting rate enclosure must round to zero. Otherwise the solver halves the proposed step. This applies the inclusion principle from Moore, Kearfott and Cloud, §5.4, (5.24), pp. 45–47, to the time argument. The extra rejection criterion is a Quaerens adaptation. Interval dependency or a poorly resolved pivot can prevent an estimate even for a stationary solution. A moving trajectory may still alias a periodic input. For validated endpoint bounds use [interval integration](PHYSICS_BOX.md).

P16b-3 applies the acceptance tests both to the full trial and to any shorter step selected by the event search. P16f uses the positive width `|h|` for scales, clipping and the controller. Stage times, increments, substeps and event localization all use the signed `h`. Each proposed width is clipped to the remaining distance from the final time.

The following are implementation choices. The controller halves the width and retries when the local indicator exceeds the requested accuracy, the stationary test fails, or a trial field or event evaluation fails. A rejected trial leaves the state, time, slope and previous event residuals unchanged. This allows a smaller trial to stay inside the domain even if a large trial sampled beyond a square root boundary. The controller may double a step when the combined indicator is at most 1/64 of the accuracy and there was no rejection on that step. Doubling scales the leading difference by 32, leaving a factor of two in reserve. The starting proposal is one quarter of the horizon. With an event the proposal and maximum step are one sixteenth of the horizon. Halve the proposal until the absolute Euler displacement in each coordinate is at most half the larger of the scale floor and the initial absolute coordinate, or until reaching the minimum step. This adapts the initial slope idea without the book's Euler reevaluation. Accuracy below 10⁻¹⁵, a failed trial at width 2⁻⁵² of the absolute span, 20,000 exhausted trials, an undefined initial sample or an arithmetic or work limit can cause refusal. The method is intended for nonstiff problems.

For an exact arithmetic convergence argument in either direction, let the one-step error on the exact solution be at most C |h|⁶ and the increment function be Lipschitz with constant Λ near the solution. With exact initial data the error after a step is at most `(1 + Λ|h|)` times the preceding error plus `C |h|⁶`. Iteration over positive duration T with `h_max = max |h|` gives the bound `C h_max⁵ (exp(ΛT) − 1) / Λ`, with multiplier T when Λ is zero. This argument assumes the steps stay in the required neighborhood. P16 does not establish these hypotheses, bound rounding effects or compute C and Λ.

## Estimating global error at a common time

Append `\mathbf{refine}` to a fixed-endpoint simulation of explicit state coordinates. All four trajectories use exactly the requested start and end times. Event stopping could yield different end times and cannot be combined with this option. Network projections through `observe` are outside the scope of this error estimate.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon\mathrm{m},y\colon\mathrm{K};\ \mathbf{laws}\ \dot{x}=x\,\mathrm{Hz},\dot{y}=-y\,\mathrm{Hz};\ \mathbf{initially}\ x=10^{-12}\,\mathrm{m},y=10^{12}\,\mathrm{K};\ \mathbf{simulate}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-6}\ \mathbf{refine}\ \mathbf{scales}\ (10^{-12}\,\mathrm{m},10^{12}\,\mathrm{K})$
\end{enumerate}
```

For this example the base grid takes four steps and the finest takes 32. The estimated absolute errors of the finest state are about 2.02 × 10⁻²³ m and 3.39 K. Comparing the finest output directly with the analytic values 10⁻¹² e m and 10¹²/e K gives discrepancies of about 2.13 × 10⁻²³ m and 3.21 K. The estimate can be smaller than the true error.

### Mixed scales

Each optional `scales` entry supplies the floor dᵢ of the mixed local scale, also used in the starting step proposal. The floor is one in coherent SI coordinates by default. Write a positive rational constant with the dimensions of each expanded state entry. P4 converts units. The order follows the declared coordinates, with each coordinate immediately followed by its derivatives in ascending order through one less than the equation order. Permutations of the laws or initial data do not change this order. A second-order length x, first-order temperature y and third-order mass z have the following scale positions.

| Entry | x | x′ | y | z | z′ | z″ |
|---|---|---|---|---|---|---|
| Example scale | 100 cm | 1000 mm/s | 1 K | 1 kg | 1 kg/s | 1 kg/s² |

With dimensionless accuracy ε, the absolute allowance near zero is εdᵢ. For a state much larger than its floor the test becomes relative. The floor does not replace the state magnitude in the global rounding diagnostic.

### Four independent trajectories

In P16e the base controller accepts each signed step h. On this same interval three other trajectories take 2, 4 and 8 equal substeps. Each starts from its own preceding endpoint, with its own last slope. Only the initial state and slope are shared. Each substep must pass the usual stage, domain, orientation and local indicator checks. A failed substep stops refinement. Finer grids cannot change the base controller. The largest reported local indicator includes all four accepted trajectories. If there are N accepted base steps and R rejected trials, the budget requires 15N + R ≤ 20,000, in addition to the arithmetic and work limits.

Times advance as exact rational numbers. Every substep must advance in the intended direction, and the last substep in each cell must land exactly on the base endpoint. This still works when adding h/8 would leave a binary64 clock unchanged. When the displayed initial and final times round to the same 15-digit value, the report also shows the signed increment. State and slope rounding remain subject to the binary64 restrictions above.

Let Yⱼ be one endpoint coordinate at subdivision factor 2ʲ, j = 0,1,2,3. Write Δⱼ = Yⱼ − Yⱼ₋₁. If the transported leading global error has a nonzero coefficient C and order five, then Yⱼ ≈ y(T) + C 2⁻⁵ʲ. Under this assumption P16e computes

```text
p₁ = log₂ |Δ₁/Δ₂|
p₂ = log₂ |Δ₂/Δ₃|
estimated absolute error in Y₃ = |Δ₃| / (2⁵ − 1).
```

This applies the leading-term elimination behind II.4 (4.4) to a global expansion as in II.8. The local two-step formula by itself says nothing about the accumulated error at T. The adaptive grid is frozen cell by cell before subdivision. This is a numerical adaptation, without any assumption that the realized adaptive widths come from a smooth spacing function. The reported state is Y₃, without extrapolating its value.

### When an estimate is withheld

The following tests are conservative implementation choices. Each coordinate needs three nonzero differences of the same sign. The orders must satisfy 4 ≤ p₁ ≤ 6, 4.5 ≤ p₂ ≤ 5.5 and |p₁ − p₂| ≤ 0.5. Exact rational comparisons of squared ratios enforce these conditions before logarithms are printed. The Math logarithm intervals must agree to three significant digits. A coordinate also needs an estimated error above

```text
8N max(2⁻⁵² M, 2⁻¹⁰⁷⁴),
```

where M is its largest absolute value at any retained grid node, including the initial point. This threshold is a warning for possible accumulation of rounding error. It cannot bound the propagated effects of rounding, cancellation or conditioning. A refusal in one coordinate leaves the other diagnostics available. Coincident grids do not establish that the global error is zero.

The expansion requires smoothness and stability. A cusp, a nearly singular mass matrix, an unstable solution, oscillations missed by all four grids, or a vanishing leading coefficient can defeat this test. None of the diagnostics verifies the assumptions. Even a consistent observed order can be misleading. A requested local accuracy is never a guarantee of absolute or relative global error. Every estimate remains **NOT PROVED**.

## Continuous interpolation and events

Each of up to 64 optional equalities defines a residual equal to the left side minus the right side. A residual may depend on time and any coordinate of the expanded state, including derivatives below the highest order. Projected networks can also supply component quantities. Every equality must be defined at the initial point, including when one already holds. The first detected event ends the simulation. The results describe samples and a numerical search. They do not prove a first crossing, continuity or the absence of an event.

For example, the following equality has three roots in the first proposed step. The estimate should stop at the first one, at 0.003 s. Reversing the motion from a suitable starting point changes their order.

```tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x\colon 1;\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz};\ \mathbf{initially}\ x=0;\ \mathbf{simulate}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-9}\ \mathbf{until}\ (x-0.003)(x-0.004)(x-0.02)=0,x=0.01$
\end{enumerate}
```

### An interior accuracy check

For a trial starting at time t with signed step h, the continuous extension of II.5 (5.7) forms the polynomial

```text
Y(θ) = y + h Σ_{j=1}^6 b_j(θ) k_j,    0 ≤ θ ≤ 1.
```

P16b stores the four vector coefficients of the powers of θ. The polynomials have zero constant terms and at θ = 1 recover the fifth-order weights exactly. The seventh stage remains available as the next initial slope. The continuous approximation has order four in exact arithmetic under the smoothness assumptions of the Runge–Kutta expansion. For the rooted trees of order n up to four, the exact tests compare each coefficient with the corresponding coefficient of θⁿ/γ. The actual stage states and slopes have already been rounded.

Every trial used for event detection also gets two independent shorter integrations using the unequal split r from P16b-1. Compare the full interpolant with the shorter interpolants at θ = r/2 and θ = (1+r)/2, and with the first shorter step’s raw endpoint at θ = r. Each difference uses the same mixed scale as the endpoint indicator. The largest of the three scaled differences, the original and shorter embedded indicators and the endpoint discrepancy governs acceptance. This extra control is a Quaerens adaptation of II.4 and II.5. The three samples supply no uniform bound. Without events the original conditional two-grid check applies.

### Searching a step in integration order

P16c adapts II.5 Algorithm 5.4. The book warns that an endpoint sign test can miss two crossings. Even an odd number of crossings can give the wrong first event. The search traverses subintervals of θ from zero towards one. Signed h places this order in the correct direction for both forward and reverse time.

For an equality with residual g, P16c computes interval values for g(t+hθ,Y(θ)) and, where possible, its derivative with respect to θ. Horner evaluation bounds each coordinate and its derivative on the current cell. The chain rule propagates the time derivative h and these coordinate derivatives through the original expression using the arithmetic of Math chapter 321b. A range excluding zero discards a cell. On a monotone cell endpoint signs suffice. Otherwise the search bisects and visits the earlier half first. A cell whose expression domain is unresolved also needs subdivision. The interval calculation applies to the interpolating polynomial only. No enclosure of the true solution is inferred.

For a comparison with zero, a strictly positive integer power can be replaced by its base while preserving its zeros. The search can apply this identity inside products and numerators and collapse repeated identical factors. It preserves denominators and verifies domains. This reveals sign changes hidden by even multiplicity, for example in `(x²−0.0002)⁴=0`. At a possible extremum inside a cell narrower than 2⁻²⁴ times its upper normalized endpoint, P16c can also try the cell boundaries, a rational point from common continued-fraction quotients and the vertex of a three-point quadratic through the endpoint and midpoint residuals. A contact proposal needs an actual zero at a fresh Runge–Kutta sample. A small nonzero value cannot establish a contact. The structural transformations, subdivision strategy and rational proposals are implementation choices.

A candidate crossing must still bracket a zero after recomputing the stages from the trial origin to the ends of the candidate cell. The search then uses bisection with fresh stages, stopping at an exact sampled zero or a bracket width at most 2⁻⁴⁸ times the absolute elapsed time from the trial origin. A step at a sampled point must meet its embedded tolerance. An exact sampled zero means an exact reduction or a singleton zero interval. For a strict sign the midpoint of the residual interval is retained for a numerical decrease test. The final absolute residual must not exceed the initial absolute residual on the retained side, and it must drop to at most 2⁻¹⁶ times the larger original absolute endpoint residual. This helps detect poles. It cannot rule out every discontinuity. A failed trial can be shortened by the controller.

P16c allows at most 1,024 cells per surface in one trial and 192 levels of subdivision. An unresolved cell reaching relative width 2⁻⁴⁸ triggers a retry. The separate bisection of a sign bracket allows at most 256 iterations. These deterministic limits allow unresolved outcomes, including near repeated roots, poles and extremely early crossings.

The search compares the candidate durations for all equalities on the same trial. The earliest detected time wins. Equal estimated times use declaration order. At the selected point a fresh evaluation can also recognize an earlier-listed equality whose exact sampled zero coincides with the retained candidate. A list of multiple equalities produces a one-based event index when an event is detected. For a truncated step the solver recomputes the stages and the interior accuracy check before accepting it. There is no reset or continuation after the reported event.

Interpolation error, rounding, unresolved domains and finite work can still hide an event or lead to a spurious report. Tangencies without a usable factorization or exactly sampled zero can remain unresolved. When a physical statement needs a certified result, use a supported proof or enclosure question.

## Regression evidence

Run `physics/test_flow_rk` in the native test driver. The test enumerates every parent-before-child labelling through the declared orders, checking all 17 and 8 distinct rooted-tree conditions for orders five and four, respectively, and requiring a failed condition at each next order. The test also measures convergence on the exponential field in both directions with 4, 8 and 16 uniform steps. It checks 102 requests from `flow_rk` in `quaerens/tests/all.tex`, including a rotation, logistic flow, time and state dependent masses, variable initial times, event location, singular samples, composite inputs, irrational mass matrices, underflow, cancellation and guards with poles. Additional controls cover steep slopes near a square root, recovery from trial states beyond the domain, backward spans in mixed time units, simultaneous and competing events, invalid directions, unresolved guards and the event count limit. Further cases place poles near the initial state and competing events at times of order 10⁻³². A separate direct test checks the stationary filter on a nonconstant forcing that vanishes at every sampled stage. Two more cases combine such a forcing with a moving coordinate and compare its integral against 1/2. Forged affirmative certificates for simulated trajectories must be rejected.

The native `physics/test_flow_mixed` group checks 32 additional requests. These include mixed orders in alternating declaration order, mass matrices coupling different orders, SI conversion of initial rates, derivative events in both time directions, a state of size 32, an oversized state and malformed initial data. It also checks variable order in the generated document and two certificates for direct mixed-order requests. Simulations remain uncertified.

The `physics/test_flow_orders` group adds 52 requests. It exercises orders up to 32, alternating block sizes, coupled highest derivatives, nonlinear lower derivatives, a mass depending on acceleration, equivalent spellings, SI conversions, crossing order, missing and duplicate data and refusal in other physical questions. Two direct mixed-order requests produce certificates. The standalone checker rejects a forged affirmative answer for every simulation that produces an estimate.

The `physics/test_flow_dense` group verifies all continuous order conditions through order four, as well as equality of the endpoint weights. Perturbing the interior while preserving both endpoints must trigger rejection. The 32 integration requests include clusters down to the first instant of order 10⁻³⁰, four distinct crossings, trigonometric phase aliasing, repeated roots, endpoint competitors, simultaneous guards, variable masses, derivatives and network observations. Their certificate stream must remain empty.

The `physics/test_flow_refine` group checks 38 requests and a controlled fourth-grid sequence with a known limiting value. It covers dimensions in mixed-order states, large and small time scales, a subnormal rate, nonsmooth laws, ill-formed requests, missing scales, event and projection exclusions, and forged certificates. It checks that every offered global estimate is reported as numerical.

The `physics/test_flow_barriers` group checks 40 requests. Among them are squared masses, a coupled matrix with an even determinant zero, cancelled quotients, tangent poles, domain gaps, events before and after a barrier, backward steps, refinement and small regularizing offsets.

For a separate analytic comparison use new empty work directories outside the source tree.

```sh
python3 -I tools/fuzz/fuzz_flow_refine.py ./mathresearcher 2040 991177 "$(mktemp -d)"
python3 -I tools/fuzz/fuzz_flow_events.py ./mathresearcher 2040 908873 "$(mktemp -d)"
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 1024 76180 "$(mktemp -d)"
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 1024 267039 "$(mktemp -d)" --domains
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 2112 573331 "$(mktemp -d)" --directed
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 512 885328 "$(mktemp -d)" --events
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 2040 787611 "$(mktemp -d)" --mixed
python3 -I tools/fuzz/fuzz_flow_rk.py ./mathresearcher 2160 981218 "$(mktemp -d)" --orders
```

The default run covers eight families compared against analytic values or expected refusals. The `--domains` run adds eight families covering composite inputs, uncertain pivots, singular matrices, underflow and regular trajectories. The `--directed` run checks twelve more families in both directions with competing surfaces, double roots, moving parameters, domain recovery and expected refusals. The first three runs use absolute and relative tolerances of 2 × 10⁻⁷. The `--events` run compares pairs of very early crossings with the same relative tolerance and zero absolute tolerance, so errors at small times remain visible. The `--mixed` run adds twelve families with analytic solutions or expected refusals. It compares both the coordinates and their reported rates. The `--orders` run exercises twelve more families. The independent oracle evaluates every derivative of a finite polynomial directly or uses a known exponential solution at every order from 3 through 32. It also checks singularities and malformed data. Each run checks event status and an empty certificate file. The derivative-order seed shown here produced no discrepancies among 2,160 cases in a C11 development build.

The separate event oracle generates ten families. It chooses the roots of product surfaces before composing them, uses logarithms for the exponential field and known phase angles for fast oscillations, and checks the order of competing equalities. Other families include nonlinear contacts, two coupled rates and observations of higher derivatives. The comparisons use analytic values, independently of the continuous extension and the step controller.

The refinement oracle compares physical values and individual error estimates against analytic solutions computed with 80-digit decimal arithmetic. It checks the refinement counts, the SI units of states and errors, and refusals on constant, nonsmooth or malformed cases. For cases with an estimate it flags discrepancies beyond a factor of three after allowing for the displayed state rounding. This is a regression criterion, without any guarantee of that factor on another problem.
