# backend/sim_runner.py
import subprocess
from pathlib import Path
import shutil
import os
import tempfile

def compile_and_simulate(module_path: str, tb_path: str, workdir: str = None):
    """
    Compile Verilog with iverilog and run simulation with vvp.
    Returns (ok:bool, logs:str)
    """
    wd = Path(workdir) if workdir else Path(tempfile.mkdtemp())
    aout = wd / "a.out"
    logs = []
    try:
        cmd = ["iverilog", "-o", str(aout), module_path, tb_path]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(wd))
        logs.append("=== iverilog stdout ===\n" + proc.stdout)
        logs.append("=== iverilog stderr ===\n" + proc.stderr)
        if proc.returncode != 0:
            return False, "\n".join(logs)
        sim = subprocess.run(["vvp", str(aout)], capture_output=True, text=True, cwd=str(wd))
        logs.append("=== vvp stdout ===\n" + sim.stdout)
        logs.append("=== vvp stderr ===\n" + sim.stderr)
        ok = sim.returncode == 0
        return ok, "\n".join(logs)
    except FileNotFoundError as e:
        return False, f"Simulation tool not found: {e}. Ensure iverilog and vvp are installed and on PATH."
    except Exception as e:
        return False, f"Exception during compile/sim: {e}"

def synthesize_with_yosys(module_path: str, top_module_hint: str = None, workdir: str = None):
    """
    Run yosys synthesis to produce a simple JSON netlist (write to workdir/netlist.json).
    Returns (netlist_text, yosys_log)
    """
    wd = Path(workdir) if workdir else Path(tempfile.mkdtemp())
    out_json = wd / "netlist.json"
    # use a simple Yosys script: read, synth -top <top or infer>, write_json
    topflag = top_module_hint or ""
    script = f"read_verilog {module_path}\n"
    if topflag:
        script += f"hierarchy -top {topflag}\n"
    script += "proc; opt; techmap; flatten\n"
    script += f"write_json {out_json}\n"
    script_file = wd / "run.ys"
    script_file.write_text(script)
    try:
        proc = subprocess.run(["yosys", "-s", str(script_file)], capture_output=True, text=True, cwd=str(wd))
        log = proc.stdout + "\n" + proc.stderr
        if out_json.exists():
            return out_json.read_text(encoding="utf-8"), log
        else:
            raise RuntimeError("Yosys failed to produce netlist; check log")
    except FileNotFoundError:
        raise RuntimeError("yosys not found on PATH. Install Yosys and retry.")
