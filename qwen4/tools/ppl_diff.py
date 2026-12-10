#!/usr/bin/env python3
"""ppl_diff.py A.txt B.txt - two model files compared token by token.

A.txt and B.txt are written by `q4 --ppl TEXT --ppl-dump FILE` on the same TEXT
with two model files (for example the original and tools/requant's output): a
line per scored token with its negative log-likelihood, the token, and the
model's most likely token.

The perplexities of the two runs share almost all of their variance (the text),
so their difference is estimated from the per-token differences (a paired
comparison): the standard error printed for ln(PPL_B / PPL_A) is that of the
mean difference, not of either perplexity.
"""
import math
import sys


def read(path):
    rows = []
    with open(path) as f:
        for line in f:
            p = line.split()
            if len(p) == 3:
                rows.append((float(p[0]), int(p[1]), int(p[2])))
    return rows


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = read(sys.argv[1]), read(sys.argv[2])
    if len(a) != len(b) or any(x[1] != y[1] for x, y in zip(a, b)):
        sys.exit("the two files do not score the same tokens")
    n = len(a)
    if n < 2:
        sys.exit("need at least two tokens")
    ma = sum(x[0] for x in a) / n
    mb = sum(y[0] for y in b) / n
    d = [y[0] - x[0] for x, y in zip(a, b)]
    md = sum(d) / n
    sd = math.sqrt(sum((v - md) ** 2 for v in d) / (n - 1))
    se = sd / math.sqrt(n)
    same = sum(1 for x, y in zip(a, b) if x[2] == y[2])
    hit_a = sum(1 for x in a if x[2] == x[1])
    hit_b = sum(1 for y in b if y[2] == y[1])
    print("tokens              %d" % n)
    print("PPL A               %.4f" % math.exp(ma))
    print("PPL B               %.4f" % math.exp(mb))
    print("ln(PPL B / PPL A)   %+.5f +/- %.5f   (PPL %+.3f%% +/- %.3f%%)" % (md, se, 100 * (math.exp(md) - 1), 100 * se))
    print("largest |difference| of one token's NLL  %.4f" % max(abs(v) for v in d))
    print("same top token      %d of %d (%.2f%%)" % (same, n, 100.0 * same / n))
    print("top token correct   A %.2f%%, B %.2f%%" % (100.0 * hit_a / n, 100.0 * hit_b / n))


if __name__ == "__main__":
    main()
