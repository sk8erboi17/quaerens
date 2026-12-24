# Certified interval results for physical systems

Chapter P18 of `main.c` handles three queries. Chapter 872 of the standalone
checker checks each result from the source formula, the printed answer and
a short proof. Both use the `physical-flow` certificate format. A `SOLVED`
answer gives closed intervals in SI units, in variable declaration order,
or an empty set for a verified absence of equilibria.
Each interval includes the effects of uncertain input, rounding and any
Taylor remainder. An unsuccessful proof leaves the query `NOT PROVED`.
Ill-formed input can instead be `UNSUPPORTED`.

## Meaning and input

```tex
\mathbf{system}\ \mathbf{variables}\ x \colon \mathrm{m}, v \colon \mathrm{m/s};
\ \mathbf{laws}\ \dot{v}=0,v=\dot{x};
\ \mathbf{initially}\ x=100\,\mathrm{cm};
\ \mathbf{box}\ v \in [-2\,\mathrm{m/s},3\,\mathrm{m/s}];
\ \mathbf{enclose}\ 0 \le t \le 2\,\mathrm{s}\ \mathbf{steps}\ 8
```

For each exact initial vector in the Cartesian product of the specified
intervals there is a unique solution throughout the time window. Its
**final state** belongs to the answer, here
`x \in [-3,7], v \in [-2,3]`. The individual step boxes in the certificate
cover the intermediate trajectory. Without `until`, this answer gives no event or safety verdict. The radius of any printed component interval bounds the absolute
error of using its midpoint as an estimate for that component.

For `a \le t \le b` use $a<b$. For `a \ge t \ge b` use $a>b$.
The data refer to the first written time $a$. The answer encloses
the state at $b$. For example, integrating the following system from
$t=2$ to $t=-1$ gives $y(t)=t^2$ and $x(t)=(t^3-8)/3$ in SI units.
The final box encloses $(-3,1)$. The initial constraint must hold at
$t=2$, so substituting $y=1$ for the initial $y=4$ fails.

```tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=y\,\mathrm{Hz},y=(t\,\mathrm{Hz})^2;
\ \mathbf{initially}\ x=0,y=4;
\ \mathbf{enclose}\ 2\,\mathrm{s}\ge t\ge -1\,\mathrm{s}\ \mathbf{steps}\ 3
```

Specify as many laws as states. They may give each first derivative
explicitly, couple several derivatives with variable coefficients or
constrain the coordinates algebraically. Constant uncertain parameters
can be additional states with zero derivatives.
The same field evaluator treats coupled systems, nonlinear coefficients,
time-dependent inputs and products or quotients of these quantities.
All input endpoints are dimension-checked rational expressions. The field
can use integers as powers, square roots, exponential, natural logarithm,
sine, cosine, tangent and pi. Every denominator must exclude zero on the
box used for evaluation. This includes cosine in a tangent and the base in
a nonpositive power. Logarithms and square roots require strictly positive
arguments. These conservative checks ensure smoothness in a neighborhood
of each closed box. In particular, the nonunique square-root flow starting
at zero in Example 10.2 (p. 152) cannot get this certificate.

```tex
\mathbf{system}\ \mathbf{variables}\ v\colon \mathrm{m/s};
\ \mathbf{laws}\ (2\,\mathrm{kg}+t\,\mathrm{kg/s})\dot{v}=2\,\mathrm{N};
\ \mathbf{initially}\ v=0;
\ \mathbf{enclose}\ 0\le t\le 2\,\mathrm{s}\ \mathbf{steps}\ 8
```

Here the coefficient of the derivative changes throughout each step.
The exact final velocity in SI units is $2\log 2$. With eight steps
the enclosure is `v \in [1.386284977102257,1.386296802663781]`.

```tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz},x^2+y^2=1;
\ \mathbf{initially}\ x=0,y=1;
\ \mathbf{enclose}\ 0\le t\le 0.5\,\mathrm{s}\ \mathbf{steps}\ 8
```

The constraint defines a branch through $(0,1)$ with final value
$(1/2,\sqrt{3}/2)$. Extending the horizon to one second reaches
$y=0$, where the differentiated constraint and the differential
equation give linearly dependent rows of the rate matrix. The shorter horizon succeeds and the
longer one remains open. Initial values must be supplied for **all**
coordinates and satisfy every algebraic law simultaneously.

```tex
\mathbf{system}\ \mathbf{variables}\ x \colon 1;
\ \mathbf{laws}\ x^2=2;
\ \mathbf{box}\ x \in [1,2];
\ \mathbf{equilibrium}
```

For a scalar autonomous law the answer encloses the **unique zero in the
specified interval**. The residual is the field of an explicit derivative
equation or the difference of the two sides of an algebraic equation.
In this example the answer is
`x \in [1.414213562373095,1.414213562373096]`.
There is no assertion of uniqueness beyond the specified interval or of
stability. A box containing two roots cannot get this certificate.

