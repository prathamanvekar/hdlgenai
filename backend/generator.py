# backend/generator.py
import os
import json
import textwrap
import re
from typing import Dict # Added for type hinting consistency

# Choose backend via env var. Options: "local" (default), "openai", "gemini"
MODEL_BACKEND = os.environ.get("MODEL_BACKEND", "gemini").lower()

def generate_with_model(prompt: str, context: list, max_tokens: int = 1024) -> Dict[str, str]:
    """
    Return dict {"code": "...", "testbench": "..."}.
    Uses backend specified in MODEL_BACKEND env var.
    """
    if MODEL_BACKEND == "openai":
        return _generate_openai(prompt, context, max_tokens)
    if MODEL_BACKEND == "gemini":
        return _generate_gemini(prompt, context, max_tokens)
    return _generate_local_stub(prompt, context)

# ------------------------------
# Local fallback generator (safe, deterministic)
# ------------------------------
def _generate_local_stub(prompt: str, context: list) -> Dict[str, str]:
    """
    Deterministic stub generator for local/fallback use.
    Handles 'adder' detection.
    """
    prompt_l = prompt.lower()
    # simple pattern matching for common modules
    if "adder" in prompt_l or "add" in prompt_l: # Added 'add' for robustness
        width_match = re.search(r"(\d+)\s*-?bit", prompt_l)
        width = int(width_match.group(1)) if width_match else 8
        
        # NOTE: Using the code structure from the first provided block
        code = f"""module ripple_carry_adder #(parameter WIDTH = {width}) (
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
    for (i=0;i<WIDTH;i=i+1) begin : bit
      assign {{c[i+1], sum[i]}} = a[i] + b[i] + c[i];
    end
  endgenerate
  assign cout = c[WIDTH];
endmodule
"""
        tb = f"""module tb;
  reg [{width-1}:0] a,b;
  reg cin;
  wire [{width-1}:0] sum;
  wire cout;
  ripple_carry_adder #(.WIDTH({width})) uut(.a(a),.b(b),.cin(cin),.sum(sum),.cout(cout));
  initial begin
    a = 0; b = 0; cin = 0; #1;
    a = {width}'d3; b = {width}'d4; cin = 0; #1 $display("sum=%d cout=%b", sum, cout);
    a = {width}'d15; b = {width}'d1; cin = 1; #1 $display("sum=%d cout=%b", sum, cout);
    $finish;
  end
endmodule
"""
        return {"code": code, "testbench": tb}
        
    # generic placeholder
    code = "// placeholder generated module\nmodule placeholder(); endmodule\n"
    tb = "module tb; initial begin $display(\"placeholder\"); $finish; end endmodule\n"
    return {"code": code, "testbench": tb}

