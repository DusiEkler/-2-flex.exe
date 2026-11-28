// Centre column: facts (left) linked to hypotheses (right).
// Green edge = the fact is explained by the hypothesis, red dashed = it contradicts it.
// Click nodes to pin the focus on them (several at once), hover to preview, Reset to clear.
// A selected trail step highlights its facts and hypotheses. Full-screen mode for exploring.
// Between revisions node positions are kept, new facts pop in and new links animate.

import {
  Background,
  Handle,
  type Edge,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Analysis, Fact, FactKind, Hypothesis } from "../types";

const FACT_X = 0;
const HYP_X = 470;
const FACT_ROW = 62;
const HYP_MIN_GAP = 120;

const KIND_DOT: Record<FactKind, string> = {
  symptom: "bg-rose-400",
  medication: "bg-violet-500",
  lab: "bg-sky-500",
  exposure: "bg-amber-500",
  history: "bg-slate-400",
  other: "bg-slate-300",
};

const sourceLabel = (source: string) =>
  source === "narrative"
    ? "patient said"
    : source === "record.notes"
      ? "note"
      : source.startsWith("answer.")
        ? `answer · ${source.slice(7)}`
        : source.replace("record.", "");

type FactNodeData = { fact: Fact; isNew: boolean; dim: boolean; pinned: boolean };
type HypNodeData = { hypothesis: Hypothesis; changed: boolean; dim: boolean; pinned: boolean };
type OthersNodeData = { count: number };

function FactNode({ data }: NodeProps<Node<FactNodeData>>) {
  const { fact, isNew, dim, pinned } = data;
  return (
    <div
      title={fact.quote ? `${fact.text}\n“${fact.quote}”` : fact.text}
      className={`w-[300px] cursor-pointer rounded-full border bg-white px-3 py-1.5 text-xs shadow-sm transition-opacity duration-300 ${pinned ? "outline outline-2 outline-sky-500" : ""} ${
        isNew ? "pop-in border-emerald-400 ring-2 ring-emerald-200" : "border-slate-200"
      } ${dim ? "opacity-20" : "opacity-100"}`}
    >
      <div className="flex items-center gap-2">
        <span className={`h-2 w-2 shrink-0 rounded-full ${KIND_DOT[fact.kind]}`} />
        <span className="line-clamp-2 flex-1 text-slate-800">{fact.text}</span>
        {isNew && <span className="rounded bg-emerald-500 px-1 text-[9px] font-bold text-white">NEW</span>}
      </div>
      <div className="ml-4 text-[9px] uppercase tracking-wide text-slate-400">{sourceLabel(fact.source)}</div>
      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-slate-300" />
    </div>
  );
}

function HypothesisNode({ data }: NodeProps<Node<HypNodeData>>) {
  const { hypothesis: h, changed, dim, pinned } = data;
  const style =
    h.status === "leading"
      ? "border-emerald-400 bg-emerald-50 ring-4 ring-emerald-100"
      : h.status === "rejected"
        ? "border-slate-200 bg-slate-50 text-slate-400"
        : "border-slate-300 bg-white";
  return (
    <div
      title={h.reasoning}
      className={`w-[280px] cursor-pointer rounded-xl border p-3 shadow-sm transition-all duration-500 ${style} ${pinned ? "outline outline-2 outline-sky-500" : ""} ${
        changed ? "flash" : ""
      } ${dim ? "opacity-20" : "opacity-100"}`}
    >
      <Handle type="target" position={Position.Left} className="!h-1.5 !w-1.5 !border-0 !bg-slate-300" />
      <div className="flex items-start gap-2">
        <span
          className={`text-sm font-semibold leading-snug ${h.status === "rejected" ? "line-through" : ""}`}
        >
          {h.name}
        </span>
      </div>
      <div className="mt-2 flex items-center gap-2 text-[10px]">
        <span
          className={`rounded px-1.5 py-0.5 font-semibold uppercase tracking-wide ${
            h.status === "leading"
              ? "bg-emerald-500 text-white"
              : h.status === "rejected"
                ? "bg-slate-200 text-slate-500"
                : "bg-slate-100 text-slate-600"
          }`}
        >
          {h.status}
        </span>
        {h.is_obvious && <span className="rounded bg-slate-800 px-1.5 py-0.5 text-white">first guess</span>}
        <span className="ml-auto text-slate-400">
          ✓{h.explains.length} ✗{h.contradicts.length}
        </span>
      </div>
    </div>
  );
}

