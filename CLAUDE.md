# Polymer brush model of the glycocalyx (undergraduate thesis)

## Project summary
The glycocalyx is the layer of sugar-rich polymers on the outside of cells. This project models it as a **polymer brush**: bead-spring chains grafted at one end to a flat surface. It uses LAMMPS molecular dynamics in LJ units. The two main questions are:
1. **Brush structure.** How do chain length, polydispersity (monodisperse vs. mixed-length brushes) and bending stiffness change the brush height, the monomer density profile p(z) and the chain-end distribution p_e(z)?
2. **Virus penetration.** How easily can a virus, modelled as a single large bead, get into the brush? This depends on virus size, a constant push force (or no force) and the brush properties above. The current focus is the critical virus size for penetration, first on mono100 and then on mixed brushes and at different forces.

Python scripts in `scripts/` generate the LAMMPS data, input and PBS job files and run the analysis. The simulations run on an HPC cluster with a PBS/Torque queue. Analysis is done locally in a Jupyter notebook. Check the official LAMMPS docs whenever command syntax or behaviour is uncertain.

## Response style
- Concise, clear, simple language.
- No patronising tone, no unnecessary praise.
- Avoid LLM-isms ("not X, but Y" constructions, overusing words like "genuinely").

## Repo and git
- `.gitignore` ignores **everything** and whitelists files by name. A new script (or any new tracked file) needs a `!name` line in `.gitignore`, or git won't see it.
- All tracked code is in `scripts/`. Simulation data, notebooks and results are never committed.

## File structure

### Server (user `ayush.gurule`, PBS head node `master`)
```
~/physics-of-the-glycocalyx/            # clone of this repo
├── scripts/                            # the scripts below; job files call the analysis scripts here by absolute path
└── sims/
    ├── brush_sims/<run>/seed_n/        # e.g. mono100_k_5, mixed_25_175_k_0_10
    └── virus_sims/
        ├── mono100/mono100_k0/mono100_vs{vs}_f10/seed_n/
        ├── mono100/mono100_k_{k}/mono100_k_{k}_vs{vs}/seed_n/
        ├── mixed_25_175/vs{vs}_k00/seed_n/        (same for mixed_50_150, mixed_75_125)
        └── mixed_50_150/mixed_50_150_vs6_f{1,10}/seed_n/   (old runs, different vs units, see below)
```
- Folders named `brush_eq_snapshots` hold only snapshot inputs for virus runs. `sim_masterlist.py` skips them.
- Python on compute nodes: `module load compiler/python3.8`, then `$HOME/venvs/lammps38/bin/python` (it has numpy). LAMMPS: `module load compiler/gcc-12.0 compiler/openmpi-3.1.6 apps/lammps-stable_2Aug2023`. The executable is `lmp`.

### Local (Windows, `C:\Users\ayush\Documents\GitHub\physics-of-the-glycocalyx`)
- `scripts/`: tracked code.
- `hpc_result_files/`: analysis outputs copied from the server (`*_heights.npz`, `*_pz.npz`, `*_virus_heights.csv`), usually without the dumps. Also holds `sim_masterlist.csv` and a few `eq_snapshot_*.lammpstraj` files.
  - `analysis.ipynb`: the main analysis notebook.
  - `brush_sims/<run>/seed_n/`. Local run names drop the underscores: `mixed25175_k_0_10` here, `mixed_25_175_k_0_10` on the server.
  - `virus_sims/mono100_k/mono100_k{k}/vs{..}/seed_n/`. On the server this is `mono100/mono100_k_{k}/mono100_k_{k}_vs{..}/`.
  - `virus_sims/mono100_k0/mono100_vs{..}_f10/`, `virus_sims/mixed_{a}_{b}/vs{..}_k00/seed_n/`.
- `eq_times`: notes on equilibration lengths. 2.5e7 steps was **not enough** for stiff chains (k ≥ 1). Brush runs now use 5e7 equilibration steps.
- `results/`, `results2/`, `sandbox_dir/`, `testing.ipynb`, `mono_10.input`, `find_end_points.py`: early prototypes. They're not part of the current pipeline.

