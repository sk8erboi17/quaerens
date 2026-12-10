#!/usr/bin/env python3
"""GPU time of a decode step from Metal's command-buffer timestamps.

Needs a GGML built with tools/metal_cb_timing.diff (a measurement aid, never
part of the build: apply it, `make ggml`, measure, revert it). Then

    GGML_METAL_CHUNK_DEBUG=0 ./build/q4 -m MODEL --bench ... 2> ERR
    tools/cb_times.py ERR
    tools/cb_times.py ERR timeline

The first prints the step period, the GPU busy time per token (the sum of the
command buffers of a step) and the idle time between steps. With the first
layer ahead of time (the default; docs/OPTIMIZATIONS.md, section 10) a step is
two graphs, the decode graph from layer 1 on and layer 0 of the next token
behind it: the small graph's command buffers count as the step's work and are
also given on their own. `timeline` says where the idle time goes: from the end
of the GPU's work to the host waking up, the host's own work, the entry of the
graph compute, the encoding and the commit of the first command buffer, and
from the commit to the GPU starting. It reads the host's wait in GGML's
synchronize, so it needs `q4 --no-ahead` (with the layer ahead the host waits
on an event instead). With one node, or one fused group, per command buffer and
the node list,

    GGML_METAL_CHUNK_DEBUG=1 GGML_METAL_CHUNK_NODES=1 ./build/q4 ... 2> ERR
    tools/cb_times.py ERR kernels [NODES]       # by kernel class, largest first
    tools/cb_times.py ERR nodes LO HI [NODES]   # the command buffers of nodes [LO, HI)

give the time of each kernel in place; NODES picks another graph of the run by
its node count (the first line of the default report lists them), such as the
graph of the layer that runs ahead. Those sum to more than the busy time:
independent kernels no longer overlap, and every command buffer adds 1-3 us.
Times are medians over the decode steps of the run.
"""
import bisect
import collections
import re
import statistics as st
import sys

EMPTY = {"RESHAPE", "VIEW", "PERMUTE", "TRANSPOSE", "NONE"}


def load(path, want=None):
    """-> (n_nodes of the decode graph, or `want`, its [(i0, i1, start_us, end_us)], {idx: (op, name, src)},
    the other graphs' [(n_nodes, start_us, end_us)])"""
    cbs, dumps, cur = [], [], None
    for line in open(path, errors="replace"):
        if line.startswith("CB "):
            p = line.split()
            cbs.append((int(p[1]), int(p[2]), int(p[3]), float(p[4]), float(p[5])))
        elif line.startswith("NODE "):
            p = line.rstrip("\n").split(None, 3)
            if int(p[1]) == 0:
                cur = {}
                dumps.append(cur)
            if cur is not None:
                cur[int(p[1])] = (p[2], p[3] if len(p) > 3 else "")
    if not cbs:
        sys.exit("no CB lines: was GGML built with tools/metal_cb_timing.diff and GGML_METAL_CHUNK_DEBUG set?")
    # the decode graph is the largest of the graphs computed about as often as the one computed
    # most often (with the first layer ahead of time, that one is the layer's small graph)
    runs = collections.Counter(c[0] for c in cbs if c[1] == 0)
    most = max(runs.values())
    nn = want if want else max(n for n, k in runs.items() if 2 * k >= most)
    if nn not in runs:
        sys.exit(f"no graph of {nn} nodes; the run has: " + ", ".join(f"{n} ({k} times)" for n, k in sorted(runs.items())))
    nodes = next((d for d in reversed(dumps) if len(d) == nn), {})
    return nn, [c[1:] for c in cbs if c[0] == nn], nodes, [(c[0], c[3], c[4]) for c in cbs if c[0] != nn]


