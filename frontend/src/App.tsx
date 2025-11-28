import React from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, useParams } from "react-router-dom";
import { ReactFlowProvider } from "react-flow-renderer";

import Index from "./pages/Index";
import NotFound from "./pages/NotFound";
import NetlistView from "./NetlistView";
import SchematicView from "./SchematicView";

const queryClient = new QueryClient();

/**
 * Wrapper that extracts runId from the route and renders NetlistView
 */
const NetlistViewWrapper: React.FC = () => {
  const params = useParams<{ runId: string }>();
  const runId = params.runId ?? "";
  if (!runId) {
    return (
      <div style={{ padding: 24 }}>
        <h2>No Run ID Provided</h2>
        <p>Usage: /netlist/&lt;runId&gt;</p>
      </div>
    );
  }
  return (
    <ReactFlowProvider>
      <div style={{ padding: 24 }}>
        <h2>Netlist Schematic — Run {runId}</h2>
        <NetlistView runId={runId} />
      </div>
    </ReactFlowProvider>
  );
};

/**
 * Wrapper that extracts runId from the route and renders SchematicView (SVG)
 */
const SchematicWrapper: React.FC = () => {
  const params = useParams<{ runId: string }>();
  const runId = params.runId ?? "";
  if (!runId) {
    return (
      <div style={{ padding: 24 }}>
        <h2>No Run ID Provided</h2>
        <p>Usage: /schematic/&lt;runId&gt;</p>
      </div>
    );
  }
  return (
    <div style={{ padding: 24 }}>
      <h2>Yosys Schematic — Run {runId}</h2>
      <SchematicView runId={runId} />
    </div>
  );
};

const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <Routes>
            {/* Home Page */}
            <Route path="/" element={<Index />} />

            {/* Netlist view (React Flow) */}
            <Route path="/netlist/:runId" element={<NetlistViewWrapper />} />

            {/* Schematic view (Yosys-generated SVG) */}
            <Route path="/schematic/:runId" element={<SchematicWrapper />} />

            {/* Catch-all route */}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
    </QueryClientProvider>
  );
};

export default App;
