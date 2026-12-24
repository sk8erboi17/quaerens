# Hybrid safety and reachability in Quaerens Physics

P19 implements a fragment of differential dynamic logic. Chapter 873 checks
its proofs independently. Both take their model from the original Physics
source. A numerical trajectory supplies no premise for either proof rule.

## Programs and questions

For $r$ explicit vector fields $f_j$ in the state $x$ and time $t$,
evolution domains $Q_j$, guards $G_i$ and simultaneous resets $R_i$,
the program is

$$
\alpha = \left(\bigcup_{j=1}^{r}(x'=f_j(x,t),\ t'=1\ \&\ Q_j)\ \cup\ \bigcup_{i=1}^{m} (?G_i\,;\, x:=R_i(x,t))\right)^* .
$$

The `\mathbf{laws}` section supplies the first field. Write the initial
values, an optional `\mathbf{domain}` and then a `\mathbf{mode}` section
for each additional field, each with its own optional `\mathbf{domain}`.
All fields share the state and clock. Each field supplies a complete
list of rates. A continuous step can use any single field whose domain
holds for the entire step. A subsequent step can change fields at a
point common to both domains, without a jump or any change to the state.

Write one `\mathbf{reset}` for each alternative. An optional
`\mathbf{guard}` applies only to the reset immediately following it.
The number $m$ can be zero. At each iteration any enabled jump or
admissible solution segment of finite nonnegative duration may be chosen.
Overlapping guards and domains enable multiple choices without priority.
The selected domain must hold at both endpoints and everywhere
between them. A jump tests its guard in the old state and uses that same
state on every right-hand side. It preserves time and every unassigned
coordinate. Omitted domains and guards mean true. The guard never forces
a jump. A jump need not respect the domain. The empty execution always
exists, even when the initial point lies outside every domain.

The clock starts at zero. From the specified exact point the question
`\mathbf{invariant}` asks for $[\alpha]F$ and `\mathbf{reachable}` asks for
$\langle\alpha\rangle F$. Here $F$ conjoins the supplied comparisons.
A cut only strengthens an attempted safety proof. It neither restricts the
executions nor becomes a target for a counterexample.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y \colon 1;
\ \mathbf{laws}\ \dot{y}=x\,\mathrm{Hz},\dot{x}=1\,\mathrm{Hz};
\ \mathbf{initially}\ x=0,y=0;
\ \mathbf{cut}\ x \ge 0;
\ \mathbf{invariant}\ y \ge 0
~~~

First $x$ stays nonnegative because its rate is positive. Then $y$ stays
nonnegative because its rate has the sign of $x$. Replacing the cut with
$x>0$ leaves the proof open at the initial point.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x \colon \mathrm{m};
\ \mathbf{laws}\ \dot{x}=2\,\mathrm{m/s};
\ \mathbf{initially}\ x=0;
\ \mathbf{domain}\ x \le 3\,\mathrm{m};
\ \mathbf{guard}\ x=3\,\mathrm{m};
\ \mathbf{reset}\ x=-1\,\mathrm{m};
\ \mathbf{invariant}\ 0 \le x \le 3\,\mathrm{m}
~~~

After $3/2$ seconds the guard holds. The jump ends at $-1$ metre, so the
invariant is false. Changing the question to `\mathbf{reachable}\ x=-1\,\mathrm{m}`
makes the same execution a positive witness.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x \colon 1;
\ \mathbf{laws}\ \dot{x}=0;
\ \mathbf{initially}\ x=0;
\ \mathbf{guard}\ x=0;\ \mathbf{reset}\ x=1;
\ \mathbf{guard}\ x=0;\ \mathbf{reset}\ x=-1;
\ \mathbf{invariant}\ x\ge 0
~~~

Both guards hold initially. Choosing the second alternative violates
the invariant. A proof that treats the first applicable guard as a
priority rule would miss this execution.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,q \colon 1;
\ \mathbf{laws}\ \dot{x}=2\,\mathrm{Hz},\dot{q}=0;
\ \mathbf{initially}\ x=0,q=0;
\ \mathbf{domain}\ q=0,x\le 3;
\ \mathbf{mode}\ \dot{q}=0,\dot{x}=-1\,\mathrm{Hz};
\ \mathbf{domain}\ q=1,x\ge 0;
\ \mathbf{guard}\ q=0,x=3;\ \mathbf{reset}\ q=1;
\ \mathbf{guard}\ q=1,x=0;\ \mathbf{reset}\ q=0;
\ \mathbf{reachable}\ q=1,x=1,t=\frac{7}{2}\,\mathrm{s}
~~~

