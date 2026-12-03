import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RepoAnalysisPage from "@/app/repo-analyzer/[id]/page";
import { ApiError, api } from "@/lib/api";
import type { CodeGraph, CodeNode, ExplorerProgress, RepoAnalysis } from "@/lib/types";
import { renderWithProviders } from "@/test/utils";
import { useReducedMotion } from "./code-explorer-parts";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("@/lib/use-explorer", async (orig) => {
  const real = await orig<typeof import("@/lib/use-explorer")>();
  return { ...real, useExplorer: (id: string, on: boolean) => real.useExplorer(id, on, { saveDelayMs: 5 }) };
});
const apiMock = vi.mocked(api);

const analysis: RepoAnalysis = {
  id: "a1", url: "https://github.com/o/r", owner: "o", repo: "r", commit_sha: null, status: "done", error: null, source_kind: "github", source_label: null, review_status: "ready", ai_consent: false,
  created_at: "2026-12-03T09:00:00Z", finished_at: "2026-12-03T09:01:00Z",
  facts: {}, sections: {}, integration_hints: [], prompt_pack: null,
};
const N = (n: Partial<CodeNode> & Pick<CodeNode, "id" | "kind" | "name">): CodeNode => ({ qname: n.name, path: null, parent: null, degree: 0, ...n });
const nodes: CodeNode[] = [
  N({ id: "d:app", kind: "folder", name: "app", path: "app", explanation: "Folder app." }),
  N({ id: "f:app/main.py", kind: "file", name: "main.py", qname: "app/main.py", path: "app/main.py", parent: "d:app", degree: 3, explanation: "Entry file." }),
  N({ id: "f:app/db.py", kind: "file", name: "db.py", qname: "app/db.py", path: "app/db.py", parent: "d:app", degree: 2, explanation: "Database access." }),
  N({ id: "s:app/main.py::Svc", kind: "class", name: "Svc", path: "app/main.py", parent: "f:app/main.py", line_start: 4, line_end: 20, signature: "(self)", bases: ["Base"], degree: 2, explanation: "Class Svc." }),
  N({ id: "s:app/main.py::<img src=x onerror=alert(1)>", kind: "function", name: "<img src=x onerror=alert(1)>", path: "app/main.py", parent: "f:app/main.py", explanation: "<script>alert(1)</script>" }),
  N({ id: "x:sqlalchemy", kind: "external", name: "sqlalchemy", path: null, degree: 1, explanation: "A package." }),
];
const baseGraph: CodeGraph = {
  status: "ready", reason: null, nodes, stats: { approximate_edges: 1 }, truncated: null,
  edges: [
    { source: "f:app/main.py", target: "f:app/db.py", kind: "imports", approximate: false },
    { source: "f:app/db.py", target: "x:sqlalchemy", kind: "imports", approximate: false },
    { source: "s:app/main.py::Svc", target: "f:app/db.py", kind: "calls", approximate: true },
  ],
  quests: [{ id: "entry-point", title: "Find the entry point", summary: "Start where the code starts.", steps: [
    { node_id: "f:app/main.py", instruction: "Open app/main.py." }, { node_id: "f:app/db.py", instruction: "Open app/db.py." }] }],
  quiz: [
    { id: "qz1", kind: "imports", prompt: "Which file imports db.py?", choices: ["a", "b", "c", "d"], node_ids: [] },
    { id: "qz2", kind: "defines", prompt: "Which file defines Svc?", choices: ["e", "f", "g", "h"], node_ids: [] },
  ],
  ai: { status: "ai_draft", items: { "f:app/main.py": { text: "AI says <b>hi</b>", source: "ai_draft" } }, prompt_pack: null },
};
const emptyProgress = (over: Partial<ExplorerProgress> = {}): ExplorerProgress => ({
  visited: [], quest_steps: { "entry-point": [] }, quiz_results: {}, xp: 0, level: 1, next_level_xp: 50, quests_completed: [],
  breakdown: { nodes: 0, quest_steps: 0, quiz: 0, quests: 0 }, ...over,
});

interface Server { graph: CodeGraph | ApiError; progress: ExplorerProgress; putError: ApiError | null; calls: { method: string; path: string; body?: unknown }[]; answers: Record<string, unknown> }
let server: Server;
const params = Object.assign(Promise.resolve({ id: "a1" }), { status: "fulfilled", value: { id: "a1" } });

