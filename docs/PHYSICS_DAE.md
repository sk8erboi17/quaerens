# Exact DAE reduction and validated continuation

A tangent query asks whether a continuously differentiable solution exists
on a neighborhood of a prescribed time and state. When the initial rates
are unique it asks for all of them. An initialize query solves for
missing coordinates. A branch query checks supplied rates, including
laws nonlinear in those rates. Appending *enclose* to *initialize* or
*branch* requests an endpoint enclosure on a specified time interval.
The Physics entry point uses main.c P15, P17 and P18. The standalone
checker rereads the original equations and answer in checker.c 870–872.

## Example

~~~tex
\mathbf{system}\
\mathbf{variables}\ x,v,z \colon 1;\
\mathbf{laws}\ \dot{x}=v\,\mathrm{Hz}, \dot{v}=z\,\mathrm{Hz}, x=(t\,\mathrm{Hz})^{2};\
\mathbf{initially}\ x=0,v=0,z=2;\
\mathbf{tangent}\ t=0
~~~

The answer is *locally consistent, initial rates in SI = (0, 2, 0)*.
In coherent SI coordinates, differentiating the last equation and using
the first gives $2t=v$. Repeating gives $2=z$, and then $\dot z=0$.
Changing the initial value of $z$ to 3 leaves the original position and
velocity constraints true at zero but yields *inconsistent initial data*.
This is a certified answer to the consistency question.

## Mixed-order data

A direct *enclose* or *tangent* query can use different derivative
orders in the same system. For example, take a position in metres and
give an interval of initial speeds in centimetres per second.

```tex
\mathbf{system}\
\mathbf{variables}\ x \colon \mathrm{m};\
\mathbf{laws}\ \ddot{x}=2\,\mathrm{m/s^2};\
\mathbf{initially}\ x=100\,\mathrm{cm};\
\mathbf{box}\ x^{(1)}\in [0,100\,\mathrm{cm/s}];\
\mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{steps}\ 1
```

The final bounds are $x\in[2,3]$ in metres and $\dot{x}\in[2,3]$
in metres per second. These intervals include every starting speed
in the declared range. A direct enclosure also supports *cells* on
the expanded state.

For each declared coordinate $x$ let $d$ be its highest derivative
order in the written laws, using $d=1$ for an undifferentiated
coordinate. Supply the $d$ entries $x,\dot x,\dots,x^{(d-1)}$ once each.
Initial data in *tangent* must be point values. Mixed orders require
one equation per declared coordinate. The limit of 32 state entries
applies after expansion. Tangent and repeated reduction support up
to 15 expanded entries. The direct laws must be affine in their joint
highest derivatives. Only the standalone first-order formulation
supports the separate nonlinear *branch* query.

