#!/usr/bin/env python3
# Usage: python job_scheduler.py JOB_LIST MAX_JOBS [POLL_SECONDS]
# Keeps at most MAX_JOBS of the jobs in JOB_LIST queued/running, submitting the next ones as earlier ones finish.
#
# JOB_LIST: text file, one .pbs path per line (blank lines and lines starting with # are ignored).
#   Relative paths are read relative to the JOB_LIST's folder. The file is re-read every cycle,
#   so jobs can be appended while the scheduler runs.
# POLL_SECONDS (default 60): time between checks.
#
# Submitted jobs are recorded in JOB_LIST.submitted ("path job_id" per line), so a restarted scheduler
# skips them. Delete a line there to resubmit that job. A failed qsub is recorded with job_id FAILED.
# Each job is submitted with qsub from the folder containing its .pbs file.
# The scheduler exits once every job in the list has been submitted and has finished.
#
# Run it inside screen/tmux so it survives logging out, e.g.:
#   screen -S sched
#   python job_scheduler.py jobs.txt 10
#   (detach: Ctrl-a d, reattach: screen -r sched)
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

job_list = Path(sys.argv[1]).resolve()
max_jobs = int(sys.argv[2])
poll = int(sys.argv[3]) if len(sys.argv) > 3 else 60
state_file = job_list.with_name(job_list.name + ".submitted")


def log(msg):
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def read_jobs():
    jobs = []
    for line in job_list.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            p = Path(line)
            jobs.append(str(p if p.is_absolute() else (job_list.parent / p).resolve()))
    return jobs


def read_state():
    state = {}
    if state_file.exists():
        for line in state_file.read_text().splitlines():
            if line.strip():
                path, job_id = line.rsplit(maxsplit=1)
                state[path] = job_id
    return state


def is_active(job_id):
    """True if the job is still queued/running. Unclear qstat output counts as active, to avoid over-submitting."""
    r = subprocess.run(["qstat", "-f", job_id], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if r.returncode != 0:
        err = r.stderr.lower()
        if "unknown job" in err or "has finished" in err:
            return False
        log(f"qstat error for {job_id}, assuming still active: {r.stderr.strip()}")
        return True
    for line in r.stdout.splitlines():
        if "job_state" in line:
            return line.split("=")[1].strip() not in ("C", "F")  # C (Torque) / F (PBS Pro) = finished
    return True


def submit(path):
    p = Path(path)
    if not p.is_file():
        log(f"missing job file: {path}")
        return "FAILED"
    r = subprocess.run(["qsub", p.name], cwd=p.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if r.returncode != 0:
        log(f"qsub failed for {path}: {r.stderr.strip()}")
        return "FAILED"
    job_id = r.stdout.strip()
    log(f"submitted {path} -> {job_id}")
    return job_id


log(f"scheduler started: {job_list}, max {max_jobs} jobs, poll {poll}s, state in {state_file}")
finished = set()  # job ids seen finished, so they aren't queried again
while True:
    jobs = read_jobs()
    state = read_state()
    active = []
    for j in state.values():
        if j == "FAILED" or j in finished:
            continue
        if is_active(j):
            active.append(j)
        else:
            finished.add(j)
    pending = [p for p in jobs if p not in state]

    while pending and len(active) < max_jobs:
        path = pending.pop(0)
        job_id = submit(path)
        with state_file.open("a") as f:
            f.write(f"{path} {job_id}\n")
        if job_id != "FAILED":
            active.append(job_id)

    if not pending and not active:
        log("all jobs submitted and finished, exiting")
        break
    log(f"{len(active)} active, {len(pending)} waiting")
    time.sleep(poll)
