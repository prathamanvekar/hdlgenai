import React, { useEffect, useState } from "react";

export default function SchematicView({ runId }: { runId: string }) {
  const [error, setError] = useState<string | null>(null);
  const [svgUrl, setSvgUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!runId) return;
    setLoading(true);
    setError(null);
    const url = `/results/${runId}/schematic.svg`;
    // fetch HEAD to check availability (optional)
    fetch(url, { method: "GET" })
      .then(async (res) => {
        if (!res.ok) {
          const t = await res.text();
          throw new Error(`HTTP ${res.status}: ${t}`);
        }
        // we can directly use the URL as browser will GET it as image
        setSvgUrl(url + `?t=${Date.now()}`); // cache-bust
      })
      .catch((err) => setError(String(err)))
      .finally(() => setLoading(false));
  }, [runId]);

  if (!runId) return <div>No run id provided</div>;
  if (loading) return <div>Loading schematic...</div>;
  if (error) return <div style={{ color: "crimson" }}>Error: {error}</div>;
  if (!svgUrl) return <div>No schematic produced for this run.</div>;

  // Use object to allow internal svg zoom/pan and preserve SVG interactivity
  return (
    <div style={{ width: "100%", height: "80vh", border: "1px solid #ddd" }}>
      <object type="image/svg+xml" data={svgUrl} style={{ width: "100%", height: "100%" }}>
        Your browser does not support SVG.
      </object>
    </div>
  );
}