For two or more variables the same query accepts a square system of
autonomous equations. Each explicit derivative is set to zero. Purely
algebraic equations contribute residuals in their original row order.
These two kinds of equations can be combined. Each derivative target
can appear at most once. The result encloses the unique joint zero in
the original search box.

```tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ x^2+y^2=1,x=y^2;
\ \mathbf{box}\ x\in[0.5,0.8],y\in[0.6,0.9];
\ \mathbf{equilibrium}
```

This is the system and initial box of Example 8.4, pp. 117–118.
The two variables are coupled. The positive coordinates satisfy
$x^2+x=1$ and $y^2=x$, which also provide independent checks.

## Uncertain trajectories

The initial box can include several states and parameters. The program
automatically tries to track differences from the initial midpoint in
small explicit systems. This helps when repeatedly enclosing the states
independently would introduce combinations that no trajectory can reach.

```tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=y\,\mathrm{Hz},\dot{y}=-x\,\mathrm{Hz};
\ \mathbf{initially}\ y=0;
\ \mathbf{box}\ x\in[-1,1];
\ \mathbf{enclose}\ 0\le t\le 8\,\mathrm{s}\ \mathbf{steps}\ 64
```

At time eight, $(x,y)=x_0(\cos 8,-\sin 8)$. Both components depend
on the same unknown $x_0$. With 64 signed Taylor steps the previous
direct calculation gave a radius of 1490.482261 for $x$ and 1490.481905
for $y$ (rounded up). Including the transported differences gives
`x \in [-0.145500033811852,0.145500033811852]` and
`y \in [-0.98935824662662,0.98935824662662]`.

For a direct `enclose` question, optional `\mathbf{cells}\ L` follows
the optional step count. It requests exactly $1\le L\le64$ closed cells
covering the initial box. More than one cell needs a nonzero initial
width. This option also works with implicit rates. The component network
and the questions that construct an initial state or a local branch use
their own syntax.

```tex
\mathbf{system}\ \mathbf{variables}\ x\colon 1;
\ \mathbf{laws}\ \dot{x}=-x^2\,\mathrm{Hz};
\ \mathbf{box}\ x\in[1,2];
\ \mathbf{enclose}\ 0\le t\le 4\,\mathrm{s}\ \mathbf{steps}\ 32\ \mathbf{cells}\ 8
```

Here the exact final range is $[1/5,2/9]$ by $x(t)=x_0/(1+tx_0)$
with $t$ in seconds. On the full initial box the original direct method
failed to certify this span. The transport method alone gives
`[0.117737491264041,0.310828369166511]`. With eight cells it gives
`[0.198904866704057,0.223354044688539]`. Both results received
independent checks. More cells can increase cost and need not improve
every bound.

## First event

A direct first-order `enclose` question can end with
`\mathbf{until}\ A=B`. Write one equality in state coordinates and
time, with compatible dimensions on both sides. Position it after
the optional `steps` and `cells` counts. It applies to explicit fields,
regular implicit rates and supported algebraic constraints. The
question asks about **every** admissible initial state. Each trajectory
can reach the equality at a different time.

```tex
\mathbf{system}\ \mathbf{variables}\ x\colon 1;
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz};
\ \mathbf{box}\ x\in[0,1];
\ \mathbf{enclose}\ 0\le t\le 2\,\mathrm{s}\ \mathbf{steps}\ 8\
\mathbf{cells}\ 4\ \mathbf{until}\ x=1.5
```

The result is `t \in [0.5,1.5], x \in [1.5,1.5]`. In SI units the
trajectory is $x(t)=x_0+t$, with first event at $1.5-x_0$. The time
interval comes first in seconds, then the state intervals in declaration
order. Decimal bounds are outward and always printed in increasing order.

```tex
\mathbf{system}\ \mathbf{variables}\ x\colon 1;
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz};
\ \mathbf{box}\ x\in[4,4];
\ \mathbf{enclose}\ 4\,\mathrm{s}\ge t\ge 0\
\mathbf{steps}\ 8\ \mathbf{until}\ (x-1)(x-3)=0
```

The first zero while integrating backward gives `t \in [3,3], x \in [3,3]`.
Starting instead from $x(0)=0$ toward $t=4$ gives the first zero at 1.
The initial and final instants both count. The result asserts existence
up to the first event, with no promise of continuation to the requested
horizon. For $\dot x=x^2$ in SI units, $x(0)=1$ reaches $x=3/2$ at
$t=1/3$. An event enclosure can succeed on a search horizon ending at
$t=2$ even though the solution has a pole at $t=1$.

The proof below requires an initial identity or a verified monotone
crossing. Tangencies away from the initial instant, overlapping signs,
a possible pole, or a family in which some initial states never reach
the equality can leave the question `NOT PROVED`. Such a result gives
no guarantee that an event is absent. Lists of alternative guards are
available for numerical `simulate` only. No sample or numerical
crossing estimate enters this certificate.

