"use client";
// The Code map, Quests and Quiz tabs of a repository analysis (ADR 0014). All repository-derived text
// (names, signatures, documentation lines, explanations) is rendered as plain text, never as HTML, and
// is never used as a link target. XP, level and quest steps are shown exactly as the server reports them.
import { CircleCheck, Circle, ListTree, Map as MapIcon, Search } from "lucide-react";
import { lazy, Suspense, useCallback, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/common";
import {
  ExplanationPromptPanel, KindIcon, Legend, NodeDetailPanel, OutlineView, SaveStatus, XpBar,
} from "@/components/code-explorer-parts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { describeNode, KIND_LABEL, KIND_ORDER, kindCounts, searchNodes, toggleKind } from "@/lib/code-map";
import {
  answerErrorMessage, CHOICE_LETTERS, firstUnanswered, LEGACY_MESSAGE, questViews, quizSummary, truncationNotes, UNAVAILABLE_FALLBACK,
} from "@/lib/code-progress";
import { ApiError } from "@/lib/api";
import { useAnswerQuiz } from "@/lib/queries-library";
import type { Explorer } from "@/lib/use-explorer";
import type { CodeGraph, QuizAnswerResult } from "@/lib/types";
import { cn } from "@/lib/utils";

// React Flow is only fetched when the canvas is first shown.
const CodeMapCanvas = lazy(() => import("@/components/code-map-canvas"));

// ------------------------------------------------------------------ loading / legacy / unavailable
export function GraphGate({ explorer, children }: { explorer: Explorer; children: (graph: CodeGraph, index: NonNullable<Explorer["index"]>) => ReactNode }) {
  const q = explorer.graphQuery;
  const refetch = () => { void explorer.graphQuery.refetch(); };
  if (q.isPending) return <LoadingState rows={5} />;
  if (q.error) {
    if (q.error instanceof ApiError && q.error.status === 404) {
      return <EmptyState title="No code map for this analysis" description={LEGACY_MESSAGE} icon={<MapIcon className="size-6" aria-hidden />} />;
    }
    return <ErrorState error={q.error} onRetry={refetch} />;
  }
  const graph = q.data;
  if (!graph) return <ErrorState error={null} onRetry={refetch} />;
  if (graph.status !== "ready" || !explorer.index) {
    return <EmptyState title="The code map is not available" description={graph.reason || UNAVAILABLE_FALLBACK} icon={<MapIcon className="size-6" aria-hidden />} />;
  }
  if (graph.nodes.length === 0) {
    return <EmptyState title="The code map is empty" description="No folders, files or code items were found to map." icon={<MapIcon className="size-6" aria-hidden />} />;
  }
  return <>{children(graph, explorer.index)}</>;
}

function Notes({ graph }: { graph: CodeGraph }) {
  const notes = truncationNotes(graph.truncated);
  const approx = Number(graph.stats?.approximate_edges ?? 0);
  return (
    <>
      {notes.length > 0 && (
        <p role="note" className="rounded-md border border-warning/40 bg-warning/10 p-2 text-sm">
          Partial map: {notes.join(" ")}
        </p>
      )}
      {approx > 0 && (
        <p className="text-xs text-muted-foreground">
          {approx} link(s) are <strong>approximate</strong>: they are matched by name only and can be wrong. They are drawn dashed.
        </p>
      )}
    </>
  );
}

// ------------------------------------------------------------------ code map tab
export function CodeMapTab({ analysisId, explorer }: { analysisId: string; explorer: Explorer }) {
  return <GraphGate explorer={explorer}>{(graph, index) => <MapBody analysisId={analysisId} explorer={explorer} graph={graph} index={index} />}</GraphGate>;
}

function MapBody({ analysisId, explorer: x, graph, index }: { analysisId: string; explorer: Explorer; graph: CodeGraph; index: NonNullable<Explorer["index"]> }) {
  const [mode, setMode] = useState<"map" | "outline">("map");
  const [query, setQuery] = useState("");
  const searchId = useId();
  const counts = useMemo(() => kindCounts(graph.nodes), [graph.nodes]);
  const hits = useMemo(() => searchNodes(index, query, x.view.kinds), [index, query, x.view.kinds]);
  const detail = useMemo(() => (x.selectedId ? describeNode(index, x.selectedId, graph.ai) : null), [index, x.selectedId, graph.ai]);
  const pack = graph.ai?.prompt_pack ?? null;
  const jump = (id: string) => { x.select(id); setQuery(""); };

  return (
    <div className="space-y-4">
      <Notes graph={graph} />
      {pack && <ExplanationPromptPanel analysisId={analysisId} pack={pack} />}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-3">
          <div className="space-y-2 rounded-xl border bg-card p-3">
            <div className="flex flex-wrap items-end gap-3">
              <div className="relative w-full sm:w-72">
                <Label htmlFor={searchId} className="mb-1 block text-xs">Find a node by name</Label>
                <Search className="pointer-events-none absolute bottom-2 left-2.5 size-4 text-muted-foreground" aria-hidden />
                <Input id={searchId} className="pl-8" placeholder="Search names and paths…" value={query} onChange={(e) => setQuery(e.target.value)} />
              </div>
              <div className="flex gap-1" role="group" aria-label="Map view">
                <Button type="button" size="sm" variant={mode === "map" ? "default" : "outline"} aria-pressed={mode === "map"} onClick={() => setMode("map")}><MapIcon aria-hidden /> Map</Button>
                <Button type="button" size="sm" variant={mode === "outline" ? "default" : "outline"} aria-pressed={mode === "outline"} onClick={() => setMode("outline")}><ListTree aria-hidden /> Outline</Button>
              </div>
            </div>
            {query.trim() && (
              <div>
                <p role="status" aria-live="polite" className="text-xs text-muted-foreground">{hits.length === 0 ? "No node matches that name." : `${hits.length} match${hits.length === 1 ? "" : "es"}${hits.length === 20 ? " (first 20)" : ""}.`}</p>
                <ul aria-label="Search results" className="mt-1 max-h-48 space-y-0.5 overflow-auto text-sm">
                  {hits.map(({ node }) => (
                    <li key={node.id}>
                      <button type="button" onClick={() => jump(node.id)} className="flex w-full items-center gap-1.5 rounded-sm px-1 py-0.5 text-left hover:bg-muted">
                        <KindIcon kind={node.kind} />
                        <span className="font-mono text-xs break-all">{node.qname || node.name}</span>
                        <span className="ml-auto shrink-0 text-xs text-muted-foreground">{KIND_LABEL[node.kind]}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <fieldset>
              <legend className="mb-1 text-xs font-medium text-muted-foreground">Show these kinds</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-1">
                {KIND_ORDER.filter((k) => counts[k]).map((k) => (
                  <label key={k} className="flex items-center gap-1.5 text-sm">
                    <input type="checkbox" className="size-4" checked={!x.view.kinds || x.view.kinds.has(k)}
                      onChange={() => x.setKinds(toggleKind(x.view.kinds, k, KIND_ORDER.filter((kk) => counts[kk])))} />
                    {KIND_LABEL[k]} ({counts[k]})
                  </label>
                ))}
              </div>
            </fieldset>
          </div>

          {mode === "map" ? (
            <Suspense fallback={<LoadingState rows={5} />}>
              <CodeMapCanvas index={index} rows={x.visible.rows} visited={x.visited} selectedId={x.selectedId} focusRequest={x.focusRequest}
                onOpen={(id) => x.select(id, { focus: false })} onToggle={x.toggle} onMore={x.more} />
            </Suspense>
          ) : (
            <OutlineView rows={x.visible.rows} selectedId={x.selectedId} visited={x.visited}
              onSelect={(id) => x.select(id, { focus: false })} onToggle={x.toggle} onMore={x.more} />
          )}
          <p className="text-xs text-muted-foreground" role="status">
            Showing {x.visible.shown} of {graph.nodes.length} nodes. Folders, files and classes start collapsed; expand them to see inside
            {x.visible.capped ? ". Some items are hidden to keep the map readable: use search, a kind filter or “show more”" : ""}.
          </p>
          <Legend />
        </div>
        <div className="space-y-3">
          <XpBar progress={x.progress} />
          <SaveStatus state={x.saveState} error={x.saveError} onRetry={x.retrySave} />
          <NodeDetailPanel detail={detail} visited={detail ? x.visited.has(detail.id) : false} onJump={(id) => x.select(id)} />
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ quests tab
export function QuestsTab({ explorer: x, onShowOnMap }: { explorer: Explorer; onShowOnMap: (nodeId: string) => void }) {
  return (
    <GraphGate explorer={x}>
      {(graph, index) => {
        const views = questViews(graph.quests, x.progress);
        return (
          <div className="space-y-4">
            <XpBar progress={x.progress} />
            <SaveStatus state={x.saveState} error={x.saveError} onRetry={x.retrySave} />
            {views.length === 0 ? (
              <EmptyState title="No quests for this repository" description="Quests are built from what the code map can prove (an entry point, a request path to a data layer, core classes, tests). None of them could be supported here, so none is shown." />
            ) : views.map(({ quest, done, total, complete }) => (
              <section key={quest.id} aria-labelledby={`quest-${quest.id}`} className="rounded-xl border bg-card p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 id={`quest-${quest.id}`} className="text-sm font-semibold">{quest.title}</h3>
                  <span className={cn("inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-xs font-medium", complete ? "border-success/40 bg-success/10" : "border-border bg-muted")}>
                    {complete ? <CircleCheck className="size-3.5" aria-hidden /> : <Circle className="size-3.5" aria-hidden />}
                    {complete ? "Quest complete" : `${done.length} of ${total} steps`}
                  </span>
                </div>
                <p className="mt-1 text-sm text-muted-foreground">{quest.summary}</p>
                <ol className="mt-3 space-y-2">
                  {quest.steps.map((step, i) => {
                    const isDone = done.includes(i);
                    const node = index.byId.get(step.node_id);
                    return (
                      <li key={`${step.node_id}-${i}`} className="flex flex-wrap items-start gap-2 text-sm">
                        {isDone ? <CircleCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden /> : <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />}
                        <span className="min-w-0 flex-1">
                          <span className="sr-only">{isDone ? "Done: " : "Not done yet: "}</span>
                          <span className={cn(isDone && "text-muted-foreground")}>{step.instruction}</span>
                          {node && <span className="ml-1 font-mono text-xs text-muted-foreground">({node.qname || node.name})</span>}
                        </span>
                        <Button type="button" size="sm" variant="outline" onClick={() => onShowOnMap(step.node_id)}>
                          Show on map<span className="sr-only">: step {i + 1} of {quest.title}</span>
                        </Button>
                      </li>
                    );
                  })}
                </ol>
              </section>
            ))}
          </div>
        );
      }}
    </GraphGate>
  );
}

// ------------------------------------------------------------------ quiz tab
export function QuizTab({ analysisId, explorer: x }: { analysisId: string; explorer: Explorer }) {
  return <GraphGate explorer={x}>{(graph) => <QuizBody analysisId={analysisId} explorer={x} graph={graph} />}</GraphGate>;
}

function QuizBody({ analysisId, explorer: x, graph }: { analysisId: string; explorer: Explorer; graph: CodeGraph }) {
  const questions = graph.quiz;
  const results = x.progress?.quiz_results;
  const answer = useAnswerQuiz(analysisId);
  const [pinned, setPinned] = useState<number | null>(null); // question being shown once the user starts
  const [choice, setChoice] = useState<number | null>(null);
  const [outcome, setOutcome] = useState<{ qid: string; choice: number; result: QuizAnswerResult } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const interacted = useRef(false);
  const groupId = useId();
  // stable callbacks: they run when the element mounts, not on every render
  const focusIfInteracted = useCallback((el: HTMLElement | null) => { if (el && interacted.current) el.focus(); }, []);
  const focusOnMount = useCallback((el: HTMLElement | null) => { el?.focus(); }, []);

  if (questions.length === 0) {
    return (
      <div className="space-y-4">
        <XpBar progress={x.progress} />
        <EmptyState title="No quiz for this repository" description="Questions are generated from the code map (which file imports what, what a class extends, which file defines an item). The map did not hold enough to ask fair questions." />
      </div>
    );
  }
  const summary = quizSummary(questions, results);
  const idx = pinned ?? firstUnanswered(questions, results);
  const done = idx >= questions.length;
  const q = done ? null : questions[idx];
  const submitted = !!outcome && q?.id === outcome.qid;

  const submit = () => {
    if (!q || choice === null) return;
    setPinned(idx);
    interacted.current = true;
    setError(null);
    answer.mutate({ qid: q.id, choice }, {
      onSuccess: (result) => setOutcome({ qid: q.id, choice, result }),
      onError: (e) => setError(answerErrorMessage(e)),
    });
  };
  const next = () => { setPinned(idx + 1); setChoice(null); setOutcome(null); setError(null); };
  const restart = () => { setPinned(0); setChoice(null); setOutcome(null); setError(null); };

  return (
    <div className="space-y-4">
      <XpBar progress={x.progress} />
      <section className="rounded-xl border bg-card p-4" aria-labelledby={`${groupId}-title`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 id={`${groupId}-title`} className="text-sm font-semibold">Quiz</h3>
          <p className="text-sm tabular-nums" data-testid="quiz-score">
            Score: {summary.correct} correct of {summary.answered} answered ({summary.total} questions)
          </p>
        </div>

        {done || !q ? (
          <div className="mt-3 space-y-2" role="status" aria-live="polite">
            <h4 ref={focusIfInteracted} tabIndex={-1} className="text-sm font-semibold">Quiz finished</h4>
            <p className="text-sm">
              You answered {summary.answered} of {summary.total} questions and got {summary.correct} right the first time
              {x.progress ? `, earning ${x.progress.breakdown.quiz} XP` : ""}.
              {summary.remaining > 0 ? ` ${summary.remaining} question(s) are still unanswered.` : ""}
            </p>
            <p className="text-xs text-muted-foreground">Only your first answer to each question scores; going through them again earns nothing.</p>
            <Button type="button" variant="outline" onClick={restart}>Go through the questions again</Button>
          </div>
        ) : (
          <form className="mt-3" onSubmit={(e) => { e.preventDefault(); submit(); }}>
            <fieldset disabled={submitted || answer.isPending}>
              <legend key={q.id} ref={focusIfInteracted} tabIndex={-1} className="text-sm font-medium">
                <span className="text-xs text-muted-foreground">Question {idx + 1} of {questions.length}. </span>
                {q.prompt}
              </legend>
              <ul className="mt-2 space-y-1.5">
                {q.choices.map((c, i) => {
                  const picked = submitted ? outcome!.choice === i : choice === i;
                  return (
                    <li key={i}>
                      <label className={cn("flex cursor-pointer items-start gap-2 rounded-lg border p-2 text-sm", picked && "border-primary bg-primary/5")}>
                        <input type="radio" name={`${groupId}-choice`} className="mt-1 size-4" checked={picked} onChange={() => setChoice(i)} />
                        <span><span className="font-medium">{CHOICE_LETTERS[i]}.</span> <span className="break-words">{c}</span></span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </fieldset>
            <p role="alert" className="mt-2 min-h-5 text-sm text-destructive">{error}</p>
            {!submitted && <Button type="submit" disabled={choice === null || answer.isPending}>Submit answer</Button>}
            {submitted && (
              <div ref={focusOnMount} tabIndex={-1} role="status" aria-live="polite" className="space-y-2 rounded-lg border p-3 outline-offset-2">
                <p className="flex items-center gap-1.5 text-sm font-semibold">
                  {outcome!.result.correct ? <><CircleCheck className="size-4 text-success" aria-hidden /> Correct</> : <>Incorrect</>}
                </p>
                <p className="text-sm whitespace-pre-wrap">{outcome!.result.explanation}</p>
                {outcome!.result.already_answered
                  ? <p className="text-xs text-muted-foreground">You answered this question before, so this attempt is not scored{outcome!.result.scored ? " (your first answer was correct)" : " (your first answer was not correct)"}.</p>
                  : <p className="text-xs text-muted-foreground">{outcome!.result.scored ? "Scored: a correct first answer earns XP." : "Scored: your first answer counts, and it was not correct, so this question earns no XP."}</p>}
                <Button type="button" onClick={next}>{idx + 1 >= questions.length ? "See results" : "Next question"}</Button>
              </div>
            )}
          </form>
        )}
      </section>
    </div>
  );
}
