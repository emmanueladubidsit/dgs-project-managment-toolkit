import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Suspense } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AiRegisterPage from "@/app/ai-governance/register/page";
import AiRegisterUsePage from "@/app/ai-governance/register/[id]/page";
import { AiGovernanceCredits } from "@/components/ai-governance";
import { ENTRIES } from "@/content/ai-governance/entries";
import { ApiError, api } from "@/lib/api";
import {
  previewAssessment, sameInput, toInput, type Assessment, type Decision, type Reference, type Scores, type Summary, type UseFull, type UseRow,
} from "@/lib/ai-governance-register";
import { renderWithProviders } from "@/test/utils";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/ai-governance/register" }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
const apiMock = vi.mocked(api);

const DIM_IDS = ["usage_adoption", "audience_reach", "business_impact", "decision_impact", "data_information", "autonomy_level", "irreversibility", "integration_dependencies", "risk_compliance", "public_consequence"];
const REF: Reference = {
  scale_note: "Workspace scale, inspired by the AI Capability Governance playbook (CC BY 4.0); not copied.",
  kinds: ["workspace_feature", "agent_on_project", "external_tool", "other"],
  capability_classes: [{ id: "generative", help: "Produces text for a person to read." }, { id: "agentic", help: "Takes steps on its own." }, { id: "declarative", help: "Follows fixed rules." }],
  dimensions: DIM_IDS.map((id, i) => ({ id, name: `Dimension ${i + 1}`, question: `Question ${i + 1}?`, guide: Object.fromEntries([1, 2, 3, 4, 5].map((s) => [String(s), `Guide ${i + 1} for ${s}`])) })),
  score_range: { min: 1, max: 5 },
  bands: [{ tier: "low", name: "Low", min: 10, max: 20 }, { tier: "moderate", name: "Moderate", min: 21, max: 30 }, { tier: "high", name: "High", min: 31, max: 40 }, { tier: "very_high", name: "Very high", min: 41, max: 50 }],
  bands_note: "Bands are a starting point.",
  tier_controls: {
    incomplete: { name: "Incomplete", controls: "Score all ten dimensions." }, low: { name: "Low", controls: "Owner review once a year." },
    moderate: { name: "Moderate", controls: "Recorded decision." }, high: { name: "High", controls: "Named person checks outputs." }, very_high: { name: "Very high", controls: "Independent second check." },
  },
  autonomy_levels: [1, 2, 3, 4, 5, 6].map((l) => ({ level: l, name: `Level name ${l}`, description: `Does thing ${l}.`, human_role: `Role ${l}` })),
  guardrails: ["g1", "g2", "g3"].map((id) => ({ id, name: `Guardrail ${id}`, description: "d" })),
  override_controls: ["o1", "o2"].map((id) => ({ id, name: `Override ${id}`, description: "d" })),
  evidence_labels: [{ id: "verified_fact", name: "Verified fact" }, { id: "unresolved", name: "Unresolved" }],
  outcomes: [{ id: "approve", name: "Approve" }, { id: "approve_with_conditions", name: "Approve with conditions" }, { id: "pilot", name: "Pilot" }, { id: "stop", name: "Stop" }],
  decision_rules: { conditions_required_for: ["approve_with_conditions", "restrict"], allowed_when_incomplete: ["pilot", "stop"] },
};

const scoresOf = (n: number, score = 2, label = "verified_fact", reason = "Because."): Scores =>
  Object.fromEntries(DIM_IDS.slice(0, n).map((id) => [id, { score, label, reason }]));
