import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import StandardsPage from "@/app/standards/page";
import { NAV } from "@/components/app-shell";
import { ApiError, api } from "@/lib/api";
import { folderNameProblem, parseSource, sourceValue } from "@/lib/standards";
import type { PreviewResult, RecommendResult, Recommendation } from "@/lib/standards";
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

function serve(handlers: { recommend?: () => unknown; preview?: () => unknown } = {}) {
  apiMock.mockImplementation(async (path: string) => {
    if (path === "/connections") return [{ project_id: "p1", project_name: "Demo", path: "/Users/me/secret/path", available: true }, { project_id: "p2", project_name: "Gone", available: false }];
    if (path === "/document-roots") return [{ id: "r1", name: "Docs folder", path: "/Users/me/docs", available: true }];
    if (path === "/repo-analyses") return [
      { id: "a1", source_kind: "local", status: "done", review_status: "ready", source_label: "local-repo", repo: "local-repo" },
      { id: "a2", source_kind: "github", status: "done", review_status: "ready", source_label: null, repo: "cat" },
    ];
    if (path === "/standards/recommend") return (handlers.recommend ?? (() => result()))();
    if (path === "/standards/preview") return (handlers.preview ?? (() => previewResult()))();
    throw new Error(`unexpected ${path}`);
  });
}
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
    expect(screen.getByText(/nothing is written, changed or run/)).toBeInTheDocument();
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
  it("has a clearly disabled Apply area", async () => {
    serve();
    await review();
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    const apply = await screen.findByRole("button", { name: /Apply/ });
    expect(apply).toBeDisabled();
    expect(screen.getByText(/Applying is not available yet \(slice 2\)/)).toBeInTheDocument();
    expect(apply).toHaveAccessibleDescription(/not available yet/);
  });
  it("drops a preview when a choice changes, so a stale preview is never shown", async () => {
    serve();
    await review();
    await userEvent.click(screen.getByRole("button", { name: /Preview files/ }));
    await screen.findByRole("heading", { name: "Preview of the files" });
    await userEvent.click(screen.getByRole("checkbox", { name: "Add continuous integration" }));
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
