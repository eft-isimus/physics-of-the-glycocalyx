# Usage: python update_folder_structure.py [--list]
# Run on the local PC. Lists the sims on the server (over ssh, read-only) and in the local hpc_result_files/,
# writes hpc_result_files/folder_structure.md, and prints which finished results are not downloaded yet.
# --list: print every missing/different file (local path), not only the runs.
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

LOCAL = Path(r"C:\Users\ayush\Documents\GitHub\physics-of-the-glycocalyx\hpc_result_files")
SIMS = "physics-of-the-glycocalyx/sims"          # on the server, relative to the home folder
SKIP_LOCAL = {"analysis.ipynb", "folder_structure.md"}

# server run folder -> local run folder. Seed folders and file names are the same on both sides.
RENAME = [(r"^brush_sims/mixed_(\d+)_(\d+)", r"brush_sims/mixed\1\2"),
          (r"virus_sims/mono100/mono100_k0/", r"virus_sims/mono100_k0/"),
          (r"virus_sims/mono100/(mono100\w*)_k_(\d+)/\1_k_\2_vs", r"virus_sims/\1_k/\1_k\2/vs")]


def local_name(run):
    for pattern, new in RENAME:
        run = re.sub(pattern, new, run)
    return run


def is_result(run, name):
    """Files that are normally downloaded."""
    return name.endswith("_virus_heights.csv") or (run.startswith("brush_sims/") and name.endswith(".npz"))


def split_runs(files):
    """{path: size} -> {run: {seed: {file name: size}}}, and the paths which are not in a run's seed folder."""
    runs, other = defaultdict(lambda: defaultdict(dict)), []
    for path, size in files.items():
        m = re.match(r"((?:brush|virus|new_virus)_sims/.+)/seed_(\d+)/([^/]+)$", path)
        if m and "brush_eq_snapshots" not in path:
            runs[m[1]][int(m[2])][m[3]] = size
        else:
            other.append(path)
    return runs, other


def seeds(numbers):
    return ", ".join(map(str, sorted(numbers))) or "-"


def finished(run, by_seed):
    """Seeds with results, per stage."""
    if run.startswith("brush_sims/"):
        return seeds(s for s, f in by_seed.items() if "prod_dump.lammpstraj_pz.npz" in f)
    text = seeds(s for s, f in by_seed.items() if "dump_virus_heights.csv" in f)
    stages = sorted({int(m[1]) for f in by_seed.values() for n in f if (m := re.match(r"input_file_cont(\d+)$", n))})
    for i in stages:
        text += f" (cont{i}: " + seeds(s for s, f in by_seed.items() if f"dump_cont{i}_virus_heights.csv" in f) + ")"
    return text


def folder_lines(paths, depth):
    """Folders (cut to a given depth) and how many files each has."""
    count = defaultdict(int)
    for p in paths:
        parts = p.split("/")
        count["/".join(parts[:-1][:depth]) + "/" if len(parts) > 1 else p] += 1
    return [f"- `{k}`" + (f" ({n} files)" if k.endswith("/") else "") for k, n in sorted(count.items())]


def natural(text):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text)]


r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "hpc",
                    f"cd {SIMS} && find . -type f -printf '%s %P\\n'"], capture_output=True, text=True)
if r.returncode != 0 or not r.stdout:
    sys.exit(f"could not list the server, nothing written:\n{r.stderr}")
server = {path: int(size) for size, path in (line.split(" ", 1) for line in r.stdout.splitlines())}
local = {p.relative_to(LOCAL).as_posix(): p.stat().st_size for p in LOCAL.rglob("*") if p.is_file()}
s_runs, s_other = split_runs(server)
l_runs, l_other = split_runs(local)

out = [f"# Folder structure ({datetime.now():%Y-%m-%d %H:%M})", "",
       "Made by `update_folder_structure.py` in the `sync-results` skill. Don't edit by hand: it is overwritten.", "",
       f"Server paths are under `~/{SIMS}/`, local paths under `hpc_result_files/`.",
       "Numbers are seeds. *Finished* = result files exist on the server. *Local* = seeds with result files on the PC."]
missing = []
for category in ("brush_sims", "virus_sims", "new_virus_sims"):
    out += ["", f"## {category}", "", "| Server run | Local run | Seeds | Finished | Local | Dumps left on server |", "|---|---|---|---|---|---|"]
    for run in sorted((x for x in s_runs if x.startswith(category + "/")), key=natural):
        name, here = local_name(run), l_runs.get(local_name(run), {})
        dumps = sorted({n for f in s_runs[run].values() for n in f if re.search(r"dump\w*\.lammpstraj$", n)})
        got = {s for s, f in here.items() if any(is_result(run, n) for n in f)}
        out.append(f"| `{run}` | {'same' if name == run else f'`{name}`'} | {seeds(s_runs[run])} | "
                   f"{finished(run, s_runs[run])} | {seeds(got)} | {', '.join(dumps) or '-'} |")
        for s, files in sorted(s_runs[run].items()):
            for n, size in sorted(files.items()):
                if is_result(run, n) and here.get(s, {}).get(n) != size:
                    missing.append(("differs" if n in here.get(s, {}) else "missing", name, s, n))

known = {local_name(x) for x in s_runs}
out += ["", "## Runs that exist only on the PC", ""]
out += [f"- `{x}`: seeds {seeds(l_runs[x])}" for x in sorted(set(l_runs) - known, key=natural)]
out += ["", "## Other server folders and files", ""] + folder_lines(s_other, 4)
out += ["", "## Other local folders and files", ""] + folder_lines([p for p in l_other if p not in SKIP_LOCAL], 3)
(LOCAL / "folder_structure.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print(f"wrote {LOCAL / 'folder_structure.md'} ({len(s_runs)} server runs)")

print(f"{len(missing)} finished result files not on the PC, or different there:")
if "--list" in sys.argv:
    for state, name, s, n in missing:
        print(f"{state} {name}/seed_{s}/{n}")
else:
    group = defaultdict(set)
    for state, name, s, n in missing:
        group[state, name].add(s)
    for (state, name), found in sorted(group.items(), key=lambda g: natural(g[0][1])):
        print(f"{state} {name}: seeds {seeds(found)}")
