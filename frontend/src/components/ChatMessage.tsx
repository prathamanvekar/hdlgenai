import { Copy, Check } from "lucide-react";
import { useState } from "react";
import { Button } from "./ui/button";

interface ChatMessageProps {
  role: "user" | "assistant";
  content: string;
}

const ChatMessage = ({ role, content }: ChatMessageProps) => {
  const [copiedSections, setCopiedSections] = useState<Set<string>>(new Set());
  const [collapsedSections, setCollapsedSections] = useState<Set<string>>(
    new Set()
  );

  const isUser = role === "user";

  const toggleCollapse = (sectionId: string) => {
    setCollapsedSections((prev) => {
      const next = new Set(prev);
      if (next.has(sectionId)) {
        next.delete(sectionId);
      } else {
        next.add(sectionId);
      }
      return next;
    });
  };

  const copyToClipboard = (text: string, sectionId: string) => {
    navigator.clipboard.writeText(text);
    setCopiedSections(new Set(copiedSections).add(sectionId));
    setTimeout(() => {
      setCopiedSections((prev) => {
        const next = new Set(prev);
        next.delete(sectionId);
        return next;
      });
    }, 2000);
  };

  const parseAndRenderContent = () => {
    if (isUser) {
      return <div className="whitespace-pre-wrap">{content}</div>;
    }

    // Parse structured response with sections
    const sections = content.split(/###\s+/);

    return (
      <div className="space-y-4">
        {sections.map((section, idx) => {
          if (!section.trim()) return null;

          const lines = section.trim().split("\n");
          const title = lines[0];
          const code = lines.slice(1).join("\n").trim();

          // Check if this is a code section
          const isCodeSection = title.match(
            /MODULE CODE|TESTBENCH|NETLIST|LOG/i
          );
          const isLogSection = title.match(/LOG/i);

          if (isCodeSection && code) {
            const sectionId = `${idx}-${title}`;
            const isCopied = copiedSections.has(sectionId);
            const isCollapsed = collapsedSections.has(sectionId);

            return (
              <div key={idx} className="space-y-2">
                <div className="flex items-center justify-between">
                  <button
                    onClick={() => toggleCollapse(sectionId)}
                    className="text-sm font-semibold text-primary uppercase tracking-wide hover:text-primary/80 flex items-center gap-2"
                  >
                    <span>{isCollapsed ? "▶" : "▼"}</span>
                    <h3>{title}</h3>
                    {isLogSection && isCollapsed && (
                      <span className="text-xs text-muted-foreground normal-case">
                        (click to expand)
                      </span>
                    )}
                  </button>
                  {!isCollapsed && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => copyToClipboard(code, sectionId)}
                      className="h-8 text-muted-foreground hover:text-foreground"
                    >
                      {isCopied ? (
                        <>
                          <Check className="h-4 w-4 mr-1" />
                          Copied!
                        </>
                      ) : (
                        <>
                          <Copy className="h-4 w-4 mr-1" />
                          Copy
                        </>
                      )}
                    </Button>
                  )}
                </div>
                {!isCollapsed && (
                  <pre className="bg-code-bg p-4 rounded-lg overflow-x-auto border border-border">
                    <code className="text-sm font-mono text-foreground">
                      {code}
                    </code>
                  </pre>
                )}
              </div>
            );
          }

          return (
            <div key={idx} className="whitespace-pre-wrap">
              {section.trim()}
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}>
      <div
        className={`max-w-[80%] rounded-lg px-4 py-3 ${
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-card text-card-foreground border border-border"
        }`}
      >
        {parseAndRenderContent()}
      </div>
    </div>
  );
};

export default ChatMessage;
