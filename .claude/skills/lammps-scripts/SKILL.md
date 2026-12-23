---
name: lammps-scripts
description: Edit, debug, explain or create the Python scripts in scripts/ that generate LAMMPS data, input and PBS job files or process dump files. Use for any change to a script or to the LAMMPS commands it writes. Not for running simulations on the server or for notebook analysis.
---

# LAMMPS scripts

## Existing scripts
All are in `scripts/`. Exact arguments are in the usage or `# inputs:` comment and the `sys.argv` lines of each script.

| Script | Purpose | Writes |
|---|---|---|
| `wrapper_data_input_creation.py` | Runs the next two scripts for seeds 1..n | `seed_n/` folders |
| `create_brush_data_file.py` | Builds the initial grafted brush | `data_file`, `data_log.txt` |
| `create_input_files.py` | Brush run: minimise, equilibrate, production | `input_file`, `input_log.txt` |
| `create_brush_eq_snapshots.py` | Picks frames of a brush production dump as virus start states | `eq_snapshot_{n}.lammpstraj`, copy of `data_file` |
| `create_virus_input_files.py` | Virus run starting from a brush snapshot | `input_file`, `input_log.txt` per seed |
| `create_virus_continuation_files.py` | Next stage of an existing virus run | `input_file_cont{i}`, `input_log_cont{i}.txt` |
| `create_job_files.py` | PBS job: LAMMPS, then the analysis scripts | `job.pbs` or `job_cont{i}.pbs` |
| `heights_calculate.py` | z of each chain end, every frame | `<dump>_heights.npz` |
| `pz_calculate.py` | z of every atom, last N frames | `<dump>_pz.npz` |
| `virus_heights_calculate.py` | z of each virus, every frame | `<dump stem>_virus_heights.csv` |
| `create_single_chain_files.py` | Free chains, to check persistence length against theory. Also writes the job file | `data_file`, `input_file`, `input_log.txt`, `job.pbs` per k |
| `tangent_correlation.py` | Bond correlation C(s) and persistence length from a dump | the `.npz` named in the command, results printed |
| `job_scheduler.py` | Submits listed jobs, up to a maximum at once | `<job list>.submitted` |
| `sim_masterlist.py` | Status table of all runs | CSV |

## Workflow
Every step works on `seed_n/` folders. Virus runs start from an equilibrated brush, so the brush part always comes first.

```
BRUSH
wrapper_data_input_creation.py            (run from scripts/: it calls the next two by relative path)
  ├─ create_brush_data_file.py            → data_file
  └─ create_input_files.py                → input_file
create_job_files.py ... brush             → job.pbs
  job: LAMMPS                             → eq_dump, eq_final.data, prod_dump
       heights_calculate.py               ← eq_dump, prod_dump
       pz_calculate.py                    ← prod_dump

VIRUS
create_brush_eq_snapshots.py              ← prod_dump and data_file of ONE brush seed
                                          → eq_snapshot_{1..N}, data_file
create_virus_input_files.py               ← eq_snapshot_{s}, data_file (virus seed s uses snapshot s)
                                          → input_file per seed
create_job_files.py ... virus             → job.pbs
  job: LAMMPS                             → dump, virus_final.data/.restart
       virus_heights_calculate.py         ← dump
       heights_calculate.py, pz_calculate.py   (only if the dump group is "all")

CONTINUATION (stage i, repeat as needed)
create_virus_continuation_files.py        ← stage-0 input_file, virus_final of stage i-1 (or its last dump frame)
                                          → input_file_cont{i}
create_job_files.py ... virus ... i       → job_cont{i}.pbs, then as for VIRUS with _cont{i} names

SINGLE CHAIN (separate from the brush and virus runs)
create_single_chain_files.py              → data_file, input_file, job.pbs
  job: LAMMPS                             → dump
       tangent_correlation.py             ← dump

ANY TIME
job_scheduler.py                          ← text file listing .pbs paths
sim_masterlist.py                         ← logs, job files and qstat for all runs
```