beforeEach(() => {
  server = { graph: baseGraph, progress: emptyProgress(), putError: null, calls: [], answers: {} };
  apiMock.mockImplementation(async (path: string, opts: { method?: string; body?: unknown } = {}) => {
    const method = opts.method ?? "GET";
    server.calls.push({ method, path, body: opts.body });
    if (path === "/repo-analyses/a1") return analysis as never;
    if (path.endsWith("/graph")) { if (server.graph instanceof ApiError) throw server.graph; return server.graph as never; }
    if (path.endsWith("/progress") && method === "GET") return server.progress as never;
    if (path.endsWith("/progress") && method === "PUT") {
      if (server.putError) throw server.putError;
      const visited = (opts.body as { visited: string[] }).visited;
      server.progress = emptyProgress({ visited, xp: visited.length * 5, next_level_xp: 50, quest_steps: { "entry-point": visited.includes("f:app/main.py") ? [0] : [] } });
      return server.progress as never;
    }
    if (path.includes("/quiz/")) {
      const qid = path.split("/quiz/")[1].split("/")[0];
      const choice = (opts.body as { choice: number }).choice;
      const already = qid in server.progress.quiz_results;
      if (!already) server.progress = { ...server.progress, quiz_results: { ...server.progress.quiz_results, [qid]: { choice, correct: choice === 0 } } };
      return { correct: choice === 0, explanation: "Because db.py is imported by main.py.", already_answered: already, scored: server.progress.quiz_results[qid].correct } as never;
    }
    if (path.endsWith("/explanations/paste")) {
      const text = (opts.body as { manual_response: string }).manual_response;
      if (text === "bad") throw new ApiError(422, "ai_format", "The answer was not valid JSON.");
      return { ai: {} } as never;
    }
    throw new Error(`unexpected ${method} ${path}`);
  });
});
afterEach(() => { vi.clearAllMocks(); });

const openPage = async () => {
  renderWithProviders(<RepoAnalysisPage params={params} />);
  await screen.findByRole("tab", { name: "Report" });
};
const graphCalls = () => server.calls.filter((c) => c.path.endsWith("/graph"));
const puts = () => server.calls.filter((c) => c.method === "PUT");

describe("tabs and states", () => {
  it("adds the three tabs but does not fetch the graph until one is opened", async () => {
    await openPage();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Report", "Code map", "Quests", "Quiz", "Review"]);
    expect(graphCalls()).toHaveLength(0);
    await userEvent.click(screen.getByRole("tab", { name: "Code map" }));
    await screen.findByRole("button", { name: /^Outline$/ });
    expect(graphCalls()).toHaveLength(1);
  });

  it("explains a legacy analysis (404 Code map not found) on every code tab", async () => {
    server.graph = new ApiError(404, "not_found", "Code map not found");
    await openPage();
    for (const name of ["Code map", "Quests", "Quiz"]) {
      await userEvent.click(screen.getByRole("tab", { name }));
      expect(await screen.findByText(/created before the code map existed/)).toBeInTheDocument();
    }
  });

  it("shows the safe reason when the map is unavailable and never calls progress", async () => {
    server.graph = { ...baseGraph, status: "unavailable", reason: "The code map could not be built for this repository.", nodes: [], edges: [], quests: [], quiz: [] };
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Code map" }));
    expect(await screen.findByText("The code map is not available")).toBeInTheDocument();
    expect(screen.getByText("The code map could not be built for this repository.")).toBeInTheDocument();
    expect(server.calls.some((c) => c.path.endsWith("/progress"))).toBe(false);
  });

  it("offers a retry for other errors", async () => {
    server.graph = new ApiError(500, "unavailable", "The workspace server is unavailable.");
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quests" }));
    expect(await screen.findByRole("button", { name: /Try again/ })).toBeInTheDocument();
  });
});

