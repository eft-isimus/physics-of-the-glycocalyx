---
name: run-sims
description: Exact command syntax for running this project's scripts on the HPC server, with each argument's usual value and how often it changes. Use when setting up brush, virus or continuation runs, creating job files, submitting or scheduling jobs, running the analysis scripts or updating the masterlist. For changing the scripts themselves, use lammps-scripts.
---

# Running simulations on the server

## Basics
- Connect with `ssh hpc`. Run everything from `~/physics-of-the-glycocalyx/scripts`. Paths below are relative to it.
- Put array arguments in double quotes: `"[0,10]"`. Double quotes also work inside `ssh hpc '...'`. Single numbers can be given with or without brackets.
- In the tables, **Fixed** = the same in every run so far, **Sometimes** = has changed between sets of runs, **Often** = changes from run to run.
- Use the usual value for Fixed arguments without asking, and point it out if a request would change one. If an Often argument isn't given and can't be worked out from the request, ask.

## Brush runs

### `wrapper_data_input_creation.py`: data and input files for all seeds
```bash
python wrapper_data_input_creation.py SQRT_NP MIXED G_RHO NM NP K T DT EQ_STEPS EQ_DUMP PROD_STEPS PROD_DUMP OUT_DIR N_SEEDS
python wrapper_data_input_creation.py 20 False 0.1 "[100]" "[400]" "[10]" 0.1 0.006 200000000 500000 2500000 2500 ../sims/brush_sims/mono100_eq2e8_k_10 2
python wrapper_data_input_creation.py 20 True 0.1 "[25,175]" "[200,200]" "[0,10]" 0.1 0.006 50000000 500000 2500000 2500 ../sims/brush_sims/mixed_25_175_k_0_10 5
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| SQRT_NP | √(number of chains) | 20 (400 chains) | Fixed |
| MIXED | More than one chain length? Only written to the log | True / False | Often (follows NM) |
| G_RHO | Grafting density | 0.1 | Fixed |
| NM | Beads per chain, one per polymer type | `[100]`, `[25,175]`, `[50,150]`, `[75,125]` | Often |
| NP | Chains per polymer type. Must add up to SQRT_NP² | mono `[400]`, mixed `[200,200]` | Follows NM |
| K | Bending constant, one per polymer type | mono: 0 to 3000. Mixed: `[0,0]`, `[0,10]` | Often |
| T | Temperature | 0.1 | Fixed |
| DT | Time step | 0.006 | Fixed |
| EQ_STEPS | Equilibration steps | 200000000 in the newest runs (`eq2e8`), 50000000 before | Sometimes |
| EQ_DUMP | Equilibration dump interval, in steps | 500000 | Fixed |
| PROD_STEPS | Production steps | 2500000 | Fixed |
| PROD_DUMP | Production dump interval, in steps | 2500 | Fixed |
| OUT_DIR | Run folder. `seed_n/` is created inside | `../sims/brush_sims/<run>` | Often |
| N_SEEDS | Makes seeds 1 to N. **Always starts at seed 1**, so raising N on an existing run overwrites its seeds | 1, 2 or 5 | Sometimes |

Random seeds: the brush scripts use unseeded `np.random`, so rerunning them for the same `seed_n` gives a different run. The seed number is only a label. In mono brushes every seed has the same `data_file`, and only the velocity and Langevin seeds in `input_file` differ. In mixed brushes the chain arrangement differs too.

The wrapper calls the two scripts below. Run them directly only to redo one part of one seed, or to add seeds to an existing run. Their OUT_DIR is the seed folder, and the arguments mean the same as above, **in a different order**:
```bash
python create_brush_data_file.py SQRT_NP MIXED NM NP G_RHO K SEED_DIR
python create_input_files.py K T DT EQ_STEPS EQ_DUMP PROD_STEPS PROD_DUMP SEED_DIR
```

## Virus runs

### `create_brush_eq_snapshots.py`: start states from a finished brush run
```bash
python create_brush_eq_snapshots.py BRUSH_SEED_DIR N_SNAP SNAP_DIR
python create_brush_eq_snapshots.py ../sims/brush_sims/mono100_eq2e8_k_50/seed_1 10 ../sims/virus_sims/brush_eq_snapshots/mono100_eq2e8_k_50/seed_1
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| BRUSH_SEED_DIR | One finished brush seed (needs `prod_dump.lammpstraj` and `data_file`) | `../sims/brush_sims/<run>/seed_1` | Often |
| N_SNAP | Number of snapshots. At least the largest virus seed number | 10 | Fixed |
| SNAP_DIR | Output folder | `../sims/virus_sims/brush_eq_snapshots/<brush>/seed_1` | Often |

Needed once per brush. Check whether SNAP_DIR already exists first, because existing snapshots are overwritten.