const assessment = (o: Partial<Assessment> = {}): Assessment => ({
  total: null, partial_total: 0, tier: "incomplete", tier_name: "Incomplete", complete: false, scored_count: 0, dimension_count: 10, missing: [], missing_names: [],
  weak_evidence_count: 0, weak_evidence: [], explanation: { contributions: [], drivers: [], summary: "" }, required_controls: "", ...o,
});
const decision = (o: Partial<Decision> = {}): Decision => ({
  id: "d1", ai_use_id: "u1", outcome: "approve", outcome_name: "Approve", conditions: "", reason: "Looks safe.", decided_by: "owner",
  decided_on: "2026-12-01", review_by: "2027-06-01", created_at: "2026-12-01T10:00:00Z",
  snapshot: { total: 18, tier: "low", autonomy_level: 2, capability_class: "generative", weak_evidence_count: 0 }, ...o,
});
const use = (o: Partial<UseFull> = {}): UseFull => ({
  id: "u1", name: "Claude Code", description: "Coding agent", kind: "agent_on_project", project_id: null, repo_analysis_id: null,
  capability_class: "agentic", autonomy_level: 3, status: "draft", created_at: "2026-12-01T09:00:00Z", updated_at: "2026-12-01T09:00:00Z",
  scores: scoresOf(6), guardrails: { g1: true }, override_controls: {}, guardrails_in_place: 1, guardrails_total: 3, overrides_in_place: 0, overrides_total: 2,
  assessment: assessment({ scored_count: 6 }), decision_count: 0, latest_decision: null, ...o,
});
const row = (o: Partial<UseRow> = {}): UseRow => ({
  id: "u1", name: "Claude Code", description: "", kind: "agent_on_project", project_id: null, repo_analysis_id: null, capability_class: "agentic",
  autonomy_level: 3, status: "draft", created_at: "", updated_at: "", tier: "incomplete", tier_name: "Incomplete", total: null, scored_count: 6,
  weak_evidence_count: 0, decision_count: 0, latest_outcome: null, review_by: null, ...o,
});
const summary = (o: Partial<Summary> = {}): Summary => ({
  total_uses: 2, by_tier: { low: 0, moderate: 0, high: 1, very_high: 0, incomplete: 1 }, by_outcome: { approve: 0, approve_with_conditions: 0, pilot: 0, restrict: 0, extend: 0, stop: 0 },
  overdue_reviews: [{ id: "u2", name: "Image to prompt", outcome: "approve", review_by: "2026-11-01", days_overdue: 37 }],
  uses_without_decision: [{ id: "u1", name: "Claude Code" }], weak_evidence: { uses_affected: 1, scores_affected: 3 }, as_of: "2026-12-08", ...o,
});

type Handlers = { uses?: UseRow[]; use?: UseFull; decisions?: Decision[]; patch?: () => unknown; decide?: () => unknown; create?: () => unknown };
function serve(h: Handlers = {}) {
  apiMock.mockImplementation(async (path: string, opts?: { method?: string }) => {
    const m = opts?.method ?? "GET";
    if (path === "/ai-governance/reference") return REF;
    if (path === "/ai-governance/summary") return summary();
    if (path === "/ai-governance/uses/starters") return { saves_nothing: true, starters: [{ name: "Optional AI assistant", description: "Answers questions.", kind: "workspace_feature", capability_class: "generative", suggested_autonomy_level: 2, autonomy_level: null, project_id: null, repo_analysis_id: null, scores: {}, guardrails: {}, override_controls: {}, status: "draft", saved: false }] };
    if (path === "/ai-governance/uses" && m === "POST") return (h.create ?? (() => use({ id: "new1" })))();
    if (path === "/ai-governance/uses") return h.uses ?? [row(), row({ id: "u2", name: "Image to prompt", tier: "high", tier_name: "High", total: 35, scored_count: 10, weak_evidence_count: 3 })];
    if (path === "/ai-governance/uses/u1" && m === "PATCH") return (h.patch ?? (() => use()))();
    if (path === "/ai-governance/uses/u1" && m === "DELETE") return undefined;
    if (path === "/ai-governance/uses/u1/decisions" && m === "POST") return (h.decide ?? (() => decision()))();
    if (path === "/ai-governance/uses/u1/decisions") return h.decisions ?? [];
    if (path === "/ai-governance/uses/u1") return h.use ?? use();
    if (path === "/projects") return [{ id: "p1", name: "Demo project" }];
    throw new Error(`unexpected ${m} ${path}`);
  });
}
const calls = (path: string, method: string) => apiMock.mock.calls.filter((c) => c[0] === path && ((c[1] as { method?: string } | undefined)?.method ?? "GET") === method);
// React reads status/value on an already-settled promise, so `use(params)` does not suspend in tests.
const settled = Object.assign(Promise.resolve({ id: "u1" }), { status: "fulfilled", value: { id: "u1" } });
const renderUse = () => renderWithProviders(<Suspense fallback="loading"><AiRegisterUsePage params={settled} /></Suspense>);
beforeEach(() => { apiMock.mockReset(); push.mockReset(); });

