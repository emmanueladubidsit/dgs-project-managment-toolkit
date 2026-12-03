"use client";
// State for the code map explorer, shared by the Code map, Quests and Quiz tabs (ADR 0014).
// Visits are applied at once (optimistic) and saved to the server after a short pause with the full
// visited list. A failed save never discards visits; the user can retry. XP, level and quest steps
// are only ever read from the server's reply.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  buildIndex, computeVisible, emptyView, forcedFor, isVirtualId, revealPath, showMore, toggleExpanded, type ViewState,
} from "./code-map";
import { saveErrorMessage, withVisits, type SaveState } from "./code-progress";
import { useRepoGraph, useRepoProgress, useSaveRepoProgress } from "./queries-library";
import type { CodeNodeKind } from "./types";

export const SAVE_DELAY_MS = 800;

export function useExplorer(analysisId: string, enabled: boolean, options: { saveDelayMs?: number } = {}) {
  const delay = options.saveDelayMs ?? SAVE_DELAY_MS;
  const graphQ = useRepoGraph(analysisId, enabled);
  const graph = graphQ.data;
  const ready = graph?.status === "ready";
  const progressQ = useRepoProgress(analysisId, enabled && ready);
  const save = useSaveRepoProgress(analysisId);
  const index = useMemo(() => (graph && ready ? buildIndex(graph.nodes, graph.edges) : null), [graph, ready]);

  // visits made on this page; the visited list is these plus whatever the server already holds
  const [local, setLocal] = useState<string[]>([]);
  const serverVisited = progressQ.data?.visited;
  const visitedList = useMemo(() => withVisits(serverVisited ?? [], ...local), [serverVisited, local]);
  const visited = useMemo(() => new Set(visitedList), [visitedList]);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<ViewState>(emptyView);
  const [focusRequest, setFocusRequest] = useState<{ id: string; nonce: number } | null>(null);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [saveError, setSaveError] = useState<string | null>(null);

  const listRef = useRef<string[]>([]);
  const savedCount = useRef<number>(0);
  const inFlight = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mutate = useRef(save.mutateAsync);
  useEffect(() => { listRef.current = visitedList; mutate.current = save.mutateAsync; });
  // what the server is known to hold (never lower than what it first reported)
  const known = serverVisited?.length ?? 0;
  useEffect(() => { savedCount.current = Math.max(savedCount.current, known); }, [known]);

  // Saves the full visited list. Visits that arrive while a save is running are picked up by the loop,
  // so only one request is ever in flight.
  const flush = useCallback(async () => {
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      for (;;) {
        const body = listRef.current;
        if (body.length <= savedCount.current) break;
        setSaveState("saving");
        setSaveError(null);
        await mutate.current(body);
        savedCount.current = body.length;
      }
      setSaveState("saved");
    } catch (e) {
      setSaveError(saveErrorMessage(e));
      setSaveState("error");
    } finally {
      inFlight.current = false;
    }
  }, []);

  const schedule = useCallback(() => {
    setSaveState("pending");
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => { void flush(); }, delay);
  }, [delay, flush]);

  // best effort: save pending visits when leaving the page
  useEffect(() => () => {
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    if (listRef.current.length > savedCount.current && !inFlight.current) void mutate.current(listRef.current).catch(() => undefined);
  }, []);

  const indexRef = useRef(index);
  useEffect(() => { indexRef.current = index; });

  /** Opening a node counts as visiting it. Virtual rows ("more", the external group) are ignored. */
  const select = useCallback((id: string | null, opts: { reveal?: boolean; focus?: boolean } = {}) => {
    const idx = indexRef.current;
    if (id === null) { setSelectedId(null); return; }
    if (!idx || isVirtualId(id) || !idx.byId.has(id)) return;
    setSelectedId(id);
    if (opts.reveal !== false) setView((v) => revealPath(idx, v, id));
    if (opts.focus !== false) setFocusRequest((f) => ({ id, nonce: (f?.nonce ?? 0) + 1 }));
    setLocal((cur) => {
      if (cur.includes(id)) return cur;
      return [...cur, id];
    });
    // schedule only when the id is new; the check uses the list the effect last saw
    if (!listRef.current.includes(id)) schedule();
  }, [schedule]);

  const toggle = useCallback((id: string, open?: boolean) => setView((v) => toggleExpanded(v, id, open)), []);
  const more = useCallback((parentId: string) => setView((v) => showMore(v, parentId)), []);
  const setKinds = useCallback((kinds: ReadonlySet<CodeNodeKind> | null) => setView((v) => ({ ...v, kinds })), []);

  const visible = useMemo(
    () => (index ? computeVisible(index, view, forcedFor(index, selectedId)) : { rows: [], shown: 0, capped: false }),
    [index, view, selectedId],
  );

  return {
    graphQuery: graphQ, progressQuery: progressQ, graph, ready, index,
    progress: progressQ.data ?? null,
    visited, visitedList, selectedId, select, view, toggle, more, setKinds, visible, focusRequest,
    saveState, saveError, retrySave: flush,
  };
}

export type Explorer = ReturnType<typeof useExplorer>;
