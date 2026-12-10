import numpy as np
import sys
import os
import re
import glob

# Usage: python create_virus_continuation_files.py n_steps sim_dir [seed_numbers]
# Writes input_file_cont{i} in every seed_* folder of sim_dir (or only the listed seeds),
# continuing the latest stage there. Stage 0 = input_file / dump.lammpstraj / virus_final.data,
# stage i = input_file_cont{i} / dump_cont{i}.lammpstraj / virus_final_cont{i}.data.
#
# Start state of the new stage, from the previous stage:
#   - virus_final*.data if it exists (positions, velocities, image flags), or
#   - the last frame of the previous dump otherwise (for runs made before write_data was added).
#     Needs a dump of all atoms (dump_group "all"). Positions are wrapped and velocities are
#     not in the dump, so velocities are redrawn at temperature T and image flags start at 0.
#
# The force field, fixes and dump settings are copied from the stage-0 input_file, so every stage
# uses the same model. Only the start state, random seeds, run length and file names change.
# The timestep carries on from the previous stage. The first frame of the new dump repeats the
# last frame of the previous one, so drop one of them when joining the analysis outputs.

def parse_array(s, dtype):
    return np.array(s.strip("[]").split(","), dtype=dtype)

n_steps = parse_array(sys.argv[1], int)[0]
sim_dir = sys.argv[2]
if len(sys.argv) > 3:
    seed_dirs = [os.path.join(sim_dir, f"seed_{s}") for s in parse_array(sys.argv[3], int)]
else:
    seed_dirs = sorted(d for d in glob.glob(os.path.join(sim_dir, "seed_*")) if os.path.isdir(d))

def names(stage):
    suffix = "" if stage == 0 else f"_cont{stage}"
    return {"input": f"input_file{suffix}", "dump": f"dump{suffix}.lammpstraj",
            "data": f"virus_final{suffix}.data", "restart": f"virus_final{suffix}.restart",
            "progress": f"progress{suffix}.txt", "frame": f"final_frame{suffix}.lammpstraj"}

