import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import StandardsPage from "@/app/standards/page";
import { NAV } from "@/components/app-shell";
import { ApiError, api } from "@/lib/api";
import { folderNameProblem, parseSource, sourceValue } from "@/lib/standards";
import type { ApplyResult, PreviewResult, UndoResult, RecommendResult, Recommendation } from "@/lib/standards";
import { renderWithProviders } from "@/test/utils";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
const apiMock = vi.mocked(api);

const HOSTILE = "<img src=x onerror=alert(1)> `x`";
const rec = (o: Partial<Recommendation>): Recommendation => ({
  id: "std.ci", title: "Add continuous integration", reason: "No CI configuration was found.", finding_rule_ids: ["operations.no_ci"],
  effort: "M", risk: "low", default_selected: true, advice_only: false, category: "tooling", phase: "tooling",
  plan_step: { action: "Add a CI workflow.", verify: "It passes.", commit_message: "ci: add" }, ...o,
});
const result = (o: Partial<RecommendResult> = {}): RecommendResult => ({
  source: { kind: "project", id: "p1", label: "Demo" },
  review: { generated_at: "2026-12-07T10:00:00Z", summary: { total: 4, by_severity: { critical: 0, high: 1, medium: 2, low: 1 } }, limitations: [], reused_analysis: false, code_map_available: true },
  stack: { language: "Python", languages: ["Python"], frameworks: ["FastAPI"], test_runner: "pytest", package_manager: "uv", lint_tools: ["ruff"], format_tools: ["ruff"], commands: {}, supported: true, note: null },
  existing_conventions: [{ id: "readme", label: "README", detail: "README.md" }, { id: "x", label: "Tests", detail: HOSTILE }],
  recommendations: [
    rec({}),
    rec({ id: "std.split_large_files", title: "Split very large files and classes", effort: "L", risk: "medium", default_selected: false, phase: "structure", finding_rule_ids: ["architecture.god_file"] }),
    rec({ id: "std.rotate_exposed_secrets", title: "Rotate secrets that look exposed", effort: "M", risk: "high", advice_only: true, phase: "owner", finding_rule_ids: [] }),
  ],
  folder: { default_name: "engineering-standards", available: true, problem: null },
  pointer_files: [{ file: "CLAUDE.md", target: "claude_code", exists: false }, { file: "AGENTS.md", target: "generic", exists: true }],
  handover: "Read engineering-standards/AGENT_INSTRUCTIONS.md and follow adoption-plan.md one step at a time; run the tests after each step.",
  ...o,
});
const previewResult = (o: Partial<PreviewResult> = {}): PreviewResult => ({
  source: { kind: "project", id: "p1", label: "Demo" }, folder_name: "engineering-standards", total_bytes: 2048, max_bytes: 204800,
  files: [
    { path: "engineering-standards/README.md", kind: "standards", text: `# Title ${HOSTILE}\nline two`, sha256: "a".repeat(64), size: 30 },
    { path: "CLAUDE.md", kind: "pointer", text: "Read the folder first.", sha256: "b".repeat(64), size: 22 },
  ],
  recommendations: [], warnings: ["No recommendations are selected; the plan will contain only the check steps."], writes_nothing: true,
  handover: "Read engineering-standards/AGENT_INSTRUCTIONS.md and follow adoption-plan.md one step at a time; run the tests after each step.",
  confirmation: { token: "tok", expires_at: "2026-12-07T10:15:00Z", content_hash: "c".repeat(64) }, ...o,
});