Here $q$ stores the location. Only a jump can change $q$, so the domains
permit a field change only after a reset. After $3/2$ seconds the first
jump switches the location to $1$. Two seconds under the second field
reach $x=1$ at global time $7/2$. Replacing the query with
`\mathbf{invariant}\ 0\le x\le 3,0\le q\le 1` gives a true safety claim.
The upper bound on $x$ follows from the first domain and the lower bound
from its positive rate. In the second mode the roles of the bounds reverse.
Both jumps preserve the bounds.

## Suggested executions

An optional suffix after the last comparison gives P19 a finite sequence
of choices to try. It works for reachability and for finding a violation
of an invariant.

~~~text
suffix := ; \mathbf{via}\ step {, step}
step   := \mathbf{move}(modeIndex, duration) | \mathbf{jump}(resetIndex)
~~~

Each index is a positive integer written in decimal digits. The first
field has index 1. Count resets separately from 1, in source order.
Write the index even when only one choice exists. A duration is a strictly
positive rational constant with time units. For example, `500\,\mathrm{ms}`
and `\frac{1}{2}\,\mathrm{s}` denote the same duration. A move advances
the clock by that duration from the current state.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=2\,\mathrm{Hz},\dot{y}=0;
\ \mathbf{initially}\ x=0,y=0;
\ \mathbf{domain}\ x\le 3;
\ \mathbf{guard}\ x=3;
\ \mathbf{reset}\ x=0,y=y+1;
\ \mathbf{reachable}\ x=1,y=4,t=\frac{13}{2}\,\mathrm{s};
\ \mathbf{via}\ \mathbf{move}(1,\frac{3}{2}\,\mathrm{s}),\mathbf{jump}(1),
\mathbf{move}(1,\frac{3}{2}\,\mathrm{s}),\mathbf{jump}(1),
\mathbf{move}(1,\frac{3}{2}\,\mathrm{s}),\mathbf{jump}(1),
\mathbf{move}(1,\frac{3}{2}\,\mathrm{s}),\mathbf{jump}(1),
\mathbf{move}(1,0.5\,\mathrm{s})
~~~

Each of the first four moves takes $x$ from zero to three. Every
subsequent jump returns $x$ to zero and adds one to $y$. The fifth
move ends at $x=1$ after a total of $13/2$ seconds. The question
`\mathbf{invariant}\ y<4` with the same suffix has a counterexample
at the same final point.

A suggested route supplies no assumption about the dynamics. The engine
still derives the polynomial solutions and checks each guard, reset,
domain and time. It tests the requested formula at the end of the entire
route. To select a shorter witness, give just that prefix. An inapplicable
route or a missed target leaves the trace attempt open. Omit the suffix
to use automatic witness search.

An invariant always concerns all finite executions. Its induction proof
still covers every field and every reset, even when the suggested route
never visits them. A well-formed route with a disabled jump cannot block
a valid induction proof. Both readers validate the complete syntax,
indices and units before considering either kind of proof.

## Rules and their source

References use printed pages in André Platzer, *Logical Foundations of
Cyber-Physical Systems* (2018). The restricted grammar, polynomial proof
search and certificate encodings are Quaerens adaptations.

