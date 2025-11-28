import React, { useState } from "react";
import { Cpu, Loader2 } from "lucide-react";
import ChatMessage from "@/components/ChatMessage";
import ChatInput from "@/components/ChatInput";
import { useToast } from "@/hooks/use-toast";
import { generate } from "@/lib/api";
import { useNavigate } from "react-router-dom";

interface Message {
  role: "user" | "assistant";
  content: string;
}

const Index = () => {
  const STORAGE_KEY = "hdlgenai_chat_history";
  const RUN_ID_KEY = "hdlgenai_last_run_id";

  // Load from localStorage on mount
  const [messages, setMessages] = useState<Message[]>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  const [isLoading, setIsLoading] = useState(false);
  const { toast } = useToast();
  const navigate = useNavigate();

  // lastRunId holds the most recent run id parsed from assistant response (if any)
  const [lastRunId, setLastRunId] = useState<string | null>(() => {
    try {
      return localStorage.getItem(RUN_ID_KEY);
    } catch {
      return null;
    }
  });

  // Persist messages to localStorage whenever they change
  React.useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
    } catch (e) {
      console.error("Failed to save chat history:", e);
    }
  }, [messages]);

  // Persist lastRunId to localStorage whenever it changes
  React.useEffect(() => {
    try {
      if (lastRunId) {
        localStorage.setItem(RUN_ID_KEY, lastRunId);
      }
    } catch (e) {
      console.error("Failed to save run ID:", e);
    }
  }, [lastRunId]);

  const extractRunId = (data: any, assistantText?: string): string | null => {
    if (data?.id) return String(data.id);
    if (data?.run_id) return String(data.run_id);
    if (data?.runId) return String(data.runId);

    const text = (assistantText ?? data?.response ?? "").toString();
    try {
      const m = text.match(/\{[\s\S]*\}/);
      if (m) {
        const parsed = JSON.parse(m[0]);
        if (parsed?.id) return String(parsed.id);
        if (parsed?.run_id) return String(parsed.run_id);
        if (parsed?.runId) return String(parsed.runId);
      }
    } catch (e) {
      // ignore parse errors
    }
    const hexMatch = text.match(/\b([a-f0-9]{6,16})\b/i);
    if (hexMatch) return hexMatch[1];
    return null;
  };

  const handleSendMessage = async (userMessage: string) => {
    const newUserMessage: Message = { role: "user", content: userMessage };
    setMessages((prev) => [...prev, newUserMessage]);
    setIsLoading(true);

    try {
      // call local FastAPI backend to generate HDL
      const data = await generate({ prompt: userMessage });

      // Build a friendly, readable assistant message
      const lines: string[] = [];
      lines.push("### RESULT");
      lines.push(`Run ID: ${data.id}`);
      lines.push(`Compile: ${data.compile_ok ? "Success" : "Failed"}`);
      if (Array.isArray(data.artifacts)) {
        lines.push(`Artifacts: ${data.artifacts.join(", ")}`);
      }
      // Helpful quick links (rendered as plain text; header buttons also available)
      lines.push(`Open Netlist: /netlist/${data.id}`);
      lines.push(`Open Schematic: /schematic/${data.id}`);

      // Show the generated Verilog code
      if (data.verilog_code) {
        lines.push("");
        lines.push("### MODULE CODE");
        lines.push(String(data.verilog_code));
      }

      // Show the testbench code
      if (data.testbench_code) {
        lines.push("");
        lines.push("### TESTBENCH");
        lines.push(String(data.testbench_code));
      }

      if (data.tools) {
        const t = data.tools;
        lines.push("");
        lines.push("### TOOLS");
        Object.keys(t).forEach((k) => {
          const info = t[k];
          lines.push(
            `${k}: ${info?.found ? "OK" : "Missing"}${
              info?.path ? ` (${info.path})` : ""
            }`
          );
        });
      }
      if (data.compile_log) {
        lines.push("");
        lines.push("### COMPILE LOG");
        lines.push(String(data.compile_log));
      }
      if (data.yosys_log) {
        lines.push("");
        lines.push("### YOSYS LOG");
        lines.push(String(data.yosys_log));
      }
      const assistantText = lines.join("\n");
      const assistantMessage: Message = {
        role: "assistant",
        content: assistantText,
      };
      setMessages((prev) => [...prev, assistantMessage]);

      const maybeRunId = extractRunId(data, assistantText);
      if (maybeRunId) {
        setLastRunId(maybeRunId);
      }
    } catch (error: any) {
      console.error("Error sending message:", error);
      let errorMessage = "Failed to generate code. Please try again.";
      if (error.message?.includes("Rate limit"))
        errorMessage = "Rate limit exceeded. Please try again in a moment.";
      else if (error.message?.includes("Payment required"))
        errorMessage = "AI credits exhausted. Please add credits to continue.";
      toast({
        title: "Error",
        description: errorMessage,
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewChat = () => {
    setMessages([]);
    setLastRunId(null);
    localStorage.removeItem(STORAGE_KEY);
    localStorage.removeItem(RUN_ID_KEY);
    toast({
      title: "New Chat",
      description: "Chat history cleared. Starting fresh!",
    });
  };

  return (
    <div className="flex flex-col h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border bg-card">
        <div className="container mx-auto px-4 py-4 flex items-center gap-3 justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-primary/10 p-2 rounded-lg">
              <Cpu className="h-6 w-6 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">HDLGenAI</h1>
              <p className="text-sm text-muted-foreground">
                Intelligent Verilog Code Generator
              </p>
            </div>
          </div>

          {/* View Schematic quick button in header when we have a runId */}
          <div className="flex items-center gap-3">
            {messages.length > 0 && (
              <button
                onClick={handleNewChat}
                className="bg-gray-600 text-white py-2 px-3 rounded hover:bg-gray-700"
              >
                New Chat
              </button>
            )}
            {lastRunId ? (
              <>
                <button
                  onClick={() => navigate(`/netlist/${lastRunId}`)}
                  className="bg-green-600 text-white py-2 px-3 rounded hover:bg-green-700"
                >
                  View Netlist (latest)
                </button>
                <button
                  onClick={() => navigate(`/schematic/${lastRunId}`)}
                  className="bg-indigo-600 text-white py-2 px-3 rounded hover:bg-indigo-700"
                >
                  View Schematic (SVG)
                </button>
              </>
            ) : (
              <div className="text-sm text-muted-foreground">
                No netlist yet
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Chat Messages */}
      <main className="flex-1 overflow-y-auto">
        <div className="container mx-auto px-4 py-6 max-w-5xl">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-center space-y-4 pt-20">
              <div className="bg-primary/10 p-6 rounded-full">
                <Cpu className="h-16 w-16 text-primary" />
              </div>
              <h2 className="text-2xl font-bold text-foreground">
                Welcome to HDLGenAI
              </h2>
              <p className="text-muted-foreground max-w-md">
                Describe any digital circuit or module you need, and I'll
                generate complete Verilog code, testbenches, and netlist
                descriptions.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-4 max-w-2xl">
                <div className="bg-card border border-border rounded-lg p-4 text-left">
                  <p className="text-sm font-semibold text-primary mb-1">
                    Example:
                  </p>
                  <p className="text-sm text-muted-foreground">
                    "Create a 4-bit ripple carry adder"
                  </p>
                </div>
                <div className="bg-card border border-border rounded-lg p-4 text-left">
                  <p className="text-sm font-semibold text-primary mb-1">
                    Example:
                  </p>
                  <p className="text-sm text-muted-foreground">
                    "Design an 8-bit ALU with basic operations"
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <>
              {messages.map((msg, idx) => (
                <ChatMessage key={idx} role={msg.role} content={msg.content} />
              ))}

              {isLoading && (
                <div className="flex justify-start mb-4">
                  <div className="bg-card text-card-foreground border border-border rounded-lg px-4 py-3 flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin text-primary" />
                    <span className="text-sm text-muted-foreground">
                      Generating HDL code...
                    </span>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </main>

      {/* Input */}
      <ChatInput onSend={handleSendMessage} disabled={isLoading} />
    </div>
  );
};

export default Index;