P15a uses the same coordinate blocks as [simulation](PHYSICS_RK.md#mixed-derivative-orders).
Write $z_j=x^{(j)}$ for $0\le j<d$. The transformed laws replace
$x^{(d)}$ by $\dot z_{d-1}$ and include $\dot z_j=z_{j+1}$ for
$0\le j<d-1$. An original trajectory with each $x$ of class $C^d$
provides a $C^1$ solution of this first-order system. Conversely, these
links imply successively that $z_0$ is $C^d$ and has the displayed
derivatives. This correspondence holds also for algebraic constraints
and coupled highest derivatives. It requires no numerical approximation.

For instance, in SI coordinates $\ddot x=y$ and $x=t^2$ require
$x(0)=\dot x(0)=0$ and $y(0)=2$. In the order $(x,\dot x,y)$ the
*tangent* rates are $(0,2,0)$. Setting $y(0)=3$ violates a hidden
constraint. A box $y(0)\in[2,3]$ cannot be certified for all initial
states. The same [reduction](#enclose-after-repeated-differentiation)
checks the hidden levels after the kinematic equations have been added.

The certificate retains the original source. Rule 870a derives the
orders and block indices independently. It checks the original laws,
both endpoints of every initial value and the transformed laws. Each
derivative divides the coordinate unit by one further second. The
first two derivatives have canonical labels `\dot{x}` and `\ddot{x}`,
even when written as `x^{(1)}` and `x^{(2)}`. The declaration order
of blocks and the increasing order of derivatives within each block
fix all endpoint labels and the meaning of each tangent component.
The checker replays the usual 871 or 872 proof on these reconstructed
nodes. A simulation remains ineligible for a certificate.

## Tangent inputs and results

Use the explicit laws and initial data of a flat physical system. Supply
every initial coordinate exactly once and give a rational time with units
or zero. State variables may have different physical dimensions. Include
parameters as exact constants or as state variables with their own laws.
The equations may be coupled. First-order systems may be rectangular. A residual may be rational
in time and state and must reduce to an affine polynomial in the joint
first derivatives after clearing regular denominators. Divisors must be
independent of the rates and nonzero at the point, even when cancellation
would hide a pole. Nonpositive powers require a regular base.

| Checked answer | Meaning |
| --- | --- |
| locally consistent, initial rates in SI = (…) | A unique local solution exists through the point. The tuple gives the exact rates in declaration order. |
| locally consistent, free rates = k | The allowable initial rate vectors form an affine space of dimension k. Each choice of the free rates occurs on a local solution. |
| inconsistent initial data | No local continuously differentiable solution passes through the specified point. |

All three use SOLVED only after independent verification. An unresolved
singular row, a failed replay or exhausted work yields NOT PROVED.
For instance $x\dot x=0$ at $x=0$ has a vanishing rate coefficient,
which alone settles neither existence nor the number of free rates.
Unsupported forms include nonlinear dependence on the rates and missing
initial coordinates. The current bounds are 15 states and 64
differentiations per law in the producer, subject to the polynomial,
memory and work budgets. Pivot order may affect whether a proof fits.
The method supplies neither a minimal index nor a trajectory over a
prescribed time span. It does not project incomplete or incompatible data
to nearby consistent data.

## Tangent certificate and justification

The physical-flow envelope carries the exact source and answer. Proof
steps refer to law and state numbers starting at one. P17 uses the
Quaerens Math rational and polynomial operations from the expression
engine. The checker uses its own reader, polynomials and partial
derivatives. It reduces each row only as needed for a step.

1. For a pivot step $i,j$, let $p$ be row $i$ and $a$ its coefficient
   of $\dot x_j$. Require $a(t_0,x_0)\ne0$. Eliminate that rate from
   another row $r$ with coefficient $b$ by forming $ar-bp$. Every such
   substitution is reversible near the initial point by continuity.
2. A derive step $i$ requires a rate-free residual $g$ with
   $g(t_0,x_0)=0$. Replace it by $Dg=g_t+\sum_j g_{x_j}\dot x_j$.
   The new equation implies that $g$ is constant along the curve. The
   checked initial value fixes this constant at zero. Substitution of
   known pivots may expose another algebraic constraint.
3. A preserve step $i$ checks the same initial conditions and tests
   whether the reduced derivative is divisible by $g$. Along a curve
   satisfying the pivots this implies $Dg=h g$ with continuous $h$,
   since all factors used to eliminate rates are locally nonzero. The
   homogeneous scalar equation preserves zero, so the row can be dropped.
4. A cycle step $i$ supplies a polynomial combination of earlier
   constraints from the same row. Each multiple gives a backward offset
   (zero for the current constraint), a rational coefficient and powers
   for the states and time. The checker verifies the sum against the
   reduced derivative. Along a curve satisfying the pivots each earlier
   derivative equals the next constraint divided by a nonvanishing
   elimination factor. The chain thus solves a homogeneous linear system
   with continuous coefficients and zero initial data. Uniqueness
   preserves all its constraints. The producer uses ordered division
   with at most 1,024 multiples per cycle. A nonzero remainder simply
   causes differentiation to continue.
5. An inconsistent step $i$ requires all remaining rate coefficients to
   vanish at the point and the constant term to be nonzero there.
6. The tangent step requires every remaining row to be a polynomial
   identity. Triangular back substitution yields a rational vector field
   on a neighborhood for each constant choice of free rates. Smoothness
   gives local existence and uniqueness for each choice. With no free
   rates the checker substitutes every reported number into every pivot
   equation. With free rates it checks their count from the distinct
   columns. Checking just the original residuals at the point would miss
   the hidden constraints in the example.

## Prescribed rates and nonlinear branches

A branch query supplies a complete first-order jet. It asks whether
a local solution can realize the stated time, coordinates and rates.
Here a law may be rational in the first derivatives, including joint
products, powers and denominators that are nonzero at the specified jet.
Give every derivative once with a rational value of the correct physical
dimension, in any order. Keep the point-valued initial state separate.

~~~tex
\mathbf{system}\
\mathbf{variables}\ x,y \colon 1;\
\mathbf{laws}\ y=x^{2}+t\,\mathrm{Hz}, \dot{x}^{2}=y\,\mathrm{Hz^2};\
\mathbf{initially}\ x=0,y=4;\
\mathbf{branch}\ t=4\,\mathrm{s};\
\mathbf{rates}\ \dot{y}=1\,\mathrm{Hz},\dot{x}=-2\,\mathrm{Hz}
~~~

At that time the algebraic equation requires a unit rate for $y$ in
SI coordinates. Both signs of $\dot x$ occur on regular branches.
Specifying the negative rate selects one. A zero rate for $y$ would
make this jet inconsistent even though the state admits solutions.

| Checked answer | Meaning |
| --- | --- |
| locally consistent prescribed rates, unique nearby branch | A unique local solution realizes the jet. Other initial rates at the same state can give other solutions. |
| locally consistent prescribed rates, free rates nearby = k | A local solution realizes the jet. At fixed time and state the admissible rate vectors near this one form a smooth graph of dimension k. |
| inconsistent prescribed rates | No local continuously differentiable solution realizes this jet. Other initial rates have not been tested. |

Both programs check all domains before clearing denominators. A
rate-independent numerator must vanish at the point. Its total derivative
then replaces it once, as in the tangent proof. A **mismatch i** proof
identifies a law whose original or required differentiated residual is
nonzero. A **regular** proof gives one distinct rate column per law, in
pivot order with indices starting at one. For a positive answer the
checker evaluates every residual and verifies the indicated square minor
of the reduced Jacobian with respect to the rates. The producer uses
polynomial coefficients and Horner evaluation for each derivative.
The checker differentiates symbolically and eliminates by scaled cross
products in the indicated order.

A nonzero minor of size $m$ for $m$ equations in $n$ rates lets the
implicit function theorem express the selected rates smoothly in terms
of time, state and $n-m$ remaining rates. Taking those remaining rates
constant at their prescribed values produces a smooth local vector field
and a solution through the jet. The same argument realizes each nearby
admissible rate. When $m=n$ the field is unique within the selected
neighborhood. Continuity keeps the solution in that neighborhood for
some positive time in each direction.

The method accepts up to 15 coordinates. A positive proof requires full
row rank after this one differentiation of algebraic laws. Redundant
equations, more laws than rates or a singular minor can therefore lead
to NOT PROVED. A zero denominator gives UNSUPPORTED. This standalone
query has local scope. It does not enumerate roots or perform the full
iterative constraint reduction available for tangent queries.

## Continue a prescribed branch

Append *enclose* to *rates* to request a continuation from exact
initial values and slopes. Use the same initial time in both sections.
Either time direction is allowed. The optional *steps* has the same
meaning as in a [direct enclosure](PHYSICS_BOX.md). Supply one equation
per coordinate. Here the equations may be rational in time, state and
first derivatives. State boxes and partial initial data are excluded.

~~~tex
\mathbf{system}\
\mathbf{variables}\ x,y \colon 1;\
\mathbf{laws}\ (\dot{x}\,\mathrm{s})^{2}=1,y=x^2;\
\mathbf{initially}\ y=1,x=1;\
\mathbf{branch}\ t=0;\
\mathbf{rates}\ \dot{x}=1\,\mathrm{Hz},\dot{y}=2\,\mathrm{Hz};\
\mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{steps}\ 1
~~~

The endpoint in SI is $x\in[2,2]$, $y\in[4,4]$, $\dot{x}\in[1,1]$,
$\dot{y}\in[4,4]$. The first two bounds concern the state, the last two
its rates. Changing both initial rates to their negatives would select
a different solution. Changing only one rate violates the derivative
of the algebraic constraint.

**Guarantee.** An accepted certificate establishes existence and
uniqueness among $C^2$ solutions with the prescribed initial state
and first derivatives on the entire requested span. The answer
encloses their final values and first derivatives in SI. It leaves
open the existence of solutions with other initial derivatives or
lower regularity.

**Construction.** P17g replaces a system $F(t,X,\dot X)=0$ of $m$
equations in $m$ coordinates by $2m$ equations in $Y=(X,V)$,

$$
\dot X-V=0,\qquad F(t,X,V)=0.
$$

A $C^2$ solution lifts to the $C^1$ curve $(X,\dot X)$. Conversely,
a $C^1$ curve satisfying these equations has $\dot X=V$ of class
$C^1$, so $X$ is $C^2$ and solves the original system. When a numerator
$G$ of a cleared equation has zero initial value, the
[reduction](#enclose-after-repeated-differentiation) can use

$$
G_t + G_X\dot X + G_V\dot V=0.
$$

P17g applies this rule again to any new rate-free constraints after
elimination. It checks each such constraint at the initial point.
The search prefers lower degrees in $V$ when choosing a constraint
to differentiate. Within a pivot row it prefers a constant nonzero
coefficient to avoid introducing an artificial singularity. For
example, in SI coordinates $V_x^2=y$ together
with $x=t+t^2/2$ gives $V_x=1+t$ directly. Differentiating the latter
first gives a constant pivot for $\dot V_x$. This avoids dividing by
$2V_x$ when $t=-1$. In contrast, the single law $V_x^2=(1+t)^2$ gives
no such independent equation. A crossing at $t=-1$ leaves the latter
problem unresolved by this regularity test.

**Replay.** In a version 1 *physical-flow* certificate, *lift* precedes
the *pivot* and *derive* instructions ending in *tangent*. Rows $1$
through $m$ express $\dot X=V$ in declaration order. Rows $m+1$ through
$2m$ follow the input equations in their written order. Columns of the
rate matrix correspond to $\dot X$ and then $\dot V$. The checker in
871d constructs the augmented system again from the exact source.
It requires all $2m$ pivots and checks the initial residuals. Every
*taylor* partition, *tube* and *solve* record then undergoes the
ordinary [interval checks](PHYSICS_BOX.md) of 872 in the augmented
coordinates. The original denominators, including those containing
first derivatives, are evaluated with $V$ ranging over the second
half of each tube. This remains necessary even for cancelled factors.
On each tube the invertible reduced rate matrix makes the eliminations
reversible. Recovering a differentiated constraint uses its initial
value and zero derivative as in P17f. The verified solution of the
smooth augmented field therefore projects to a solution of the source.
Any competing $C^2$ solution with the same initial data would lift to
the same field locally and coincide by uniqueness on successive tubes.
The checker compares all $2m$ bounds and their labels against the answer.

**Limits.** The polynomial representation needs $4m+1$ columns for
the augmented state, its rates and time. This allows up to seven
original coordinates. The method uses sufficient conditions and one
chosen reduction. Singular or redundant rows, loss of a pivot within
a tube, a possible pole, excessive enclosure growth or exhausted work
can all produce *NOT PROVED*. This verdict gives no nonexistence claim.
A local *branch* result alone cannot certify an interval.

## Determine missing initial coordinates

An *initialize* query fixes a rational time and any subset of the
coordinates, including the empty set. Omit the *initially* section if
there are no supplied values. As in *tangent*, the laws are rational
and affine in the rates after clearing denominators. Each admissible
state must lie on a local continuously differentiable solution.

~~~tex
\mathbf{system}\
\mathbf{variables}\ x,v,z \colon 1;\
\mathbf{laws}\ \dot{x}=v\,\mathrm{Hz}, \dot{v}=z\,\mathrm{Hz}, x=(t\,\mathrm{Hz})^{3};\
\mathbf{initialize}\ t=2\,\mathrm{s}
~~~

The answer is *unique initial state in SI = (8, 12, 12)*. The position
law implies $v=3t^2$ and $z=6t$ in SI. Supplying $z=13$ makes the
initial conditions incompatible even though the original position law
contains no $z$. With only the law $x^2+y^2=25$ and the supplied
coordinate $x=3$, both $(3,4)$ and $(3,-4)$ admit local solutions.

| Checked answer | Meaning |
| --- | --- |
| unique initial state in SI = (…) | Every admissible state has precisely these coordinates and a local solution exists there. Its rates may have free components. |
| multiple initial states in SI, examples = (…), (…) | At least two distinct states with the specified data admit local solutions. The tuple pair need not enumerate all possibilities. |
| incompatible initial conditions | No admissible initial state meets all the data. |

### Necessary conditions and existence

P17e builds a list of polynomials $H$ that must vanish at every
admissible starting point. The first is $t-t_0$, followed by the
prescribed coordinate differences $x_j-a_j$ in declaration order. The
remaining generators come from the laws. An *eliminate* step removes
a rate by forming $ar-bp$ as in a tangent reduction. This implication
remains valid when $a$ vanishes because it uses no division. A
*constraint* step saves a rate-free consequence $g$ and replaces its
row with $Dg$. Only laws valid along a whole solution are differentiated.
A prescribed value at one instant gives no derivative condition.
Each step states the row to use. Elimination also states the rate
column. The checker reconstructs each consequence independently.

Quaerens Math computes a Gröbner basis and tracks polynomial cofactors.
The certificate uses only identities involving the original generators.
A *multiple* record names a generator by its one-based index and gives
a rational coefficient followed by exponents in declaration order, then
the time exponent. A *closed* record ends the sum. The checker expands
the products and tests the resulting polynomial directly.

* For *unique*, a *fixed* record for every missing coordinate proves
  $x_j-v_j=\sum_i q_i H_i$. These identities exclude every other
  real state. A separate *witness* restarts the local tangent check at
  the resulting tuple, including every initial denominator and every
  original law. Existence requires the regular reduction to finish.
* For *excluded*, the same identities force a single candidate and
  the pointwise reduction must establish a contradiction there.
* For *empty*, a combination of the generators is strictly positive.
  A positive constant suffices. More generally the checker allows
  nonnegative even monomials and bounds a linear term together with
  its pure square using $a x^2+b x\ge -b^2/(4a)$ for $a>0$. The
  remaining constant margin must be strictly positive.
* For multiple states the answer supplies two rational tuples.
  Each must match every supplied coordinate and pass a fresh local
  check. The checker also verifies that the two tuples differ.

The search allows at most 64 rounds of differentiation and 128
generators including the given data. A zero polynomial remainder
against the dynamic constraints stops a redundant derivative chain.
For undetermined coordinates the engine tries up to 32 rational
proposals from the normal forms, using exact linear or quadratic
corrections where possible. Failed proposals cannot certify uniqueness
or nonexistence. Even a single valid witness does not suffice in the
absence of the required identities. Irrational coordinates, repeated
roots, singular reductions and exhausted budgets can leave the question
open. For instance $x^2=2$ and $x^2=0$ both stay open for an unspecified
$x$ with no other laws. The initial data are never adjusted.

## Enclose the trajectory from the completed state

~~~tex
\mathbf{system}\
\mathbf{variables}\ x,y \colon 1;\
\mathbf{laws}\ \dot{x}=1\,\mathrm{Hz}, y=2x+3;\
\mathbf{initially}\ y=3;\
\mathbf{initialize}\ t=0;\
\mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}
~~~

The result is
`unique initial state in SI = (0, 3), endpoint in SI = x \in [1,1], y \in [5,5]`.
The initial relation forces $x=0$. Along the solution the rates in SI
are $1$ and $2$. Both coordinates refer to the same declared system.

Supply only point values, including the case of no supplied coordinates.
The time in the initialization must equal the first time in the enclosure
after exact unit conversion. The span and optional step count follow
the ordinary enclosure syntax.

The two checks have different hypotheses.

1. P17e and 871b use the fixed data and the starting time as in the
   initialization above. The only admissible first result for the
   composed query is a unique state with a valid local witness.
2. [P18 and 872](PHYSICS_BOX.md) require a square system for the
   trajectory, with a regular rate matrix on the validated tubes.
   They verify each time step starting from the exact rational state.
   Each reported endpoint interval must include the resulting bound.

The single *physical-flow* certificate binds the original source to
the initial tuple and the endpoint box in declaration order. After
checking the identities and local witness, the checker reads an
*enclose* record and uses the verified tuple for both ends of each
initial coordinate interval. The proof carries no second initial tuple.
The usual Taylor records must follow and cover the entire span.
The local consistency argument follows Kunkel and Mehrmann §6.2.
The interval argument and its references are those of P18.

A completed state can still fail the interval check. For example, a pole
inside the requested interval prevents a certificate even if the laws
are smooth near the initial state. The composed request then stays
*NOT PROVED*. Use *initialize* alone to ask just for the state.

## Enclose after repeated differentiation

~~~tex
\mathbf{system}\
\mathbf{variables}\ x\colon \mathrm{m},v\colon \mathrm{m/s};\
\mathbf{laws}\ \dot{x}=v,x=2\,\mathrm{m}+3 t^{2}\,\mathrm{m/s^2};\
\mathbf{initialize}\ t=0;\
\mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}
~~~

In coherent SI coordinates, differentiating $x-2-3t^2=0$ gives
$\dot x-6t=0$. Substitution of $\dot x=v$ exposes $v-6t=0$.
Its derivative supplies $\dot v=6$. The initial state is $(2,0)$ and
the endpoint is enclosed by $x\in[5,5]$, $v\in[6,6]$. Altering the
initial velocity would invalidate the second constraint, even if the
position and the new rate equations remained consistent.

The same reduction is available to a direct *enclose* query with point
or interval data. It works in either time direction. If the first
differentiation fails to yield a verified regular rate matrix on the
initial box, P17f tries the following sufficient test. It is restricted
to square rational systems affine in the first derivatives, with up to
15 coordinates. A divisor must be free of derivatives. The original
domain restrictions still apply after any cancellation.

1. Clear the denominators and reduce the rows by the *pivot* and
   *derive* operations of P17. The producer uses the lower corner to
   choose a possible pivot order. Whenever a rate-free residual $g$
   is to be replaced by $Dg$, substitute the initial time and every
   singleton coordinate into $g$. Its remaining polynomial must be
   identically zero. This proves the discarded condition for every
   allowed initial state, including all hidden levels.
2. Keep the $n$ pivot rows in order. With rate columns in pivot order,
   their coefficient matrix is upper triangular. The diagonal entries
   are exactly the coefficients $a$ used when replacing $r$ by $ar-bp$
   with pivot row $p$. At every step [P18 and 872](PHYSICS_BOX.md)
   verify invertibility on the entire proposed tube. Thus every such
   coefficient is nonzero there. They also evaluate the original
   expressions to check their domains throughout the tube. Setting
   the rates to zero for this domain test is valid because no divisor
   depends on them.
3. Solve the interval Taylor recurrence for the reduced polynomial
   rows. The strict inclusion and Taylor remainder checks are the same
   as for an ordinary implicit enclosure. To recover the original
   equations, reverse the row operations along the verified solution.
   Cross multiplication is reversible by step 2. At a differentiation
   step $Dg=0$ preserves the known zero value from step 1 throughout
   the connected time interval. The converse follows by differentiating
   identities along any original solution. Only rate-free residuals
   are differentiated, so this direction requires a continuously
   differentiable curve.

The optional *reduce* record precedes *taylor*. It contains the pivot
and differentiation instructions ending with *tangent*. The checker
reconstructs the polynomial rows independently and requires all $n$
pivots. Each *solve* record then refers to those rows in pivot order.
It verifies the displayed bounds from the original source, including
the original denominators, the verified initial conditions and every
tube. The displayed intervals enclose the exact constrained solution.
Arbitrary points of a printed interval box need not satisfy the
algebraic identities.

The search can stop at the differentiation limit, on excessive
polynomial growth or when no single pivot choice can be verified
throughout all tubes. An unresolved reduction or interval check gives
*NOT PROVED*. No minimal index or general regularity classification
is inferred.

## Source and adaptation

Peter Kunkel and Volker Mehrmann, *Differential-Algebraic Equations.
Analysis and Numerical Solution*, second edition, 2024. Page numbers
refer to the printed pages.

| Book | Use in P17 and 871 |
| --- | --- |
| §4.1, Theorems 4.1.14 and 4.1.15, pp. 249–251 | The two directions of local reduction have separate hypotheses. Here each certificate step directly preserves local solutions through the fixed point. |
| §4.1, pp. 248–252, especially Example 4.1.18 | Branch analysis uses a local implicit function with a regular rate minor. A prescribed jet distinguishes nearby solutions from other velocity branches through the same state. |
| §4.1, Theorems 4.1.14–15 and Remarks 4.1.16–17, pp. 249–252 | P17g and 871d adapt the two-way reconstruction and the restriction to one initial branch. The augmented state and full-span interval checks are specific to this implementation. |
| §4.2, Theorems 4.2.2 and 4.2.4, pp. 254 and 257 | Regular semi-explicit systems and hidden constraints motivate testing rate coefficients and the Jacobian of each differentiated constraint. |
| §4.2, Theorems 4.2.9 and 4.2.10, Example 4.2.11, pp. 264–265 | Index reduction by successive differentiation, including the velocity and acceleration constraints of (4.2.9) and (4.2.10). P17f differentiates general residuals and checks each discarded level on the entire initial box. |
| §4.3, (4.3.8) and Theorem 4.3.2, pp. 270–271 | The reduced equations may contain free functions and identities. Here the triangular certificate establishes the dimension of the initial rate space constructively. |
| §8.1, Example 8.1.1 and (8.1.1)–(8.1.2), pp. 471–472 | The position and velocity formulation of a constrained second-order system motivates the repeated kinematic links in P15a and 870a. The induction to arbitrary supported orders and separate unit and enclosure checks are adaptations. |
| Chapter 6, p. 383 | The warning about losing constraints during numerical integration motivates the separate equivalence proof. The combination with interval tubes is an adaptation in P17f and P18. |
| §6.2, (6.2.14), Theorem 6.2.4 and Remarks 6.2.5–6, pp. 392–393 | Consistency requires compatible derivative data. Page 393 discusses preserving selected components. P17e keeps them fixed, derives necessary polynomial identities with Quaerens Math and verifies existence separately. It does not implement the numerical Gauss–Newton initialization algorithm or infer a strangeness index from a pointwise rank. |

The polynomial divisibility and cycle checks are sufficient conditions
derived from the homogeneous equation above. These checks cover systems
for which the local triangular reduction succeeds. They do not assume the
general derivative-array rank hypotheses from the book without evidence.

## Reproduction

Run the test groups **physics/test_flow_dae** and
**checker/test_flow_dae_certificates**. The first includes all 228
items of the flow_dae block in quaerens/tests/all.tex and replays its
133 certified answers. The second runs with the checker alone and includes
forged pivots, missing derivative steps, poles, altered answers, invalid
cofactors, nonpositive margins and repeated witnesses.

~~~sh
python3 -I tools/fuzz/fuzz_physical_dae.py ./mathresearcher ./checker 3600 231778 "$work"
~~~

Set the work directory outside the repository. This seed gave 1,796
consistent systems and 1,804 inconsistent systems. The independent oracle
used exact rational expressions for a time-dependent graph with mixed
equations, a polynomial derivative chain and constrained motion with a
multiplier. It permuted laws, sides and state declarations. All 3,600
answers matched and replayed. The standalone checker rejected 3,600
altered sources and 3,600 altered answers.

~~~sh
python3 -I tools/fuzz/fuzz_physical_dae.py ./mathresearcher ./checker 1200 231779 "$work/cycles" --cycles
~~~

This second run used chains of two to six coordinates with a prescribed
linear first coordinate and a polynomial feedback equation at the end.
The known solution fixes every remaining coordinate to zero. All 629
consistent instances closed a cycle and all 571 incompatible points
were detected. All proofs replayed and all 2,400 mutations were rejected.

~~~sh
python3 -I tools/fuzz/fuzz_physical_dae.py ./mathresearcher ./checker 2400 231781 "$work/branches" --branches
~~~

The branch oracle used independent square and cube roots of two linear
combinations, a time-dependent graph with a rational rate law, a free
product constraint and triangular power systems. Of 2,400 jets, 909
selected a unique nearby branch, 299 had nearby free rates and 1,192
were incompatible. Every answer matched and replayed. The standalone
checker rejected all 4,800 source and answer mutations.

~~~sh
python3 -I tools/fuzz/fuzz_physical_dae.py ./mathresearcher ./checker 5000 241772 "$work/initialize" --initialize
~~~

The initialization oracle withholds coordinates of time-dependent
graphs, polynomial chains, constrained motion and feedback cycles.
It also generates translated quadratics with either two explicit roots
or a strictly positive minimum. All 2,005 unique states, 498 pairs and
2,497 incompatible systems matched. The checker accepted the 5,000
original certificates and rejected 5,000 altered sources, 5,000 altered
answers and 5,000 altered proofs. The cycle tests
exposed unnecessary differentiation when a derivative was a sum of
multiples of earlier constraints. Two such cases are permanent tests.

~~~sh
python3 -I tools/fuzz/fuzz_physical_dae.py ./mathresearcher ./checker 3000 267182 "$work/compose" --compose
~~~

This oracle evaluates both ends of five families of curves directly
from their formulas. It covers time-dependent nonlinear graphs,
algebraic systems, coupled rates, mixed units and missing differential
coordinates. All 3,000 initial tuples and endpoint enclosures matched
and replayed. The checker rejected 15,000 separate changes to starting
times, initial coordinates, endpoint intervals, witnesses and Taylor
step counts.

~~~sh
python3 -I tools/fuzz/fuzz_physical_reduction.py ./mathresearcher ./checker 3000 273091 "$work/reduction"
~~~

The reduction oracle checks derivative chains of two through five
coordinates, a nonlinear graph, implicit linear combinations, a varying
mass and geometric constraints with a multiplier. It evaluates exact
rational endpoint formulas and uses pairs of consecutive alternating
partial sums to bound circular motion. The signs of the time steps,
coordinate order, equation order and sides vary. Every one of the
3,000 results included the independent bounds and replayed. The checker
rejected all 15,000 separate changes to hidden data, original divisors,
endpoint answers, derivative steps and pivot steps.

~~~sh
python3 -I tools/fuzz/fuzz_physical_branch.py ./mathresearcher ./checker 2400 284102 "$work/continued"
python3 -I tools/fuzz/fuzz_physical_branch.py ./mathresearcher ./checker 800 284120 "$work/continued2"
~~~

The continuation oracle checks signed roots, time-dependent slopes,
algebraic graphs, hidden velocities, coupled rate combinations, rate
denominators, parabolic solutions and varying mass. Its references
are rational formulas or rational bounds on the exponential and
logarithm series. All 3,200 certificates replayed and the checker
rejected all 22,400 independent changes to rates, divisors,
endpoint rates, labels, derivative steps, pivot steps and the *lift*
record. Two valid single-step answers exceeded the test's width target
of 0.1 in SI. Both refined to widths below 0.00001 in four steps.
A separate set of 800 spans included colliding roots, a disappearing
real root and poles in time or velocity. All remained *NOT PROVED*
without certificates.

~~~sh
python3 -I tools/fuzz/fuzz_physical_jet.py ./mathresearcher ./checker 2400 298152 "$work/jet"
~~~

The mixed-order oracle compares finite polynomial derivatives,
intervals of starting rates, implicitly coupled derivatives, geometric
constraints with multipliers, nonlinear velocity laws and blocks up
to order 32. The references use exact rational formulas or bounded
series. All 2,400 endpoint answers included the independent values and
replayed. The checker rejected all 12,000 changes to initial units,
orders, derivative endpoints, labels and integration step counts.
The native *physics/test_flow_mixed* and *physics/test_flow_orders*
groups also verify their two exact answers each and require all
numerical estimates to remain uncertified.