describe("code map", () => {
  const openOutline = async () => {
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Code map" }));
    await userEvent.click(await screen.findByRole("button", { name: /^Outline$/ }));
  };

  it("renders the canvas lazily with a node button for each visible node, fogged until opened", async () => {
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Code map" }));
    const region = await screen.findByRole("region", { name: "Code map canvas" });
    const app = await within(region).findByRole("button", { name: "app, Folder, Unexplored" });
    expect(app).toBeInTheDocument();
    await userEvent.click(app);
    expect(await within(region).findByRole("button", { name: "app, Folder, Explored" })).toBeInTheDocument();
    expect(screen.getByLabelText("Node details")).toHaveTextContent("Explored");
  });

  it("outline: expand, select, and the selection follows to the map view", async () => {
    await openOutline();
    await userEvent.click(screen.getByRole("button", { name: "Expand app" }));
    await userEvent.click(screen.getByRole("button", { name: /^main\.py/ }));
    const detail = screen.getByLabelText("Node details");
    expect(detail).toHaveTextContent("app/main.py");
    expect(detail).toHaveTextContent("Entry file.");
    expect(screen.getByRole("button", { name: /^main\.py/ })).toHaveAttribute("aria-current", "true");
    await userEvent.click(screen.getByRole("button", { name: /^Map$/ }));
    const region = await screen.findByRole("region", { name: "Code map canvas" });
    const node = await within(region).findByRole("button", { name: "main.py, File, Explored" });
    expect(node).toHaveAttribute("aria-current", "true");
  });

  it("saves the full visited list after a pause and shows XP, level and title from the server", async () => {
    await openOutline();
    await userEvent.click(screen.getByRole("button", { name: /^app/ }));
    await userEvent.click(screen.getByRole("button", { name: "Expand app" }));
    await userEvent.click(screen.getByRole("button", { name: /^db\.py/ }));
    await waitFor(() => expect(puts().at(-1)?.body).toEqual({ visited: ["d:app", "f:app/db.py"] }));
    const bar = await screen.findByTestId("xp-bar");
    await waitFor(() => expect(bar).toHaveTextContent("10 XP"));
    expect(bar).toHaveTextContent("Level 1");
    expect(bar).toHaveTextContent("Newcomer");
    await waitFor(() => expect(screen.getByText("Progress saved.")).toBeInTheDocument());
    // the client never sends XP or level
    expect(JSON.stringify(puts().map((p) => p.body))).not.toMatch(/xp|level/);
    expect(screen.getByText(/Gained 5 XP|Gained 10 XP/)).toBeInTheDocument();
  });

  it("keeps local visits when saving fails and retries on request", async () => {
    server.putError = new ApiError(0, "network_error", "Cannot reach the workspace server.");
    await openOutline();
    await userEvent.click(screen.getByRole("button", { name: /^app/ }));
    expect(await screen.findByText(/visits are kept on this page/)).toBeInTheDocument();
    expect(screen.getByLabelText("Node details")).toHaveTextContent("Explored");
    expect(screen.getByRole("button", { name: /^app/ })).toHaveTextContent("Explored");
    server.putError = null;
    await userEvent.click(screen.getByRole("button", { name: /Retry saving/ }));
    await waitFor(() => expect(screen.getByText("Progress saved.")).toBeInTheDocument());
    expect(puts().at(-1)?.body).toEqual({ visited: ["d:app"] });
  });

  it("labels the AI explanation by source, renders repository text as text, and jumps via Used by", async () => {
    await openOutline();
    await userEvent.click(screen.getByRole("button", { name: "Expand app" }));
    await userEvent.click(screen.getByRole("button", { name: /^main\.py/ }));
    const detail = screen.getByLabelText("Node details");
    expect(within(detail).getByText("AI draft — awaiting review")).toBeInTheDocument();
    expect(detail).toHaveTextContent("AI says <b>hi</b>");
    expect(detail.querySelector("b")).toBeNull();
    await userEvent.click(within(detail).getByRole("button", { name: "app/db.py" }));
    expect(screen.getByLabelText("Node details")).toHaveTextContent("Database access.");
    expect(within(screen.getByLabelText("Node details")).getByText("Not available — AI is off")).toBeInTheDocument();
    expect(screen.getByLabelText("Node details")).toHaveTextContent(/approximate/i);
  });

  it("never turns repository names into markup", async () => {
    await openOutline();
    await userEvent.click(screen.getByRole("button", { name: "Expand app" }));
    await userEvent.click(screen.getByRole("button", { name: "Expand main.py" }));
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("<img src=x onerror=alert(1)>", { exact: false })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /<img src=x/ }));
    expect(document.querySelector("img, script")).toBeNull();
  });

  it("searches by name, filters by kind and reveals the match", async () => {
    await openOutline();
    await userEvent.type(screen.getByLabelText("Find a node by name"), "svc");
    await userEvent.click(within(screen.getByRole("list", { name: "Search results" })).getByRole("button", { name: /Svc/ }));
    expect(screen.getByLabelText("Node details")).toHaveTextContent("(self)");
    expect(screen.getByRole("button", { name: /^Svc/ })).toBeInTheDocument(); // ancestors were expanded
    expect(screen.getByRole("button", { name: /^db\.py/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("checkbox", { name: /File \(2\)/ })); // hide files that hold nothing else of interest
    expect(screen.queryByRole("button", { name: /^db\.py/ })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^main\.py/ })).toBeInTheDocument(); // kept: it holds the class
  });

  it("caps a 5,000-node graph at 300 drawn items and offers 'more'", async () => {
    const many: CodeNode[] = [];
    for (let i = 0; i < 5000; i++) many.push(N({ id: `f:m${i}.py`, kind: "file", name: `m${i}.py`, qname: `m${i}.py`, path: `m${i}.py`, degree: 5000 - i }));
    server.graph = { ...baseGraph, nodes: many, edges: [], quests: [], quiz: [] };
    await openOutline();
    const list = await screen.findByRole("list", { name: "Code map outline" });
    expect(within(list).getAllByRole("listitem").length).toBeLessThanOrEqual(300);
    await userEvent.click(within(list).getByRole("button", { name: /Show more \(4960 more\)/ }));
    expect(within(screen.getByRole("list", { name: "Code map outline" })).getAllByRole("listitem").length).toBeLessThanOrEqual(300);
    expect(screen.getByText(/Showing \d+ of 5000 nodes/)).toBeInTheDocument();
  });

  it("shows copy-and-paste mode with the stored prompt and explains a bad answer", async () => {
    server.graph = { ...baseGraph, ai: { status: "prompt_only", items: {}, prompt_pack: { system: "s", user: "u", prompt: "THE EXPLANATION PROMPT", expected_format: "A JSON object." } } };
    await openOutline();
    expect(screen.getByLabelText("Prompt to copy")).toHaveValue("THE EXPLANATION PROMPT");
    await userEvent.type(screen.getByLabelText("Paste the AI answer"), "bad");
    await userEvent.click(screen.getByRole("button", { name: "Use this answer" }));
    expect(await screen.findByRole("alert", {}, { timeout: 2000 })).toHaveTextContent(/not valid JSON\. Ask the AI to reply with only the JSON/);
  });

  it("notes truncation", async () => {
    server.graph = { ...baseGraph, truncated: { symbols: true, limits: { files: 3000, symbols: 5000, edges: 15000, file_bytes: 1 } } };
    await openOutline();
    expect(screen.getByRole("note")).toHaveTextContent(/Only the 5000 most-connected/);
  });
});

