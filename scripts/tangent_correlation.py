#!/usr/bin/env python3
# Usage: python tangent_correlation.py OUT_NPZ DUMP [DUMP ...] [--skip F] [--end E] [--smax S] [--cmin C] [--k K ...] [--T T]
# Bond tangent-tangent correlation C(s) = <t_i . t_{i+s}> per polymer type, and the persistence length from it.
#   DUMP: one or more dumps (id mol type x y z, any number of frames). Virus atoms (mol 0) are ignored.
#         Bonds crossing a periodic boundary (from the BOX BOUNDS line, e.g. "pp pp ff") get the minimum-image correction.
#   --skip F  fraction of frames to drop from the start of each dump (equilibration), default 0
#   --end E   bonds left out at each chain end, default 2 (the grafted end and the free end behave differently)
#   --smax S  largest s, default: longest usable chain
#   --cmin C  exponential fit of ln C(s) uses s = 1 .. the last s before C(s) < C, default 0.3
#   --k, --T  bending constant(s) per polymer type and temperature, to print the theoretical l_p
# Persistence length:
#   local: l_p = -<b> / ln <cos phi>,  <cos phi> = C(1)
#   fit:   ln C(s) = a - s <b> / l_p over the initial decay
#   theory (cosine/squared, theta0 = 180, freely rotating chain, no excluded volume):
#     <u> = (1 - exp(-4K)) / (sqrt(pi K) erf(2 sqrt(K))),  <cos phi> = 1 - <u>,  K = k / T
# Errors: frames are split into up to 10 consecutive blocks, error = std of block values / sqrt(n_blocks).
# Output npz keys: s; per type p: C_type_p (frames x len(s)), b_type_p (frames), n_chains_type_p.
import argparse
import math
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("dumps", nargs="+")
ap.add_argument("--skip", type=float, default=0.0)
ap.add_argument("--end", type=int, default=2)
ap.add_argument("--smax", type=int, default=None)
ap.add_argument("--cmin", type=float, default=0.3)
ap.add_argument("--k", type=float, nargs="*", default=None)
ap.add_argument("--T", type=float, default=None)
args = ap.parse_args()


def read_frames(path):
    """Yield (box lengths, periodic flags, array id mol type x y z) per frame."""
    with open(path) as f:
        while True:
            line = f.readline()
            if not line:
                return
            if not line.startswith("ITEM: TIMESTEP"):
                continue
            f.readline()
            f.readline()
            n = int(f.readline())
            flags = f.readline().split()[3:6]
            bounds = np.array([[float(v) for v in f.readline().split()[:2]] for _ in range(3)])
            cols = f.readline().split()[2:]
            idx = [cols.index(c) for c in ("id", "mol", "type", "x", "y", "z")]
            data = np.array([f.readline().split() for _ in range(n)], dtype=float)[:, idx]
            yield bounds[:, 1] - bounds[:, 0], np.array([fl == "pp" for fl in flags]), data


def frame_stats(L, periodic, data):
    """Per polymer type: C(s) for s = 0..smax and mean bond length."""
    data = data[data[:, 1] > 0]                          # drop viruses (mol 0)
    data = data[np.lexsort((data[:, 0], data[:, 1]))]    # by mol, then id (id increases along the chain)
    cuts = np.flatnonzero(np.diff(data[:, 1])) + 1
    chains = {}
    for c in np.split(data, cuts):
        p = int(c[:, 2].max()) // 2                      # polymer type p: atom types 2p-1 (base), 2p
        chains.setdefault(p, []).append(c[:, 3:6])
    out = {}
    for p, cs in chains.items():
        r = np.stack(cs)                                 # chains x beads x 3 (same length within a type)
        d = np.diff(r, axis=1)
        d[..., periodic] -= L[periodic] * np.round(d[..., periodic] / L[periodic])
        blen = np.linalg.norm(d, axis=2)
        t = (d / blen[..., None])[:, args.end:d.shape[1] - args.end]
        smax = t.shape[1] - 1 if args.smax is None else min(args.smax, t.shape[1] - 1)
        C = np.array([np.mean(np.sum(t[:, :t.shape[1] - s] * t[:, s:], axis=2)) for s in range(smax + 1)])
        out[p] = (C, blen.mean(), r.shape[0])
    return out


def lp_local(C1, b):
    return -b / math.log(C1) if 0 < C1 < 1 else float("nan")  # C1 <= 0 happens for flexible phantom chains


def lp_fit(C, b):
    s = np.arange(len(C))
    last = np.flatnonzero(C < args.cmin)
    stop = last[0] if len(last) else len(C)
    if stop < 3:
        return float("nan"), stop - 1
    slope = np.polyfit(s[1:stop], np.log(C[1:stop]), 1)[0]
    return -b / slope, stop - 1


def lp_theory(K):
    u = (1 - math.exp(-4 * K)) / (math.sqrt(math.pi * K) * math.erf(2 * math.sqrt(K))) if K > 0 else 1.0
    return u, (-1 / math.log(1 - u) if u < 1 else 0.0)


# collect frames
Cs, bs, nch = {}, {}, {}
for path in args.dumps:
    frames = list(read_frames(path))
    for L, per, data in frames[int(args.skip * len(frames)):]:
        for p, (C, b, n) in frame_stats(L, per, data).items():
            Cs.setdefault(p, []).append(C)
            bs.setdefault(p, []).append(b)
            nch[p] = n

save = {}
for p in sorted(Cs):
    C = np.array(Cs[p])
    b = np.array(bs[p])
    save[f"C_type_{p}"], save[f"b_type_{p}"], save[f"n_chains_type_{p}"] = C, b, nch[p]
    save["s"] = np.arange(C.shape[1])

    nb = min(10, len(C))
    blocks = np.array_split(np.arange(len(C)), nb)
    loc = np.array([lp_local(C[i, 1].mean(), b[i].mean()) for i in blocks])
    fit = np.array([lp_fit(C[i].mean(axis=0), b[i].mean())[0] for i in blocks])
    Cm, bm = C.mean(axis=0), b.mean()
    lf, sfit = lp_fit(Cm, bm)
    def err(x):
        x = x[np.isfinite(x)]
        return np.std(x, ddof=1) / math.sqrt(len(x)) if len(x) > 1 else float("nan")

    print(f"polymer type {p}: {nch[p]} chains, {len(C)} frames, {nb} blocks")
    print(f"  <b> = {bm:.4f},  <cos phi> = C(1) = {Cm[1]:.4f}")
    print(f"  l_p local = {lp_local(Cm[1], bm):.3f} +- {err(loc):.3f}  (= {lp_local(Cm[1], bm)/bm:.3f} b)")
    print(f"  l_p fit   = {lf:.3f} +- {err(fit):.3f}  (s = 1..{sfit}, C > {args.cmin})")
    if args.k is not None and args.T:
        k = args.k[p - 1] if len(args.k) >= p else args.k[-1]
        u, lpb = lp_theory(k / args.T)
        print(f"  theory (k = {k}, T = {args.T}, K = {k/args.T:g}): <cos phi> = {1-u:.4f}, l_p = {lpb:.3f} b = {lpb*bm:.3f}")

np.savez(args.out, **save)
print(f"wrote {args.out}")