def steps(nn, cbs, others):
    """A step runs from the decode graph's first command buffer to the next step's; what other
    graphs ran in between (the layer that runs ahead) is the step's work too."""
    cbs = sorted(cbs, key=lambda c: c[2])
    others = sorted(others, key=lambda c: c[1])
    ot = [o[1] for o in others]
    first = [k for k, c in enumerate(cbs) if c[0] == 0]
    period, busy, extra, idle, sizes = [], [], [], [], collections.Counter()
    for a, b in zip(first, first[1:]):
        t0, t1 = cbs[a][2], cbs[b][2]
        if t1 - t0 >= 1e5:           # not two decode steps in a row
            continue
        mine = cbs[a:b]
        between = others[bisect.bisect_left(ot, t0):bisect.bisect_left(ot, t1)]
        own = sum(c[3] - c[2] for c in mine)
        more = sum(o[2] - o[1] for o in between)
        for o in between:
            sizes[o[0]] += 1
        period.append(t1 - t0)
        busy.append(own + more)
        extra.append(more)
        idle.append(t1 - max([c[3] for c in mine] + [o[2] for o in between]))
    if not period:
        sys.exit("no consecutive decode steps found")
    also = ""
    if sizes:
        also = (f" ({st.median(extra) / 1e3:.3f} ms of it in other graphs: "
                + ", ".join(f"{n} nodes" for n, _ in sizes.most_common(3)) + ")")
    print(f"{len(period)} steps of {nn} nodes in {len(set((c[0], c[1]) for c in cbs))} command buffers: "
          f"period {st.median(period) / 1e3:.3f} ms ({1e6 / st.median(period):.2f} tok/s), "
          f"GPU busy {st.median(busy) / 1e3:.3f} ms{also}, "
          f"idle between steps {st.median(idle) / 1e3:.3f} ms (min {min(idle) / 1e3:.3f})")


def medians(cbs):
    dur = collections.defaultdict(list)
    for i0, i1, s, e in cbs:
        dur[(i0, i1)].append(e - s)
    return {k: st.median(v) for k, v in dur.items()}


def label(nodes, k):
    ops = [i for i in range(k[0], k[1]) if nodes[i][0] not in EMPTY]
    if not ops:
        return "(no kernel)"
    op, rest = nodes[ops[0]]
    name = op
    if op.startswith("MUL_MAT") or op == "GET_ROWS":
        src = rest.split()[-1] if rest.split() else ""
        name += "[" + re.sub(r"\d+", "N", src) + "]"
    if len(ops) > 1:
        name += " +" + "+".join(nodes[j][0] for j in ops[1:])
    return name


def kernels(nn, cbs, nodes):
    if not nodes:
        sys.exit("no NODE lines: run with GGML_METAL_CHUNK_NODES=1")
    med = medians(cbs)
    cls = collections.defaultdict(lambda: [0.0, 0])
    for k, m in med.items():
        c = cls[label(nodes, k)]
        c[0] += m
        c[1] += 1
    print(f"{nn} nodes, {len(med)} command buffers, {sum(med.values()) / 1e3:.3f} ms per token")
    for name, (t, n) in sorted(cls.items(), key=lambda kv: -kv[1][0]):
        print(f"{t:8.1f} us  x{n:4d}  {t / n:7.1f} each  {name[:110]}")


def span(nn, cbs, nodes, lo, hi):
    med = medians(cbs)
    for k in sorted(med):
        if k[1] <= lo or k[0] >= hi:
            continue
        print(f"{k[0]:5d}-{k[1]:5d} {med[k]:8.1f} us  {label(nodes, k)[:120] if nodes else ''}")