## Complete isolation

Use `\mathbf{isolate}` to ask for **every** equilibrium in the original
closed search box. The input laws and coordinate data follow the same
rules as `\mathbf{equilibrium}`. The latter keeps its single-root contract.

```tex
\mathbf{system}\ \mathbf{variables}\ x\colon 1;
\ \mathbf{laws}\ x^2(x^2-1)=0;
\ \mathbf{box}\ x\in[-2,2];
\ \mathbf{isolate}
```

The result is `(x \in [-1,-1]) \lor (x \in [0,0]) \lor (x \in [1,1])`.
The root at zero lies on a subdivision boundary and has multiplicity two.
It occurs once in the answer. Each printed box contains exactly one
equilibrium from the search domain, and every equilibrium in that
domain belongs to a printed box. Membership in an enclosure alone does
not assert that a point is a zero. The statement concerns only equilibria
in the original domain, even if decimal rounding enlarges an enclosure
beyond an endpoint.

```tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ x+y=3,x-y=3;
\ \mathbf{box}\ x\in[-2,2],y\in[-2,2];
\ \mathbf{isolate}
```

Here the answer is `\varnothing`. Each law can hold separately in the
box. Their joint solution $(3,0)$ lies outside it. A disjoint Krawczyk
image proves exclusion.

## Method and source

Page references are to the printed pages of Moore, Kearfott and Cloud,
*Introduction to Interval Analysis* (2009).

| Source | Application |
| --- | --- |
| §2.3, pp. 10–14, §3.2, Definition 3.1, p. 22, §5.4, (5.24), pp. 45–47 | Interval operations, directed rounding, inclusion for rational expressions |
| §6.2, pp. 53–56 | Subdivision of the initial set or a derivative domain |
| §6.4, (6.25), pp. 68–69, §7.1, (7.2), p. 85, §9.2, (9.13), p. 133 | Differences between solutions, row norm and inclusion for ordered integrals |
| §7.4, Theorem 7.1, pp. 89–91 | Full rank and solution bounds for all coefficient matrices in an interval matrix by direct interval elimination |
| §6.4, (6.25), pp. 68–69 | Mean value exclusion for any residual row, including when the Jacobian is singular |
| §8.1, Theorem 8.1, (8.7)–(8.8), p. 106 | Scalar interval Newton contraction |
| §§7.1, 7.4, pp. 85, 91, §8.2, Theorem 8.2, (8.13)–(8.15), pp. 116–118 | Preconditioned Jacobian, Krawczyk inclusion and contraction on a box |
| §8.3, (8.19)–(8.20), pp. 121–123 | Inclusion and exclusion of roots in a cell |
| §9.3, (9.18), (9.20)–(9.21), pp. 135–141 | Scaled derivatives and a finite Taylor expansion with an interval remainder |
| §§10.1–10.2, Theorem 10.1 and Example 10.3, pp. 149–155 | Integral enclosure on a time interval, Taylor bounds and restarting from an enclosure |
| §11.2.1, Algorithm 11.1, pp. 159–161 | Subdivision along a widest coordinate, adapted from optimization to complete root isolation |

P18 reuses the outward-rounded dyadic intervals and Taylor coefficients
of Quaerens Math chapter 61. The independent computation uses the
checker's chapter 40. They use 96 and 144 bits of precision respectively.
Input bounds are rounded outward from exact rationals. A printed endpoint
is the floor or ceiling of the computed dyadic bound on a grid of
$10^{-15}$ SI units. The checker reads decimal endpoints as exact
rationals and checks the inclusions, including coordinate names and order.
No floating-point simulation is an input to these proofs.

### Validated time steps

For $N$ steps from $a$ to $b$ let $h=(b-a)/N$ be the signed increment.
A step starts at $t_j=a+jh$ with box $Y$. Put
$H=[\min(0,h),\max(0,h)]$ and $T=t_j+H$. The engine searches for a
box $B$ satisfying

$$Y + H F(T,B) \subset \operatorname{int}(B).$$

Here $F$ encloses the exact vector field. This strict interior test is an
adaptation of the integral argument in §10.2. For $h<0$, apply the
same argument with elapsed time $s=t_j-t$ and field $-f(t_j-s,y)$.
The resulting displacement lies in $[h,0] F(T,B)$. The smooth field gives local
existence and uniqueness. At any first contact with the boundary the
integral equation places the state strictly inside the box. Boundedness
of the field on the compact tube gives a limit at any earlier finite end
of the solution. That limit is still inside the box, so local existence
extends the solution. The proof uses smoothness for uniqueness and
requires no inference of uniqueness from a self-map alone.