| Reference | Application |
| --- | --- |
| Corollary 2.1, p. 55, Lemma 10.2, p. 304 and Lemma 10.4, p. 305 | The two coupled proof rules below are local consequences of uniqueness for a linear homogeneous system and a first-zero argument for inequalities along a given finite solution. |
| Lemma 7.3, p. 221, §§11.4–11.5, pp. 329–340 and Lemma 11.6, p. 349 | A strengthened conjunction needs the same proof at the start and at every branch. Choosing its extra comparisons and their order is local search. |
| Lemmas 12.2 and 12.3, pp. 379–380 | A scalar linear ghost with continuous coefficients exists over the entire given finite segment. The extension to a signed residual uses the product rule and differential induction. |
| Proposition 2.1, pp. 55–56 and Theorem 2.2, p. 54 | P19c uses closure under polynomial integration and termination for nilpotent linear dynamics. Dependency ordering and coefficient tests for coupled and nonlinear systems are local extensions. A proposed solution still has to satisfy the entire system. |
| Definitions 3.2 and 3.3, pp. 79–80, §4.4.2, p. 112 | P19a and 873 give tests, assignments, choice, composition, repetition, flows and the two modalities the semantics above. Simultaneous assignment is equivalent to saving the old values in fresh variables before the updates. |
| Exercise 3.18, pp. 91–92, especially parts 3–6 | The optional location encoding uses a state coordinate with zero rate and distinct rational values for locations. Guards restrict edges and resets update the location. Without a location coordinate the choices are unrestricted except for the stated guards and domains. |
| §5.3, Lemmas 5.1, 5.2, 5.5 and 5.6, pp. 144–153 | A universal proof covers every branch. Each reset uses only its own precondition and all right-hand sides read the old state. A witness identifies one enabled branch at each step. |
| Definitions 3.2(5–6) and 3.3, pp. 79–80, Lemmas 5.6–5.8, pp. 153–157 | The `via` extension uses relational composition and finite iteration. The last state of each transition supplies the initial state of the next. A witness for the negated safety predicate refutes the universal claim. The suggested sequence and its replay format are local adaptations. |
| §7.3.3, Lemma 7.3, p. 221 | P19b and `ck_dl_induction` prove the conjunction of all cuts and goals initially and preserve it across each branch. The conjunction entails the safety formula. |
| §10.3, pp. 295–307 | For every comparison $p\bowtie0$ compute the Lie derivative $L_fp=\partial_t p+\sum_i f_i\partial_{x_i}p$. The solver differentiates monomials by the product rule. The checker constructs each partial derivative separately. |
| §10.3, Lemma 10.4, p. 305 | On either side of a stationary point a quadratic has a derivative of fixed sign. The segment test uses the mean-value theorem to bound it by its values at the endpoints and any interior vertex. This rational procedure is a local adaptation. |
| §11.3, p. 327, §11.4, Lemma 11.3, pp. 331–336 | Weakening proves the comparison from the evolution domain. Differential induction proves nondecrease for lower bounds, nonincrease for upper bounds, and zero derivative for equality or disequality. Strict bounds use the strict initial comparison. |
| §11.8, Lemma 11.6, p. 349 | Differential cut adds a proved comparison to the evolution domain for later comparisons. A scalar step never assumes the comparison under proof for its own derivative obligation. The compact proof processes cuts before goals. The extended proof records the order explicitly. |
| §12.4, Lemma 12.2, p. 379 and §12.6, p. 386 | P19b finds a polynomial cofactor by exact division. Chapter 873 checks the product identity, which admits a fresh scalar linear differential ghost. |
| §21.5, Theorem 21.1, pp. 618–621 | P19c uses the sign intervals between roots to try interior points as well as boundaries. The implementation searches using the rational roots it found. It does not implement full virtual substitution or infer impossibility from missed witnesses. |
| §21.5, Figure 21.3 and the discussion on pp. 620–621 | The full-segment test accounts for every root and every region of constant sign. The higher-degree algorithm uses the existing rational Sturm procedures of Quaerens Math 291 and checker 12a. The book motivates the sign partition, while the multiplicity algorithms below are Quaerens adaptations. |
| Definition 3.3 and §4.4.2 | P19c proposes concrete paths. Chapter 873 checks every transition and the final point. A path proves reachability or refutes an invariant. |

For the ghost rule, if $L_fp=g p$, extend each continuous segment by a fresh
$z'=-g z$ with initial value $1$. The coefficient is continuous along the
entire finite segment. Thus $z=\exp(-\int g)$ exists there and stays
positive. The product $pz$ has zero derivative, so $p$ preserves its initial
sign, including zero. For example $x'=-x^3$ admits $p=x$ and $g=-x^2$ in
coherent units. The checker never needs to evaluate an exponential.
The ghost is local to this proof and cannot occur in the input model.

Each mode starts a separate proof with only its own domain. A cut
proved along one field still needs a proof along every other field.
The cofactor of a comparison may differ between fields. The common
invariant therefore survives any finite sequence of field changes.

For jumps the sign engine sees the guard and the entire pre-jump invariant.
It must derive every comparison after substitution of the reset. In
particular, no domain condition is available merely because it was needed
on a continuous segment. The engine reuses the rational polynomial
operations of chapter 91 and the P5 sign rules. Chapter 873 uses the
checker's own chapter 4 polynomials and chapter 848 sign reasoning.

## Proving several comparisons together

P19 first tries a proof in the order of the question. If that fails, it
can order the comparisons independently for each field. For a field with
$x'=1,\ y'=x$ it proves $x\ge 0$ before $y\ge 0$. For a second field
with $x'=y,\ y'=1$ it can use the reverse order. A scalar step uses
only its domain and comparisons proved earlier in the current field.
The checker counts each supplied cut and goal exactly once per field.
Every jump uses the entire conjunction in the old state and only the
guard of that jump.

### Derived comparisons

The solver can strengthen the conjunction with generated comparisons.
They apply to the real state and clock in coherent SI coordinates.
A proposed equality might arise from a Lie derivative that needs to
vanish. A proposed lower bound can come from the sign needed on that
derivative or on its remainder after polynomial division. A failed
reset obligation can suggest the preimage of a comparison under that
reset. These proposals may be stronger than necessary. The solver
checks the initial point and starts the proof again for the larger
conjunction, including every field and every reset. The checker receives
the extra polynomials explicitly and verifies the same obligations,
without needing the strategy that proposed them.