## Run naming
- `mono100`: monodisperse brush, N = 100 beads per chain.
- `mixed_25_175` (local `mixed25175`): 50/50 mixture of N = 25 and N = 175 chains (mean 100). The same pattern applies to `50_150`, `75_125` and `90_110`.
- `_k_{k}` / `_k_0_10` / `k00`: bending constants, one per polymer type. `k00` = 0 for both types.
- `vs{x}`, with `p` as the decimal point (`vs2p5` = 2.5): virus size. **In current runs vs is in units of the grafting spacing**: d_v = vs × 1/√g_rho = vs × 3.1623 (e.g. vs2 → d_v = 6.325). The old `mixed_50_150_vs6_f*` runs used units of the monomer diameter instead (d_v = 6 × 1.12246 = 6.735).
- `f{x}`: force label = force × 100 (`f10` → force 0.1, `f1` → 0.01).
- Seeds: brush runs use `seed_1..seed_5`. Virus runs use seeds `1, 3, 5, 7, 10`. A virus seed number is also the index of the brush snapshot it starts from.

## Model conventions
- Square box, L = √(N_chains / g_rho). Chains are grafted on a square xy grid at z = 0.5. Chain types are shuffled randomly over grid sites. Chains start straight up along z with bond length 1.12246.
- Brush box height = 1.1 × the fully extended length of the longest chain (1.1 × 1.12246 × max Nm). Brushes made before 2026-12-10 used 1.5×.
- `processors * * 1` in every brush, virus and continuation input splits the domain grid in x and y only (4×4×1 on 16 cores). The brush fills only the lower part of the box, so slicing in z left domains empty. Continuations of older virus runs get the line added automatically if their `input_file` lacks it.
- `units lj`, `boundary p p f`, `atom_style molecular`. FENE bonds (`bond_coeff 1 30.0 1.5 1.0 1.0`). `angle_style cosine/squared`, with one angle type per polymer type, coefficient k, θ0 = 180. WCA pairs (`lj/cut` at 2^(1/6)σ, shifted).
- Langevin thermostat (damping 100·dt) + `fix nve`. Base atoms are frozen (`setforce 0`, zero velocity). Reflecting walls at zlo/zhi.
- **Atom types:** N polymer types → 2N+1 atom types. Polymer type k: `2k-1` = grafted base atom, `2k` = the rest of the chain. `2N+1` = virus. Each chain is one mol id (from 1). Viruses get mol id 0 (the `create_atoms` default).
- Dumps: `custom ... id mol type x y z`, sorted by id.
- Every generating script writes a log (`data_log.txt`, `input_log.txt`, `input_log_cont{i}.txt`). The masterlist reads parameters from these logs, so don't rename their keys.

## Scripts

Array arguments use the format `[a,b,c]`, with no spaces. **Scalars are also given in brackets** wherever the script uses `parse_array` (e.g. `[0.1]`). In bash, quote them (`'[0.1]'`) so the shell never treats them as glob patterns.

### Brush pipeline
1. **`wrapper_data_input_creation.py`** loops over `seed_1..seed_n` and calls the next two scripts. It calls them by relative path, so **run it from `scripts/`**.
   ```
   python wrapper_data_input_creation.py SQRT_NP MIXED G_RHO [Nm] [Np] [k] [T] [dt] [EQ_STEPS] [EQ_DUMP_FREQ] [PROD_STEPS] [PROD_DUMP_FREQ] OUT_DIR N_SEEDS
   ```
   Note: the order here (G_RHO before Nm/Np) differs from `create_brush_data_file.py`. The wrapper reorders the arguments itself.
2. **`create_brush_data_file.py SQRT_NP MIXED [Nm] [Np] G_RHO [k] OUT_DIR`** writes `data_file` and `data_log.txt`. `MIXED` is only recorded in the log. Grid shuffling is unseeded.
3. **`create_input_files.py [k] [T] [dt] [EQ_STEPS] [EQ_DUMP] [PROD_STEPS] [PROD_DUMP] OUT_DIR`** writes `input_file` and `input_log.txt`. The run goes: minimise → equilibrate (`eq_dump.lammpstraj`) → `write_data eq_final.data` → production (`prod_dump.lammpstraj`). Progress goes to `progress.txt` every 10%. LAMMPS random seeds are unseeded `np.random`.