function serve(handlers: { recommend?: () => unknown; preview?: () => unknown; apply?: (body: unknown) => unknown; undo?: (body: unknown) => unknown } = {}) {
  apiMock.mockImplementation(async (path: string, opts?: { body?: unknown }) => {
    if (path === "/connections") return [{ project_id: "p1", project_name: "Demo", path: "/Users/me/secret/path", available: true }, { project_id: "p2", project_name: "Gone", available: false }];
    if (path === "/document-roots") return [{ id: "r1", name: "Docs folder", path: "/Users/me/docs", available: true }];
    if (path === "/repo-analyses") return [
      { id: "a1", source_kind: "local", status: "done", review_status: "ready", source_label: "local-repo", repo: "local-repo" },
      { id: "a2", source_kind: "github", status: "done", review_status: "ready", source_label: null, repo: "cat" },
    ];
    if (path === "/standards/recommend") return (handlers.recommend ?? (() => result()))();
    if (path === "/standards/preview") return (handlers.preview ?? (() => previewResult()))();
    if (path === "/standards/apply") return (handlers.apply ?? (() => applyResult()))(opts?.body);
    if (path === "/standards/undo") return (handlers.undo ?? (() => undoResult()))(opts?.body);
    throw new Error(`unexpected ${path}`);
  });
}
const applyResult = (o: Partial<ApplyResult> = {}): ApplyResult => ({
  folder_name: "engineering-standards", applied_at: "2026-12-08T10:00:00Z",
  written: [{ path: "engineering-standards/README.md", sha256: "a".repeat(64), size: 30 }, { path: "engineering-standards/manifest.json", sha256: "d".repeat(64), size: 99 }],
  skipped: [{ path: "CLAUDE.md", reason: "already present in the project root" }],
  handover: "Read engineering-standards/AGENT_INSTRUCTIONS.md and follow adoption-plan.md one step at a time; run the tests after each step.", ...o,
});
const undoResult = (o: Partial<UndoResult> = {}): UndoResult => ({
  folder_name: "engineering-standards", removed: ["engineering-standards/README.md"], kept: [{ path: "engineering-standards/adoption-plan.md", reason: "edited since it was written" }],
  missing: ["engineering-standards/code-hygiene.md"], folder_removed: false, ...o,
});
const calls = (path: string) => apiMock.mock.calls.filter((c) => c[0] === path);
beforeEach(() => { apiMock.mockReset(); });

async function review() {
  renderWithProviders(<StandardsPage />);
  const select = await screen.findByLabelText("Project to review");
  await waitFor(() => expect(within(select).getByRole("option", { name: "Demo" })).toBeInTheDocument());
  await userEvent.selectOptions(select, "project:p1");
  await userEvent.click(screen.getByRole("button", { name: /Run review/ }));
  await screen.findByRole("heading", { name: "Recommendations" });
}

describe("helpers and navigation", () => {
  it("builds and parses source values, and mirrors the folder-name rule", () => {
    expect(parseSource(sourceValue({ kind: "folder", id: "r1" }))).toEqual({ kind: "folder", id: "r1" });
    expect(parseSource("nonsense")).toBeNull();
    expect(parseSource("url:x")).toBeNull();
    for (const ok of ["engineering-standards", "Team_Standards.v2", "a"]) expect(folderNameProblem(ok)).toBeNull();
    for (const bad of ["", "../x", "a/b", ".git", "a b", "x".repeat(65), "name.", "a..b"]) expect(folderNameProblem(bad)).not.toBeNull();
  });
  it("is in the navigation next to the repository analyzer", () => {
    const hrefs = NAV.flatMap((g) => g.items.map((i) => i.href));
    expect(hrefs).toContain("/standards");
    expect(hrefs.indexOf("/standards")).toBe(hrefs.indexOf("/repo-analyzer") + 1);
  });
});

