const BASE = import.meta.env.VITE_API_URL ?? "";

async function handle(res: Response) {
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `HTTP ${res.status}`);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res.text();
}

export async function generate(body: { prompt: string; width?: number }) {
  const url = BASE ? `${BASE}/generate` : `/generate`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle(res);
}

export async function listResults() {
  const url = BASE ? `${BASE}/results` : `/results`;
  const res = await fetch(url);
  return handle(res);
}

export async function getNetlistGraph(runId: string) {
  const base = BASE
    ? `${BASE}/results/${runId}/netlist_graph`
    : `/results/${runId}/netlist_graph`;
  const res = await fetch(base);
  return handle(res);
}
