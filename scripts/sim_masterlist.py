#!/usr/bin/env python3
# Usage: python sim_masterlist.py SIMS_DIR OUT_CSV
# One row per seed folder and stage (stage 0 = input_file, stage i = input_file_cont{i}) under
# SIMS_DIR/brush_sims and SIMS_DIR/virus_sims (brush_eq_snapshots is skipped: it only holds inputs).
# Status per stage:
#   no input       seed folder exists, but no input file
#   no job file    input file, but no job file
#   not run        job file, but no job log, no progress file and not in qstat
#   queued/running found in qstat (matched by the job's output path)
#   completed      job log has "Total wall time" and no ERROR
#   failed         job log has an ERROR line
#   incomplete     job log without "Total wall time" (e.g. killed at the walltime)
#   started (no job log)  progress file but no job log and not in qstat
import csv
import re
import subprocess
import sys
from pathlib import Path

sims = Path(sys.argv[1]).resolve()
out_csv = Path(sys.argv[2])


def qstat_jobs():
    """Map job log path -> (state, job id) for the user's jobs in qstat."""
    try:
        r = subprocess.run(["qstat", "-f"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    except FileNotFoundError:
        return {}
    text = re.sub(r"\n\t", "", r.stdout)  # qstat -f wraps long values onto tab-indented lines
    jobs = {}
    for block in text.split("\n\n"):
        jid = re.search(r"^Job Id:\s*(\S+)", block, re.M)
        state = re.search(r"job_state = (\S+)", block)
        out = re.search(r"Output_Path = \S*?:(\S+)", block)
        if jid and state and out:
            jobs[out.group(1)] = (state.group(1), jid.group(1))
    return jobs


def read_log(path):
    """key: value pairs from an input_log*.txt."""
    d = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                d[k.strip()] = v.strip()
    return d


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def fmt(x):
    if x is None:
        return ""
    return str(int(x)) if float(x).is_integer() else str(x)


def last_progress(path):
    if not path.exists():
        return ""
    lines = [l for l in path.read_text().splitlines() if "%" in l]
    m = re.search(r"(\d+)% done", lines[-1]) if lines else None
    return m.group(1) if m else ""


QSTATE = {"Q": "queued", "R": "running", "H": "held", "E": "exiting", "W": "waiting"}
jobs = qstat_jobs()
rows = []

for category in ("brush_sims", "virus_sims"):
    root = sims / category
    if not root.is_dir():
        continue
    for sd in sorted(root.rglob("seed_*")):
        if not sd.is_dir() or "brush_eq_snapshots" in sd.parts:
            continue
        run = sd.parent.relative_to(root).as_posix()
        seed = int(sd.name.split("_")[1])
        is_virus = category == "virus_sims"
        stages = sorted({0} | {int(m.group(1)) for p in sd.glob("input_file_cont*")
                               if (m := re.fullmatch(r"input_file_cont(\d+)", p.name))})
        base = read_log(sd / "input_log.txt")
        m = re.search(r"vs(\d+(?:p\d+)?)", run)
        vs = num(m.group(1).replace("p", ".")) if (is_virus and m) else None
        k_list = base.get("Bending constants", "").strip("[]").split()
        for st in stages:
            suf = f"_cont{st}" if st else ""
            inp, job = sd / f"input_file{suf}", sd / f"job{suf}.pbs"
            jlog, prog = sd / f"job{suf}.log", sd / f"progress{suf}.txt"
            slog = read_log(sd / f"input_log{suf}.txt")

            wall, status = "", ""
            q = jobs.get(str(jlog))
            if not inp.exists():
                status = "no input"
            elif not job.exists():
                status = "no job file"
            elif q:
                status = QSTATE.get(q[0], q[0])
            elif jlog.exists():
                text = jlog.read_text(errors="replace")
                w = re.findall(r"Total wall time: (\S+)", text)
                wall = w[-1] if w else ""
                if re.search(r"^ERROR", text, re.M):
                    status = "failed"
                elif w:
                    status = "completed"
                else:
                    status = "incomplete"
            elif prog.exists():
                status = "started (no job log)"
            else:
                status = "not run"

            if is_virus:
                steps = slog.get("Steps", "")
                analysis = (sd / f"dump{suf}_virus_heights.csv").exists()
            else:
                steps = f"{base.get('Equilibriation steps', '')} + {base.get('Production steps', '')}"
                analysis = (sd / "prod_dump.lammpstraj_heights.npz").exists() and (sd / "prod_dump.lammpstraj_pz.npz").exists()

            rows.append({
                "category": "virus" if is_virus else "brush",
                "run": run,
                "seed": seed,
                "stage": st,
                "bending_k": " / ".join(fmt(num(k)) for k in k_list),
                "vs": fmt(vs),
                "virus_diameter": base.get("Virus contact diameter", "") if is_virus else "",
                "n_virus": base.get("Number of viruses", "") if is_virus else "",
                "force": base.get("Force per virus (-z)", "") if is_virus else "",
                "temperature": base.get("Temperature", ""),
                "dt": base.get("dt", ""),
                "steps": steps,
                "dump_group": base.get("Dump group", "") if is_virus else "",
                "input_file": "yes" if inp.exists() else "no",
                "job_file": "yes" if job.exists() else "no",
                "status": status,
                "progress_%": last_progress(prog),
                "wall_time": wall,
                "job_id": q[1] if q else "",
                "analysis_output": "yes" if analysis else "no",
                "path": str(sd),
            })


def sort_key(r):
    return (r["category"] != "brush", r["run"].split("/")[0],
            [num(k) or 0 for k in r["bending_k"].split(" / ")],
            num(r["vs"]) or 0, num(r["force"]) or 0, r["run"], r["seed"], r["stage"])


rows.sort(key=sort_key)
with open(out_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows to {out_csv}")
