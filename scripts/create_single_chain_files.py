#!/usr/bin/env python3
# Usage: python create_single_chain_files.py [k] [T] [dt] [N_STEPS] [DUMP_FREQ] [Nm] PAIR WALLTIME OUT_DIR [N_CHAINS=1] [N_CORES=1]
# Free chain(s), to check the persistence length of the cosine/squared bending potential against theory.
# One run folder per bending constant: OUT_DIR/N{Nm}_k{k}_{PAIR}/ (N{Nm}_k{k}_{PAIR}_{N_CHAINS}ch if N_CHAINS > 1)
# with data_file, input_file, input_log.txt, job.pbs.
#   N_CHAINS > 1: independent chains on an xy grid; pairs between different chains are excluded
#                 (neigh_modify exclude molecule/inter), so each chain is still a free chain, with better statistics.
#   PAIR: none = phantom chain (pair_style zero): bonds and angles only, a freely rotating chain, should match theory exactly
#         wca  = WCA between non-bonded beads, as in the brush (adds excluded volume)
# Same force field as the brush: FENE 30 1.5 1 1, cosine/squared with theta0 = 180, default special_bonds (lj 0 0 0),
# Langevin (damping 100 dt) + nve. The chain is free (not grafted), in a periodic cubic box.
# Start: an equilibrium freely rotating chain. Each bond angle is drawn from the exact distribution, u = 1 - cos(phi)
# with p(u) ~ exp(-K u^2) on [0, 2] (K = k/T), azimuth uniform. For wca, beads that overlap earlier beads (< 0.9) are
# redrawn. A straight start relaxes too slowly for k >= 10: C(s) at s ~ l_p was still drifting after 2e7 steps.
# The job runs LAMMPS on N_CORES cores, then tangent_correlation.py on dump.lammpstraj (first 20% of frames dropped).
import os
import sys
from pathlib import Path
import numpy as np

SCRIPTS = Path(__file__).resolve().parent


def chain_conf(Nm, K, b, avoid, rng):
    """Unwrapped bead positions of an equilibrium freely rotating chain (centre of mass at 0)."""
    def draw_u():
        if K == 0:
            return rng.uniform(0, 2)
        while True:
            u = abs(rng.normal(0, 1 / np.sqrt(2 * K)))
            if u <= 2:
                return u
    for _ in range(1000):                       # restart the chain if it gets stuck
        r = [np.zeros(3), np.array([0.0, 0.0, b])]
        t = np.array([0.0, 0.0, 1.0])
        ok = True
        for i in range(2, Nm):
            for _ in range(1000):
                c = 1 - draw_u()
                s = np.sqrt(max(0.0, 1 - c * c))
                a = rng.uniform(0, 2 * np.pi)
                e1 = np.cross(t, [1.0, 0, 0] if abs(t[0]) < 0.9 else [0, 1.0, 0])
                e1 /= np.linalg.norm(e1)
                e2 = np.cross(t, e1)
                tn = c * t + s * (np.cos(a) * e1 + np.sin(a) * e2)
                new = r[-1] + b * tn
                if not avoid or i < 3 or np.min(np.linalg.norm(np.array(r[:-2]) - new, axis=1)) > 0.9:
                    break
            else:
                ok = False
                break
            r.append(new)
            t = tn
        if ok:
            r = np.array(r)
            return r - r.mean(axis=0)
    raise RuntimeError("could not grow a non-overlapping chain")


def parse_array(s, dtype):
    return np.array(s.strip("[]").split(","), dtype=dtype)


bending_const = parse_array(sys.argv[1], float)
Temperature = parse_array(sys.argv[2], float)[0]
dt = parse_array(sys.argv[3], float)[0]
n_steps = parse_array(sys.argv[4], int)[0]
dump_freq = parse_array(sys.argv[5], int)[0]
Nm = parse_array(sys.argv[6], int)[0]
pair = sys.argv[7]
walltime = sys.argv[8]
out_dir = Path(sys.argv[9]).resolve()
n_chains = int(sys.argv[10]) if len(sys.argv) > 10 else 1
n_cores = int(sys.argv[11]) if len(sys.argv) > 11 else 1
if pair not in ("none", "wca"):
    sys.exit("PAIR must be none or wca")

bond_len = 0.97          # FENE + WCA bond minimum, start length
box = 200.0              # cubic, periodic; much larger than the chain, so it never meets its own image

