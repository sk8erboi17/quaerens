# Exact local DAE reduction

A tangent query asks whether a continuously differentiable solution exists
on a neighborhood of a prescribed time and state. When the initial rates
are unique it asks for all of them. The real Physics entry point is
implemented in main.c P15 and P17. The standalone checker reads the
original equations and the answer again in checker.c 870 and 871.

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

## Tangent inputs and results

Use the explicit laws and initial data of a flat physical system. Supply
every initial coordinate exactly once and give a rational time with units
or zero. State variables may have different physical dimensions. Include
parameters as exact constants or as state variables with their own laws.
The equations may be coupled and rectangular. A residual may be rational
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
to NOT PROVED. A zero denominator gives UNSUPPORTED. Branch analysis
does not enumerate roots, follow a branch in time or perform the full
iterative constraint reduction available for tangent queries.

## Source and adaptation

Peter Kunkel and Volker Mehrmann, *Differential-Algebraic Equations.
Analysis and Numerical Solution*, second edition, 2024. Page numbers
refer to the printed pages.

| Book | Use in P17 and 871 |
| --- | --- |
| §4.1, Theorems 4.1.14 and 4.1.15, pp. 249–251 | The two directions of local reduction have separate hypotheses. Here each certificate step directly preserves local solutions through the fixed point. |
| §4.1, pp. 248–252, especially Example 4.1.18 | Branch analysis uses a local implicit function with a regular rate minor. A prescribed jet distinguishes nearby solutions from other velocity branches through the same state. |
| §4.2, Theorems 4.2.2 and 4.2.4, pp. 254 and 257 | Regular semi-explicit systems and hidden constraints motivate testing rate coefficients and the Jacobian of each differentiated constraint. |
| §4.2, Theorems 4.2.9 and 4.2.10, Example 4.2.11, pp. 264–265 | Index reduction by successive differentiation, including the velocity and acceleration constraints of (4.2.9) and (4.2.10). The implementation differentiates general residuals and checks each discarded level at the initial point. |
| §4.3, (4.3.8) and Theorem 4.3.2, pp. 270–271 | The reduced equations may contain free functions and identities. Here the triangular certificate establishes the dimension of the initial rate space constructively. |
| §6.2, (6.2.14), Theorem 6.2.4 and Remarks 6.2.5–6, pp. 392–393 | Consistency requires compatible derivative data. The implementation uses exact elimination for prescribed rational data. It does not implement the numerical Gauss–Newton initialization algorithm or infer a strangeness index from a pointwise rank. |

The polynomial divisibility and cycle checks are sufficient conditions
derived from the homogeneous equation above. These checks cover systems
for which the local triangular reduction succeeds. They do not assume the
general derivative-array rank hypotheses from the book without evidence.

## Reproduction

Run the test groups **physics/test_flow_dae** and
**checker/test_flow_dae_certificates**. The first includes all 51
items of the flow_dae block in quaerens/tests/all.tex and replays its
36 certified answers. The second runs with the checker alone and includes
forged pivots, missing derivative steps, poles and altered answers.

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