function OthersNode({ data }: NodeProps<Node<OthersNodeData>>) {
  return (
    <div className="w-[300px] rounded-full border border-dashed border-slate-300 px-3 py-1.5 text-center text-xs text-slate-400">
      + {data.count} other facts, not linked to any hypothesis
    </div>
  );
}

const nodeTypes = { fact: FactNode, hypothesis: HypothesisNode, others: OthersNode };

interface Props {
  analysis: Analysis;
  previous: Analysis | null;
  selectedStep: number | null;
}

interface GraphProps extends Props {
  pinned: Set<string>;
  onTogglePin: (id: string) => void;
  fullscreen: boolean;
}

function Graph({ analysis, previous, selectedStep, pinned, onTogglePin, fullscreen }: GraphProps) {
  const { fitView } = useReactFlow();
  const [hovered, setHovered] = useState<string | null>(null);
  // Facts shown on the graph, in a stable order: a fresh analysis (revision 0) starts a new
  // order, later revisions only append, so existing nodes keep their positions.
  const factOrder = useRef<string[]>([]);
  const shownFacts = useMemo(() => {
    const linked = new Set(analysis.hypotheses.flatMap((h) => [...h.explains, ...h.contradicts]));
    const order = analysis.revision === 0 ? [] : [...factOrder.current];
    for (const f of analysis.facts) if (linked.has(f.id) && !order.includes(f.id)) order.push(f.id);
    factOrder.current = order;
    return order;
  }, [analysis]);

  const { nodes, edges } = useMemo(() => {
    const facts = new Map(analysis.facts.map((f) => [f.id, f]));
    const prevHyps = new Map(previous?.hypotheses.map((h) => [h.id, h]) ?? []);
    const prevEdges = new Set(
      previous?.hypotheses.flatMap((h) => [
        ...h.explains.map((f) => `${f}-${h.id}-e`),
        ...h.contradicts.map((f) => `${f}-${h.id}-c`),
      ]) ?? [],
    );

    // What is in focus: pinned nodes and their neighbours; otherwise the hovered node
    // and its neighbours; otherwise the selected trail step.
    const withNeighbours = (ids: Iterable<string>) => {
      const result = new Set<string>();
      for (const id of ids) {
        result.add(id);
        for (const h of analysis.hypotheses) {
          const linkedIds = [...h.explains, ...h.contradicts];
          if (h.id === id) linkedIds.forEach((f) => result.add(f));
          if (linkedIds.includes(id)) result.add(h.id);
        }
      }
      return result;
    };
    let focus: Set<string> | null = null;
    if (pinned.size > 0) {
      focus = withNeighbours(pinned);
    } else if (hovered) {
      focus = withNeighbours([hovered]);
    } else if (selectedStep !== null) {
      const step = analysis.trail.find((s) => s.order === selectedStep);
      if (step) focus = new Set([...step.fact_ids, ...step.hypothesis_ids]);
    }
    const dim = (id: string) => focus !== null && !focus.has(id);

    const factsHeight = Math.max(shownFacts.length, 1) * FACT_ROW;
    const gap = Math.max(HYP_MIN_GAP, factsHeight / Math.max(analysis.hypotheses.length, 1));
    const hypOffset = Math.max(0, (factsHeight - gap * analysis.hypotheses.length) / 2);

    const nodes: Node[] = [
      ...shownFacts.map((id, i) => {
        const fact = facts.get(id)!;
        const isNew = analysis.revision > 0 && fact.added_in === analysis.revision;
        return {
          id,
          type: "fact",
          position: { x: FACT_X, y: i * FACT_ROW },
          data: { fact, isNew, dim: dim(id), pinned: pinned.has(id) },
        };
      }),
      ...analysis.hypotheses.map((h, i) => {
        const before = prevHyps.get(h.id);
        return {
          id: h.id,
          type: "hypothesis",
          position: { x: HYP_X, y: hypOffset + i * gap },
          data: {
            hypothesis: h,
            changed: !!before && before.status !== h.status,
            dim: dim(h.id),
            pinned: pinned.has(h.id),
          },
        };
      }),
    ];
    const others = analysis.facts.length - shownFacts.length;
    if (others > 0) {
      nodes.push({
        id: "others",
        type: "others",
        position: { x: FACT_X, y: shownFacts.length * FACT_ROW + 12 },
        data: { count: others },
      });
    }

    const edges: Edge[] = analysis.hypotheses.flatMap((h) => {
      const make = (factId: string, kind: "e" | "c"): Edge => {
        const id = `${factId}-${h.id}-${kind}`;
        const inFocus = focus !== null && focus.has(factId) && focus.has(h.id);
        const faded = focus !== null && !inFocus;
        const color = kind === "e" ? "#10b981" : "#ef4444";
        return {
          id,
          source: factId,
          target: h.id,
          animated: previous !== null && !prevEdges.has(id),
          style: {
            stroke: color,
            strokeWidth: inFocus ? 2.5 : 1.5,
            strokeDasharray: kind === "c" ? "5 4" : undefined,
            opacity: faded ? 0.05 : inFocus ? 1 : 0.45,
            transition: "opacity 300ms",
          },
        };
      };
      return [
        ...h.explains.filter((id) => facts.has(id)).map((id) => make(id, "e")),
        ...h.contradicts.filter((id) => facts.has(id)).map((id) => make(id, "c")),
      ];
    });

    return { nodes, edges };
  }, [analysis, previous, hovered, selectedStep, shownFacts, pinned]);

  // Re-fit when the set of nodes changes (new revision or new case).
  const nodeCount = nodes.length;
  useEffect(() => {
    const timer = setTimeout(() => fitView({ padding: 0.12, duration: 500 }), 50);
    return () => clearTimeout(timer);
  }, [nodeCount, analysis.case_id, fullscreen, fitView]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodeMouseEnter={(_, node) => node.type !== "others" && setHovered(node.id)}
      onNodeMouseLeave={() => setHovered(null)}
      onNodeClick={(_, node) => node.type !== "others" && onTogglePin(node.id)}
      className="light" // Force the light theme; otherwise it follows the OS dark mode.
      nodesDraggable={false}
      nodesConnectable={false}
      elementsSelectable={false}
      fitView
      minZoom={0.2}
    >
      <Background gap={24} color="#e2e8f0" />
    </ReactFlow>
  );
}

