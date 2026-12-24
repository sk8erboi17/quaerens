# Finite observations of component systems

A component question can ask for a force, a current, a derivative or
a product of quantities. P15b reduces the connected model once and
evaluates every requested expression on the same trajectory. The
[formal syntax](../INSTRUCTION.md#finite-observations-of-a-component-system)
uses the existing reference model, user classes and connections.

## Two questions about one network

~~~tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \operatorname{Mass}\ b(m = 2\,\mathrm{kg});\ \operatorname{Spring}\ k(k = 50\,\mathrm{N/m}, l_0 = 0);\ \operatorname{Fixed}\ w(s_0 = 0);\ \mathbf{connect}\ b.p, k.b;\ \mathbf{connect}\ k.a, w.p;\ \mathbf{initially}\ b.v = 0, b.s = 0.1\,\mathrm{m};\ \mathbf{observe}\ b.s, b.v, b.p.f;\ \mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{steps}\ 64$
\item $\displaystyle \mathbf{system}\ \operatorname{Mass}\ b(m = 2\,\mathrm{kg});\ \operatorname{Spring}\ k(k = 50\,\mathrm{N/m}, l_0 = 0);\ \operatorname{Fixed}\ w(s_0 = 0);\ \mathbf{connect}\ b.p, k.b;\ \mathbf{connect}\ k.a, w.p;\ \mathbf{initially}\ b.v = 0, b.s = 0.1\,\mathrm{m};\ \mathbf{observe}\ b.s, b.v, b.p.f;\ \mathbf{simulate}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{accuracy}\ 10^{-9}\ \mathbf{until}\ b.s=0$
\end{enumerate}
~~~

The first question encloses displacement, velocity and port force at one
second. In the second, the event detector finds a displacement crossing
near 0.31416 seconds. Those estimates carry no certificate. A crossing
may be missed between samples. A step count in an enclosure specifies a
partition of the entire window. It does not impose a sampling schedule
on the numerical integrator.

A thermal connection provides an example of a dependent state and an
algebraic output.

~~~tex
\begin{enumerate}
\item $\displaystyle \mathbf{system}\ \operatorname{VoltageSource}\ s(V = 12\,\mathrm{V});\ \operatorname{Resistor}\ r(R = 2\,\mathrm{\Omega});\ \operatorname{Capacitor}\ c(C = 3\,\mathrm{F});\ \operatorname{ThermalBody}\ b(C=10\,\mathrm{J/K});\ \operatorname{Ground}\ g;\ \mathbf{connect}\ s.p, r.p;\ \mathbf{connect}\ r.n, c.p;\ \mathbf{connect}\ c.n, s.n, g.p;\ \mathbf{connect}\ r.h,b.p;\ \mathbf{initially}\ c.v=0, b.T=300\,\mathrm{K};\ \mathbf{observe}\ c.v, b.T, r.i\cdot c.v;\ \mathbf{enclose}\ 0\le t\le 1\,\mathrm{s}\ \mathbf{steps}\ 16$
\end{enumerate}
~~~

Here the temperature depends on the electrical subsystem through heat
flow. The checker uses the block order of the derivation for all tubes,
then computes the three answers in the order written in `observe`.
Changing that order must preserve the bounds for each expression.

## Evidence required for a certified answer

1. Chapters P7–P10 expand the instances, enforce units and connection
   rules, choose the reference model, derive the state rates and recover
   rational starts. P15b stops before solving for characteristic roots.
   Products of state quantities with time functions are allowed. The
   coefficient representation can retain rational expressions in π
   and previously established positive radicals.
2. In `physical-system` version 4 the certificate records the original
   source and answer, model choices, state blocks, equation combinations
   and initial derivations. In place of closed solutions, `trajectory`
   introduces a `taylor` line and one `tube` per subinterval. No new
   differential equations are supplied by the certificate.
3. Checker chapters 852 and 872d independently recover the field from the
   original laws and check the initial data. Substituting the reconstructed
   quantities must also satisfy the entire system. A freely chosen
   auxiliary value cannot justify a rate or an observed expression.
   This separation adapts Kunkel and Mehrmann §4.1, Theorem 4.1.12.
   The theorem is local and assumes the stated rank conditions. The
   implementation requires explicit identities for this particular
   reduction and does not infer a general index from a successful run.
4. The [interval integrator](PHYSICS_BOX.md) proves existence on each
   panel with a tube inclusion, and bounds the endpoint by four Taylor
   terms after the constant term and a fifth-order remainder. The checker
   recomputes these bounds and evaluates every output on the resulting
   endpoint box. The construction uses Moore, Kearfott and Cloud §§9.3
   and 10.1–10.2, Theorem 10.1 and Example 10.3. Smoothness of the
   reduced field on the checked tubes gives local uniqueness. The claim
   applies to all solutions of the original model on the stated window.
5. The separate [numerical route](PHYSICS_RK.md) uses Hairer, Nørsett
   and Wanner II.2–II.5, including the embedded pair in Table 2.3 and
   the event approach of Algorithm 5.4. The reduction and output
   reconstruction are shared. Its error indicator is local. For a
   cancellation at a numerical sample, P9 can substitute the rational
   values of the sampled state and time before evaluating irrational
   factors. The exact substitution does not certify the sampled state.

## Limits and tests

The engine needs a fixed, smooth reference model and a full set of
determined rational initial states. A selected model with active validity
conditions, prescribed switching, a free parameter, a free pivot or an
unsupported expression can leave a request open. The projection uses
the expression classes supported by component elimination. The more
general mass matrices of P16 and P18 remain available through direct
coordinate input. A failed enclosure gives no conclusion about existence
or finite escape. The answer at a common endpoint says nothing about a
global invariant, earlier extrema or a closed form.

The `component_trajectories` and `physical_system_certificates` blocks
exercise the real document reader and the standalone checker. The
independent oracle in `tools/fuzz/fuzz_flow_observations.py` compares
estimates and enclosures against analytic solutions and mutates the
source, elimination, tubes and printed intervals.
