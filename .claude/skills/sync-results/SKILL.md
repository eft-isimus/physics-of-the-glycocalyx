---
name: sync-results
description: Find simulation files and results on the local PC and the HPC server, and copy files between the two. Knows the folder structure on both sides. Use whenever a task needs a result file or run folder located, such as analysing or plotting a run, recapping an old result, downloading or uploading files, or answering "what has finished" and "what have I not downloaded yet".
---

# Finding and transferring files

## Where things are
- **Server:** `~/physics-of-the-glycocalyx/sims/` (connect with `ssh hpc`)
- **Local:** `C:\Users\ayush\Documents\GitHub\physics-of-the-glycocalyx\hpc_result_files\`. Always use this full path. The folder isn't in git, so worktrees don't have it.
- **Every run on both sides:** `folder_structure.md` in the local folder. One table row per run: server path, local path, seeds, which seeds have finished, which are on the PC, and which dumps still exist on the server. It also lists everything that isn't a run.

## Finding a run
1. Search `folder_structure.md` instead of reading it whole, e.g. `grep "k_10_vs2p5" folder_structure.md`.
2. If the run isn't there, or the question is about what has finished, update the file first.
3. If more than one run matches, say which ones, and ask if it isn't clear which is meant. `virus_sims` and `new_virus_sims` have runs with the same names (e.g. mono100 k = 5, vs2), but they are different runs. For k = 1 to 30, `virus_sims` started from brushes equilibrated for 5e7 steps, and `new_virus_sims` from 2e8. Never mix them.

## Updating the file
From the repo root:
```bash
python .claude/skills/sync-results/update_folder_structure.py          # add --list for every missing file
```
It takes a few seconds, only reads from the server, and rewrites `folder_structure.md`. It also prints the finished results that are missing locally, or have a different size there.

- Run it after creating, finishing or downloading runs. Never edit `folder_structure.md` by hand.
- Local run folders are named differently from the server's. The rules are in `RENAME` at the top of the script, and the notebook relies on the local names. If a new type of run needs its own local name, agree it with the user and add a rule.
- For runs that are queued, running or failed, use "Checking on jobs" in the `run-sims` skill.

## What is in a seed folder
| File | Contents | Where |
|---|---|---|
| `eq_dump.lammpstraj_heights.npz`, `prod_dump.lammpstraj_heights.npz` | Brush runs: chain-end heights during equilibration and production | both |
| `prod_dump.lammpstraj_pz.npz` | Brush runs: z of every atom, for p(z) | both |
| `dump_virus_heights.csv`, `dump_cont{i}_virus_heights.csv` | Virus runs: height of each virus, per stage | both |
| `dump.lammpstraj_heights.npz`, `dump.lammpstraj_pz.npz` (and `dump_cont{i}...`) | Older virus runs: the brush during the virus run | server |
| `input_log.txt`, `data_log.txt` (brush only) | Settings used | server, a few local |
| `input_file`, `data_file`, `job.pbs`, `job.log`, `log.lammps`, `progress.txt` | Inputs, job and LAMMPS logs | server |
| `eq_final.data`, `virus_final.data`, `virus_final.restart` | Final states | server, a few local |
| `*.lammpstraj` | Trajectories. Many older ones have been deleted. `dump_virus.lammpstraj` has only the virus atoms | server |

Outside the run folders:
- Snapshots that virus runs start from: `virus_sims/brush_eq_snapshots/<brush>/seed_n/` (server). `old_seed_1_eq5e7` holds the ones used for `virus_sims`.
- Persistence length results: `single_chain_sims/<run>/dump_tangent.npz` on the server is `tangent_correlation/single_chain/<run>.npz` locally. `eq_snapshots_tangent.npz` in a snapshot folder is `tangent_correlation/<brush>_eq_snapshots_tangent.npz`.
- Local `virus_sims/mono100_k0/seed_1` is the k = 0, vs1 run, so seed 1 of that run is wrongly listed as missing.
- Analysis and plots: `analysis.ipynb` in the local folder.

## What to download
| Run | Files | Size per seed |
|---|---|---|
| Brush | `eq_dump.lammpstraj_heights.npz`, `prod_dump.lammpstraj_heights.npz`, `prod_dump.lammpstraj_pz.npz` | about 70 MB |
| Virus | `dump_virus_heights.csv`, and `dump_cont{i}_virus_heights.csv` if continued | under 2 MB |

Don't download these unless asked: `.lammpstraj` dumps (up to several GB), and the brush `_heights.npz` and `_pz.npz` files of virus runs (about 70 MB per stage).

Some older brushes (`mono50`, `mono75`, `mono100`, `mixed25175` and others) exist only locally and can't be downloaded again.

## Downloading
`rsync` isn't installed locally. Stream a `tar` of the wanted files, one run at a time, which keeps the seed folders (Git Bash):

```bash
LOCAL=/c/Users/ayush/Documents/GitHub/physics-of-the-glycocalyx/hpc_result_files
SRC=new_virus_sims/mono100/mono100_k_10/mono100_k_10_vs2p5      # server run, under sims/
DST=new_virus_sims/mono100_k/mono100_k10/vs2p5                  # local run, from folder_structure.md
FILES='seed_*/dump*_virus_heights.csv'                          # brush: 'seed_*/*.npz'

mkdir -p "$LOCAL/$DST"
ssh hpc "cd ~/physics-of-the-glycocalyx/sims/$SRC && tar cf - $FILES" | tar xf - -C "$LOCAL/$DST" --skip-old-files
```
- `--skip-old-files` keeps existing local files. To replace a file marked `differs`, tell the user first, then leave the option out.
- For some seeds only, use e.g. `FILES='seed_{1,3}/dump*_virus_heights.csv'`.
- Brush files are slow to download (one test took several minutes for two seeds). Run those in the background, and don't start several large downloads at once.
- Single files: `scp hpc:physics-of-the-glycocalyx/sims/<path> "$LOCAL/<path>"`.
- Afterwards, run `update_folder_structure.py` and report what was downloaded, and where.

## Uploading
- **Tracked scripts go through git**, never `scp`: commit and push locally, then pull on the server. First run `git status` on the server, because scripts are sometimes edited there. Keep those edits, and ask if they conflict. Queued jobs use whatever is in `scripts/` when they run.
- **Other files:** `scp LOCAL_FILE hpc:physics-of-the-glycocalyx/<path>`. Check that the target doesn't already exist, since `scp` overwrites without asking.

## Rules
- Only read from `sims/` when downloading. Never delete, move or rename anything on the server or in `hpc_result_files/` unless the user asks for exactly that.
- Never copy a whole run folder without checking its size with `du -sh`.
