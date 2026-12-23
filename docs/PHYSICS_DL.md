# Hybrid safety and reachability in Quaerens Physics

P19 implements a fragment of differential dynamic logic. Chapter 873 checks
its proofs independently. Both take their model from the original Physics
source. A numerical trajectory supplies no premise for either proof rule.

## Programs and questions

For an explicit vector field $f$ in the state $x$ and time $t$, an evolution
domain $Q$, guards $G_i$ and simultaneous resets $R_i$, the program is

$$
\alpha = ((x'=f(x,t),\ t'=1\ \&\ Q)\ \cup\ \bigcup_{i=1}^{m} (?G_i\,;\, x:=R_i(x,t)))^* .
$$

Write one `\mathbf{reset}` for each alternative. An optional
`\mathbf{guard}` applies only to the reset immediately following it.
The number $m$ can be zero. At each iteration any enabled jump or
admissible solution segment of finite nonnegative duration may be chosen.
Overlapping guards enable multiple choices without priority.
The domain must hold at both endpoints and everywhere
between them. A jump tests its guard in the old state and uses that same
state on every right-hand side. It preserves time and every unassigned
coordinate. Omitted domains and guards mean true. The guard never forces
a jump. A jump need not respect the domain. The empty execution always
exists, even when the initial point lies outside the domain.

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

## Rules and their source

References use printed pages in André Platzer, *Logical Foundations of
Cyber-Physical Systems* (2018). The restricted grammar, polynomial proof
search and certificate encodings are Quaerens adaptations.

| Reference | Application |
| --- | --- |
| Definitions 3.2 and 3.3, pp. 79–80, §4.4.2, p. 112 | P19a and 873 give tests, assignments, choice, composition, repetition, flows and the two modalities the semantics above. Simultaneous assignment is equivalent to saving the old values in fresh variables before the updates. |
| §5.3, Lemmas 5.1, 5.2, 5.5 and 5.6, pp. 144–153 | A universal proof covers every branch. Each reset uses only its own precondition and all right-hand sides read the old state. A witness identifies one enabled branch at each step. |
| §7.3.3, Lemma 7.3, p. 221 | P19b and `ck_dl_induction` prove the conjunction of all cuts and goals initially and preserve it across each branch. The conjunction entails the safety formula. |
| §10.3, pp. 295–307 | For every comparison $p\bowtie0$ compute the Lie derivative $L_fp=\partial_t p+\sum_i f_i\partial_{x_i}p$. The solver differentiates monomials by the product rule. The checker constructs each partial derivative separately. |
| §11.3, p. 327, §11.4, Lemma 11.3, pp. 331–336 | Weakening proves the comparison from the evolution domain. Differential induction proves nondecrease for lower bounds, nonincrease for upper bounds, and zero derivative for equality or disequality. Strict bounds use the strict initial comparison. |
| §11.8, Lemma 11.6, p. 349 | Differential cut adds a proved comparison to the evolution domain for later comparisons. The checker processes cuts first and goals second. It never assumes the comparison under proof for its own derivative obligation. |
| §12.4, Lemma 12.2, p. 379 and §12.6, p. 386 | P19b finds a polynomial cofactor by exact division. Chapter 873 checks the product identity, which admits a fresh scalar linear differential ghost. |
| Definition 3.3 and §4.4.2 | P19c proposes concrete paths. Chapter 873 checks every transition and the final point. A path proves reachability or refutes an invariant. |

For the ghost rule, if $L_fp=g p$, extend each continuous segment by a fresh
$z'=-g z$ with initial value $1$. The coefficient is continuous along the
entire finite segment. Thus $z=\exp(-\int g)$ exists there and stays
positive. The product $pz$ has zero derivative, so $p$ preserves its initial
sign, including zero. For example $x'=-x^3$ admits $p=x$ and $g=-x^2$ in
coherent units. The checker never needs to evaluate an exponential.
The ghost is local to this proof and cannot occur in the input model.

For jumps the sign engine sees the guard and the entire pre-jump invariant.
It must derive every comparison after substitution of the reset. In
particular, no domain condition is available merely because it was needed
on a continuous segment. The engine reuses the rational polynomial
operations of chapter 91 and the P5 sign rules. Chapter 873 uses the
checker's own chapter 4 polynomials and chapter 848 sign reasoning.

## Certificate replay

The `physical-flow` envelope binds source and answer by their exact bytes.
An invariant proof has answer `true` and a `loop` line. There follows one
line for each cut, then one for each goal, with indices starting at one
in each group. Each such line names `weaken`, `induct` or `ghost`.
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

A witness starts with `trace`, contains a sequence of `jump` and `move`
steps, and ends with `done`. A single alternative uses `jump`.
With several alternatives each jump needs its one-based index as in
`jump 2` for the third example. Its answer is `true` for reachability and
`false` for a safety counterexample. A move supplies a degree and a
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

The checker verifies $X'(s)=f(X(s),t(s))$ as a full polynomial identity
and $t'(s)=1$. On $[0,h]$ each nonconstant term $c s^k$ lies between zero
and $c h^k$. Summing these exact rational ranges with the constant term
must establish every domain constraint throughout the segment. This
sufficient check can be inconclusive. The checker substitutes $h$ to get
the next point. A jump reevaluates the guard and all assignments. The
final test evaluates exactly the conjunction in the question.

## Limits and regression evidence

* The model needs 1–31 real state coordinates plus the clock, one explicit
  first-order equation and one rational initial value per coordinate.
  Expressions are polynomials with rational coefficients after conversion
  to coherent units. Every divisor must simplify to a nonzero constant.
  The program admits up to 32 discrete alternatives. The engine accepts
  at most 128 comparisons across domain, all guards, cuts and goals.
  Duplicate targets within a reset, a guard without a reset and cuts on
  a reachability query are unsupported.
* The generator tries the empty path and up to three polynomial solution
  segments of degree at most four. Each segment may be preceded and
  followed by at most eight consecutive jumps. Breadth-first exploration
  keeps up to 128 distinct exact states per jump sequence search. The
  search increases the number of segments, with up to 1,536 duration
  trials and 32,768 discrete branch tests at each depth.
  It derives coefficients by comparing powers in the ODE and checks the
  complete identities. Candidate durations are positive rational zeros
  of affine or quadratic target or guard expressions along the flow,
  when the discriminant has a supported exact square root, and powers
  of two from $2^{-8}$ to $2^8$. The checker accepts arbitrary finite
  concatenations within its work, exponent and memory limits.
* Invariant proofs cover every finite execution. They imply neither
  termination nor existence for all future times. Failed induction, a
  false cut, missed witnesses and exhausted resources never imply a
  negative reachability result. This fragment has no general decision
  procedure for hybrid programs.
* `physics/test_flow_dl` and `checker/test_flow_dl_certificates` cover
  exact executions, polynomial conservation, ghost and cut conditions,
  guard scope, simultaneous swaps, open questions, forged proofs and
  exhausted budgets. The source group is `physical_hybrid` in
  `quaerens/tests/all.tex`.
* The independent oracles in `tools/fuzz/fuzz_physical_hybrid.py` use
  separable flows, guarded threshold crossings, rotations, uniform
  acceleration, finite counters, ordered integrals, repeated resets and
  quadratic crossings, finite transition graphs and overlapping guards.
  A run with seed 190533 gave 3,210 proved and 790 false out of 4,000,
  matching every oracle. The standalone checker accepted all 4,000
  proofs and rejected all 4,000 inverted answers.

~~~sh
python3 -I tools/fuzz/fuzz_physical_hybrid.py ./mathresearcher ./checker 4000 190533 "$workdir"
~~~