describe("register list and summary", () => {
  it("renders uses, tier text with icon, and the summary strip with links", async () => {
    serve();
    renderWithProviders(<AiRegisterPage />);
    expect(await screen.findByRole("heading", { level: 1, name: "AI use register" })).toBeInTheDocument();
    const table = await screen.findByRole("table");
    expect(within(table).getByRole("link", { name: "Claude Code" })).toHaveAttribute("href", "/ai-governance/register/u1");
    expect(within(table).getByText("Incomplete")).toBeInTheDocument();
    expect(within(table).getByText("High (35)")).toBeInTheDocument();
    expect(table.querySelectorAll("svg[aria-hidden='true']").length).toBeGreaterThanOrEqual(2);
    const strip = (await screen.findByRole("heading", { level: 2, name: "Summary" })).closest("section")!;
    expect(within(strip).getByLabelText("AI uses by tier")).toHaveTextContent(/Very high0/);
    expect(within(strip).getByRole("link", { name: "Claude Code" })).toHaveAttribute("href", "/ai-governance/register/u1");
    expect(within(strip).getByText(/37 days overdue/)).toBeInTheDocument();
    expect(within(strip).getByText(/3 scores across 1 use/)).toBeInTheDocument();
    expect(screen.getByText(/UK public-sector playbook/)).toBeInTheDocument();
  });

  it("shows an empty state when nothing is recorded", async () => {
    serve({ uses: [] });
    renderWithProviders(<AiRegisterPage />);
    expect(await screen.findByText("No AI uses recorded yet")).toBeInTheDocument();
  });

  it("templates are drafts: nothing is saved until Keep", async () => {
    serve();
    const user = userEvent.setup();
    renderWithProviders(<AiRegisterPage />);
    await user.click(await screen.findByRole("button", { name: /Start from a workspace template/ }));
    expect(await screen.findByText("Optional AI assistant")).toBeInTheDocument();
    expect(screen.getByText(/Nothing is saved/)).toBeInTheDocument();
    expect(calls("/ai-governance/uses", "POST")).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Discard Optional AI assistant" }));
    expect(screen.queryByText("Optional AI assistant")).not.toBeInTheDocument();
    expect(calls("/ai-governance/uses", "POST")).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Close templates" }));
  });

  it("Keep saves the template unscored and opens it", async () => {
    serve();
    const user = userEvent.setup();
    renderWithProviders(<AiRegisterPage />);
    await user.click(await screen.findByRole("button", { name: /Start from a workspace template/ }));
    await user.click(await screen.findByRole("button", { name: "Keep Optional AI assistant" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/ai-governance/register/new1"));
    const post = calls("/ai-governance/uses", "POST");
    expect(post).toHaveLength(1);
    expect((post[0][1] as { body: unknown }).body).toEqual({ name: "Optional AI assistant", description: "Answers questions.", kind: "workspace_feature", capability_class: "generative" });
  });

  it("creates a new AI use from the form", async () => {
    serve();
    const user = userEvent.setup();
    renderWithProviders(<AiRegisterPage />);
    await user.click(await screen.findByRole("button", { name: "New AI use" }));
    await user.type(screen.getByLabelText("Name (required)"), "My tool");
    await user.click(screen.getByRole("button", { name: "Create AI use" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/ai-governance/register/new1"));
    expect((calls("/ai-governance/uses", "POST")[0][1] as { body: { name: string; kind: string } }).body).toMatchObject({ name: "My tool", kind: "other" });
  });
});

describe("assessment page", () => {
  it("shows the progress counter and an incomplete result, never a guessed tier", async () => {
    serve();
    renderUse();
    expect(await screen.findByRole("heading", { level: 1, name: "Claude Code" })).toBeInTheDocument();
    expect(screen.getByText("6 of 10 dimensions scored")).toBeInTheDocument();
    expect(screen.getByText(/Incomplete: 4 to score/)).toBeInTheDocument();
    expect(screen.queryByText(/Total \d+ of 50/)).not.toBeInTheDocument();
    expect(screen.getByText("Score all ten dimensions.")).toBeInTheDocument();
  });

  it("updates the counter and shows the tier with text once all ten are scored", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    await screen.findByText("6 of 10 dimensions scored");
    for (const n of [7, 8, 9, 10]) {
      const group = screen.getByRole("group", { name: `Dimension ${n}` });
      await user.click(within(group).getByRole("radio", { name: "3" }));
    }
    expect(screen.getByText("10 of 10 dimensions scored")).toBeInTheDocument();
    // 6 x 2 + 4 x 3 = 24, moderate
    expect(screen.getByText(/Total 24 of 50, tier Moderate/)).toBeInTheDocument();
    expect(screen.getByText("Moderate (24)")).toBeInTheDocument();
    expect(screen.getByText("Recorded decision.")).toBeInTheDocument();
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();
  });

  it("shows the guide for the selected score, with evidence label and reason fields", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    const group = await screen.findByRole("group", { name: "Dimension 1" });
    expect(within(group).getByText("Guide 1 for 2")).toBeInTheDocument();
    await user.click(within(group).getByRole("radio", { name: "4" }));
    expect(within(group).getByText("Guide 1 for 4")).toBeInTheDocument();
    expect(within(group).getByLabelText("Evidence label for Dimension 1")).toBeInTheDocument();
    expect(within(group).getByLabelText("Reason for Dimension 1")).toBeInTheDocument();
    const unscored = screen.getByRole("group", { name: "Dimension 9" });
    expect(within(unscored).getByText("Not scored yet.")).toBeInTheDocument();
    expect(within(unscored).queryByLabelText(/Evidence label/)).not.toBeInTheDocument();
  });

  it("counts weak evidence and lists the weak items", async () => {
    serve({ use: use({ scores: { ...scoresOf(6), usage_adoption: { score: 2, label: "unresolved", reason: "Because." }, audience_reach: { score: 3, label: "verified_fact", reason: "" } } }) });
    renderUse();
    expect(await screen.findByText(/Weak evidence: 2 of 6 scored/)).toBeInTheDocument();
    const evidence = screen.getByRole("heading", { level: 3, name: "Evidence" }).parentElement!;
    expect(within(evidence).getAllByRole("listitem").map((l) => l.textContent)).toEqual(["Dimension 1", "Dimension 2"]);
  });

  it("shows autonomy levels with named human roles, the scale note and checklist counters", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    expect(await screen.findByText(/inspired by the AI Capability Governance playbook/)).toBeInTheDocument();
    expect(screen.getAllByRole("radio", { name: /Level \d:/ })).toHaveLength(6);
    expect(screen.getByText(/Named human role: Role 3/)).toBeInTheDocument();
    expect(screen.getAllByText("1 of 3 in place").length).toBe(1);
    expect(screen.getByText("0 of 2 in place")).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: /Guardrail g2/ }));
    expect(screen.getByText("2 of 3 in place")).toBeInTheDocument();
  });

  it("links to matching library entries that exist", async () => {
    serve();
    renderUse();
    await screen.findByRole("heading", { level: 1, name: "Claude Code" });
    const hrefs = screen.getAllByRole("link", { name: /^Library:/ }).map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(expect.arrayContaining(["/ai-governance#capability-classes", "/ai-governance#criticality-and-gates", "/ai-governance#autonomy-boundaries"]));
    for (const h of hrefs) expect(ENTRIES.some((e) => `/ai-governance#${e.id}` === h)).toBe(true);
  });

  it("saves explicitly with a PATCH carrying the full assessment", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    const save = await screen.findByRole("button", { name: /Save assessment/ });
    expect(save).toBeDisabled();
    await user.click(within(screen.getByRole("group", { name: "Dimension 7" })).getByRole("radio", { name: "5" }));
    await user.click(screen.getByRole("checkbox", { name: /Guardrail g2/ }));
    expect(calls("/ai-governance/uses/u1", "PATCH")).toHaveLength(0);
    await user.click(save);
    await waitFor(() => expect(calls("/ai-governance/uses/u1", "PATCH")).toHaveLength(1));
    const body = (calls("/ai-governance/uses/u1", "PATCH")[0][1] as { body: Record<string, unknown> }).body;
    expect(Object.keys(body).sort()).toEqual(["autonomy_level", "capability_class", "description", "guardrails", "kind", "name", "override_controls", "project_id", "scores"]);
    expect(body.scores).toMatchObject({ irreversibility: { score: 5, label: "unresolved", reason: "" }, usage_adoption: { score: 2, label: "verified_fact", reason: "Because." } });
    expect(body.guardrails).toEqual({ g1: true, g2: true });
    expect(body.autonomy_level).toBe(3);
  });

  it("warns on unload while there are unsaved changes and shows server validation errors by the field", async () => {
    serve({ patch: () => { throw new ApiError(422, "validation_error", "bad", [{ field: "name", message: "Give the AI use a name." }, { field: "scores.irreversibility.label", message: "label must be one of: x." }]); } });
    const user = userEvent.setup();
    renderUse();
    await screen.findByText("All changes saved");
    const quiet = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(quiet);
    expect(quiet.defaultPrevented).toBe(false);
    await user.click(within(screen.getByRole("group", { name: "Dimension 7" })).getByRole("radio", { name: "5" }));
    const loud = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(loud);
    expect(loud.defaultPrevented).toBe(true);
    const name = screen.getByLabelText("Name (required)");
    await user.clear(name);
    await user.click(screen.getByRole("button", { name: /Save assessment/ }));
    expect(await screen.findByText("Give the AI use a name.")).toBeInTheDocument();
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(name).toHaveAccessibleDescription("Give the AI use a name.");
    expect(screen.getByText("label must be one of: x.")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/not saved/);
  });

  it("offers headings in order and labelled controls", async () => {
    serve();
    const { container } = renderUse();
    await screen.findByRole("heading", { level: 1, name: "Claude Code" });
    const levels = screen.getAllByRole("heading").map((h) => Number(h.tagName[1]));
    expect(levels[0]).toBe(1);
    levels.forEach((l, i) => { if (i > 0) expect(l - levels[i - 1]).toBeLessThanOrEqual(1); });
    for (const el of container.querySelectorAll("input:not([type=radio]):not([type=checkbox]), select, textarea")) {
      expect(el, el.outerHTML).toHaveAccessibleName();
    }
  });
});

