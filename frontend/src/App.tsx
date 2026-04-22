// frontend/src/App.tsx
import { useState, useEffect, useRef } from "react";
import { Send, Terminal } from "lucide-react";
import LiveGraph from "./components/LiveGraph";

export default function App() {
  const [input, setInput] = useState("");
  const [activeNode, setActiveNode] = useState<string | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [plan, setPlan] = useState<any[]>([]);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    ws.current = new WebSocket("ws://localhost:8000/ws/chat");

    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.node === "end") {
        setActiveNode(null);
        setLogs((prev) => [...prev, "✅ Execution Complete."]);
        return;
      }

      // Update active node in the graph
      setActiveNode(data.node);

      // Parse the state update from LangGraph
      const stateUpdate = data.state_update;

      if (data.node === "planner" && stateUpdate.plan) {
        setPlan(stateUpdate.plan);
        setLogs((prev) => [
          ...prev,
          `🧠 Planner generated a plan with ${stateUpdate.plan.length} steps.`,
        ]);
      }

      if (data.node === "critic") {
        if (stateUpdate.is_approved) {
          setLogs((prev) => [...prev, "✅ Critic approved the plan."]);
        } else {
          setLogs((prev) => [
            ...prev,
            `❌ Critic rejected plan: ${stateUpdate.feedback}`,
          ]);
        }
      }

      if (data.node === "executor" && stateUpdate.execution_results) {
        stateUpdate.execution_results.forEach((res: string) => {
          setLogs((prev) => [...prev, `⚙️ ${res}`]);
        });
      }
    };

    return () => ws.current?.close();
  }, []);

  const handleSend = () => {
    if (!input.trim() || !ws.current) return;

    setLogs([`👤 User: ${input}`]);
    setPlan([]);
    setActiveNode("user");

    ws.current.send(JSON.stringify({ message: input }));
    setInput("");
  };

  return (
    <div className="flex h-screen bg-slate-950 p-4 gap-4">
      <div className="flex flex-col w-2/3 gap-4">
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-700 flex gap-2 shadow-lg">
          <input
            className="flex-1 bg-slate-800 text-white rounded-lg px-4 py-2 outline-none border border-slate-700 focus:border-blue-500 transition-colors"
            placeholder="e.g., Search memory, then check the weather in Paris..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
          />
          <button
            onClick={handleSend}
            className="bg-blue-600 hover:bg-blue-500 text-white px-4 py-2 rounded-lg flex items-center justify-center transition-colors"
          >
            <Send size={18} />
          </button>
        </div>

        <div className="flex-1 min-h-0 relative">
          <div className="absolute top-4 left-4 z-10 text-slate-400 font-semibold bg-slate-900 px-3 py-1 rounded-md border border-slate-700">
            Live Orchestration Graph
          </div>
          <LiveGraph activeNode={activeNode} />
        </div>
      </div>

      <div className="w-1/3 bg-slate-900 rounded-xl border border-slate-700 flex flex-col overflow-hidden shadow-lg">
        <div className="bg-slate-800 p-3 border-b border-slate-700 flex items-center gap-2 font-semibold text-slate-200">
          <Terminal size={18} className="text-blue-400" />
          Engine Telemetry
        </div>

        <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-4 text-sm font-mono">
          <div className="flex flex-col gap-2">
            {logs.map((log, i) => (
              <div
                key={i}
                className={`p-2 rounded border ${
                  log.includes("❌") || log.includes("FAILED")
                    ? "bg-red-900/20 border-red-800 text-red-300"
                    : log.includes("✅") || log.includes("SUCCESS")
                      ? "bg-green-900/20 border-green-800 text-green-300"
                      : "bg-slate-800/50 border-slate-700 text-slate-300"
                }`}
              >
                {log}
              </div>
            ))}
          </div>

          {plan.length > 0 && (
            <div className="mt-4 border-t border-slate-700 pt-4">
              <h3 className="text-slate-400 mb-2 uppercase text-xs tracking-wider font-sans">
                Current Plan Context
              </h3>
              {plan.map((step, i) => (
                <div
                  key={i}
                  className="mb-2 p-3 bg-slate-800 rounded border border-slate-600"
                >
                  <div className="text-blue-400 font-bold">
                    Step {i + 1}: {step.tool_name}
                  </div>
                  <div className="text-slate-400 text-xs mt-1 italic">
                    "{step.rationale}"
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
