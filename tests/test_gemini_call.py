import sys, pathlib
# ensure project root is on sys.path so imports like `backend.*` work
ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.generator import _generate_gemini
# rest of your test...
if __name__ == "__main__":
    prompt = "Generate an 8-bit ripple-carry adder with carry in and carry out. Provide synthesizable Verilog and a testbench."
    ctx = ["module ripple_carry_adder: parameter WIDTH = 4 ... (example)"]
    out = _generate_gemini(prompt, ctx, max_tokens=800)
    print("CODE:\n", out.get("code")[:800])
    print("\nTESTBENCH:\n", out.get("testbench")[:400])