describe("decisions", () => {
  const fill = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.selectOptions(await screen.findByLabelText("Outcome (required)"), "approve");
  };

  it("requires an outcome, a reason, and conditions for approve with conditions; review date must follow the decision date", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    await user.click(await screen.findByRole("button", { name: "Record decision" }));
    expect(screen.getByText("Choose an outcome.")).toBeInTheDocument();
    expect(screen.getByText("Give the reason for the decision.")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Outcome (required)"), "approve_with_conditions");
    expect(screen.getByLabelText("Conditions (required for this outcome)")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Reason (required)"), "ok");
    await user.type(screen.getByLabelText("Decision date"), "2026-12-01");
    await user.type(screen.getByLabelText("Review by"), "2026-12-01");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(screen.getByText("State the conditions for this outcome.")).toBeInTheDocument();
    expect(screen.getByText("The review date must be after the decision date.")).toBeInTheDocument();
    expect(calls("/ai-governance/uses/u1/decisions", "POST")).toHaveLength(0);
  });

  it("posts a valid decision", async () => {
    serve();
    const user = userEvent.setup();
    renderUse();
    await fill(user);
    await user.type(screen.getByLabelText("Reason (required)"), "Looks safe.");
    await user.type(screen.getByLabelText("Review by"), "2027-06-01");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    await waitFor(() => expect(calls("/ai-governance/uses/u1/decisions", "POST")).toHaveLength(1));
    expect((calls("/ai-governance/uses/u1/decisions", "POST")[0][1] as { body: unknown }).body).toEqual({
      outcome: "approve", reason: "Looks safe.", conditions: "", decided_by: "owner", decided_on: null, review_by: "2027-06-01",
    });
  });

  it("explains a 409 use_incomplete refusal", async () => {
    serve({ decide: () => { throw new ApiError(409, "use_incomplete", "Score all ten dimensions before this decision. Only 'pilot' or 'stop' can be recorded on an AI use that is not fully scored."); } });
    const user = userEvent.setup();
    renderUse();
    await fill(user);
    await user.type(screen.getByLabelText("Reason (required)"), "Go.");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Score all ten dimensions before this decision/);
    expect(screen.getByText(/not fully scored\. Only pilot or stop/)).toBeInTheDocument();
  });

  it("shows history with the snapshot tier and offers no edit or delete controls for decisions", async () => {
    serve({ decisions: [decision({ id: "d2", outcome: "restrict", outcome_name: "Restrict", conditions: "Read-only.", reason: "Newer.", snapshot: { total: 35, tier: "high", autonomy_level: 3, capability_class: "agentic", weak_evidence_count: 1 } }), decision()], use: use({ decision_count: 2 }) });
    renderUse();
    const history = (await screen.findByRole("heading", { name: /History/ })).parentElement!;
    const items = await within(history).findAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Restrict");
    expect(items[0]).toHaveTextContent("Tier at the time: High (35)");
    expect(items[0]).toHaveTextContent("Conditions: Read-only.");
    expect(items[1]).toHaveTextContent("Low (18)");
    for (const li of items) expect(within(li).queryAllByRole("button")).toHaveLength(0);
  });
});