### Virus pipeline
4. **`create_brush_eq_snapshots.py IN_SEED_DIR N_SNAP OUT_DIR`** picks N_SNAP evenly spaced frames from `prod_dump.lammpstraj` and writes `eq_snapshot_{1..N}.lammpstraj` with the timestep reset to 0. It also copies `data_file`. N_SNAP must be ≥ the largest virus seed number (10).
5. **`create_virus_input_files.py [k] [T] [dt] [N_STEPS] [DUMP_FREQ] [D_V] [N_VIRUS] [FORCE] SNAP_DIR OUT_DIR [seeds]`**
   - For each seed it creates `seed_{s}/` and copies `data_file` and `eq_snapshot_{s}` into it. The start state comes from `read_data` + `read_dump`.
   - D_V is the virus **contact** diameter. Virus mass = d_v / 1.12246. Viruses go on an even xy grid (error if the grid spacing < d_v), with their bottoms 1σ above the highest polymer bead. The box top and a virus-only reflecting wall sit 1σ above the viruses' tops.
   - WCA σ per pair is set so the WCA minimum equals the contact distance: virus–virus d_v, virus–polymer (d_p + d_v)/2.
   - `neighbor 1.0 multi` + `comm_modify mode multi cutoff/multi * 3.0`. This keeps the large virus cutoffs from slowing the polymer neighbour lists.
   - No minimisation. Constant −z `addforce` of size FORCE (0 = no-force mode). A single run writes `dump.lammpstraj` and ends with `virus_final.restart` + `virus_final.data`.
   - `dump_group` is hard-coded near the top: `"virus_atoms"` (current) or `"all"` (runs before 2026-12, so those dumps include the brush).
6. **`create_virus_continuation_files.py [N_STEPS] RUN_DIR [seeds]`** writes `input_file_cont{i}` + `input_log_cont{i}.txt` for the next stage in each seed. Stage i writes `dump_cont{i}.lammpstraj`, `progress_cont{i}.txt` and `virus_final_cont{i}.data/.restart`.
   - It starts from the previous `virus_final*.data`. If that doesn't exist (old runs), it uses the last complete frame of the previous dump. That needs dump group `all`; velocities are redrawn and image flags reset.
   - Force field, fixes and dump settings are copied from the stage-0 `input_file`. Langevin seeds are new and the timestep continues.
   - The first frame of a continuation dump repeats the last frame of the previous stage. Drop one of them when joining stages (the notebook already does this).

### Job files
7. **`create_job_files.py RUN_DIR WALLTIME N_FRAMES SIM_TYPE JOB_NAME [STAGE]`** writes `job.pbs` (or `job_cont{i}.pbs` for STAGE i, virus only) in every `seed_*` that has the stage's input file. Seeds without one are skipped.
   - PBS settings: `-q cpu`, `nodes=1:ppn=16`, `mem=8gb`, `mpirun -np 16 lmp < input_file`. The core count is `N_CORES` at the top of the script. Before 2026-12-10 it was 8 cores and 4 GB. 16 cores with the x–y grid ran ~3.4× faster than 8 cores with the default grid. The log goes to `seed_n/job{suffix}.log` (the masterlist relies on this path). The job name is `{JOB_NAME}_seed_n{suffix}`.
   - After LAMMPS finishes, the job runs the analysis using absolute paths to this `scripts/` folder. Moving the scripts or sims folders breaks existing job files.
     - `brush`: `heights_calculate.py` on the eq and prod dumps, then `pz_calculate.py` on prod.
     - `virus`: `virus_heights_calculate.py`. Brush heights/pz are added only if the dump group is `all`.
   - N_FRAMES is the number of **last frames** `pz_calculate.py` uses. It counts frames, not timesteps, despite the old name `N_DUMP_STEPS`.