For each component, let $y_k$ denote its derivative of order $k$ divided
by $k!$. The degree $k-1$ coefficient of $f(t,y(t))$ equals $k y_k$.
The implementation evaluates the field using all the states through
degree $k-1$ to compute degree $k$. It bounds $y_0$ through $y_4$ at
the start and $y_5$ over the whole tube. Taylor's formula then gives

$$Y_{\rm next} = B \cap
   \left(\sum_{k=0}^4 Y_k h^k + Y_5(T,B) h^5\right).$$

Both enclosures contain every endpoint, so their intersection does too.
The full result becomes the next start box. Taylor coefficients always
use derivatives with respect to the original time $t$. Both programs
evaluate the polynomial by Horner's rule with the outward enclosure of
the **signed** $h$ at each order. In particular the fifth-order remainder
has factor $h^5$ in both explicit and implicit systems. The checker
derives the direction and each starting time from the source independently.
The certificate lists tubes in the order of traversal from $a$ to $b$.

The line `taylor N` precedes exactly $N$ lines beginning with `tube`.
Each line provides two signed mantissa and exponent pairs per state in
declaration order. A pair $(m,e)$ encodes $m\,2^e$. The checker validates
each strict inclusion, then derives the Taylor bounds independently.
The requested step count is a minimum. The engine starts with that count
(default 8) and can double it up to five times, with an absolute maximum
of 4096. The checker validates binary refinement of any explicit count.
Inflating candidate tubes and selecting a partition are search heuristics.

### Transport of initial differences

The following construction applies the book's interval mean value,
matrix norm and integral rules to the wrapping problem discussed on
p. 155. The finite matrix expansion, bounds and certificate are specific
to this implementation.

Take any two solutions $u,v$ in the same validated tube $B$ of an
explicit smooth field $f$. Normalize time by $t=t_j+hs$, $0\le s\le1$,
including backward steps. Convexity puts the whole segment from $v$ to
$u$ inside $B$. Integrating the derivative along this segment gives

$$
z'=A(s)z,\qquad z=u-v,\qquad
A(s)=h\int_0^1 f_x(t,v+\theta z)\,d\theta \in D=hJ(T,B).
$$

The prime here means differentiation in $s$. The checker obtains every
column of $J(T,B)$ by seeding one state derivative and freezing the time
derivative. It requires the maximum row sum of entry magnitudes of $D$
to be at most five. For the integral equation
$z(s)=z(0)+\int_0^s A(r)z(r)\,dr$, repeated substitution produces
ordered products $A(s_1)\cdots A(s_k)$ with
$1\ge s_1\ge\cdots\ge s_k\ge0$. The simplex has volume $1/k!$.
The remainder containing $z(s_k)$ tends to zero because its maximum
norm is bounded by $5^k\max_s\|z(s)\|_\infty/k!$.

Compute interval matrices $P_0=I$ and $P_k=D P_{k-1}/k$ for
$k=1,\ldots,10$. Every ordered product lies in the corresponding
interval product, so its integral belongs to $P_k$. The program adds
these intervals separately. Terms of different orders need not share
a common matrix factor. This is important when the field varies with
time and the matrices do not commute.

For order $10+j$, bound the leftmost ten factors by $10!P_{10}$
and the remaining product in maximum row norm by $5^j$. Each entry
in row $i$ of the tail after order ten therefore has absolute value
at most

$$
\left(\sum_r \operatorname{mag}(P_{10,ir})\right)
\sum_{j\ge1}\frac{10!\,5^j}{(10+j)!}
\le \left(\sum_r\operatorname{mag}(P_{10,ir})\right)
\sum_{j\ge1}(5/11)^j.
$$

Here $\operatorname{mag}$ is the largest absolute endpoint. The last
series sums to $5/6$. Adding the full symmetric row bound to each entry
of $\sum_{k=0}^{10}P_k$ gives a matrix enclosure $P$ with
$z(1)\in Pz(0)$. This proof allows each factor to vary independently
over the same interval matrix.

Let $C$ enclose the trajectory from the exact initial midpoint $m$,
let $\Delta=X_0-m$ and initialize $G=I$. For each step the
`transport N` proof supplies the usual `tube` and a `base` line with
one dyadic pair per coordinate for a reference point $p$. The same
strict tube test must hold for $p$ separately. Evaluate the endpoint
$\Phi(p)$ by Taylor with the full tube remainder, or use $p$ exactly
when every component of $f(T,p)$ is identically zero by interval
evaluation. With $Y$ the direct Taylor endpoint enclosure, update

$$
C^+=(\Phi(p)+P(C-p))\cap Y,\qquad
G^+=PG,\qquad Y^+=Y\cap(C^++G^+\Delta).
$$

The first pair of solutions starts from the actual current centre
and the supplied reference point. The second pair starts from any
admissible initial state and its original midpoint. The corresponding
real matrices can differ. The enclosure $P$ holds for both pairs.
Keeping $C-p$ includes all reference error. Keeping the full product
$G$ retains the dependence on the original data across steps. A failed
transport attempt can fall back to the direct proof.

