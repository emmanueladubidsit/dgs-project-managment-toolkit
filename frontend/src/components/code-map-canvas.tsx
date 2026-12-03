"use client";
// The React Flow canvas of the code map (ADR 0014). It is loaded on demand (React.lazy) so the report
// page never pays for the graph library. Node labels are repository text and are rendered as plain
// text. Every node is a real button, so the canvas is keyboard-operable; the outline view is the
// alternative for screen readers.
import {
  Background, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow, ReactFlowProvider, useNodesInitialized, useReactFlow,
  type Edge, type Node, type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { ChevronDown, ChevronRight, CircleCheck, EyeOff } from "lucide-react";
import { useTheme } from "next-themes";
import { memo, useEffect, useMemo, useRef } from "react";
import { EDGE_COLOUR, EDGE_WIDTH, KindIcon, useReducedMotion } from "@/components/code-explorer-parts";
import {
  EDGE_LABEL, KIND_LABEL, layoutRows, NODE_HEIGHT, NODE_WIDTH, visibleEdges, visitedLabel, type GraphIndex, type VisibleRow,
} from "@/lib/code-map";
import { cn } from "@/lib/utils";

interface FlowData extends Record<string, unknown> {
  row: VisibleRow; visited: boolean; selected: boolean;
  onOpen: (id: string) => void; onToggle: (id: string) => void; onMore: (parentId: string) => void;
}
type FlowNode = Node<FlowData, "code">;

// React Flow turns pointer events off for nodes that are neither draggable nor selectable, which would make
// the buttons inside unclickable; switch them back on explicitly.
const clickable = { pointerEvents: "all" as const };
const hidden = { opacity: 0, pointerEvents: "none" as const, width: 1, height: 1 };

const CodeNodeView = memo(function CodeNodeView({ data }: NodeProps<FlowNode>) {
  const { row, visited, selected, onOpen, onToggle, onMore } = data;
  const n = row.node;
  const frame = "nodrag nopan flex items-center gap-1 rounded-lg border px-2 text-sm";
  const size = { width: NODE_WIDTH, height: NODE_HEIGHT, ...clickable };
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} style={hidden} />
      {row.rowKind === "more" ? (
        <button type="button" onClick={() => onMore(row.moreFor ?? "")} style={size}
          className={cn(frame, "justify-center border-dashed bg-card font-medium hover:bg-muted")}>
          {row.hidden} more — show more
        </button>
      ) : (
        <div style={size} className={cn(frame,
          row.rowKind === "group" || visited ? "border-primary/60 bg-card text-foreground" : "border-dashed border-muted-foreground/70 bg-muted text-muted-foreground",
          selected && "outline-3 outline-offset-2 outline-focus")}>
          {row.hasChildren ? (
            <button type="button" aria-expanded={row.expanded} onClick={() => onToggle(row.id)} className="rounded p-0.5 hover:bg-background"
              aria-label={`${row.expanded ? "Collapse" : "Expand"} ${n!.name}`}>
              {row.expanded ? <ChevronDown className="size-4" aria-hidden /> : <ChevronRight className="size-4" aria-hidden />}
            </button>
          ) : null}
          {row.rowKind === "group" ? (
            <span className="flex min-w-0 flex-1 items-center gap-1.5"><KindIcon kind="group" /> <span className="truncate font-medium">{n!.name}</span></span>
          ) : (
            <button type="button" onClick={() => onOpen(row.id)} aria-current={selected ? "true" : undefined}
              aria-label={`${n!.name}, ${KIND_LABEL[n!.kind]}, ${visitedLabel(visited)}`}
              className="flex min-w-0 flex-1 items-center gap-1.5 rounded-sm text-left">
              <KindIcon kind={n!.kind} />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-mono text-xs">{n!.name}</span>
                <span className="block text-[10px] leading-none">{KIND_LABEL[n!.kind]}</span>
              </span>
              {visited ? <CircleCheck className="size-4 shrink-0 text-success" aria-hidden /> : <EyeOff className="size-4 shrink-0" aria-hidden />}
            </button>
          )}
        </div>
      )}
      <Handle type="source" position={Position.Right} isConnectable={false} style={hidden} />
    </>
  );
});
const nodeTypes = { code: CodeNodeView };
// Keep a strip free on the right so the overview (top-right) never sits on top of nodes after a fit.
const FIT = { maxZoom: 1, padding: { top: "24px", left: "24px", bottom: "24px", right: "160px" } } as const;

export interface CanvasProps {
  index: GraphIndex;
  rows: readonly VisibleRow[];
  visited: ReadonlySet<string>;
  selectedId: string | null;
  focusRequest: { id: string; nonce: number } | null;
  onOpen: (id: string) => void; onToggle: (id: string) => void; onMore: (parentId: string) => void;
}