### Analysis
- **`heights_calculate.py DUMP`** → `DUMP_heights.npz`: the z of each chain's last bead (highest id per mol), every frame. Keys are `timesteps` and `type_k` (frames × chains). It gives the brush height vs. time and p_e(z). It reads only even types, so viruses are ignored.
- **`pz_calculate.py DUMP N`** → `DUMP_pz.npz`: the z of every atom over the last N frames, per polymer type, for p(z). Base atoms are included. **Known bug:** the virus type 2N+1 maps to "polymer type N+1", so virus dumps with all atoms get an extra `type_{N+1}` key that holds the viruses.
- **`virus_heights_calculate.py DUMP`** → `{dump stem}_virus_heights.csv`: one row per frame, columns `timestep,z_<id>,...`. Virus atoms are those with mol id 0. It works with both dump groups.
- **`tangent_correlation.py OUT_NPZ DUMP [DUMP ...] [--skip F] [--end E] [--smax S] [--cmin C] [--k K ...] [--T T]`**: bond tangent correlation C(s) = ⟨t_i·t_{i+s}⟩ per polymer type. It prints l_p two ways: local (−⟨b⟩/ln C(1)) and from an exponential fit over s where C > cmin. With `--k --T` it also prints the theory value for cosine/squared (θ0 = 180, freely rotating chain, K = k/T). Minimum image is applied in periodic directions; virus atoms (mol 0) are ignored. npz keys: `s`, `C_type_p` (frames × s), `b_type_p`, `n_chains_type_p`.
  - Brush results (10 eq snapshots per k, in `brush_eq_snapshots/mono100*/seed_1/eq_snapshots_tangent.txt`): local l_p matches theory within ~4%. The full-range fit is 5–10× too large, because stretching in the brush leaves C(s) on a plateau instead of decaying to zero.

### Single-chain check: `create_single_chain_files.py`
```
python create_single_chain_files.py [k] [T] [dt] [N_STEPS] [DUMP_FREQ] [Nm] PAIR WALLTIME OUT_DIR [N_CHAINS=1] [N_CORES=1]
```
- Writes one free (not grafted) chain per k in `OUT_DIR/N{Nm}_k{k}_{PAIR}/`, with the brush force field, in a periodic 200³ box. Chains start in an equilibrium freely-rotating-chain conformation (bond angles drawn from p(u) ∝ exp(−K u²), u = 1 − cos φ; overlaps redrawn for wca). A straight start (used in the 1-chain runs) relaxes too slowly for k ≥ 10: C(s ≈ l_p) still drifted after 2e7 steps and the fit came out 10–40% high. `PAIR none` = phantom chain (`pair_style zero`, should match theory exactly); `wca` = WCA as in the brush.
- N_CHAINS > 1 puts independent chains on an xy grid in one box (folder suffix `_{N}ch`). `neigh_modify exclude molecule/inter all` switches off pairs between chains, so each is still a free chain. Needed for k ≥ 10: one chain gives too few independent samples of bends on the scale of l_p, and the exponential fit is noise.
- `job.pbs` uses N_CORES cores (`processors * * 1` if > 1), then runs `tangent_correlation.py` (first 20% of frames dropped) into `tangent_correlation.txt`. 2e7 steps of one chain took ~2.4 h on a compute node.
- Runs in `sims/single_chain_sims/`: 1 chain for k = 0, 1, 5, 10, 30 (none and wca; 2e7 steps, dump every 1e4); 50 chains for k = 10, 30 (8 cores, dump every 2e4).
- Result (1 chain): local l_p matches theory within 1% for all k, with and without WCA. The fit works for k = 1, 5.