describe("delete", () => {
  it("states that decision history is deleted too and deletes with confirm=true", async () => {
    serve({ use: use({ decision_count: 2 }) });
    const user = userEvent.setup();
    renderUse();
    await user.click(await screen.findByRole("button", { name: /Delete AI use/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent(/decision history \(2 recorded\) too/);
    await user.click(within(dialog).getByRole("button", { name: "Delete AI use" }));
    await waitFor(() => expect(calls("/ai-governance/uses/u1", "DELETE")).toHaveLength(1));
    expect(calls("/ai-governance/uses/u1", "DELETE")[0][1]).toMatchObject({ query: { confirm: true } });
    await waitFor(() => expect(push).toHaveBeenCalledWith("/ai-governance/register"));
  });
});

describe("helpers", () => {
  it("never gives a tier before all ten are scored and bands the total after", () => {
    expect(previewAssessment(scoresOf(9), REF)).toMatchObject({ tier: "incomplete", total: null, scoredCount: 9 });
    expect(previewAssessment(scoresOf(10, 1), REF)).toMatchObject({ tier: "low", total: 10 });
    expect(previewAssessment(scoresOf(10, 5), REF)).toMatchObject({ tier: "very_high", total: 50 });
  });
  it("lists drivers highest first and falls back to the top three", () => {
    const s = { ...scoresOf(10, 2), irreversibility: { score: 5, label: "verified_fact", reason: "r" }, data_information: { score: 4, label: "verified_fact", reason: "r" } };
    expect(previewAssessment(s, REF).drivers.map((d) => d.score)).toEqual([5, 4]);
    expect(previewAssessment(scoresOf(10, 2), REF).drivers).toHaveLength(3);
  });
  it("ignores unticked flags when comparing drafts", () => {
    const base = toInput(use());
    expect(sameInput(base, { ...base, guardrails: { ...base.guardrails, g2: false } })).toBe(true);
    expect(sameInput(base, { ...base, guardrails: { ...base.guardrails, g2: true } })).toBe(false);
  });
});

describe("credits page", () => {
  it("still renders", () => {
    renderWithProviders(<AiGovernanceCredits />);
    expect(screen.getByRole("heading", { level: 1, name: "Credits and licences" })).toBeInTheDocument();
  });
});