describe("source choice", () => {
  it("lists available projects, folders and ready local analyses by name only, and starts disabled", async () => {
    serve();
    renderWithProviders(<StandardsPage />);
    const select = await screen.findByLabelText("Project to review");
    await waitFor(() => expect(within(select).getByRole("option", { name: "Demo" })).toBeInTheDocument());
    const names = within(select).getAllByRole("option").map((o) => o.textContent);
    expect(names).toEqual(["Choose a project or folder", "Demo", "Docs folder", "local-repo"]); // unavailable and GitHub ones are left out
    expect(document.body.textContent).not.toContain("/Users/me");
    expect(screen.getByRole("button", { name: /Run review/ })).toBeDisabled();
    expect(screen.getByRole("group", { name: "Agent targets" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Claude Code" })).toBeChecked();
    expect(screen.getByText(/Reviewing and previewing only read the project/)).toBeInTheDocument();
  });
  it("says what to do when no folder is connected", async () => {
    apiMock.mockImplementation(async () => []);
    renderWithProviders(<StandardsPage />);
    expect(await screen.findByText(/No folder is connected yet/)).toBeInTheDocument();
  });
  it("needs at least one agent target", async () => {
    serve();
    renderWithProviders(<StandardsPage />);
    const select = await screen.findByLabelText("Project to review");
    await waitFor(() => expect(within(select).getByRole("option", { name: "Demo" })).toBeInTheDocument());
    await userEvent.selectOptions(select, "project:p1");
    await userEvent.click(screen.getByRole("checkbox", { name: "Claude Code" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Other agents (AGENTS.md)" }));
    expect(screen.getByRole("button", { name: /Run review/ })).toBeDisabled();
  });
});

describe("review and recommendations", () => {
  it("posts the source and targets, then lists stack, conventions and recommendations with text labels", async () => {
    serve();
    await review();
    expect(calls("/standards/recommend")[0][1]).toEqual({ method: "POST", body: { source: { kind: "project", id: "p1" }, agent_targets: ["claude_code", "generic"] } });
    expect(screen.getByText("FastAPI")).toBeInTheDocument();
    expect(screen.getByText(/4 finding\(s\)/)).toBeInTheDocument();
    // project text is shown as text, never as markup
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText(new RegExp("<img src=x onerror=alert\\(1\\)>"))).toBeInTheDocument();
    const ci = screen.getByRole("checkbox", { name: "Add continuous integration" });
    expect(ci).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Split very large files and classes" })).not.toBeChecked();
    expect(screen.getAllByText("Medium effort").length).toBeGreaterThan(0);
    expect(screen.getByText("High risk")).toBeInTheDocument();
    expect(screen.getByText("Owner action: advice only")).toBeInTheDocument();
    expect(screen.getByText("operations.no_ci")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Owner actions" })).toBeInTheDocument();
  });
  it("shows the server's message when the review is refused", async () => {
    serve({ recommend: () => { throw new ApiError(422, "validation_error", "That folder cannot be used. Check the path and choose a project folder you can read."); } });
    renderWithProviders(<StandardsPage />);
    const select = await screen.findByLabelText("Project to review");
    await waitFor(() => expect(within(select).getByRole("option", { name: "Demo" })).toBeInTheDocument());
    await userEvent.selectOptions(select, "project:p1");
    await userEvent.click(screen.getByRole("button", { name: /Run review/ }));
    expect(await screen.findByRole("alert", { name: "" })).toHaveTextContent("That folder cannot be used");
    expect(screen.queryByRole("heading", { name: "Recommendations" })).toBeNull();
  });
  it("shows an empty state when no gaps were found", async () => {
    serve({ recommend: () => result({ recommendations: [] }) });
    await review();
    expect(screen.getByText("No gaps found")).toBeInTheDocument();
  });
});

describe("folder name, pointer files and preview", () => {
  it("validates the folder name early and disables the preview for a bad name", async () => {
    serve();
    await review();
    const input = screen.getByLabelText("Standards folder name");
    expect(input).toHaveValue("engineering-standards");
    await userEvent.clear(input);
    await userEvent.type(input, "../x");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("button", { name: /Preview files/ })).toBeDisabled();
    expect(screen.getByText(/Use 1 to 64 letters/)).toBeInTheDocument();
  });
  it("offers pointer files separately, and an existing one is disabled", async () => {
    serve();
    await review();
    expect(screen.getByRole("checkbox", { name: /CLAUDE\.md says only/ })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: /AGENTS\.md says only/ })).toBeDisabled();
    expect(screen.getByText(/already exists; it will be left unchanged/)).toBeInTheDocument();
  });
  it("sends the ticked recommendations, folder name and pointer files and shows every file with its text", async () => {
    serve();
    await review();
    await userEvent.click(screen.getByRole("checkbox", { name: "Split very large files and classes" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Rotate secrets that look exposed" }));
    await userEvent.click(screen.getByRole("checkbox", { name: /CLAUDE\.md says only/ }));
    const input = screen.getByLabelText("Standards folder name");
    await userEvent.clear(input);
    await userEvent.type(input, "team-standards");
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    await screen.findByRole("heading", { name: "Preview of the files" });
    expect(calls("/standards/preview")[0][1]).toEqual({ method: "POST", body: {
      source: { kind: "project", id: "p1" }, agent_targets: ["claude_code", "generic"],
      selected: ["std.ci", "std.split_large_files"], folder_name: "team-standards", pointer_files: ["CLAUDE.md"],
    } });
    expect(screen.getByText(/Nothing has been written/)).toBeInTheDocument();
    expect(screen.getByLabelText("Text of engineering-standards/README.md")).toHaveTextContent("line two");
    expect(screen.getByLabelText("Text of CLAUDE.md")).toHaveTextContent("Read the folder first.");
    expect(screen.getByText("a".repeat(64))).toBeInTheDocument();
    expect(screen.getByText(/No recommendations are selected/)).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull(); // file text is plain text
    expect(screen.getByText(/Read engineering-standards\/AGENT_INSTRUCTIONS\.md and follow/)).toBeInTheDocument();
  });
  it("keeps a preview visible but marks it stale and disables Apply when a choice changes", async () => {
    serve();
    await review();
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    await screen.findByRole("heading", { name: "Preview of the files" });
    await userEvent.click(screen.getByRole("checkbox", { name: /I have reviewed these files/ }));
    expect(screen.getByRole("button", { name: "Apply" })).toBeEnabled();
    await userEvent.click(screen.getByRole("checkbox", { name: "Add continuous integration" }));
    expect(screen.getByText(/Stale preview/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Apply" })).toHaveAccessibleDescription(/Run Preview files again/);
  });
  it("hides a preview for a different source or targets", async () => {
    serve();
    await review();
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    await screen.findByRole("heading", { name: "Preview of the files" });
    await userEvent.click(screen.getByRole("checkbox", { name: "Claude Code" }));
    expect(screen.queryByRole("heading", { name: "Preview of the files" })).toBeNull();
  });
  it("shows a server refusal of the folder name", async () => {
    serve({ preview: () => { throw new ApiError(422, "validation_error", "A file or folder with that name already exists in the project. Choose another name."); } });
    await review();
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    expect(await screen.findByText(/already exists in the project/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Preview of the files" })).toBeNull();
  });
});

async function toApply(opts: { pointers?: boolean } = {}) {
  await review();
  if (opts.pointers) await userEvent.click(screen.getByRole("checkbox", { name: /CLAUDE\.md says only/ }));
  await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
  await screen.findByRole("heading", { name: "Preview of the files" });
}
const confirmApply = () => userEvent.click(screen.getByRole("checkbox", { name: /I have reviewed these files and want them written to engineering-standards/ }));

describe("apply", () => {
  it("states plainly what will happen and keeps Apply disabled until the confirmation is ticked", async () => {
    serve();
    await toApply({ pointers: true });
    const panel = screen.getByRole("region", { name: "Apply" });
    expect(within(panel).getByText(/Creates one new folder/)).toHaveTextContent("engineering-standards");
    expect(panel).toHaveTextContent(/Adds CLAUDE\.md\s*to the project root only if absent/);
    expect(within(panel).getByText("No existing file is changed.")).toBeInTheDocument();
    expect(within(panel).getByText(/Git is not touched/)).toBeInTheDocument();
    expect(within(panel).getByText(/Undo is available/)).toBeInTheDocument();
    const button = screen.getByRole("button", { name: "Apply" });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(/Tick the confirmation/);
    await confirmApply();
    expect(button).toBeEnabled();
    expect(calls("/standards/apply")).toHaveLength(0);
  });
  it("sends the token, confirm true and exactly the previewed options", async () => {
    serve();
    await toApply({ pointers: true });
    await confirmApply();
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    await screen.findByRole("heading", { name: /Applied: engineering-standards/ });
    expect(calls("/standards/apply")).toHaveLength(1);
    expect(calls("/standards/apply")[0][1]).toEqual({ method: "POST", body: {
      source: { kind: "project", id: "p1" }, agent_targets: ["claude_code", "generic"], selected: ["std.ci", "std.rotate_exposed_secrets"],
      folder_name: "engineering-standards", pointer_files: ["CLAUDE.md"], confirmation_token: "tok", confirm: true,
    } });
  });
  it("sends one request on a double click", async () => {
    let release: (v: unknown) => void = () => {};
    serve({ apply: () => new Promise((r) => { release = r; }) });
    await toApply();
    await confirmApply();
    const button = screen.getByRole("button", { name: "Apply" });
    await userEvent.dblClick(button);
    expect(calls("/standards/apply")).toHaveLength(1);
    release(applyResult());
    await screen.findByRole("heading", { name: /Applied:/ });
    expect(calls("/standards/apply")).toHaveLength(1);
  });
  it("shows written and skipped files, the handover with a copy button and the not-committed reminder, and moves focus", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    serve();
    await toApply();
    await confirmApply();
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    const heading = await screen.findByRole("heading", { name: /Applied: engineering-standards/ });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(screen.getByText("engineering-standards/manifest.json")).toBeInTheDocument();
    expect(screen.getByText("a".repeat(12))).toBeInTheDocument(); // short hash
    expect(screen.getByText(/already present in the project root/)).toBeInTheDocument();
    expect(screen.getByText(/Nothing has been committed/)).toBeInTheDocument();
    expect(screen.getAllByText(/Read engineering-standards\/AGENT_INSTRUCTIONS\.md/).length).toBeGreaterThan(1);
    await userEvent.click(screen.getByRole("button", { name: /Copy handover sentence/ }));
    expect(writeText).toHaveBeenCalledWith(applyResult().handover);
    expect(screen.queryByRole("button", { name: "Apply" })).toBeNull(); // the token is spent
    vi.unstubAllGlobals();
  });
  it.each([
    ["folder_exists", 409, /Choose another folder name/],
    ["confirmation_invalid", 409, /Run the preview again/],
    ["unsafe_folder", 422, /cannot be written to safely/],
    ["validation_error", 422, /server refused the request/],
  ])("shows a specific message for %s and focuses it", async (code, status, text) => {
    serve({ apply: () => { throw new ApiError(status, code, "raw server text"); } });
    await toApply();
    await confirmApply();
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    const alert = await screen.findByRole("alert", { name: "Apply error" });
    expect(alert).toHaveTextContent(text);
    expect(alert).not.toHaveTextContent("raw server text");
    await waitFor(() => expect(alert).toHaveFocus());
    expect(screen.queryByRole("heading", { name: /Applied:/ })).toBeNull();
  });
  it("disables Apply after confirmation_invalid until a fresh preview", async () => {
    let n = 0;
    serve({ apply: () => { throw new ApiError(409, "confirmation_invalid", "x"); }, preview: () => previewResult({ confirmation: { token: `tok${++n}`, expires_at: "x", content_hash: "c" } }) });
    await toApply();
    await confirmApply();
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    await screen.findByRole("alert", { name: "Apply error" });
    const button = screen.getByRole("button", { name: "Apply" });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(/no longer valid/);
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled()); // new panel: needs the confirmation again
    await confirmApply();
    expect(screen.getByRole("button", { name: "Apply" })).toBeEnabled();
  });
});

describe("undo", () => {
  const undoAfterReview = async () => {
    await review();
    return screen.getByRole("region", { name: "Undo a standards folder" });
  };
  it("is not enabled without its own confirmation, and says why", async () => {
    serve();
    const section = await undoAfterReview();
    const button = within(section).getByRole("button", { name: /Undo/ });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(/Tick the confirmation/);
    expect(within(section).getByText(/edited, files that are not in the manifest and links are left alone|files you have edited/i)).toBeInTheDocument();
    expect(calls("/standards/undo")).toHaveLength(0);
  });
  it("posts the source, folder name and confirm true, then lists removed, kept, missing and the folder state", async () => {
    serve();
    const section = await undoAfterReview();
    await userEvent.click(within(section).getByRole("checkbox", { name: /remove the unedited standards files from engineering-standards/ }));
    await userEvent.click(within(section).getByRole("button", { name: /Undo/ }));
    const heading = await screen.findByRole("heading", { name: /Undo finished: engineering-standards/ });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(calls("/standards/undo")).toHaveLength(1);
    expect(calls("/standards/undo")[0][1]).toEqual({ method: "POST", body: { source: { kind: "project", id: "p1" }, folder_name: "engineering-standards", confirm: true } });
    expect(screen.getByText("engineering-standards/README.md")).toBeInTheDocument();
    expect(screen.getByText(/edited since it was written/)).toBeInTheDocument();
    expect(screen.getByText("engineering-standards/code-hygiene.md")).toBeInTheDocument();
    expect(screen.getByText(/folder was kept because some files remain/)).toBeInTheDocument();
  });
  it("reports when the folder itself was removed", async () => {
    serve({ undo: () => undoResult({ kept: [], missing: [], folder_removed: true }) });
    const section = await undoAfterReview();
    await userEvent.click(within(section).getByRole("checkbox"));
    await userEvent.click(within(section).getByRole("button", { name: /Undo/ }));
    expect(await screen.findByText("The folder itself was removed.")).toBeInTheDocument();
  });
  it.each([
    ["folder_missing", 404, /does not exist in the project/],
    ["manifest_invalid", 422, /missing, damaged or does not match/],
    ["unsafe_folder", 422, /is a link/],
  ])("shows a specific message for %s", async (code, status, text) => {
    serve({ undo: () => { throw new ApiError(status, code, "raw"); } });
    const section = await undoAfterReview();
    await userEvent.click(within(section).getByRole("checkbox"));
    await userEvent.click(within(section).getByRole("button", { name: /Undo/ }));
    const alert = await screen.findByRole("alert", { name: "Undo error" });
    expect(alert).toHaveTextContent(text);
    await waitFor(() => expect(alert).toHaveFocus());
  });
  it("sends one request on a double click", async () => {
    let release: (v: unknown) => void = () => {};
    serve({ undo: () => new Promise((r) => { release = r; }) });
    const section = await undoAfterReview();
    await userEvent.click(within(section).getByRole("checkbox"));
    await userEvent.dblClick(within(section).getByRole("button", { name: /Undo/ }));
    expect(calls("/standards/undo")).toHaveLength(1);
    release(undoResult());
    await screen.findByRole("heading", { name: /Undo finished/ });
  });
});