describe("quests", () => {
  it("lists steps from the server's quest_steps and focuses a step on the map", async () => {
    server.progress = emptyProgress({ visited: ["f:app/main.py"], quest_steps: { "entry-point": [0] }, xp: 25 });
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quests" }));
    const quest = await screen.findByRole("region", { name: "Find the entry point" });
    expect(within(quest).getByText("1 of 2 steps")).toBeInTheDocument();
    const steps = within(quest).getAllByRole("listitem");
    expect(steps[0]).toHaveTextContent("Done:");
    expect(steps[1]).toHaveTextContent("Not done yet:");
    await userEvent.click(within(steps[1]).getByRole("button", { name: /Show on map/ }));
    expect(screen.getByRole("tab", { name: "Code map", selected: true })).toBeInTheDocument();
    const detail = await screen.findByLabelText("Node details");
    expect(detail).toHaveTextContent("app/db.py");
    expect(within(await screen.findByRole("region", { name: "Code map canvas" })).getByRole("button", { name: "db.py, File, Explored" })).toBeInTheDocument();
  });

  it("marks a completed quest with an icon and words", async () => {
    server.progress = emptyProgress({ quest_steps: { "entry-point": [0, 1] }, quests_completed: ["entry-point"], xp: 90, level: 2, next_level_xp: 200 });
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quests" }));
    expect(await screen.findByText("Quest complete")).toBeInTheDocument();
    expect(screen.getByTestId("xp-bar")).toHaveTextContent("Level 2");
  });

  it("says so when no quest could be generated", async () => {
    server.graph = { ...baseGraph, quests: [] };
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quests" }));
    expect(await screen.findByText("No quests for this repository")).toBeInTheDocument();
  });
});