# last frame of a (possibly very large) dump, read backwards from the end of the file
def last_frame(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        chunk = 1 << 20
        while True:
            start = max(0, size - chunk)
            f.seek(start)
            text = f.read().decode()
            k = text.rfind("ITEM: TIMESTEP")
            if k != -1:
                lines = text[k:].splitlines()
                n_atoms = int(lines[3])
                if len(lines) >= 9 + n_atoms:          # frame is complete
                    return lines[:9 + n_atoms]
                k2 = text.rfind("ITEM: TIMESTEP", 0, k)  # last frame cut off mid-write: use the one before
                if k2 != -1:
                    lines = text[k2:k].splitlines()
                    return lines[:9 + int(lines[3])]
            if start == 0:
                raise RuntimeError(f"no complete frame in {path}")
            chunk *= 4

def data_file_atoms(path):
    with open(path) as f:
        for line in f:
            if line.strip().endswith(" atoms"):
                return int(line.split()[0])
    raise RuntimeError(f"no atom count in {path}")

def data_file_timestep(path):
    with open(path) as f:
        m = re.search(r"timestep\s*=\s*(\d+)", f.readline())
    if m is None:
        raise RuntimeError(f"no timestep in the header of {path}")
    return int(m.group(1))

# swap the n-th whitespace-separated field of a line, keeping any trailing comment
def set_field(line, n, value):
    code, sep, comment = line.partition("#")
    parts = code.split()
    parts[n] = str(value)
    return " ".join(parts) + (f"   {sep}{comment}" if sep else "")

for seed_dir in seed_dirs:
    seed = int(os.path.basename(os.path.normpath(seed_dir)).split("_")[1])

    # latest stage with an input file, and what it left behind
    prev = 0
    while os.path.exists(os.path.join(seed_dir, names(prev + 1)["input"])):
        prev += 1
    stage = prev + 1
    old, new = names(prev), names(stage)
    p = lambda name: os.path.join(seed_dir, name)

    if not os.path.exists(p("input_file")):
        raise RuntimeError(f"{seed_dir}: no input_file")
    with open(p("input_file")) as f:
        template = f.read().splitlines()

    virus_type = int(next(l for l in template if l.startswith("mass ")).split()[1])
    temperature = next(l for l in template if l.startswith("velocity all create")).split()[3]
    rng = np.random.default_rng([seed, stage])

    if os.path.exists(p(old["data"])):
        mode = "data"
        step = data_file_timestep(p(old["data"]))
        start_block = [f"read_data {old['data']}                     # final state of the previous stage"]
    elif os.path.exists(p(old["dump"])):
        mode = "dump"
        frame = last_frame(p(old["dump"]))
        step = int(frame[1])
        cols = frame[8].split()[2:]
        atoms = np.array([l.split() for l in frame[9:]], dtype=float)
        ids, types = atoms[:, cols.index("id")].astype(int), atoms[:, cols.index("type")].astype(int)
        xyz = atoms[:, [cols.index(c) for c in "xyz"]]
        is_virus = types == virus_type
        n_brush = data_file_atoms(p("data_file"))
        if len(ids) != n_brush + is_virus.sum():
            raise RuntimeError(f"{p(old['dump'])}: last frame has {len(ids)} atoms, expected {n_brush} brush atoms + viruses "
                               f"(the dump must contain all atoms; continue from {old['data']} instead)")
        order = np.argsort(ids)
        # create_atoms gives ids max+1, max+2, ... so creating the viruses in id order restores their ids
        if not np.array_equal(np.sort(ids[is_virus]), np.arange(n_brush + 1, n_brush + 1 + is_virus.sum())):
            raise RuntimeError(f"{p(old['dump'])}: virus ids are not {n_brush+1}..{len(ids)}")
        with open(p(new["frame"]), "w") as f:
            f.write("\n".join(frame) + "\n")
        virus_lines = [f"create_atoms {virus_type} single {x:.6f} {y:.6f} {z:.6f} units box"
                       for x, y, z in xyz[order][is_virus[order]]]
        change_box = next(l for l in template if l.startswith("change_box"))
        start_block = (["read_data data_file", change_box,
                        next(l for l in template if l.startswith("mass "))]
                       + virus_lines
                       + [f"read_dump {new['frame']} {step} x y z box no     # last frame of {old['dump']}"])
    else:
        raise RuntimeError(f"{seed_dir}: neither {old['data']} nor {old['dump']} exists (has stage {prev} run?)")

    out = [f"# continuation {stage} of input_file, from {old['data'] if mode == 'data' else 'last frame of ' + old['dump']}"]
    found = set()
    for line in template:
        s = line.strip()
        key = s.split()[0] if s else ""
        if s.startswith("read_data"):
            if not any(l.startswith("processors") for l in template):
                out.append("processors * * 1                                        # split the box in x and y only")
            out += start_block
            found.add("read_data")
        elif key in ("read_dump", "change_box", "mass", "create_atoms"):
            continue                                            # handled in start_block
        elif s.startswith("velocity all create"):
            if mode == "dump":                                  # no velocities in the dump
                out.append(set_field(line, 4, rng.integers(100_000, 999_999)))
            found.add("velocity")
        elif s.startswith("fix 1 all langevin"):
            out.append(set_field(line, 7, rng.integers(100_000, 999_999)))
            found.add("langevin")
        elif key == "reset_timestep":
            out.append(f"reset_timestep {step}                                     # continue from the previous stage")
            found.add("reset_timestep")
        elif s.startswith("fix prog"):
            out.append(f'fix prog all print {max(n_steps//10, 1)} "RUN $(100*elapsed/{n_steps}:%.0f)% done, '
                       f'step $(step), est. time left $(cpuremain:%.0f) s" file {new["progress"]} screen no')
            found.add("prog")
        elif s.startswith("dump traj_dump"):
            if names(0)["dump"] not in line:
                raise RuntimeError(f"{seed_dir}: unexpected dump line: {line}")
            out.append(line.replace(names(0)["dump"], new["dump"]))
            found.add("dump")
        elif key == "run":
            out.append(f"run {n_steps}")
            found.add("run")
        elif key in ("write_restart", "write_data") or s == "# final state, to continue the run later":
            continue                                            # rewritten below with the new names
        else:
            out.append(line)
    missing = {"read_data", "velocity", "langevin", "reset_timestep", "prog", "dump", "run"} - found
    if missing:
        raise RuntimeError(f"{p('input_file')}: lines not found: {missing}")

    out += ["",
            "# final state, to continue the run later",
            f"write_restart {new['restart']}",
            f"write_data {new['data']}",
            ""]
    with open(p(new["input"]), "w") as f:
        f.write("\n".join(out))

    with open(p(f"input_log_cont{stage}.txt"), "w") as f:
        f.write(f"""Continuation {stage} of input_file
Start state: {old['data'] if mode == 'data' else 'last frame of ' + old['dump'] + ' (velocities redrawn at T = ' + temperature + ', image flags reset)'}
Start timestep: {step}
Steps: {n_steps}
End timestep: {step + n_steps}
Dump: {new['dump']}
Final state: {new['restart']}, {new['data']}
""")
    print(f"wrote {p(new['input'])} (from {mode}, timestep {step})")