For example, the following query contains no user-supplied cut.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz},\dot{y}=x\,\mathrm{Hz};
\ \mathbf{initially}\ x=0,y=0;
\ \mathbf{invariant}\ y\ge 0
~~~

The derivative of the goal suggests $x\ge 0$. Its initial value and
positive derivative prove it. Once it is available as a differential
cut, it proves that $y$ cannot decrease. Adding a reset $x:=-1$ would
break the proposed cut. The solver must then look for another proof or
a genuine counterexample to the goal. The proof document shows the
generated comparisons in SI coordinates.

### Polynomial arithmetic under hypotheses

Write $H_i$ for the left side minus the right side of the $i$th
available comparison and put $H_0=1$. The solver looks for identities

$$
p=R+\sum_{i\colon H_i=0} a_i H_i+
       \sum_j c_j H_{u_j}H_{v_j} S_j^2.
$$

Coefficients $c_j$ are rational. Each $a_i$ and $S_j$ is a polynomial.
For example, the guard $x^2+y^2=25,\ x\ge0,\ y\ge0$ proves the reset
$z:=25-(x-y)^2$ preserves $z\ge0$, because its image is the sum of
$-(x^2+y^2-25)$ and $2xy$. A weak sign on either factor allows zero.
To obtain a strict bound one needs a strict margin from a summand or
the remainder. The product rule also handles a repeated factor whose
sign is unknown but whose value is known to be nonzero.

P19 uses Math chapter 91 to reduce polynomials modulo available
equalities and keep the multipliers. It completes small systems with a
Gröbner basis. For candidate products and squares it equates polynomial
coefficients and uses the exact rational simplex of chapter 651 to seek
nonnegative weights after orienting signs. A strict target requires
both a positive margin and a positive target weight. They can be
rescaled together to be at least one. After the search, P19 reconstructs
the identity. Chapter 873 only subtracts the supplied terms, checks
the factor signs and evaluates the sign of the resulting $R$ by its own
rules. It never trusts a claimed ideal membership or a simplex verdict.

For a continuous step this arithmetic can also prove the sign of
$L_fp-gp$. With the same fresh positive ghost as above, $(pz)' =
(L_fp-gp)z$. Thus $L_fp-gp\ge0$ preserves both $p\ge0$ and $p>0$
from their respective starting signs. Equality and disequality require
a zero remainder. The polynomial $p$ may participate in division to
find $g$. Its sign is unavailable as a premise for its own proof.

### Coupled equations and inequalities

A group of equality residuals $P$ starting at zero can be proved
together by demonstrating $L_fP=A P$ modulo already available
equalities. Along any admissible finite segment, the matrix $A$ is
continuous and bounded. The homogeneous linear system for $P$ is
Lipschitz in $P$ on the whole time interval. Uniqueness forces the
zero solution. Chapter 873 checks exact identities for this step.
It cannot conclude that a derivative vanishes merely by assuming the
equality under proof.

For inequalities orient each residual toward $P_i\ge0$. The solver
can also prove a group with

$$
L_fP_i=g_iP_i+\sum_j B_{ij}P_j+r_i,\qquad
B_{ij}\ge0,\quad r_i\ge0.
$$

The diagonal $g_i$ is unrestricted. A product in this proof may
reference at most one pending component. Its coefficient has to be
nonnegative after accounting for the orientations, using only
earlier facts. The checker excludes the entire pending group when
computing the sign of the remainder.

To see the result, fix a finite solution segment and choose $M$
larger than every $g_i+\sum_j B_{ij}$ on it. For each $\epsilon>0$
all $W_i=P_i+\epsilon\exp(Ms)$ start positive. At the first zero of
any $W_i$ all $W_j$ would be nonnegative and

$$
W_i'=\sum_j B_{ij}W_j+r_i+
\epsilon\exp(Ms)(M-g_i-\sum_j B_{ij})>0.
$$

A first zero from the left cannot have positive derivative. It
follows by letting $\epsilon$ decrease to zero that all $P_i\ge0$.
Now the scalar ghost proves strict positivity for each component
that started strictly positive. A zero-duration segment preserves
the starting state directly.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=(-x+y)\,\mathrm{Hz},\dot{y}=(x-y)\,\mathrm{Hz};
\ \mathbf{initially}\ x=3,y=1;
\ \mathbf{reset}\ x=y,y=x;
\ \mathbf{invariant}\ x>0,y>0
~~~

Here both diagonal coefficients are $-1$ and both off-diagonal
coefficients are $1$ in SI coordinates. The jump only swaps the
two positive values. Replacing the second rate by $-x$ would give
a negative off-diagonal entry. The checker cannot accept that row
as a proof of mutual positivity.


