# backend/main.py
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import subprocess, shlex, uuid, json, os, shutil
import subprocess
import shlex
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

app = FastAPI(title="HDLGenAI Backend (robust netlist)")

# Enable CORS for local frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# serve frontend index if exists
FRONTEND_DIR = ROOT / "frontend"
if (FRONTEND_DIR / "index.html").exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
    @app.get("/", include_in_schema=False)
    def serve_index():
        return FileResponse(FRONTEND_DIR / "index.html")

# --- simple generator (stub). Replace with LLM call if ready ---
def safe_generate(prompt: str, width: int = 8):
    """
    Return valid (syntactically correct) Verilog + testbench.
    If the LLM output is invalid (missing module or endmodule mismatch),
    we return a minimal fallback module (synthesizable).
    """
    import re
    p = (prompt or "").lower()

    # Try to extract bit width from prompt
    try:
        m = re.search(r"(\d+)\s*-?bit", p)
        w = int(m.group(1)) if m else width
    except Exception:
        w = width

    # Counter generation
    if "counter" in p or "count" in p:
        verilog = f"""// auto-generated {w}-bit counter
module counter #(parameter WIDTH = {w}) (
  input clk,
  input rst,
  input en,
  output reg [WIDTH-1:0] count
);
  always @(posedge clk or posedge rst) begin
    if (rst)
      count <= 0;
    else if (en)
      count <= count + 1;
  end
endmodule
"""
        testbench = f"""`timescale 1ns/1ps
module tb;
  reg clk, rst, en;
  wire [{w-1}:0] count;

  counter #(.WIDTH({w})) uut(.clk(clk), .rst(rst), .en(en), .count(count));

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst = 1; en = 0; #20;
    rst = 0; en = 1; #100;
    $display("Final count: %d", count);
    en = 0; #20;
    $finish;
  end

  always @(posedge clk) begin
    if (!rst && en)
      $display("Time=%0t count=%d", $time, count);
  end
endmodule
"""
        return verilog, testbench

    # Adder generation
    if "adder" in p or "add" in p:
        verilog = f"""// auto-generated ripple-carry adder
module ripple_adder #(parameter WIDTH = {w}) (
  input  [WIDTH-1:0] a,
  input  [WIDTH-1:0] b,
  input  cin,
  output [WIDTH-1:0] sum,
  output cout
);
  wire [WIDTH:0] c;
  assign c[0] = cin;
  genvar i;
  generate
    for (i=0; i<WIDTH; i=i+1) begin : bits
      assign {{c[i+1], sum[i]}} = a[i] + b[i] + c[i];
    end
  endgenerate
  assign cout = c[WIDTH];
endmodule
"""
        testbench = f"""`timescale 1ns/1ps
module tb;
  reg [{w-1}:0] a,b;
  reg cin;
  wire [{w-1}:0] sum;
  wire cout;
  ripple_adder #(.WIDTH({w})) uut(.a(a),.b(b),.cin(cin),.sum(sum),.cout(cout));
  initial begin
    a = 0; b = 0; cin = 0; #5;
    a = {w}'d3; b = {w}'d4; cin = 0; #5 $display("sum=%d cout=%b", sum, cout);
    a = {w}'d15; b = {w}'d1; cin = 1; #5 $display("sum=%d cout=%b", sum, cout);
    $finish;
  end
endmodule
"""
        return verilog, testbench

    # fallback placeholder (valid)
    verilog = """// placeholder AND gate module (valid)
module placeholder(input a, input b, output y);
  assign y = a & b;
endmodule
"""
    testbench = """`timescale 1ns/1ps
module tb;
  reg a,b;
  wire y;
  placeholder uut(.a(a), .b(b), .y(y));
  initial begin
    a=0; b=0; #1;
    a=1; b=0; #1;
    a=1; b=1; #1;
    $finish;
  end
endmodule
"""
    return verilog, testbench

# helper: safely write text as utf-8 (no BOM)
def write_text(path: Path, text: str):
    path.write_text(text.encode("utf-8").decode("utf-8"), encoding="utf-8")

