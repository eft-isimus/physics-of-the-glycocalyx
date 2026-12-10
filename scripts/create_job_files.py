#!/usr/bin/env python3
# Usage: python create_job_files.py FOLDER WALLTIME N_DUMP_STEPS SIM_TYPE JOB_NAME [STAGE]
# SIM_TYPE: brush or virus
# STAGE (virus only, default 0): continuation number from create_virus_continuation_files.py.
#   Stage i > 0 runs input_file_cont{i}, analyses dump_cont{i}.lammpstraj and writes job_cont{i}.pbs.
# Note: This script should be placed in the same place as the analysis scripts
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
N_CORES = 16    # with `processors * * 1` in the input: 4x4x1 grid, ~3.4x faster than 8 cores with the default grid

folder, walltime, n_steps, sim_type, job_name = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
stage = int(sys.argv[6]) if len(sys.argv) > 6 else 0
if stage and sim_type != "virus":
    sys.exit("STAGE is only for virus continuations")
suffix = f"_cont{stage}" if stage else ""
INPUT = f"input_file{suffix}"
DUMP = f"dump{suffix}.lammpstraj"

for sd in sorted(d for d in folder.glob("seed_*") if d.is_dir()):
    if not (sd / INPUT).exists():
        print(f"skipped {sd} (no {INPUT})")
        continue
    analysis = ""
    if sim_type == "brush":
        analysis = f""" && \\
module load compiler/python3.8
$HOME/venvs/lammps38/bin/python {SCRIPTS}/heights_calculate.py {sd}/eq_dump.lammpstraj && \\
$HOME/venvs/lammps38/bin/python {SCRIPTS}/heights_calculate.py {sd}/prod_dump.lammpstraj && \\
$HOME/venvs/lammps38/bin/python {SCRIPTS}/pz_calculate.py {sd}/prod_dump.lammpstraj {n_steps}"""
    elif sim_type == "virus":
        # brush analysis only if the dump has the brush atoms (dump group "all")
        dump_line = next(l for l in (sd / INPUT).read_text().splitlines() if l.startswith("dump traj_dump"))
        brush = "" if dump_line.split()[2] != "all" else f"""
$HOME/venvs/lammps38/bin/python {SCRIPTS}/heights_calculate.py {sd}/{DUMP} && \\
$HOME/venvs/lammps38/bin/python {SCRIPTS}/pz_calculate.py {sd}/{DUMP} {n_steps} && \\"""
        analysis = f""" && \\
module load compiler/python3.8{brush}
$HOME/venvs/lammps38/bin/python {SCRIPTS}/virus_heights_calculate.py {sd}/{DUMP}"""

    (sd / f"job{suffix}.pbs").write_text(f"""#!/bin/bash
#PBS -N {job_name}_{sd.name}{suffix}
#PBS -l nodes=1:ppn={N_CORES}
#PBS -l walltime={walltime}
#PBS -l mem=8gb
#PBS -q cpu
#PBS -j oe
#PBS -o {sd}/job{suffix}.log

cd {sd}
module load compiler/gcc-12.0
module load compiler/openmpi-3.1.6
module load apps/lammps-stable_2Aug2023
mpirun -np {N_CORES} lmp < {INPUT}{analysis}
""")
    print(f"wrote {sd / f'job{suffix}.pbs'}")
