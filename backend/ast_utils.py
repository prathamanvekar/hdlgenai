# backend/ast_utils.py
import re

def validate_verilog_basic(code: str) -> dict:
    """
    Do a few lightweight checks:
      - balanced module / endmodule count
      - presence of module keyword
      - suspicious tokens missing semicolons
    Returns dict: { ok: bool, issues: [..] }
    """
    issues = []
    if "module" not in code:
        issues.append("no 'module' keyword found")
    # count endmodule
    mod_count = len(re.findall(r"\bmodule\b", code))
    end_count = len(re.findall(r"\bendmodule\b", code))
    if end_count < mod_count:
        issues.append("missing 'endmodule' (auto-fixable)")
    # very naive semicolon check: lines that end with assignment but no semicolon
    lines = code.splitlines()
    for i,l in enumerate(lines[-200:], start=max(0,len(lines)-200)):
        s = l.strip()
        if s and re.search(r"assign\s+.*[^;]$", s):
            issues.append(f"possible missing semicolon on line {i+1}")
    return {"ok": len(issues)==0, "issues": "; ".join(issues)}
