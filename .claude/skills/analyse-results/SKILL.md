---
name: analyse-results
description: Analyse or plot brush and virus simulation results in hpc_result_files/analysis.ipynb. Has the notebook's map and functions, the agreed definitions (penetrated, halfway, levelled off, touch height) and the rules for comparing runs. Use for any plot, calculation, notebook edit or recap of a past result. For finding or downloading files use sync-results. For the analysis scripts that run on the server use lammps-scripts.
---

# Analysing results

## Working in the notebook
The notebook is `C:\Users\ayush\Documents\GitHub\physics-of-the-glycocalyx\hpc_result_files\analysis.ipynb`. It isn't in git, so a bad save can't be undone, and the user often has it open.

1. Read the cells you need from the current file each time. It changes often, so don't rely on this skill for exact code or cell positions.
2. Copy it to the scratchpad. Edit and run the copy there, with `hpc_result_files/` as the working directory (paths in the notebook are relative to it).
3. Check the numbers, look at the plots, and check that the output of existing cells hasn't changed unless it was meant to.
4. Save back only if the original is still identical to your copy of it. If it isn't, redo the edit on the new version. Save the new cells with their outputs, and keep the format (indent 1, `ensure_ascii=False`).
5. Tell the user to reload the notebook from disk.

- Add new cells, next to related ones. Change or delete the user's cells only if asked.
- Helper functions and classes stay in the notebook for now. The user may move them to a `.py` file later.
- Python: `C:\Users\ayush\miniconda\envs\summer24\python.exe` (numpy, scipy, matplotlib, pandas, nbformat, nbconvert). Set `PYTHONIOENCODING=utf-8` when printing cells.
- To test a virus cell, run the setup and function cells (everything before "Load brush data") and the cells after "Virus simulations". This takes about 20 s. Loading the brush data is only needed for brush plots.

## Notebook map
| Section | Contents |
|---|---|
| Setup | imports, `run_data`, `load_brush`, `load_brush_height`, `virus_data`, `load_virus`, the normalising functions, `make_color_strip` |
| Load brush data, Equilibration checks | brush objects such as `mono100_k_5_data`, height vs time |
| Monodisperse, Mixed brushes, Bending stiffness, Density strips | p(z), p_e(z), brush height vs k, tangent correlation |
| Virus simulations | loads the 2e7-step runs, height histograms |
| Continued virus runs | the same runs continued to 6e7 steps (`..._long`) |
| Penetration vs virus size | older plots, using the old criterion |
| New virus runs, new criterion | current results: penetration vs size, k and time, halfway vs k, normalised heights |

| Object | Contents | Brush eq. steps |
|---|---|---|
| `new_virus[k][vs]` | k = 1, 5, 10, 30, 6e7 steps | 2e8 |
| `through_runs[k]` = (vs list, data list) | `new_virus` plus the full-length k = 50 to 800 runs. **Use this for current results** | 2e8 |
| `eq2e8_virus[k][i]` | k = 50, 100, 300, 800, **cut at 2e7 steps**. `i` is the position in `eq2e8_vs` | 2e8 |
| `long_runs[label]` = (vs list, data list) | every older 6e7-step run. Labels `k0`, `k1`, ..., `k50 (eq 2e8)` | 5e7 for k = 1 to 30, 2e8 for k ≥ 50 |

## Loading data
- `load_brush(run, seeds, n_types)` loads `brush_sims/<run>/seed_<s>/` into a `run_data` object. It needs the eq heights, prod heights and prod p(z) files.
- `load_virus(run, seeds, n_cont, virus_diameter, max_step, brush_k)` loads `virus_sims/<run>/seed_<s>/` into a `virus_data` object. For the newer runs start `run` with `../new_virus_sims/`.
  - `n_cont`: number of continuation stages to join on. `max_step`: drop everything after this step.
  - `virus_diameter` = vs × 3.1623. Needed for penetration.
  - `brush_k`: k of the mono100 brush. Needed for halfway, which is `nan` without it (e.g. mixed brushes).