describe("quiz", () => {
  const openQuiz = async () => {
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quiz" }));
    await screen.findByText(/Which file imports db\.py\?/);
  };

  it("scores one question at a time, announces the result, and finishes with a summary", async () => {
    await openQuiz();
    expect(screen.getAllByRole("radio")).toHaveLength(4);
    expect(screen.getByRole("button", { name: "Submit answer" })).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: /A\. a/ }));
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await screen.findByText("Because db.py is imported by main.py.");
    const live = screen.getByText("Correct").closest("[aria-live]")!;
    expect(live).toHaveAttribute("aria-live", "polite");
    expect(live).toHaveFocus();
    expect(screen.getAllByRole("radio")[0]).toBeDisabled();
    expect(server.calls.find((c) => c.path.includes("/quiz/qz1/answer"))?.body).toEqual({ choice: 0 });
    await waitFor(() => expect(screen.getByTestId("quiz-score")).toHaveTextContent("1 correct of 1 answered (2 questions)"));
    await userEvent.click(screen.getByRole("button", { name: "Next question" }));
    expect(screen.getByText(/Which file defines Svc\?/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: /B\. f/ }));
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await screen.findByText("Incorrect");
    await userEvent.click(screen.getByRole("button", { name: "See results" }));
    expect(await screen.findByText("Quiz finished")).toBeInTheDocument();
    expect(screen.getByText(/answered 2 of 2 questions and got 1 right the first time/)).toBeInTheDocument();
  });

  it("says a repeated answer is not scored", async () => {
    server.progress = emptyProgress({ quiz_results: { qz1: { choice: 1, correct: false } } });
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quiz" }));
    await screen.findByText(/Which file defines Svc\?/); // starts at the first unanswered question
    await userEvent.click(screen.getByRole("radio", { name: /A\. e/ }));
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await screen.findByText("Correct");
    await userEvent.click(screen.getByRole("button", { name: "See results" }));
    await userEvent.click(await screen.findByRole("button", { name: "Go through the questions again" }));
    await userEvent.click(screen.getByRole("radio", { name: /A\. a/ }));
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(await screen.findByText(/already answered|answered this question before/)).toBeInTheDocument();
    expect(screen.getByText(/this attempt is not scored/)).toBeInTheDocument();
  });

  it("shows an inline error when an answer cannot be sent", async () => {
    await openQuiz();
    apiMock.mockImplementationOnce(async () => { throw new ApiError(409, "code_map_unavailable", "x"); });
    await userEvent.click(screen.getByRole("radio", { name: /A\. a/ }));
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(await screen.findByRole("alert", {}, { timeout: 2000 })).toHaveTextContent(/cannot be scored/);
    expect(screen.getByRole("button", { name: "Submit answer" })).toBeEnabled();
  });

  it("says so when there are no questions", async () => {
    server.graph = { ...baseGraph, quiz: [] };
    await openPage();
    await userEvent.click(screen.getByRole("tab", { name: "Quiz" }));
    expect(await screen.findByText("No quiz for this repository")).toBeInTheDocument();
  });
});

describe("useReducedMotion", () => {
  const original = window.matchMedia;
  afterEach(() => { window.matchMedia = original; });
  const Probe = () => <p>{useReducedMotion() ? "reduced" : "full"}</p>;
  it("follows the prefers-reduced-motion setting", () => {
    window.matchMedia = ((q: string) => ({ matches: true, media: q, addEventListener: () => undefined, removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
    renderWithProviders(<Probe />);
    expect(screen.getByText("reduced")).toBeInTheDocument();
  });
  it("defaults to full motion when the browser cannot say", () => {
    renderWithProviders(<Probe />);
    expect(screen.getByText("full")).toBeInTheDocument();
  });
});