The analysis scripts run inside the PBS job, by absolute path to `scripts/`. Changing one also affects jobs that are already queued.

## What depends on what
Check these before changing an output, a file name or a line of generated LAMMPS input:

- **Virus `input_file` text** is parsed by `create_virus_continuation_files.py`, which matches the start of lines such as `velocity all create`, `fix 1 all langevin`, `fix prog`, `dump traj_dump` and `mass`, and replaces fields by position. `create_job_files.py` also reads the dump group from the `dump traj_dump` line.
- **Log keys** (`input_log.txt`, `input_log_cont{i}.txt`) are read by `sim_masterlist.py`.
- **Dump columns** `id mol type x y z` are read by the snapshot, continuation and analysis scripts.
- **Atom types and mol ids** (base `2k-1`, chain `2k`, virus `2N+1` with mol id 0) are assumed by the analysis scripts.
- **Force field, walls and thermostat** are written separately in `create_input_files.py` and `create_virus_input_files.py`. A change to the brush model normally has to go in both. `create_single_chain_files.py` has its own copy of the force field and thermostat.
- **Argument order** of the two brush scripts is repeated in the wrapper.
- **Output names and formats** (`.npz` keys, CSV columns) are read by the analysis notebook.

## Known issues and gotchas
- `pz_calculate.py`: the virus type 2N+1 is counted as an extra polymer type, so dumps with all atoms get a `type_{N+1}` key that holds the viruses.
- The virus `input_log.txt` line "Checkpoints: virus.restart.1/.2 every ... steps" is stale. The input file has no `restart` command, so only the final restart/data files are written.
- `create_input_files.py` still has old "NOTE: change this when adding viruses" comments. Viruses are handled in `create_virus_input_files.py` instead.
- Brush setup is not reproducible from a seed number (it uses unseeded `np.random`). Virus inputs are reproducible: the RNG is seeded by the seed number, and by (seed, stage) for continuations.
- Virus dumps with `virus_atoms` only can't give brush heights or p(z) during penetration. Change `dump_group` to `"all"` if a run needs them (much larger files).
- Minimisation is deliberately left out of virus runs. It ignores the walls, which let atoms escape through the lower boundary.

## Editing a script
1. Read the whole script and anything that depends on the part being changed.
2. Make the smallest change that does the job. Keep existing arguments and defaults working, because old runs are continued with these scripts. Add new arguments at the end.
3. Say so if a change alters the physics, or makes new runs not comparable with old ones.

## Creating a script
- First check whether a small addition to an existing script would do.
- Match the existing style: plain script, `sys.argv` inputs, `parse_array` for `[a,b]` arguments, numpy and the standard library only, a usage comment at the top.
- Anything that sets up a simulation also writes its settings to a log file.
- Read dumps frame by frame. They can be too large to load whole.
- Keep to Python 3.7 syntax: `python` on the server login node is 3.7, and the job files use 3.8.
- Add a `!name.py` line to `.gitignore`, and a row to the table above.

## LAMMPS documentation
Official docs: https://docs.lammps.org/ (command pages are named like https://docs.lammps.org/fix_langevin.html).

- Look up the command's page when adding a command, changing its arguments, or unsure of syntax, defaults or restrictions. Don't rely on memory for these.
- The site describes the newest LAMMPS release. The server runs **stable_2Aug2023**, so check the page for "New in version", "Changed in version" and "Removed in version" notes dated after that.
- Tell the user which page a new command was checked against.

## Checking the result
- Generate files into a temporary folder with a small case (e.g. `SQRT_NP` 4, short chains, few steps), and read the generated input, not only the exit code.
- For an edit, compare the output before and after, and confirm only the intended lines changed. Brush scripts use unseeded random numbers, so chain order and LAMMPS seeds differ between runs.
- For an analysis script, test on a small dump whose answer is known.
- Generating a file doesn't show that LAMMPS accepts it. If it hasn't been run in LAMMPS, say so.
