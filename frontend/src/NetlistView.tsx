import React, { useEffect, useState, useCallback } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Node,
  Edge,
  useReactFlow,
} from "react-flow-renderer";
import { useNavigate } from "react-router-dom";

type GraphNode = {
  id: string;
  type: string;
  label: string;
  meta?: any;
};

type GraphEdge = {
  id: string;
  source: string;
  target: string;
  label?: string;
};

export default function NetlistView({ runId }: { runId: string }) {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [rawData, setRawData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTable, setShowTable] = useState(false);
  const reactFlowInstance = useReactFlow();
  const navigate = useNavigate();

  const fetchGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`/results/${runId}/netlist_graph`);
      if (!resp.ok) {
        const txt = await resp.text();
        throw new Error(`HTTP ${resp.status}: ${txt}`);
      }
      const data = await resp.json();
      setRawData(data);

      if (!data.nodes || data.nodes.length === 0) {
        setError("No nodes found in netlist");
        setNodes([]);
        setEdges([]);
        return;
      }

      // Simple grid layout - easier to debug
      const n: Node[] = data.nodes.map((nd: GraphNode, idx: number) => ({
        id: nd.id,
        data: { label: nd.label },
        position: {
          x: (idx % 6) * 200,
          y: Math.floor(idx / 6) * 100,
        },
        style: {
          padding: 8,
          borderRadius: 4,
          border: "1px solid #888",
          background: nd.type === "cell" ? "#fff3cd" : "#cfe2ff",
          fontSize: 10,
          minWidth: 80,
        },
      }));

      const e: Edge[] = data.edges.map((ed: GraphEdge) => ({
        id: ed.id,
        source: ed.source,
        target: ed.target,
        label: ed.label,
        animated: false,
      }));

      console.log(`Loaded ${n.length} nodes and ${e.length} edges`);
      setNodes(n);
      setEdges(e);

      // Try fitView
      setTimeout(() => {
        try {
          reactFlowInstance.fitView({ padding: 0.1 });
        } catch (err) {
          console.error("fitView error:", err);
        }
      }, 200);
    } catch (err: any) {
      console.error(err);
      setError(err.message || String(err));
    } finally {
      setLoading(false);
    }
  }, [runId, reactFlowInstance]);

  useEffect(() => {
    if (!runId) return;
    fetchGraph();
  }, [runId, fetchGraph]);

  if (!runId) return <div>Please run a generation to see netlist.</div>;

  const openSchematic = () => {
    // open the Yosys SVG endpoint in a new tab
    const url = `/results/${runId}/schematic.svg`;
    window.open(url, "_blank");
  };

  return (
    <div
      style={{
        height: "70vh",
        border: "1px solid #ddd",
        borderRadius: 8,
        padding: 8,
      }}
    >
      <div
        style={{
          marginBottom: 8,
          display: "flex",
          gap: 8,
          alignItems: "center",
        }}
      >
        <button
          onClick={fetchGraph}
          disabled={loading}
          className="px-3 py-1 bg-slate-200 rounded"
        >
          {loading ? "Loading..." : "Reload Netlist Graph"}
        </button>
        <button
          onClick={openSchematic}
          className="px-3 py-1 bg-indigo-600 text-white rounded"
        >
          Open Yosys Schematic (SVG)
        </button>
        <button
          onClick={() => navigate(`/schematic/${runId}`)}
          className="px-3 py-1 bg-indigo-400 text-white rounded"
        >
          View Schematic (in-app)
        </button>
        {nodes.length > 0 && (
          <span className="text-sm text-gray-600">
            {nodes.length} nodes, {edges.length} edges
          </span>
        )}
        {error && (
          <span style={{ color: "crimson", marginLeft: 8 }}>
            Error: {error}
          </span>
        )}
      </div>

      <div style={{ marginBottom: 8 }}>
        <button
          onClick={() => setShowTable(!showTable)}
          className="px-3 py-1 bg-gray-100 rounded text-sm"
        >
          {showTable ? "Show Graph" : "Show Table View"}
        </button>
      </div>

      {nodes.length === 0 && !loading && !error ? (
        <div className="flex items-center justify-center h-full text-gray-500">
          <p>
            No netlist data available. Click "Reload Netlist Graph" to fetch.
          </p>
        </div>
      ) : showTable && rawData ? (
        <div
          style={{
            height: "calc(70vh - 80px)",
            overflow: "auto",
            background: "#f9fafb",
            padding: 12,
            borderRadius: 4,
          }}
        >
          <div style={{ marginBottom: 16 }}>
            <h3 style={{ fontWeight: "bold", marginBottom: 8 }}>
              Top Module: {rawData.top_module}
            </h3>
            <p style={{ fontSize: 14, color: "#666" }}>
              {nodes.length} nodes, {edges.length} edges
            </p>
          </div>

          <div style={{ marginBottom: 20 }}>
            <h4 style={{ fontWeight: "600", marginBottom: 8, fontSize: 14 }}>
              Cells (
              {rawData.nodes.filter((n: any) => n.type === "cell").length})
            </h4>
            <div style={{ display: "grid", gap: 8 }}>
              {rawData.nodes
                .filter((n: any) => n.type === "cell")
                .map((node: any) => (
                  <div
                    key={node.id}
                    style={{
                      background: "white",
                      padding: 8,
                      borderRadius: 4,
                      border: "1px solid #ddd",
                    }}
                  >
                    <div style={{ fontSize: 12, fontWeight: "500" }}>
                      {node.id}
                    </div>
                    <div style={{ fontSize: 11, color: "#666" }}>
                      {node.label}
                    </div>
                  </div>
                ))}
            </div>
          </div>

          <div>
            <h4 style={{ fontWeight: "600", marginBottom: 8, fontSize: 14 }}>
              Connections ({edges.length})
            </h4>
            <div style={{ display: "grid", gap: 4 }}>
              {rawData.edges.slice(0, 50).map((edge: any, i: number) => (
                <div
                  key={i}
                  style={{
                    fontSize: 11,
                    padding: 4,
                    background: "white",
                    borderRadius: 2,
                  }}
                >
                  {edge.source} → {edge.target}{" "}
                  {edge.label && `(${edge.label})`}
                </div>
              ))}
              {rawData.edges.length > 50 && (
                <div style={{ fontSize: 11, color: "#666", padding: 4 }}>
                  ... and {rawData.edges.length - 50} more connections
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div style={{ height: "calc(70vh - 80px)", width: "100%" }}>
          <ReactFlow
            nodes={nodes}
            edges={edges}
            fitView
            attributionPosition="bottom-left"
          >
            <Background gap={12} />
            <MiniMap />
            <Controls />
          </ReactFlow>
        </div>
      )}
    </div>
  );
}