### Cover of the initial data

The `partition L` proof must match the source. When $L>1$,
`split i` specifies a coordinate of positive width. Its exact rational
midpoint defines two closed children. The checker requires
$\lfloor L/2\rfloor$ leaves on the left and the remaining leaves on
the right. Every leaf supplies its own `taylor` or `transport` proof
for the entire time span and satisfies the same step count rule.
These checks imply complete coverage by induction. Shared faces are
included, so a pole on a splitting face cannot be skipped.

The engine prioritizes uncertain arguments of the laws. Within the
same priority it chooses a widest coordinate relative to the original
width of that coordinate. The checker accepts any valid split. It
combines the verified endpoints by the componentwise interval hull.
The result can include unattained combinations of final coordinates.
A single unverified leaf keeps the full question open.

### Proof of the first zero

The proof in P18f and 872f adapts the subdivision and mean value rules
of §§6.2 and 6.4, the single-coordinate Newton inclusion of §8.1,
(8.3)–(8.8) and Theorem 8.1 on pp. 105–106, Taylor's remainder
(9.21) in §9.3, and the step enclosures of §10.2. The event proof and
its four instructions are specific to this implementation.

For a signed step $h$ beginning at $a_j$, use increasing
$s\in[0,1]$ and $t=a_j+hs$. Let $g=A-B$ be the equality residual.
The usual `taylor N` or `transport N` header sets the grid over the
requested span. Each visited panel must verify the usual tube and
any implicit solve. It must also verify the domain of $g$ throughout
the tube. The complete prefix up to the accepted event is mandatory.
The event instruction follows `tube` and any `solve`. In a transport
proof the usual `base` follows that instruction only if integration
continues.

On a subinterval $S$ of the panel, the signed Taylor expression

$$
Y(S)= B\cap\left(\sum_{k=0}^4 Y_k(hS)^k + Y_5(T,B)(hS)^5\right)
$$

encloses all the states there, with $B$ the verified tube. The checker
reuses the full tube remainder, including on backward steps. Evaluating
$g$ with the first time jet of the entire tube encloses
$g_t+g_x\dot x$. Multiplying its sign by the sign of $h$ gives the
direction of change in $s$.

* `initial` is legal only on the first panel. All initial states must
  satisfy the equality exactly. A rational identity at fixed coordinates
  can establish this after the interval domain checks.
* `clear` excludes zero from the residual on the entire tube.
* `away` uses a strict derivative sign on the whole panel and the same
  strict residual sign at both endpoints. These two exclusions are
  legal only before the crossing window opens.
* `cross d final lo hi` opens or continues a window of consecutive
  panels. The sign $d$ is $1$ or $-1$. The first left endpoint must
  satisfy $dg\ge0$. Every panel of the window must have a strictly
  negative derivative of $dg$ in $s$, with the same $d$. A closing flag
  of 1 requires $dg\le0$ at the final right endpoint. By continuity and
  strict monotonicity every trajectory has exactly one zero in this
  window. The preceding exclusions prove it is the first.

The two integers `lo` and `hi` specify ordered fractions of the panel
on a grid of $2^{40}$ parts. If the lower fraction exceeds zero,
the checker verifies $dg\ge0$ there. If the upper fraction is below
one, it verifies $dg\le0$ there. Each actual zero on this panel must
lie between the two fractions. Bisection only proposes these fractions.
All signs are checked with the dense inclusion above. The grid limits
search resolution. It gives no independent accuracy guarantee.

To tighten the event box, use the known identity $g=0$. At fixed
values of the other coordinates, the mean value rule for coordinate
$j$ gives the inclusion

$$
X_j \gets X_j\cap\left(m-\frac{g(\ldots,m,\ldots)}{D_jg}\right)
$$

whenever the derivative interval excludes zero. For the time coordinate
the reference is $a_j$ and the derivative is the partial derivative
with the state fixed. A tighter time bound allows a second evaluation
of the signed Taylor expression. For state coordinates the reference
is the lower edge of the verified tube, with the partial derivative
evaluated on that entire tube. In both cases the derivative domain
contains the segment to the actual root coordinate.

Each leaf collects time and state bounds for every panel in its
crossing window. A partition collects the hull over all leaves. A
missing closing flag, omitted panel or unverified initial cell leaves
the request unproved. The checker reads the time enclosure and all
state entries back as exact decimals. Additional workspace is one
state jet per coordinate and $n+1$ intervals per leaf, reused between
leaves. A partition stores one additional interval for the time hull.

### Implicit laws and constraints

This extension combines the direct interval solve of §7.4 with the
scaled derivatives of §9.3 and the integration argument of §10.2.
The reduction below is specific to these proof rules. It requires no
general existence result for singular differential-algebraic systems.