## Constructing polynomial moves

The elapsed time $s$ starts at zero on each move. The global clock starts
at its previous value $t_0$ and advances as $t_0+s$. Every rate whose
arguments have already been solved becomes a polynomial in $s$. For a
rate $\sum_k a_k s^k$ the corresponding coordinate is

$$
X(s)=X(0)+\sum_k\frac{a_k}{k+1}s^{k+1}.
$$

Repeating this operation in dependency order solves triangular fields
even when the declarations are in reverse order or the rates are nonlinear.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y,z\colon 1;
\ \mathbf{laws}\ \dot{z}=9x^{3}y\,\mathrm{Hz},\dot{y}=5x^{4}\,\mathrm{Hz},\dot{x}=1\,\mathrm{Hz};
\ \mathbf{initially}\ x=0,y=0,z=0;
\ \mathbf{reachable}\ z=19683
~~~

With time measured in seconds, the three coordinates are $s$, $s^5$
and $s^9$. The last equation of the query gives $s^9=19683$. The
positive root $s=3$ supplies the duration.

For remaining coupled equations the solver builds the coefficients
simultaneously. The coefficient of $s^k$ in a rate determines that of
$s^{k+1}$ in its coordinate. At every order the solver tests the whole
polynomial identity. A zero coefficient alone cannot establish that the
series ends.

When the remaining $u$ equations have the form $X'=A X+b(s)$ with
constant $A$ and polynomial forcing of degree at most $d$, the coefficient
recurrence is homogeneous above the forcing degree. The sequence then
follows powers of $A$ up to nonzero rational factors. The kernels of
those powers form an increasing chain of subspaces that stabilizes by
power $u$. If the solution terminates, degree $d+u$ suffices. This also
covers initial data for which the series terminates even though $A$
itself is not nilpotent. For nonlinear cycles the solver can continue
up to its exponent and work limits, with no assertion of termination.

## Checking the whole domain

After substituting the trajectory, each comparison becomes a sign
condition on a rational polynomial $p(s)$ over $[0,h]$. Tests at a finite
set of sample times can miss a single forbidden point or a narrow gap.
For example, with $x(s)=s$, the condition $(x^2-2)^2>0$ fails only at
$\sqrt 2$ in $[0,2]$. It passes at both endpoints and every rational
sample. The non-strict version holds on the whole segment.

A nonzero polynomial can be written as $p(s)=s^r q(s^k)$, with $r$ its
smallest exponent and $k$ the greatest common divisor of the remaining
exponent differences. For a single term the range bound already suffices.
The point $s=0$ is checked separately. For $s>0$ the factor $s^r$ is
positive, and $s^k$ covers $(0,h^k]$. The sign of $q(0)$ gives the sign
immediately after the start. Any root at the final point must be allowed
by the comparison. The solver and checker remove its factors before
counting interior roots.

* Strict inequalities and disequalities exclude all roots.
* For weak inequalities an interior root changes the sign exactly when
  its multiplicity is odd. The solver separates square-free factors by
  multiplicity with polynomial greatest common divisors and counts roots
  of the odd layers by Sturm's theorem.