### Scheduler: `job_scheduler.py`
Keeps at most MAX_JOBS of your listed jobs queued or running, so the queue isn't flooded.
```
python job_scheduler.py JOB_LIST MAX_JOBS [POLL_SECONDS=60]
```
- JOB_LIST is a text file with one `.pbs` path per line (`#` comments allowed). Relative paths are resolved against the list's folder. The list is **re-read every cycle**, so jobs can be appended while it runs.
- Submitted jobs are recorded in `JOB_LIST.submitted` (`path job_id`). A restarted scheduler skips those jobs. To resubmit a job, delete its line there. A failed qsub (or a missing file) is recorded as `FAILED` and **not retried** until you delete that line.
- It checks status with `qstat -f <id>`. A job counts as finished on "unknown job" or state C/F. Unclear qstat output counts as still active, to avoid over-submitting. Each job is submitted with `qsub` from its own folder.
- It exits once every listed job has been submitted and has finished. Run it inside `screen`/`tmux`.

### Masterlist: `sim_masterlist.py`
Builds a status table of every simulation.
```
python sim_masterlist.py ~/physics-of-the-glycocalyx/sims OUT_CSV
```
- One row per seed **and stage** under `sims/brush_sims` and `sims/virus_sims`.
- Columns: category, run, seed, stage, bending_k, vs, virus_diameter, n_virus, force, temperature, dt, steps, dump_group, input_file, job_file, status, progress_%, wall_time, job_id, analysis_output, path.
- Status values: `no input`, `no job file`, `not run`, `queued`/`running`/`held`/... (matched in `qstat -f` by the job's Output_Path), `completed` ("Total wall time" in the job log, no `ERROR`), `failed` (an `ERROR` line), `incomplete` (no "Total wall time", e.g. killed at walltime), `started (no job log)`.
- `vs` is parsed from the run path (`vs(\d+(p\d+)?)`). Everything else comes from the input logs.
- **It isn't updated automatically.** Re-run it on the server whenever you need current status, then copy the CSV to local `hpc_result_files/sim_masterlist.csv`. The local copy is only a snapshot from the last copy.
- It crashes if no seed folders are found, because it reads `rows[0]` for the header.

## Typical server workflow
```bash
cd ~/physics-of-the-glycocalyx/scripts

# 1. brush (example: mixed 50/150, k = 0 and 10, 5 seeds)
python wrapper_data_input_creation.py 20 true 0.1 '[50,150]' '[200,200]' '[0,10]' '[0.1]' '[0.006]' '[50000000]' '[EQ_DUMP]' '[2500000]' '[PROD_DUMP]' ../sims/brush_sims/mixed_50_150_k_0_10 5
python create_job_files.py ../sims/brush_sims/mixed_50_150_k_0_10 WALLTIME N_FRAMES brush mixed50150k010

# 2. snapshots from one equilibrated brush seed
python create_brush_eq_snapshots.py ../sims/brush_sims/mono100_k_5/seed_1 10 SNAP_DIR

# 3. virus runs (example: mono100 k=5, vs6 → d_v = 6 × 3.1623 = 18.974, 4 viruses, force 0.1)
python create_virus_input_files.py '[5]' '[0.1]' '[0.006]' '[60000000]' '[DUMP_FREQ]' '[18.974]' '[4]' '[0.1]' SNAP_DIR ../sims/virus_sims/mono100/mono100_k_5/mono100_k_5_vs6 '[1,3,5,7,10]'
python create_job_files.py ../sims/virus_sims/mono100/mono100_k_5/mono100_k_5_vs6 WALLTIME N_FRAMES virus m100k5vs6

# 4. continuation (stage 1, 4e7 more steps)
python create_virus_continuation_files.py '[40000000]' ../sims/virus_sims/mono100/mono100_k_5/mono100_k_5_vs6 '[1,3]'
python create_job_files.py ../sims/virus_sims/mono100/mono100_k_5/mono100_k_5_vs6 WALLTIME N_FRAMES virus m100k5vs6 1

# 5. queue through the scheduler
find ~/physics-of-the-glycocalyx/sims/virus_sims/mono100/mono100_k_5/mono100_k_5_vs6 -name 'job*.pbs' >> jobs.txt
screen -S sched
python job_scheduler.py jobs.txt 10            # detach: Ctrl-a d, reattach: screen -r sched
                                               # each job now takes 16 cores, so MAX_JOBS uses twice the cores it did at 8

# 6. status table
python sim_masterlist.py ~/physics-of-the-glycocalyx/sims ~/physics-of-the-glycocalyx/sims/sim_masterlist.csv
```

## Settings used so far
| | Value |
|---|---|
| Chains | 400 (SQRT_NP = 20) |
| Grafting density g_rho | 0.1 → box 63.25 × 63.25, grafting spacing 3.162 |
| Chain lengths | mono: 50, 75, 100, 125, 150. Mixed (Np = [200,200]): 25/175, 50/150, 75/125, 90/110 |
| Bending k | 0 (flexible), 1, 5, 10, 30. Mixed series: 0/0 and 0/10. Effective stiffness is k/T = 10k (T = 0.1). Theory l_p ≈ 5.1, 12.0, 17.2, 30.2 bonds for k = 1, 5, 10, 30 |
| Temperature | 0.1 |
| dt | 0.006 |
| Brush steps | eq 5e7 (2.5e7 too short for stiff chains), prod 2.5e6 |
| Virus steps | stage 0: 2e7 (6e7 for the vs6/vs9 runs). Stage-1 continuations: 4e7 |
| Virus sizes (vs) | 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 6, 9 |
| n_virus | vs1: 64. vs1.25–1.5: 49. vs1.75: 36. vs2: 16, 25 or 36 depending on the run. vs2.5–3: 16. vs6: 4. vs9: 1 |
| Force per virus | 0.1 (mostly). 0.01 in one old run |
| Virus dump group | `all` for older runs, `virus_atoms` from the vs6/vs9 runs on |
| Cores / memory per job | 16 cores, 8 GB (8 cores, 4 GB before 2026-12-10) |
| Run times (old 8-core setup) | brush 28–57 h. Virus 2e7 steps 15–32 h. Virus 4e7-step continuation 50–76 h. Expect roughly 3× faster on 16 cores |

## Notebook (`hpc_result_files/analysis.ipynb`)
- `run_data(eq_heights, prod_heights, prod_pz, n_types)` loads the npz files. Passing a list of files combines seeds along the chain axis (timesteps must match). Methods: `check_eqbm` (mean height vs. time), `pz_hist`, `pez_hist`, `*_vf` variants. `make_color_strip` draws density strips.
- `virus_data(csv)` provides `plot_all_h`, `plot_h`, `hist` (all rows, including the initial approach) and `end_hist`. A list combines seeds. A nested list joins one seed's stages in time and drops each continuation's repeated first frame. `load_virus(run, seeds, n_cont)` builds paths under `virus_sims/`.
- `volume_fraction_constant` hard-codes 400 chains and g_rho = 0.1. The `*_vf` histograms also pass `density=True`, which overrides their weights.

## Known issues and gotchas
- `pz_calculate.py`: the virus type is counted as an extra polymer type (see above).
- The virus `input_log.txt` line "Checkpoints: virus.restart.1/.2 every ... steps" is stale. The input file has no `restart` command, so only the final restart/data files are written.
- `create_input_files.py` still has old "NOTE: change this when adding viruses" comments. Viruses are handled in `create_virus_input_files.py` instead.
- Brush setup is not reproducible from a seed number (it uses unseeded `np.random`). Virus inputs are reproducible: the RNG is seeded by the seed number, and by (seed, stage) for continuations.
- Virus dumps with `virus_atoms` only can't give brush heights or p(z) during penetration. Change `dump_group` to `"all"` if a run needs them (much larger files).
- Minimisation is deliberately left out of virus runs. It ignores the walls, which let atoms escape through the lower boundary.

## Planned work
- Virus–polymer Morse attraction on top of WCA (r_0 = WCA minimum, strength as an input). Always define both the force and Morse terms, and switch off the unused one by setting it to zero.
  **Caveat to flag whenever relevant:** with WCA + Morse both on, the repulsive core is stiffer than with WCA alone. Revisit this for high Morse strengths.
- Notebook TODOs: x–z plots for mixed brushes. Critical virus size without force on mono100, then on mixed brushes, then at different forces. Rerun the k-series brushes with longer equilibration.
- Run the remaining seeds (3–5 for brushes, 5/7/10 for many virus runs) that the masterlist shows as `not run`.