For the differential laws, both readers verify from the expression tree
that the residual has the form $M(t,x)\dot x-b(t,x)$. Sums and differences
may combine several rate terms. At most one factor of a product may
depend on rates. A divisor, a nonlinear function argument or the base
of a power other than one must be free of rates. A row containing no
rates is an algebraic constraint $g_i(t,x)=0$.

First both programs verify $g(t_0,x)=0$ for every $x$ in the input box.
An interval evaluation equal to $[0,0]$ suffices. For rational expressions
in up to 15 coordinates, P17 and checker chapter 871 can also establish
the identity by substituting the initial time and all singleton coordinates
into the residual numerator and checking for the zero polynomial in the
remaining variables. For systems with 16 through 32 coordinates, an
exact rational evaluation at the initial time also suffices if each
coordinate occurring in the constraint is fixed. Other coordinates may
remain uncertain. This evaluation cannot use an endpoint as the value
of an uncertain coordinate. All routes require every original divisor
to be defined before cancellation.

Differentiating each constraint once gives a square system for the rates,

$$ A(t,x)\dot x =
 \begin{pmatrix}M(t,x)\\g_x(t,x)\end{pmatrix}\dot x
 =\begin{pmatrix}b(t,x)\\-g_t(t,x)\end{pmatrix}. $$

The rows can be interleaved in any order. Each column of $A$ is obtained
by differentiating the corresponding law with respect to a rate or a
coordinate, holding time fixed. At each step interval elimination must
succeed with every pivot separated from zero on $T\times B$. By Theorem
7.1, the system defines a unique vector field there, with an interval
bound obtained by triangular solves. Smoothness follows from smooth
coefficients and invertibility on the tube. Along a solution of this
field the total derivative of each constraint vanishes, so its initial
value is conserved. Conversely every differentiable solution of the
original laws solves this field. Thus the same strict interior test and
continuation argument apply. A purely algebraic system with invertible
$g_x$ selects the differentiable branch through the prescribed initial
point. Other isolated roots outside that branch may exist.

For the normalized Taylor coefficient $x_r$ with $r\ge1$, set $x_r=0$
temporarily and form the residual using known coefficients. For a
differential law use degree $r-1$ with velocity coefficients
$\dot x_j=(j+1)x_{j+1}$. Restoring $x_r$ adds $rM x_r$ to this residual.
For an algebraic law use degree $r$, where restoring $x_r$ adds $g_x x_r$.
Negate the known residuals and divide the differential rows by $r$.
Solving with $A$ then encloses $x_r$. This accounts for derivatives of
the mass matrix along a trajectory. The factors are reused within each
expansion. The remainder uses a separate expansion over the full tube.