# helper: run subprocess and capture output (timeout in seconds)
def run_cmd(cmd_list, cwd, timeout=60):
    proc = subprocess.run(cmd_list, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout or "", proc.stderr or ""

def tool_available(name: str) -> bool:
    """Return True if the given executable is available on PATH."""
    return shutil.which(name) is not None

def tool_info():
    tools = {}
    for t in ["iverilog", "vvp", "yosys", "dot"]:
        path = shutil.which(t)
        ver = None
        if path:
            try:
                # Try common version flags
                if t == "yosys":
                    rc, out, err = run_cmd([t, "-V"], cwd=ROOT, timeout=5)
                elif t in ("iverilog", "vvp"):
                    rc, out, err = run_cmd([t, "-V"], cwd=ROOT, timeout=5)
                else:
                    rc, out, err = run_cmd([t, "-V"], cwd=ROOT, timeout=5)
                ver = (out or err).strip().splitlines()[0] if (out or err) else None
            except Exception:
                ver = None
        tools[t] = {"found": bool(path), "path": path, "version": ver}
    return tools

def run_yosys_show(run_dir: Path, module_filename: str = "module.v", svg_name: str = "schematic.svg"):
    """
    Run Yosys and generate a schematic SVG for the given module in run_dir.
    Returns tuple (ok: bool, log: str, svg_path: Path or None)
    """
    run_dir = Path(run_dir)
    module_path = run_dir / module_filename
    svg_path = run_dir / svg_name

    # create a Yosys script that reads the verilog and produces a schematic via "show"
    # - we call "show -format svg -prefix schematic" which creates schematic.svg
    ys_script = (
        f"read_verilog {module_filename}\n"
        "hierarchy -auto-top -check\n"  # auto-detect top if not specified
        "proc; opt\n"
        "flatten\n"
        "show -format svg -prefix schematic -viewer none\n"  # generate SVG without opening viewer
    )
    script_path = run_dir / "show_schematic.ys"
    script_path.write_text(ys_script, encoding="utf-8")

    try:
        # run yosys script
        proc = subprocess.run(["yosys", "-s", str(script_path.name)],
                              cwd=str(run_dir),
                              capture_output=True,
                              text=True,
                              timeout=60)
        yosys_log = proc.stdout + proc.stderr
        if proc.returncode != 0:
            return False, yosys_log, None

        # Yosys 'show -format svg -prefix schematic' may generate 'schematic' files:
        # it creates schematic.svg if Graphviz is available. Check for file.
        if svg_path.exists():
            return True, yosys_log, svg_path
        # Some Yosys builds name generated file 'schematic.svg' or 'schematic0.svg' — try to find any schematic*.svg
        for p in run_dir.glob("schematic*.svg"):
            return True, yosys_log, p
        return False, yosys_log + "\nNo schematic SVG produced by Yosys (check Graphviz/dot is installed)", None
    except Exception as e:
        return False, f"Exception running Yosys show: {e}", None


# debug helper: list runs
@app.get("/results")
def list_runs():
    runs=[]
    for p in sorted(RESULTS_DIR.iterdir(), key=lambda x: x.stat().st_ctime, reverse=True):
        if p.is_dir():
            runs.append({"run_id": p.name, "artifacts": [f.name for f in p.iterdir() if f.is_file()]})
    return {"runs": runs}

# main generate endpoint
@app.post("/generate")
async def generate(req: Request):
    body = await req.json()
    prompt = body.get("prompt","")
    width = int(body.get("width",8))
    if not prompt:
        raise HTTPException(status_code=400, detail="Empty prompt")

    verilog, testbench = safe_generate(prompt, width=width)

    run_id = uuid.uuid4().hex[:8]
    run_dir = RESULTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # write files safely
    write_text(run_dir / "module.v", verilog)
    write_text(run_dir / "tb.v", testbench)

    # compile with iverilog
    compile_ok = False
    compile_log = ""
    if not tool_available("iverilog") or not tool_available("vvp"):
        missing = []
        if not tool_available("iverilog"): missing.append("iverilog")
        if not tool_available("vvp"): missing.append("vvp")
        compile_log += (
            "Missing external tools: " + ", ".join(missing) +
            "\nInstall Icarus Verilog (provides iverilog and vvp) and ensure they are on PATH.\n"
        )
    else:
        try:
            rc, out, err = run_cmd(["iverilog", "-o", "a.out", "module.v", "tb.v"], cwd=run_dir, timeout=30)
            compile_log += out + err
            if rc == 0 and (run_dir/"a.out").exists():
                compile_ok = True
                # run simulation (vvp)
                rc2, out2, err2 = run_cmd(["vvp", "a.out"], cwd=run_dir, timeout=20)
                compile_log += "\n=== SIM LOG ===\n" + out2 + err2
        except Exception as e:
            compile_log += f"\nException running iverilog/vvp: {e}"

    # synthesize with yosys
    yosys_log = ""
    netlist_json_text = None
    if compile_ok:
        if not tool_available("yosys"):
            yosys_log += (
                "Missing external tool: yosys\n"
                "Install Yosys and ensure 'yosys' is on PATH to generate netlist and schematic.\n"
            )
        else:
            ys = (
                "read_verilog module.v\n"
                "hierarchy -auto-top -check\n"
                "proc; opt; flatten\n"
                "write_json netlist.json\n"
            )
            write_text(run_dir / "run_yosys.ys", ys)
            try:
                rc3, out3, err3 = run_cmd(["yosys","-s","run_yosys.ys"], cwd=run_dir, timeout=60)
                yosys_log += out3 + err3
                if rc3 == 0 and (run_dir/"netlist.json").exists():
                    netlist_json_text = (run_dir/"netlist.json").read_text(encoding="utf-8")
            except Exception as e:
                yosys_log += f"\nException running yosys: {e}"

    artifacts = [p.name for p in run_dir.iterdir() if p.is_file()]

    resp = {
        "id": run_id,
        "compile_ok": compile_ok,
        "compile_log": compile_log,
        "yosys_log": yosys_log,
        "artifacts": artifacts,
        "tools": tool_info(),
        "verilog_code": verilog,
        "testbench_code": testbench,
    }
    return JSONResponse(resp)

# Tool availability endpoint for debugging environment issues
@app.get("/health")
def health():
    return {"tools": tool_info()}

# endpoint to parse netlist.json into graph (nodes + edges)
@app.get("/results/{run_id}/netlist_graph")
def netlist_graph(run_id: str):
    run_dir = RESULTS_DIR / run_id
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail="Run ID not found")
    nf = run_dir / "netlist.json"
    if not nf.exists():
        raise HTTPException(status_code=404, detail="netlist.json not found for this run")
    text = nf.read_text(encoding="utf-8")
    # simple parser: cells -> nodes, nets -> nodes, connect cell->net
    data = json.loads(text)
    modules = data.get("modules", {})
    if not modules:
        raise HTTPException(status_code=500, detail="no modules in netlist.json")
    top = next(iter(modules.keys()))
    mod = modules[top]
    cells = mod.get("cells", {}) or {}
    nets = mod.get("nets", {}) or {}

    nodes = []
    edges = []
    for cname, cinfo in cells.items():
        nodes.append({"id": cname, "type":"cell", "label": f"{cname}\\n{cinfo.get('type','')}"})
    for netname in nets.keys():
        nid = f"net::{netname}"
        nodes.append({"id": nid, "type":"net", "label": netname})
    for cname, cinfo in cells.items():
        conns = cinfo.get("connections", {}) or {}
        for port, netbits in conns.items():
            for nb in netbits:
                nbstr = nb.split(":")[0] if isinstance(nb, str) and ":" in nb else str(nb)
                nid = f"net::{nbstr}"
                if not any(n["id"]==nid for n in nodes):
                    nodes.append({"id": nid, "type":"net", "label": nbstr})
                edges.append({"id": f"e::{cname}::{nid}::{port}", "source": cname, "target": nid, "label": port})
    return {"top_module": top, "nodes": nodes, "edges": edges}

# Serve or generate Yosys schematic SVG for a run
@app.get("/results/{run_id}/schematic.svg")
def get_schematic_svg(run_id: str):
    run_dir = RESULTS_DIR / run_id
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail="Run ID not found")
    svg_path = run_dir / "schematic.svg"
    if not svg_path.exists():
        ok, log, produced = run_yosys_show(run_dir, module_filename="module.v", svg_name="schematic.svg")
        if not ok or produced is None or not produced.exists():
            raise HTTPException(status_code=404, detail="Schematic not available. Ensure Yosys + Graphviz are installed.")
        svg_path = produced
    return FileResponse(svg_path, media_type="image/svg+xml")