* The checker instead counts distinct interior roots of $q$, then of
  $\gcd(q,q')$, and repeats on the successive greatest common divisors.
  Each step lowers every positive multiplicity by one. The alternating sum
  of root counts is the number of roots with odd multiplicity. This
  deterministic check needs no proposed isolating intervals.
* Equality over a positive duration requires the zero polynomial.

The domain check applies independently on each move, even for an
execution supplied with `via`. A valid final point cannot repair an
invalid segment.

## Algebraic times and symbolic resets

Suppose $x'=1$, $x(0)=0$ and the target is $x^2=2$. No rational
duration can reach the target. An exact polynomial solution still
determines a witness because $x(s)=s$ and $s^2-2$ has one positive
root in $(1,2)$. The same duration refutes the proposed invariant
$x^2\ne2$, even though every rational sample satisfies it.

~~~tex
\mathbf{system}\ \mathbf{variables}\ x,y\colon 1;
\ \mathbf{laws}\ \dot{x}=1\,\mathrm{Hz},\dot{y}=0;
\ \mathbf{initially}\ x=0,y=0;
\ \mathbf{guard}\ x^{2}=2;
\ \mathbf{reset}\ x=0,y=x;
\ \mathbf{reachable}\ y^{2}=2,y>0,x=0
~~~

Here the final move ends at the positive zero of $s^2-2$. The guard
holds there. Simultaneous assignment then gives $x=0,\ y=s$. All three
comparisons in the target hold at that same root. Replacing the guard
with $x^2>2$ would exclude the endpoint.

### How P19 finds a duration

P19 can follow a rational prefix with a polynomial move of unknown
duration $s>0$ and a finite sequence of resets. It substitutes the
solution into the evolution domain. It then applies each proposed
reset symbolically, preserving $s$ as the only indeterminate, and
records every guard in the state before its reset. Finally it
substitutes the resulting state into the whole target conjunction.

Platzer §21.5, Figure 21.3 and Note 85 on pp. 620–621 motivate the
partition into critical points and open intervals. Theorem 21.1 is for
quadratics. P19 extends the partition to bounded univariate polynomial
degrees with the existing Math chapter 291 Sturm operations. In
particular, a single goal polynomial may omit the only boundary
relevant to a different comparison.

The solver collects the nonconstant polynomials in all of these
comparisons. It removes powers of $s$, which are strictly positive
on this search interval. Zero time is considered separately by the
ordinary trace search. Taking the least common multiple of the
square-free parts preserves the union of the positive root sets,
including roots that occur with even multiplicity. A Cauchy bound
contains every positive root. Sturm counts partition this interval
into ordered rational brackets, each containing exactly one distinct
root and no roots at its endpoints. A split avoids all roots by
trying more distinct rational points than the degree of the product.

For each bracket $(a,b)$ the solver tests the root and a rational
point after it. The left endpoint of the first bracket also tests
the initial open interval. For instance, a target
$2<x^2<2+10^{-6}$ excludes both boundary roots but has a rational
witness between them. The solver sends an ordinary rational move
in that case. These representatives handle signs for one fixed
symbolic path. The path search itself remains incomplete.

### What the checker proves

Chapter 873c receives only the two rational endpoints $0<a<b$ and
the usual trajectory coefficients. It reconstructs the polynomials
from the source and computes the root counts separately with chapter
12a. A nonzero polynomial must be nonzero at both endpoints. It may
have zero or one distinct root inside. The first polynomial with a
root anchors the duration. Whenever another polynomial has a root,
its greatest common divisor with the anchor must have a root in the
bracket. The gcd then becomes the new anchor. At least one polynomial
must have a root. Thus all comparisons refer to a single real time
$h\in(a,b)$. This characterization permits both rational and irrational
algebraic times and does not infer irrationality.

The zero polynomial has sign zero throughout. A nonzero polynomial
with a root in the bracket has sign zero at $h$. All others have their
sign at $a$ by continuity. The checker processes every comparison,
even when one failed comparison is sufficient to refute a conjunction.
An invalid isolation interval cannot serve as a refutation.

For a domain condition the checker also establishes the comparison on
the whole interval $[0,a]$ by the rational segment test. No nonzero
domain polynomial can have a root in $(a,h)$, so the sign at $a$
continues up to $h$, where the comparison is tested again. A forbidden
point before $a$ or a strict boundary at $h$ therefore prevents the
move. No domain condition is imposed after a jump. Subsequent guards
and the final goal are evaluated on symbolic images at the same $h$.

## Certificate replay

The `physical-flow` envelope binds source and answer by their exact bytes.
An invariant proof has answer `true`. The compact payload starts with `loop`. For each field
the proof gives one line for each cut, then one for each goal, with
indices starting at one in each group. With several fields prefix
each group of cuts and goals by `mode j` in declaration order from
`mode 1` through `mode r`. A single field has no marker.
Each cut and goal names `weaken`, `induct` or `ghost`.
A ghost supplies a positive term count on the same line and that many
`term` lines, each with a rational coefficient and one exponent per
declared coordinate, followed by the time exponent. A rational is written
as an integer numerator and a positive integer denominator. A `reset`
line is required for a single alternative. With $m>1$ alternatives
the proof must supply `reset 1` through `reset m` in declaration
order, one line per branch. No such line is allowed for $m=0$.

~~~text
loop
cut 1 induct
goal 1 induct
~~~

A second safety payload starts with `induction n`. All indices are
one-based, except the literal factor index zero described below. An
`extra sign d` line followed by $d$ terms introduces each generated
comparison. The sign mask uses 1 for negative, 2 for zero and 4 for
positive. For instance, 6 means nonnegative. Claim indices refer
first to the supplied cuts, then to the goals and then to the extra
comparisons.

Each field starts with `mode j`, even for one field. Every claim
must occur once, in the order supplied by the proof.

* `weak i` precedes the sign proof for claim $i$.
* `flow i d` precedes the $d$ terms of its cofactor and then the
  sign proof for the derivative remainder. Zero terms mean $g=0$.
* `block k i1 ... ik` lists a group of equalities. Each row has an
  exact combination of equality multiples, with zero residual.
* `coupled k i1 ... ik` lists a group of inequalities. Each row
  starts with `row d`, followed by its cofactor and sign proof.

After all fields, each `reset j` has one sign proof per comparison
after substitution, in claim index order. No previous reset result
enters the next comparison.

The sign proof `sum m k` has $m$ entries `multiple i d`, each
followed by $d$ terms of $a_i$, and $k$ entries
`piece u v numerator denominator d` followed by $d$ terms of $S_j$.
For a piece, zero terms mean $S_j=1$. The factor indices $u,v$ name
the domain comparisons followed by earlier proved claims in proof
order. Within a group the members appear last in group order and
are subject to the group restrictions above. For resets the list is
the guard followed by every pre-jump claim in index order. Factor
index zero denotes the constant one.

The generated cut for the example $y\ge0$ above gives the payload

~~~text
induction 1
extra 6 1
term 1 1 1 0 0
mode 1
flow 2 0
sum 0 0
flow 1 0
sum 0 0
~~~


A witness starts with `trace`, contains a sequence of `jump`, `move`
or `rootmove` steps, and ends with `done`. A single alternative uses `jump`.
With several alternatives each jump needs its one-based index as in
`jump 2` for the third example. Its answer is `true` for reachability and
`false` for a safety counterexample. With several fields each continuous step
must immediately follow a `mode j` line naming its field. A move
supplies a degree and a
positive rational duration $h$. Each `axis` row gives the rational
coefficients of the elapsed-time powers $s^1,\dots,s^d$. The constant
term comes from the current point. Rows follow declaration order and the
clock comes last. For the second example the payload is

~~~text
trace
move 1 3 2
axis 2 1
axis 1 1
jump
done
~~~

For the fourth example the trace is

~~~text
trace
mode 1
move 1 3 2
axis 2 1
axis 0 1
axis 1 1
jump 1
mode 2
move 1 2 1
axis -1 1
axis 0 1
axis 1 1
done
~~~

The checker verifies $X'(s)=f_j(X(s),t(s))$ as a full polynomial identity
and $t'(s)=1$. It substitutes the trajectory in the selected domain. On
$[0,h]$ the range of a polynomial of degree at most two follows exactly
from the endpoints and any interior vertex. For higher degrees each
nonconstant term $c s^k$ lies between zero and $c h^k$. The sum of these
rational intervals and the constant term bounds the full range. If
that bound is inconclusive, the checker applies the exact sign procedure
above within its degree limits. The checker substitutes $h$ to get
the next point. A jump reevaluates the guard and all assignments. The
final test evaluates exactly the conjunction in the question.

An automatic trace may replace its last continuous step by
`rootmove degree a_num a_den b_num b_den`. Its two positive
rationals bound the isolated duration in seconds. It uses exactly
the same `axis` rows and mode marker rules as `move`. Only jumps
can follow. The guard and reset example above has the payload

~~~text
trace
rootmove 1 1 1 2 1
axis 1 1
axis 0 1
axis 1 1
jump
done
~~~

A route supplied with `via` has specified rational durations, so
`rootmove` is unavailable for its replay.

A `trace` certificate for a query with `via` uses the same rows as
an automatically discovered execution. Chapter 873 reads the suffix
independently. It requires the same number, order and kind of steps,
the same field or reset at each step, and an equal rational duration
in seconds for every move. For a single field or a single reset the
corresponding implicit certificate index is 1. Even an alternative
execution reaching the same target fails this comparison. A `loop`
or `induction` certificate verifies universal safety independently of any route.

## Limits and regression evidence

* The model needs 1–31 real state coordinates plus the clock, one explicit
  first-order equation per coordinate in each field and one rational
  initial value per coordinate.
  Expressions are polynomials with rational coefficients after conversion
  to coherent units. Every divisor must simplify to a nonzero constant.
  The program admits 1–32 fields and 0–32 discrete alternatives. The
  engine accepts at most 128 comparisons across all domains, guards,
  cuts and goals.
  Duplicate targets within a reset, a guard without a reset and cuts on
  a reachability query are unsupported.
* Automatic strengthening tries up to 12 extra comparisons within the
  shared limit of 128. It considers one sequence of failed premises,
  with proposals of degree at most 16 and up to 40 terms. The finite
  product search uses up to 192 columns and 96 distinct monomials.
  The solver completes a basis for two to five nonzero generators
  when each has up to eight terms and degree at most three. Otherwise
  it reduces by the monic generators in order. Limits on work, memory
  and polynomial representation can stop the attempt earlier. A
  different supplied cut can still yield a shorter proof.
* Automatic search tries the empty path and up to three polynomial solution
  segments of degree at most 100. Each segment may be preceded and
  followed by at most eight consecutive jumps. Breadth-first exploration
  keeps up to 128 distinct exact states per jump sequence search. The
  search increases the number of segments, with up to 1,536 duration
  trials and 32,768 discrete branch tests at each depth.
  Candidate durations include positive rational zeros of affine and
  quadratic target, guard or domain expressions along the flow, and
  binomials of higher degree when the required exact root is supported.
  The search tries the midpoints between consecutive known positive roots,
  half the first root and one second beyond the last, as well as powers of
  two from $2^{-8}$ to $2^8$. For instance, if $x'=1$ and $x(0)=0$,
  a switch requiring $11<x<12$ can occur at $23/2$ even though neither
  boundary permits it. The checker accepts arbitrary finite concatenations
  within its work, exponent and memory limits.
* For the last move the algebraic search tries up to 32 symbolic
  reset sequences per candidate field, including the empty sequence.
  It allows up to eight resets and up to 128 symbolic paths per
  continuous search depth. Each comparison after removing the
  initial power of elapsed time and the square-free union polynomial
  must fit degree 48. The isolation loop bounds subdivision work.
  Earlier moves still need rational durations.
* With `via` the solver processes the steps in order without the depth
  or branching limits of automatic search. It still needs exact polynomial
  curves and a verified domain on every move. Input, work and memory
  limits remain in force in both executables.
* The trajectory degree and intermediate substituted monomials must
  fit the exponent bound of 100. The solver can stop before combining
  terms that would cancel beyond that bound. The exact sign test accepts
  reduced polynomials of degree at most 48. A higher degree can still
  pass the initial range bound. Otherwise the proof remains open.
* Invariant proofs cover every finite execution. They imply neither
  termination nor existence for all future times. Failed induction, a
  false cut, missed witnesses and exhausted resources never imply a
  negative reachability result. This fragment has no general decision
  procedure for hybrid programs.
* `physics/test_flow_dl` and `checker/test_flow_dl_certificates` cover
  exact executions, polynomial conservation, ghost and cut conditions,
  mode switching with and without resets, domain and guard scope, quadratic
  extrema, cyclic polynomial trajectories, odd and even root multiplicities,
  simultaneous swaps, long suggested routes, incorrect durations,
  disabled jumps, open questions, forged proofs and
  exhausted budgets. The source group is `physical_hybrid` in
  `quaerens/tests/all.tex`.
* The independent oracles in `tools/fuzz/fuzz_physical_hybrid.py` use
  separable flows, guarded threshold crossings, rotations, uniform
  acceleration, finite counters, ordered integrals, repeated resets and
  quadratic crossings, finite transition graphs, overlapping guards,
  switched fields, open domains, long suggested routes, triangular
  fields, nilpotent systems, polynomial domains, nonlinear feedback,
  coupled preservation, strict guards, polynomial reset images and
  several modes requiring different cut orders.
  Seed 444121 gave 8,000 matching verdicts across 36 families, with
  6,698 proofs and 1,302 refutations. Of the 8,000 queries, 1,599
  included suggested routes. The checker accepted all 8,000 certificates.
  The 2,080 extended induction proofs included 746 generated comparisons,
  207 equality blocks and 378 coupled inequality blocks.
* The checker rejected 8,000 inverted answers, 4,075 invalid or missing
  mode indices, 714 altered routes and 650 curves changed between their
  original endpoints. It also rejected 5,604 mutations of induction
  proofs. Those changed initial facts or indices, dropped reset
  obligations, duplicated rows or changed coefficients in coupled
  identities.
* For 8,000 additional traces with quadratic domains, generated without
  the engine, the checker accepted 4,087 and rejected 3,913 as expected.
  An oracle evaluates a grid that includes both endpoints and every
  quadratic extremum. For 8,000 higher-degree domains the checker
  accepted 1,781 and rejected 6,219 as expected. The oracle constructs
  products of factors with known zeros in $x$ or $x^2$ for nonnegative
  $x$. It evaluates each boundary and one point between consecutive
  boundaries in that variable. This includes isolated irrational zeros
  in $x$ and avoids polynomial expansion and Sturm computations.

* The algebraic duration campaign uses positive roots of prime
  integers, monotone powers, translated states, ordered resets and
  narrow open intervals. Seed 444130 gave 2,956 proofs and 1,044
  exact refutations across 4,000 cases in eight families. The checker
  accepted all 4,000 certificates. Of these, 3,485 used an isolated
  root and 515 used a rational interior time. The checker rejected
  all 6,970 reversed or collapsed brackets. An independent generator
  used integer powers to classify 4,000 more certificates without
  invoking the solver. The checker accepted 1,189 and rejected
  2,811 as expected.

~~~sh
python3 -I tools/fuzz/fuzz_physical_hybrid.py ./mathresearcher ./checker 8000 444121 "$workdir"
python3 -I tools/fuzz/fuzz_physical_algebraic.py ./mathresearcher ./checker 4000 444130 "$workdir"
~~~