### `create_virus_input_files.py`: input files for each seed
```bash
python create_virus_input_files.py K T DT N_STEPS DUMP_FREQ D_V N_VIRUS FORCE SNAP_DIR OUT_DIR SEEDS
python create_virus_input_files.py "[10]" 0.1 0.006 60000000 20000 7.906 16 0.1 ../sims/virus_sims/brush_eq_snapshots/mono100_k_10/seed_1 ../sims/new_virus_sims/mono100/mono100_k_10/mono100_k_10_vs2p5 "[1,3,5]"
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| K | Bending constants. **Must match the brush in SNAP_DIR** (not checked by the script) | same as the brush | Often |
| T | Temperature | 0.1 | Fixed |
| DT | Time step | 0.006 | Fixed |
| N_STEPS | Steps | 60000000 (20000000 before December 2026) | Sometimes |
| DUMP_FREQ | Dump interval, in steps | 20000 | Fixed |
| D_V | Virus contact diameter = vs × 3.1623, **not vs itself** | see below | Often |
| N_VIRUS | Number of viruses | see below | Follows D_V |
| FORCE | Downward force per virus (0 = none) | 0.1 | Sometimes (0.01 once) |
| SNAP_DIR | Folder with `data_file` and `eq_snapshot_{seed}` | `../sims/virus_sims/brush_eq_snapshots/<brush>/seed_1` | Often |
| OUT_DIR | Run folder | ends in `_vs{vs}`, e.g. `vs2p5` | Often |
| SEEDS | Virus seeds. Seed s starts from snapshot s | `[1,3]` up to `[1,3,5,7,9,10]` | Often |

| vs | 1 | 1.25 | 1.5 | 1.75 | 1.875 | 2 | 2.25 | 2.5 | 2.75 | 3 | 6 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D_V | 3.163 | 3.953 | 4.743 | 5.534 | 5.929 | 6.325 | 7.115 | 7.906 | 8.696 | 9.487 | 18.974 | 28.46 |
| N_VIRUS | 64 | 49 | 49 | 36 | 25 | 25 | 16 | 16 | 9 | 9 | 4 | 1 |

The dump group isn't an argument. It is set near the top of the script (`virus_atoms` now).

### `create_virus_continuation_files.py`: extend existing virus runs
```bash
python create_virus_continuation_files.py N_STEPS RUN_DIR [SEEDS]
python create_virus_continuation_files.py 40000000 ../sims/virus_sims/mono100/mono100_k_10/mono100_k_10_vs3 "[1,3]"
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| N_STEPS | Extra steps | 40000000 | Sometimes |
| RUN_DIR | Existing virus run folder | | Often |
| SEEDS | Seeds to extend. All seeds if left out | `[1,3]` | Often |

Run it only after the previous stage has finished. The stage number is worked out from the files present, so running it twice tries to create a further stage.

## Single-chain runs
### `create_single_chain_files.py`: free chains, to check persistence length against theory
```bash
python create_single_chain_files.py K T DT N_STEPS DUMP_FREQ NM PAIR WALLTIME OUT_DIR [N_CHAINS] [N_CORES]
python create_single_chain_files.py "[10,30]" 0.1 0.006 20000000 20000 100 wca 24:00:00 ../sims/single_chain_sims 50 8
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| K | Bending constants. **One run folder per value**, not one per polymer type | 0, 1, 5, 10, 30 | Often |
| T, DT | Temperature, time step | 0.1, 0.006 | Fixed |
| N_STEPS | Steps | 20000000 | Fixed |
| DUMP_FREQ | Dump interval, in steps | 10000 (1 chain), 20000 (50 chains) | Follows N_CHAINS |
| NM | Beads per chain | 100 | Fixed |
| PAIR | `none` (phantom chain) or `wca` (as in the brush) | both are run | Often |
| WALLTIME | `HH:MM:SS` | 24:00:00 | Fixed |
| OUT_DIR | Parent folder. Run folders are named automatically | `../sims/single_chain_sims` | Fixed |
| N_CHAINS | Independent chains | 1 or 50 | Sometimes |
| N_CORES | Cores | 1 (1 chain), 8 (50 chains) | Follows N_CHAINS |

It writes `job.pbs` itself, so `create_job_files.py` isn't needed. There are no seed folders.

### `tangent_correlation.py`: bond correlation and persistence length
```bash
python tangent_correlation.py OUT_NPZ DUMP [DUMP ...] [--skip F] [--end E] [--smax S] [--cmin C] [--k K ...] [--T T]
```
OUT_NPZ, DUMP and `--k` (one per polymer type, separated by spaces) change with the run. `--T` is 0.1. Single-chain jobs run it automatically with `--skip 0.2`. The other options are normally left at their defaults. It also works on brush dumps and snapshots. The persistence length is printed, so redirect the output to a `.txt` file to keep it.

## Jobs

### `create_job_files.py`: PBS job file for each seed
```bash
python create_job_files.py RUN_DIR WALLTIME N_FRAMES SIM_TYPE JOB_NAME [STAGE]
python create_job_files.py ../sims/brush_sims/mono100_eq2e8_k_10 200:00:00 200 brush mono100eq2e8k10
python create_job_files.py ../sims/new_virus_sims/mono100/mono100_k_10/mono100_k_10_vs2p5 200:00:00 100 virus nm100k10vs2p5
python create_job_files.py ../sims/virus_sims/mono100/mono100_k_10/mono100_k_10_vs3 200:00:00 100 virus mono100k10vs3 1
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| RUN_DIR | Folder that contains the `seed_n/` folders | | Often |
| WALLTIME | `HH:MM:SS` | 200:00:00 | Sometimes |
| N_FRAMES | Last frames used for p(z). No effect on virus runs with dump group `virus_atoms` | brush 200, virus 100 | Fixed |
| SIM_TYPE | `brush` or `virus`. A wrong value isn't caught, and the wrong analysis runs at the end of the job | | Follows the run |
| JOB_NAME | Short name. `_seed_n` is added | run name without underscores | Often |
| STAGE | Continuation number. Leave out for the first stage | 1 | Continuations only |