function Inner({ index, rows, visited, selectedId, focusRequest, onOpen, onToggle, onMore }: CanvasProps) {
  const reduced = useReducedMotion();
  const { resolvedTheme } = useTheme();
  const { setCenter, getZoom, fitView } = useReactFlow();
  const positions = useMemo(() => layoutRows(rows), [rows]);
  const positionsRef = useRef(positions);
  useEffect(() => { positionsRef.current = positions; });

  const nodes = useMemo<FlowNode[]>(() => rows.map((row) => ({
    id: row.id, type: "code", position: positions.get(row.id)!, draggable: false, selectable: false, connectable: false,
    width: NODE_WIDTH, height: NODE_HEIGHT,
    data: { row, visited: visited.has(row.id), selected: row.id === selectedId, onOpen, onToggle, onMore },
  })), [rows, positions, visited, selectedId, onOpen, onToggle, onMore]);

  const drawn = useMemo(() => visibleEdges(index, rows), [index, rows]);
  const edges = useMemo<Edge[]>(() => drawn.edges.map((e) => {
    const adjacent = selectedId !== null && (e.source === selectedId || e.target === selectedId);
    const colour = EDGE_COLOUR[e.kind];
    return {
      id: e.id, source: e.source, target: e.target, focusable: false, selectable: false,
      markerEnd: { type: MarkerType.ArrowClosed, color: colour },
      style: {
        stroke: colour, strokeWidth: EDGE_WIDTH[e.kind] + (adjacent ? 1 : 0),
        strokeDasharray: e.approximate ? "6 4" : e.kind === "tests_for" ? "2 4" : undefined,
        opacity: selectedId === null || adjacent ? 1 : 0.35,
      },
      label: adjacent ? `${EDGE_LABEL[e.kind]}${e.approximate ? " (approximate)" : ""}` : undefined,
      labelStyle: { fontSize: 11, fill: "var(--foreground)" },
      labelBgStyle: { fill: "var(--card)" },
    };
  }), [drawn, selectedId]);

  // Centre on a node when the user jumps to it (search, a link, a quest step). Waits until the canvas has
  // measured its nodes so the first fit does not override it. No animated move with reduced motion.
  const ready = useNodesInitialized();
  useEffect(() => {
    if (!focusRequest || !ready) return;
    const frame = requestAnimationFrame(() => {
      const p = positionsRef.current.get(focusRequest.id);
      if (p) void setCenter(p.x + NODE_WIDTH / 2, p.y + NODE_HEIGHT / 2, { zoom: Math.max(getZoom(), 0.8), duration: reduced ? 0 : 350 });
    });
    return () => cancelAnimationFrame(frame);
  }, [focusRequest, ready, reduced, setCenter, getZoom]);

  // Re-fit the view when rows are expanded or collapsed (not when only the selection or progress changes),
  // unless the user has just jumped to a node, which is centred instead.
  const rowKey = useMemo(() => rows.map((r) => r.id).join("|"), [rows]);
  const fitRef = useRef({ fitView, reduced });
  useEffect(() => { fitRef.current = { fitView, reduced }; });
  const focusRef = useRef(focusRequest);
  useEffect(() => { focusRef.current = focusRequest; });
  const lastFocus = useRef(focusRequest);
  const lastKey = useRef(rowKey);
  useEffect(() => {
    if (lastKey.current === rowKey) return;
    lastKey.current = rowKey;
    if (focusRef.current !== lastFocus.current) { lastFocus.current = focusRef.current; return; }
    // Wait a beat so React Flow has measured the new nodes; fitting sooner uses the old bounds.
    const timer = setTimeout(() => { void fitRef.current.fitView({ duration: fitRef.current.reduced ? 0 : 250, ...FIT }); }, 150);
    return () => clearTimeout(timer);
  }, [rowKey]);

  return (
    <ReactFlow<FlowNode> nodes={nodes} edges={edges} nodeTypes={nodeTypes} colorMode={resolvedTheme === "dark" ? "dark" : "light"}
      nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} nodesFocusable={false} edgesFocusable={false}
      fitView fitViewOptions={{ duration: 0, ...FIT }} minZoom={0.05} maxZoom={2}>
      <Background gap={20} />
      <Controls showInteractive={false} aria-label="Map zoom controls" />
      <MiniMap pannable zoomable position="top-right" style={{ width: 120, height: 80 }} ariaLabel="Overview of the code map"
        nodeColor={(node) => ((node.data as FlowData).visited ? "var(--primary)" : "var(--muted-foreground)")} />
    </ReactFlow>
  );
}

export default function CodeMapCanvas(props: CanvasProps) {
  return (
    <div role="region" aria-label="Code map canvas" aria-describedby="code-map-canvas-help" className="h-[min(44rem,75vh)] min-h-[30rem] w-full overflow-hidden rounded-xl border bg-card">
      <p id="code-map-canvas-help" className="sr-only">
        Press Tab to move between nodes and Enter to open one. For a list you can read line by line, switch to the Outline view.
      </p>
      <ReactFlowProvider><Inner {...props} /></ReactFlowProvider>
    </div>
  );
}