If this rate matrix cannot be verified at the initial box, a square
rational system with at most 15 coordinates may also use
[repeated differentiation](PHYSICS_DAE.md#enclose-after-repeated-differentiation).
P17f and 871c check every hidden constraint on the full initial box.
The Taylor recurrence then uses the resulting triangular differential
equations. The original divisors must stay regular on each tube.

For implicit laws each `tube` line is immediately followed by
`solve p_1 ... p_n`, a permutation of the one-based law numbers.
After a `reduce` record, the numbers refer to the verified pivot rows
in their order of selection.
The engine selects a pivot order for the tube. Following the interval
elimination discussion in §§7.4 and 7.6, the local search prefers a row
that determines a single remaining rate. This avoids introducing
unnecessary dependencies in a triangular system when coordinate order
changes. Within either class the exponent of the distance from zero
breaks ties. The checker validates the permutation, independently factors the interval matrix in that
order by columns, and checks all coefficient solves on both the tube
and the starting box. An explicit field needs no `solve` lines.

### Scalar contraction

The engine bounds the derivative of the residual on the entire input
interval, subdividing uniformly up to 32 pieces if necessary. A strict
common derivative sign proves monotonicity. Opposite endpoint signs,
including exact endpoint zeros, establish existence. Up to 24 iterations
then contract the current interval $X$ using a midpoint $m$ and the
mean-value inclusion

$$X \gets X \cap (m-F(m)/F'(X)).$$

The proof line `newton sign pieces` gives the derivative sign and the
partition size. The checker covers the original interval with that many
pieces and independently verifies the strict sign on each. It intersects
the printed interval with the search interval and verifies a zero bracket
there. This checks the actual answer even if the engine's search changes.

### Vector contraction

The engine builds an interval Jacobian one column at a time by seeding a
first derivative in the selected coordinate. It proposes a real dyadic
matrix $C$ by pivoted elimination on the midpoint matrix. With $m$ in
the working box $X$, its interval Jacobian $J(X)$ and residual $f$,
the Krawczyk enclosure is

$$K(X)=m-Cf(m)+(I-CJ(X))(X-m).$$

The first line `krawczyk N` is followed by one `matrix` line per
row of $C$, each containing one exact dyadic mantissa and exponent pair
per column. The checker verifies two conditions on the full starting box.

1. The first Krawczyk image fits in the original rational search box,
   including when its endpoints required outward dyadic conversion.
2. Every row sum of upper bounds on absolute values in $I-CJ(X)$ is
   strictly below one.

By the componentwise mean-value theorem, $K(X)$ contains the image of
$g(x)=x-Cf(x)$. The first test gives a self-map. The second test makes
it a contraction in the maximum norm, so its fixed point exists and is
unique. The norm bound also forces $C$ to be nonsingular, since otherwise
$I-Cf'(m)$ would have eigenvalue one. Thus the fixed point is exactly
a zero of $f$. This argument adapts the norm criterion to rectangular
boxes and does not rely on the cube hypothesis of Theorem 8.3.

The engine uses eight images with the same $C$. The checker accepts
a count from 1 to 24 and recomputes each image column by column. Each
intersection with the preceding box preserves the zero. The printed
intervals must contain the final intersection. A failure to find a
contractive preconditioner leaves the question open.

### Cover and separation proof

The `isolate N` certificate describes a tree in prefix order. The search
visits the left child first and splits a widest coordinate. The checker
accepts any specified nondegenerate axis. For `split j` it computes the
rational midpoint of axis $j$ and requires **both** closed children.
The search uses no diameter threshold for accepting a leaf.

For a cell $X$, let $U$ extend each side by one width of its coordinate,
clipped to the original search box. Thus $X \subseteq U$. The checker
reconstructs the same enlargement. A zero in $U$ can lie across a split
from $X$. It still belongs to the domain, and uniqueness in $U$ covers
all of $X$.

* `free i` verifies that residual $i$ has a strict sign throughout $X$.
  `centered i` uses its mean value enclosure
  $f_i(m) + J_i(X)(X-m)$ at the midpoint. Both tests verify regularity
  of all laws on the cell.
* `outside` uses a Krawczyk matrix and iteration count on $U$. Any zero
  remains in each intersection because it is a fixed point of
  $x-Cf(x)$ for every matrix $C$. One empty intersection excludes
  all zeros. This case needs neither a nonsingular $C$ nor contraction.
* `root` certifies a unique zero on $U$ by the scalar or vector tests
  above and binds its enclosure to the next printed tuple.
* `inside i` requires that all of $X$ lie in a previously certified
  uniqueness region $U_i$. It introduces no new tuple.

The scalar alternative `contact side k` gives an exact zero $p$ in $U$.
The witness `side` selects a lower endpoint, midpoint or upper endpoint
of $U$ (0 through 2), of $X$ (3 through 5) or the nearest integer to
the midpoint of $X$ (6, ties upward). For $1\le k\le5$ the checker
verifies the vanishing derivatives of orders $1$ through $k-1$ at $p$
and a strict sign of the order-$k$ derivative throughout $U$. Taylor's
remainder in (9.21) then excludes another zero. Order zero is reserved
for a singleton $U$. An exact rational substitution at a point can
establish a zero after the interval checks have verified the domain.

The vector alternatives `corner` and `faces` retain the strict norm
bound on $U$ and supply another existence argument if $K(U)$ crosses
the boundary. For `corner`, `anchor` selects an endpoint or midpoint
in each coordinate and all residuals must vanish there. The `faces`
rule adapts the fixed point argument of §8.2, p. 116. Project
$x-Cf(x)$ coordinatewise onto $U$. This continuous self-map has a fixed
point. On each entire lower face the checker requires $(Cf)_i\le0$
and on each upper face $(Cf)_i\ge0$. At a fixed point on the lower
face of a nondegenerate coordinate, projection requires $(Cf)_i\ge0$,
so equality holds. The upper face is symmetric. Both signs apply for a
degenerate coordinate. Interior coordinates satisfy equality directly.
The strict norm bound ensures $C$ is invertible and proves uniqueness.
Every subsequent Krawczyk intersection preserves that zero.

Induction over the tree proves that every root is represented. Each
new printed box must be strictly separated from every earlier one on
at least one coordinate. Even touching after decimal rounding fails
this test. Thus two tuples cannot refer to the same zero. An answer
with $N=0$ requires the complete exclusion tree and `\varnothing`.
The checker rejects a missing child, a forward reference, an incorrect
count or any unused tuple.

## Limits and regression checks

The proof rules cover regular flows with up to 32 scalar states and
square equilibrium systems that pass the scalar, vector or exclusion
tests above. Nonlinear dependence on rates and uncertainty described by
correlations beyond a Cartesian product lie outside these flow rules.
The rank test is sufficient. A pivot interval containing zero can stop
the proof even for a regular system. Other failures can occur
due to dependency, wrapping, insufficiently sharp endpoint signs,
step limits, finite precision, representation limits or the work budget.
For example, the checker limits tube exponents to $[-4096,4096]$ and
decimal bounds to 35 digits. No assertion about a singularity follows
from a failed tube search.

The engine tries transport automatically for direct explicit fields
with uncertain data, up to 8 states and up to 256 steps per leaf.
Implicit or larger systems retain direct Taylor integration. Partition
depth is at most 6. The extra working storage is reused across leaves.
For $n$ states the engine uses $5n^2+3n$ additional intervals and $n$
Taylor jets. The checker uses $3n^2+5n$ additional intervals, $n$
jets and up to eight row magnitudes. Partitioning uses one additional
flow record and $n$ intervals for the hull. The certificate stores all
tubes, row permutations when needed and reference points on transport
steps. Certificate size grows with the sum of step counts across leaves.
Each transport step includes $O(n^3)$ interval matrix work and Jacobian
evaluation.

`physics/test_flow_event` covers signed time, multiple roots,
uncertainty across panels and initial cells, implicit and algebraic
laws, poles, tangencies and the signed fifth remainder.
`checker/test_flow_event_certificates` alters sign witnesses, skips
panels, changes bracket endpoints by one grid unit and attempts to
discard part of an uncertain family. The independent generator compares
first times and states with exact rational solution formulas.

```sh
python3 -I tools/fuzz/fuzz_flow_event.py "$PROGRAM" "$CHECKER" 1056 267517 "$WORK/event"
```

`physics/test_flow_transport` and
`checker/test_flow_transport_certificates` cover forward and backward
steps, a changing Jacobian, variable parameters, shared and interior
poles, misplaced references, an omitted child, false endpoint bounds,
and failure of the norm test. The component tests reject a `cells`
suffix in a version 4 network certificate. The independent generator
uses rational formulas or scalar series with a rational tail bound.
The optional final argument names a baseline program. That comparison
uses identical laws, data and step request and omits the new `cells`
option from the baseline input.

```sh
python3 -I tools/fuzz/fuzz_flow_transport.py "$PROGRAM" "$CHECKER" 1152 265589 "$WORK/transport" "$BASE"
```

Isolation allows at most 128 distinct roots, 4,095 tree nodes and
48 splits along any branch. Singular systems may resist contraction.
Exact scalar contacts require a candidate the search can find.
Continuous families of roots, unresolved poles or roots too close for
separated decimal output can leave the question open. A single unresolved
cell prevents publication of even a partial list.

`physics/test_flow_isolation` exercises the `flow_isolation` block
of `quaerens/tests/all.tex`, including boundary roots, repeated roots,
trigonometric laws, singular Jacobians and verified absence.
`checker/test_flow_isolation_certificates` also challenges the coverage
tree, face signs, Taylor orders, separation and correspondence between
answers and proofs. The independent generator compares the closed boxes
with a known set of exact rational roots and corrupts accepted proofs.

```sh
python3 -I tools/fuzz/fuzz_flow_isolation.py "$PROGRAM" "$CHECKER" 1152 195173 "$WORK/isolation"
```

`physics/test_flow_box` covers 119 queries in the `flow_box` block of
`quaerens/tests/all.tex`, including refinement, SI conversion, uncertain
data, a finite-time pole, an invalid root domain and dishonest answer
bindings. It also exercises variable mass matrices, geometric constraints
and consistent initial boxes, including a 32-coordinate system and a
constraint discrepancy of $10^{-60}$ below the working precision.
`checker/test_flow_box_certificates` tests 78 handcrafted certificates
including a tube touching the boundary, an omitted step, a singular
preconditioner, an image outside the original box, false row permutations,
interior poles, rank loss and inconsistent constraints. The backward tests
include a time-dependent law with only the fifth Taylor term nonzero at
the start, reversed tube order and a change of direction under the same
candidate tube.
The separate generative check compares exact rational extrema and root
brackets against the public CLI and changes each accepted certificate
twice. The backward family additionally reverses the comparisons while
keeping the endpoints fixed. Run it from the repository root with binaries and a work directory
outside the source tree.

```sh
python3 -I tools/fuzz/fuzz_flow_box.py "$PROGRAM" "$CHECKER" 1152 73249 "$WORK/scalar"
python3 -I tools/fuzz/fuzz_flow_box.py "$PROGRAM" "$CHECKER" 1152 83251 "$WORK/vector" vector
python3 -I tools/fuzz/fuzz_flow_box.py "$PROGRAM" "$CHECKER" 1152 94213 "$WORK/mass" mass
python3 -I tools/fuzz/fuzz_flow_box.py "$PROGRAM" "$CHECKER" 512 94241 "$WORK/wide" wide
python3 -I tools/fuzz/fuzz_flow_box.py "$PROGRAM" "$CHECKER" 1152 147197 "$WORK/backward" backward
```