- Seeds are combined along the virus axis, so all seeds must have the same timesteps.
- `mono100_brush_heights.csv` (columns `k,height,std,eq_steps,run`) has the mean chain-end height of each mono100 brush, from seed 1's production run. A new k needs a new row before its virus runs can be loaded with `brush_k`. The k = 10 row was calculated on the server.

## Definitions
Heights in the data are of the virus **centre**. Virus bottom = centre − d_v/2.

| Term | Definition | Where |
|---|---|---|
| Penetrated | the virus bottom, averaged over blocks of 1e6 steps, stays below 3 + 1.6 d_v for the last 1e7 steps. Covers the surface and one stacked layer | `prop_N_v_through`, `virus_through` |
| Halfway | the virus centre, averaged over the last 1% of frames, is at or below half the brush height for that k | `prop_N_v_halfway`, `half_limit` |
| Levelled off | every block in the last 1e7 steps is within max(3, d_v/2) of their mean, extended back for as long as that holds | `virus_eq_height` (centre), `virus_eq_time` |
| State | `surface`, `stacked`, `low` (penetrated, still changing height), `stuck` (level higher up, may be temporary), `moving` | `virus_state` |
| Touch height | the mean falling speed of all viruses of one size and k drops below 70% of free fall | `touch_height(data, virus_diameter)` |
| Normalised height | virus bottom ÷ its height at touch, with time counted from touch | `normalise_heights(data, virus_diameter)` returns t, z, touch height |
| Penetrated by time t | the penetration criterion applied as if the run ended at t (from 1e7 steps on) | `through_vs_time(data, virus_diameter)` returns t, proportion |

- Stacked viruses count as penetrated (the user's decision).
- Flat height alone doesn't mean penetrated: viruses also level off on top of the brush or partway down.
- `prop_N_v_penetrated` is the **old** criterion (bottom below a fixed 4.22). It misses stacked viruses and some that are on the surface. Don't use it for new results.
- The limits were chosen from 6e7-step mono100 runs with force 0.1, vs1 to vs3. Check them against the trajectories before using them for other sizes, forces or mixed brushes.
- `touch_height` and `normalise_heights` assume force 0.1 and dt 0.006. Pass `force=` or `dt=` if a run differs. They don't work for runs without a force.
- Brush height = mean z of the chain ends over the production run. A brush is equilibrated when its mean height vs time is flat (`check_eqbm`, judged by eye). 5e7 steps wasn't enough for k ≥ 1, so use the 2e8-step brushes.

## Comparing runs
- Penetration is compared **at the same run time**. Slower penetration for some size and k is a real result, so don't call it unfinished or suggest running until every virus settles.
- Compare only runs with the same length, force and brush equilibration. Don't mix 2e7- and 6e7-step runs, or `virus_sims` and `new_virus_sims` for k = 1 to 30.
- Give the run time and the number of viruses with every proportion.
- Put error bars on every proportion: `wilson(p, n)`, a 68% interval. Viruses in one run affect each other, so the real uncertainty is larger. Don't rank points whose error bars overlap.
- Use measured values only. If a run is missing, leave the point out and say so.

## Known problems
- In the older penetration vs size plots, the values for k = 1 to 30 at vs1 to vs1.75 are typed in as 1, not measured.
- The mean height plot titled "Virus size 3 -- avg. penetration (adjusted)" shows vs2.5 runs (vs2 for k = 0), scaled by the highest mean height instead of the height at touch.
- `pez_hist_vf` passes `density=True`, which cancels its volume fraction weights (`pz_hist_vf` is fine). `volume_fraction_constant` assumes 400 chains and g_rho = 0.1.
- A virus on top of two others isn't counted as penetrated. Height alone can't tell it from a stuck one, and the CSVs have no x and y. The dumps on the server do.

## Recapping an old result
1. Find the run with `sync-results`, and the matching cells in the notebook.
2. Recalculate from the data with the current definitions. Saved plots may use old criteria or fewer seeds.
3. Say which runs, seeds, run time and definition the numbers come from. If they differ from what the user remembers, say why.
