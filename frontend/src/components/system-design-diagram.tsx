"use client";
// The inferred architecture drawn with React Flow (ADR 0023). Loaded on demand (React.lazy) so the page does
// not pay for the graph library. Labels come from a repository and are rendered as plain text. The canvas is
// read-only; the list view next to it is the accessible alternative.
import { Background, Controls, Handle, MarkerType, Position, ReactFlow, ReactFlowProvider, type Edge, type Node, type NodeProps } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTheme } from "next-themes";
import { memo, useMemo } from "react";
import { DIAGRAM_NODE, layoutDiagram, type DiagramEdge, type DiagramNode } from "@/lib/system-design";
import { cn } from "@/lib/utils";

type FlowNode = Node<{ node: DiagramNode }, "design">;
const hidden = { opacity: 0, pointerEvents: "none" as const, width: 1, height: 1 };

const DesignNodeView = memo(function DesignNodeView({ data }: NodeProps<FlowNode>) {
  const n = data.node;
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} style={hidden} />
      <div style={{ width: DIAGRAM_NODE.width, height: DIAGRAM_NODE.height }}
        className={cn("flex flex-col justify-center rounded-lg border bg-card px-2 text-sm", n.basis === "stated" ? "border-primary/60" : "border-dashed border-muted-foreground/70")}>
        <span className="truncate font-medium">{n.label}</span>
        <span className="truncate text-xs text-muted-foreground">{n.kind}{n.basis === "inferred" ? " (inferred)" : ""}</span>
      </div>
      <Handle type="source" position={Position.Right} isConnectable={false} style={hidden} />
    </>
  );
});
const nodeTypes = { design: DesignNodeView };

function Inner({ nodes, edges }: { nodes: DiagramNode[]; edges: DiagramEdge[] }) {
  const { resolvedTheme } = useTheme();
  const positions = useMemo(() => layoutDiagram(nodes), [nodes]);
  const flowNodes = useMemo<FlowNode[]>(() => nodes.map((n) => ({
    id: n.id, type: "design", position: positions.get(n.id)!, draggable: false, selectable: false, connectable: false,
    width: DIAGRAM_NODE.width, height: DIAGRAM_NODE.height, data: { node: n },
  })), [nodes, positions]);
  const flowEdges = useMemo<Edge[]>(() => edges.map((e, i) => ({
    id: `${e.source}>${e.target}>${i}`, source: e.source, target: e.target, label: `${e.label} (${e.kind})`,
    animated: false, markerEnd: { type: MarkerType.ArrowClosed },
    style: { strokeDasharray: e.kind === "async" ? "6 4" : e.kind === "stream" ? "2 3" : undefined, strokeWidth: 1.5 },
  })), [edges]);
  return (
    <ReactFlow<FlowNode> nodes={flowNodes} edges={flowEdges} nodeTypes={nodeTypes} colorMode={resolvedTheme === "dark" ? "dark" : "light"}
      nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} nodesFocusable={false} edgesFocusable={false}
      fitView fitViewOptions={{ duration: 0, padding: 0.2 }} minZoom={0.2} maxZoom={2}>
      <Background gap={20} />
      <Controls showInteractive={false} aria-label="Diagram zoom controls" />
    </ReactFlow>
  );
}

export default function SystemDesignDiagram(props: { nodes: DiagramNode[]; edges: DiagramEdge[] }) {
  return (
    <div role="img" aria-label={`Architecture diagram with ${props.nodes.length} elements and ${props.edges.length} connections. The list view has the same information as text.`}
      className="h-[min(32rem,70vh)] min-h-[18rem] w-full overflow-hidden rounded-xl border bg-card">
      <ReactFlowProvider><Inner {...props} /></ReactFlowProvider>
    </div>
  );
}