export function HypothesisGraph(props: Props) {
  const [pinned, setPinned] = useState<Set<string>>(new Set());
  const [fullscreen, setFullscreen] = useState(false);

  const togglePin = (id: string) =>
    setPinned((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  // A new case or a fresh analysis clears the pinned nodes.
  const { case_id: caseId, revision } = props.analysis;
  useEffect(() => {
    if (revision === 0) setPinned(new Set());
  }, [caseId, revision]);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setFullscreen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fullscreen]);

  return (
    <>
      {fullscreen && (
        <div className="fixed inset-0 z-40 bg-slate-900/40" onClick={() => setFullscreen(false)} />
      )}
      <div
        className={
          fullscreen
            ? "fixed inset-4 z-50 overflow-hidden rounded-xl border border-slate-300 bg-white shadow-2xl"
            : "relative h-full overflow-hidden rounded-xl border border-slate-200 bg-white"
        }
      >
        <div className="absolute left-3 top-3 z-10 flex items-center gap-3 rounded-lg bg-white/90 px-2 py-1 text-[10px] text-slate-500 shadow-sm">
          <span className="flex items-center gap-1">
            <span className="h-0.5 w-4 bg-emerald-500" /> explains
          </span>
          <span className="flex items-center gap-1">
            <span className="h-0.5 w-4 border-t-2 border-dashed border-red-500" /> contradicts
          </span>
          <span>{pinned.size > 0 ? `${pinned.size} pinned` : "click nodes to pin the focus"}</span>
        </div>
        <div className="absolute right-3 top-3 z-10 flex gap-2">
          {pinned.size > 0 && (
            <button
              onClick={() => setPinned(new Set())}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-700 shadow-sm hover:bg-slate-50"
            >
              Reset focus
            </button>
          )}
          <button
            onClick={() => setFullscreen(!fullscreen)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-700 shadow-sm hover:bg-slate-50"
          >
            {fullscreen ? "Close (Esc)" : "⤢ Full screen"}
          </button>
        </div>
        <ReactFlowProvider>
          <Graph {...props} pinned={pinned} onTogglePin={togglePin} fullscreen={fullscreen} />
        </ReactFlowProvider>
      </div>
    </>
  );
}