# ------------------------------
# OpenAI backend (if you want to use OpenAI)
# ------------------------------
def _generate_openai(prompt, context, max_tokens):
    try:
        import openai
    except Exception as e:
        raise RuntimeError("openai package not installed. pip install openai") from e
    openai.api_key = os.environ.get("OPENAI_API_KEY")
    if not openai.api_key:
        raise RuntimeError("OPENAI_API_KEY not set")

    combined = "You are an HDL assistant. Produce JSON with keys 'code' and 'testbench'.\n\n"
    for i, c in enumerate(context):
        combined += f"Example {i+1}:\n{c}\n\n"
    combined += f"User request:\n{prompt}\n\nReturn only valid JSON."

    resp = openai.ChatCompletion.create(
        model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role":"user","content":combined}],
        max_tokens=max_tokens,
        temperature=0.0
    )
    text = resp.choices[0].message.content
    # try to parse JSON block from response
    m = re.search(r"\{.*\}", text, flags=re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    # fallback: return raw text into code field
    return {"code": text, "testbench": ""}

# ------------------------------
# Robust Gemini caller (tries multiple SDK shapes)
# ------------------------------
def _generate_gemini(prompt, context, max_tokens):
    try:
        from google import genai
    except Exception:
        raise RuntimeError("google-genai SDK not installed. pip install google-genai")

    api_key = os.environ.get("AIzaSyDSQL6INyTM0z1lUsD4lgWDYuSk6BTMiw0") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY environment variable not set")

    # Build client robustly across SDK versions
    client = None
    try:
        # try common configure + Client pattern
        try:
            genai.configure(api_key=api_key)
            client = genai.Client()
        except Exception:
            try:
                client = genai.Client(api_key=api_key)
            except Exception:
                client = genai
    except Exception:
        client = genai

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-pro")

    combined_examples = ""
    for i, ctx in enumerate(context):
        combined_examples += f"Example {i+1}:\n{ctx}\n\n"

    system_prompt = textwrap.dedent("""
    You are an HDL assistant. When given a user's hardware request, return valid JSON:
    { "code": "<verilog code string>", "testbench": "<verilog testbench string>" }
    Respond with JSON only.
    """).strip()

    user_prompt = f"Context:\n{combined_examples}\nUser request:\n{prompt}\nReturn only JSON."

    # try a few call patterns that different SDK versions expose
    response_text = None
    # Pattern: client.models.generate(...) or client.models.generate_content(...)
    try:
        if hasattr(client, "models"):
            if hasattr(client.models, "generate"):
                # Use a combined message list for generate if system role is not supported
                messages = [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}]
                resp = client.models.generate(model=model_name, messages=messages)
                response_text = getattr(resp, "output_text", None) or getattr(resp, "text", None) or str(resp)
            elif hasattr(client.models, "generate_content"):
                # Using the list of strings for contents, which some versions accept
                contents = [system_prompt, user_prompt] 
                resp = client.models.generate_content(model=model_name, contents=contents)
                response_text = getattr(resp, "text", None) or getattr(resp, "output_text", None) or str(resp)
    except Exception:
        response_text = None

    # Pattern: genai.generate_text / client.generate_text
    if response_text is None:
        try:
            full_input = system_prompt + "\n\n" + user_prompt
            if hasattr(client, "generate_text"):
                resp = client.generate_text(model=model_name, input=full_input, max_output_tokens=max_tokens)
                response_text = getattr(resp, "text", None) or str(resp)
            elif hasattr(genai, "generate_text"):
                resp = genai.generate_text(model=model_name, input=full_input, max_output_tokens=max_tokens)
                response_text = getattr(resp, "text", None) or str(resp)
        except Exception:
            response_text = None

    # Pattern: client.generate (legacy)
    if response_text is None:
        try:
            if hasattr(client, "generate"):
                resp = client.generate(model=model_name, prompt=system_prompt + "\n\n" + user_prompt, max_output_tokens=max_tokens)
                response_text = getattr(resp, "text", None) or str(resp)
        except Exception:
            response_text = None

    if not response_text:
        # Return an informative error to help debugging of SDK shape
        debug = {
            "msg": "Unable to invoke google-genai using found SDK methods.",
            "client_dir": [a for a in dir(client) if not a.startswith("_")]
        }
        raise RuntimeError(json.dumps(debug))

    s = str(response_text)
    # extract JSON blob
    m = re.search(r"\{.*\}", s, flags=re.S)
    if m:
        try:
            j = json.loads(m.group(0))
            # Safely extract 'code' and 'testbench' accepting alternative keys
            code = j.get("code", "") or j.get("verilog", "") or ""
            tb = j.get("testbench", "") or j.get("tb", "") or ""
            
            # Clean up escape sequences
            if isinstance(code, str):
                code = code.replace("\\r\\n", "\n").replace("\\n", "\n")
            if isinstance(tb, str):
                tb = tb.replace("\\r\\n", "\n").replace("\\n", "\n")
                
            return {"code": code, "testbench": tb}
        except Exception:
            # if parse fails, fall through
            pass

    # fallback: return the raw model text in 'code' for debugging
    return {"code": s, "testbench": ""}