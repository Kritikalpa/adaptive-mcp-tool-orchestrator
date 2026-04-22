// frontend/src/components/LiveGraph.tsx
import { useEffect } from "react";
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

const initialNodes = [
  {
    id: "user",
    position: { x: 50, y: 200 },
    data: { label: "👤 User Input" },
    type: "input",
  },
  {
    id: "planner",
    position: { x: 250, y: 100 },
    data: { label: "🧠 Planner Node" },
  },
  {
    id: "critic",
    position: { x: 450, y: 100 },
    data: { label: "🔍 Critic Node" },
  },
  {
    id: "executor",
    position: { x: 650, y: 100 },
    data: { label: "⚙️ Executor Node" },
  },
  {
    id: "reflection",
    position: { x: 850, y: 100 },
    data: { label: "💡 Reflection Node" },
    type: "output",
  },
];

const initialEdges = [
  { id: "e-user-planner", source: "user", target: "planner", animated: true },
  { id: "e-plan-crit", source: "planner", target: "critic", animated: true },
  { id: "e-crit-exec", source: "critic", target: "executor", animated: true },
  {
    id: "e-crit-plan",
    source: "critic",
    target: "planner",
    animated: true,
    type: "step",
    label: "Rejected",
    style: { stroke: "#ef4444" },
  },
  {
    id: "e-exec-ref",
    source: "executor",
    target: "reflection",
    animated: true,
  },
];

export default function LiveGraph({
  activeNode,
}: {
  activeNode: string | null;
}) {
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, onEdgesChange] = useEdgesState(initialEdges);

  // Dynamically highlight the active node
  useEffect(() => {
    setNodes((nds) =>
      nds.map((node) => ({
        ...node,
        style: {
          background: node.id === activeNode ? "#3b82f6" : "#1e293b",
          color: "white",
          border:
            node.id === activeNode ? "2px solid #60a5fa" : "1px solid #475569",
          borderRadius: "8px",
          padding: "10px 20px",
          boxShadow:
            node.id === activeNode
              ? "0 0 15px rgba(59, 130, 246, 0.5)"
              : "none",
          transition: "all 0.3s ease",
        },
      })),
    );
  }, [activeNode, setNodes]);

  return (
    <div className="w-full h-full bg-slate-900 rounded-xl overflow-hidden border border-slate-700">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
      >
        <Background color="#334155" gap={16} />
        <Controls style={{ fill: "white" }} />
      </ReactFlow>
    </div>
  );
}