for k in bending_const:
    k_lab = f"{k:g}".replace(".", "p")
    tag = f"N{Nm}_k{k_lab}_{pair}" + (f"_{n_chains}ch" if n_chains > 1 else "")
    run_dir = out_dir / tag
    os.makedirs(run_dir, exist_ok=True)
    rng = np.random.default_rng(int(1000 * k) + Nm + (pair == "wca") + 10 * n_chains)

    # data file: chains = mol 1..n_chains, type 1 = first bead, type 2 = rest (same as polymer type 1 in the brush)
    n_grid = int(np.ceil(np.sqrt(n_chains)))
    spacing = box / n_grid
    atoms, bonds, angles = [], [], []
    for c in range(n_chains):
        x, y = (c % n_grid + 0.5) * spacing, (c // n_grid + 0.5) * spacing
        off = c * Nm
        r = chain_conf(Nm, k / Temperature, bond_len, pair == "wca", rng) + [x, y, box / 2]
        img = np.floor(r / box).astype(int)     # wrap into the box, keep image flags so bonds stay whole
        r -= img * box
        atoms += [f"{off+i} {c+1} {1 if i == 1 else 2} {r[i-1,0]:.5f} {r[i-1,1]:.5f} {r[i-1,2]:.5f} {img[i-1,0]} {img[i-1,1]} {img[i-1,2]}"
                  for i in range(1, Nm + 1)]
        bonds += [f"{c*(Nm-1)+i} 1 {off+i} {off+i+1}" for i in range(1, Nm)]
        angles += [f"{c*(Nm-2)+i} 1 {off+i} {off+i+1} {off+i+2}" for i in range(1, Nm - 1)]
    atoms, bonds, angles = "\n".join(atoms), "\n".join(bonds), "\n".join(angles)
    (run_dir / "data_file").write_text(f"""{n_chains} free chain(s), N = {Nm}

{n_chains*Nm} atoms
{n_chains*(Nm-1)} bonds
{n_chains*(Nm-2)} angles
2 atom types
1 bond types
1 angle types

0 {box} xlo xhi
0 {box} ylo yhi
0 {box} zlo zhi

Masses

1 1
2 1

Atoms # molecular

{atoms}

Bonds

{bonds}

Angles

{angles}
""")

    pair_lines = ("pair_style zero 1.12246" if pair == "none" else
                  "pair_style lj/cut 1.12246   # WCA, as in the brush\npair_modify shift yes")
    pair_coeff = "pair_coeff * *" if pair == "none" else "pair_coeff * * 1.0 1.0 1.12246"
    (run_dir / "input_file").write_text(f"""
units lj
boundary p p p
{'processors * * 1' if n_cores > 1 else ''}
dimension 3
atom_style molecular
bond_style fene
angle_style cosine/squared

{pair_lines}

read_data data_file

{pair_coeff}
bond_coeff 1 30.0 1.5 1.0 1.0
angle_coeff 1 {k} 180.0

neighbor 1.0 bin
neigh_modify delay 0 every 1 check yes{chr(10) + 'neigh_modify exclude molecule/inter all   # chains do not see each other' if n_chains > 1 else ''}
comm_modify cutoff 3.0
timestep {dt}

velocity all create {Temperature} {rng.integers(100_000, 999_999)} mom yes rot yes
fix 1 all langevin {Temperature} {Temperature} {100*dt} {rng.integers(100_000, 999_999)}
fix 2 all nve

fix prog all print {max(n_steps//10, 1)} "RUN $(100*elapsed/{n_steps}:%.0f)% done, step $(step), est. time left $(cpuremain:%.0f) s" file progress.txt screen no
thermo {max(n_steps//100, 1)}
dump traj_dump all custom {dump_freq} dump.lammpstraj id mol type x y z
dump_modify traj_dump sort id
run {n_steps}
""")

    (run_dir / "input_log.txt").write_text(f"""Single chain (free, not grafted), {n_chains} independent copies
Temperature: {Temperature}
dt: {dt}
Bending constants: [{k}]
Chain length: {Nm}
Pair: {pair}
Box: {box}

Steps: {n_steps}
Time: {n_steps*dt}
Dump freq.: {dump_freq}
""")

    (run_dir / "job.pbs").write_text(f"""#!/bin/bash
#PBS -N chain_{tag}
#PBS -l nodes=1:ppn={n_cores}
#PBS -l walltime={walltime}
#PBS -l mem=2gb
#PBS -q cpu
#PBS -j oe
#PBS -o {run_dir}/job.log

cd {run_dir}
module load compiler/gcc-12.0
module load compiler/openmpi-3.1.6
module load apps/lammps-stable_2Aug2023
mpirun -np {n_cores} lmp -in input_file && \\
module load compiler/python3.8
$HOME/venvs/lammps38/bin/python {SCRIPTS}/tangent_correlation.py {run_dir}/dump_tangent.npz {run_dir}/dump.lammpstraj --skip 0.2 --k {k} --T {Temperature} > {run_dir}/tangent_correlation.txt
""")
    print(f"wrote {run_dir}")