Cores (16) and memory (8 GB) are set in the script.

### `job_scheduler.py`: submit a list of jobs, a few at a time
```bash
find "$(realpath RUN_DIR)" -name job.pbs | sort -V >> JOB_LIST      # job_cont1.pbs for stage 1
screen -S sched
python job_scheduler.py JOB_LIST MAX_JOBS [POLL_SECONDS]
```
| Argument | Meaning | Usual value | Changes |
|---|---|---|---|
| JOB_LIST | Text file with one `.pbs` path per line | `../sims/virus_sims/mono100/job.txt` (also lists the `new_virus_sims` jobs) | Sometimes |
| MAX_JOBS | Most jobs queued or running at once, 16 cores each | 25 | Sometimes |
| POLL_SECONDS | Time between checks | left out (60) | Fixed |

- **First check for a running scheduler:** `ps -u $USER -o pid,etime,args | grep job_scheduler`. If one is running on the right list, append to that list, which is re-read every cycle. Never start a second one on the same list. MAX_JOBS applies per scheduler, so two lists can together exceed it.
- Appending to a list that a scheduler is using submits those jobs.
- To submit only some seeds, without the scheduler: `for s in 1 2 3; do (cd RUN_DIR/seed_$s && qsub job.pbs); done`. Don't also put these jobs in a list, or they run twice.

## Checking on jobs
```bash
qstat -u $USER                                   # S column: Q = queued, R = running
tail -n 1 SEED_DIR/progress.txt                  # % done and time left, updated every 10% (progress_cont1.txt for stage 1)
grep -E "ERROR|Total wall time" SEED_DIR/job.log # job_cont1.log for stage 1
```
- `job.log` appears only when the job ends. While it runs, look at `progress.txt` and `log.lammps`.
- "Total wall time" means LAMMPS finished. An `ERROR` line means it failed. Neither means it was stopped, usually by the walltime.
- LAMMPS can finish and the analysis still fail. Check that the result files exist (`*_heights.npz`, `*_virus_heights.csv`).
- A virus run that was stopped early has no `virus_final.data`. With dump group `virus_atoms` it can't be continued, so it has to be rerun from the start.
- To rerun a job that went through the scheduler, delete its line from `JOB_LIST.submitted`. If the scheduler has already exited, start it again.
- Cancel a job with `qdel JOB_ID`, only if the user asks for it.

## Analysis and status
The job files already run the first three. Run them by hand only if that step failed or a dump needs redoing. By hand, use the same Python as the jobs:
```bash
module load compiler/python3.8
PY=$HOME/venvs/lammps38/bin/python
$PY heights_calculate.py DUMP                 # brush dumps: eq_dump or prod_dump
$PY pz_calculate.py DUMP N_FRAMES             # brush production dump, N_FRAMES 200
$PY virus_heights_calculate.py DUMP           # virus dumps: dump or dump_cont{i}
$PY sim_masterlist.py ../sims ../sims/sim_masterlist.csv
```
DUMP is the path to the `.lammpstraj` file, not its folder. `sim_masterlist.py` covers only `brush_sims` and `virus_sims`, so `new_virus_sims` is missing from it.

## Before submitting
1. Check that the output folder doesn't already hold a run. The scripts overwrite `input_file`, `data_file` and `job.pbs` without warning.
2. Read `input_log.txt` (and `data_log.txt` for a brush) in one seed, and compare K, D_V, N_VIRUS, force, steps and snapshot with the request.
3. Check that K matches the snapshot folder, and SIM_TYPE matches the run.
4. Show the user the commands used and the number of jobs. Submit only if they have asked for that.