def timeline(path):
    """The EV lines: W (wait t0..t1), E (compute entry t0, chunks begin t1), C (chunk i0 i1: begin t0,
    encoded t1, committed t2), G (chunk i0 i1: GPU start t0, GPU end t1, kernel start t2, kernel end t3)."""
    ev = []
    for line in open(path, errors="replace"):
        if line.startswith("EV "):
            p = line.split()
            ev.append((p[1], int(p[2]), int(p[3]), int(p[4]), [float(x) for x in p[5:9]]))
    if not ev:
        sys.exit("no EV lines: was GGML built with tools/metal_cb_timing.diff and GGML_METAL_CHUNK_DEBUG set?")
    nn = collections.Counter(e[1] for e in ev if e[0] == "E").most_common(1)[0][0]
    wakes = sorted(e[4][1] for e in ev if e[0] == "W")
    enters = sorted((e for e in ev if e[0] == "E" and e[1] == nn), key=lambda e: e[4][0])
    chunks = sorted((e for e in ev if e[0] == "C" and e[1] == nn), key=lambda e: e[4][0])
    gpus = sorted((e for e in ev if e[0] == "G" and e[1] == nn), key=lambda e: e[4][0])
    ct = [c[4][0] for c in chunks]
    gt = [g[4][0] for g in gpus]

    # one record per decode step that follows another decode step
    names = ["GPU end -> host awake", "host: readback, sampling, inputs, scheduler", "graph compute entry",
             "first command buffer: encode", "first command buffer: commit", "commit -> GPU start",
             "= idle before the step", "gaps between the step's command buffers", "GPU busy",
             "= step (GPU end to GPU end)", "command buffers"]
    steps, prev_end = [], None
    for k, e in enumerate(enters):
        t_enter, t_begin = e[4][0], e[4][1]
        t_next = enters[k + 1][4][0] if k + 1 < len(enters) else float("inf")
        cs = chunks[bisect.bisect_left(ct, t_enter):bisect.bisect_left(ct, t_next)]
        gs = gpus[bisect.bisect_left(gt, t_enter):bisect.bisect_left(gt, t_next)]
        if not cs or len(gs) != len(cs):
            prev_end = None
            continue
        c0, g0 = cs[0], gs[0]
        end = max(g[4][1] for g in gs)
        i = bisect.bisect_right(wakes, t_enter) - 1
        if prev_end is not None and i >= 0 and wakes[i] >= prev_end - 50 and g0[4][0] - prev_end < 1e5:
            gaps = sum(max(0.0, b[4][0] - a[4][1]) for a, b in zip(gs, gs[1:]))
            steps.append((k, c0[3] - c0[2], [
                wakes[i] - prev_end, t_enter - wakes[i], t_begin - t_enter, c0[4][1] - t_begin,
                c0[4][2] - c0[4][1], g0[4][0] - c0[4][2], g0[4][0] - prev_end, gaps,
                sum(g[4][1] - g[4][0] for g in gs), end - prev_end, len(gs)]))
        prev_end = end
    if not steps:
        sys.exit("no consecutive decode steps found")

    groups = collections.defaultdict(list)
    for k, first, vals in steps:
        groups[first].append(vals)
    for first in sorted(groups):
        rows = groups[first]
        print(f"{len(rows)} decode steps of {nn} nodes, {first} nodes in the first command buffer; "
              f"microseconds: quartile 1, median, quartile 3")
        for j, name in enumerate(names):
            v = sorted(r[j] for r in rows)
            print(f"  {name:44s} {v[len(v) // 4]:9.1f} {st.median(v):9.1f} {v[len(v) * 3 // 4]:9.1f}")

    if len(groups) == 2:
        # GGML_METAL_CHUNK_ALT: adjacent steps differ only in the first command buffer's size
        small = min(groups)
        by_k = {k: (first, vals) for k, first, vals in steps}
        for j in (6, 7, 9):
            d = []
            for k in sorted(by_k):
                if k + 1 in by_k and by_k[k][0] != by_k[k + 1][0]:
                    a, b = by_k[k], by_k[k + 1]
                    d.append((a[1][j] - b[1][j]) if a[0] != small else (b[1][j] - a[1][j]))
            if len(d) > 1:
                d.sort()
                trim = d[len(d) // 10:len(d) - len(d) // 10]
                print(f"adjacent steps, large first buffer minus small, {names[j].lstrip('= ')}: "
                      f"median {st.median(d):+.1f} us, mean of the middle 80% {st.mean(trim):+.1f} "
                      f"+/- {st.stdev(trim) / len(trim) ** 0.5:.1f} ({len(d)} pairs)")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if len(sys.argv) > 2 and sys.argv[2] == "timeline":
        timeline(sys.argv[1])
        return
    mode = sys.argv[2] if len(sys.argv) > 2 else "steps"
    want = {"kernels": 3, "nodes": 5}.get(mode)
    nn, cbs, nodes, others = load(sys.argv[1], int(sys.argv[want]) if want and len(sys.argv) > want else None)
    if mode == "kernels":
        kernels(nn, cbs, nodes)
    elif mode == "nodes":
        span(nn, cbs, nodes, int(sys.argv[3]), int(sys.argv[4]))
    else:
        steps(nn, cbs, others)


if __name__ == "__main__":
    main()
