import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import type { AiResult, AiStatus } from "@/lib/design-ai";
import { parsePins } from "@/lib/design-ai";
import type { Spec } from "@/lib/design-document";
import type { DesignSystemSummary } from "@/lib/design-system";
import { REGISTRY, SPEC, fullDoc } from "@/test/prototype-fixtures";
import { renderWithProviders } from "@/test/utils";
import { AIManualProvider } from "./ai";
import { PrototypeEditor } from "./prototype-editor";
import { Prototypes } from "./prototypes";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);

const DS: DesignSystemSummary[] = [{ id: "ds1", name: "Acme", created_at: "x", updated_at: "x", counts: { stated: 1, default: 1, warnings: 0, extra_colours: 0, has_dark: false } }];
const REMOTE: AiStatus = { available: true, mode: "connected", reason: null, service_label: "model-x at api.example.com (Example)", locality: "remote" };
const LOCAL: AiStatus = { available: true, mode: "connected", reason: null, service_label: "llama at localhost:11434", locality: "loopback" };
const MANUAL: AiStatus = { available: true, mode: "manual", reason: null, service_label: "Copy and paste (a chat tool you choose; nothing is sent from here)", locality: "manual" };
const OFF: AiStatus = { available: false, mode: "off", reason: "The AI assistant is turned off. Choose a provider in Administration.", service_label: null, locality: "none" };

const DRAFT_SPEC: Spec = {
  version: 1, title: "AI plan", settings: { viewport: "desktop" },
  screens: [{ id: "home", name: "Home", root: { id: "root", type: "stack", children: [{ id: "intro", type: "heading", props: { text: "Welcome" } }, { id: "body", type: "text", props: { text: "Invented copy" } }] } }],
};
const draftResult = (over: Partial<AiResult> = {}): AiResult => ({
  spec: DRAFT_SPEC, label: "AI draft — awaiting review", service_label: REMOTE.service_label, locality: "remote",
  assumptions: [{ node_id: "intro", note: "The heading wording is invented." }], warnings: ["Repaired: one id was shortened."], ...over,
});

type Handler = (body: unknown) => unknown;
let status: AiStatus;
function setup(extra: Record<string, Handler> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { method?: string; body?: unknown }) => {
    const key = `${opts?.method ?? "GET"} ${path}`;
    if (extra[key]) return extra[key](opts?.body);
    if (key === "GET /design-components") return REGISTRY;
    if (key === "GET /design-starters") return [];
    if (key === "GET /design-documents") return [];
    if (key === "GET /design-systems") return DS;
    if (key === "GET /design-ai/status") return status;
    if (key === "POST /design-documents/validate") return { ok: true, errors: [] };
    if (key === "POST /design-documents/preview") return { html: "<p>x</p>", warnings: [] };
    throw new Error(`unexpected ${key}`);
  }) as never);
}
const calls = (key: string) => apiMock.mock.calls.filter(([p, o]) => `${(o as { method?: string } | undefined)?.method ?? "GET"} ${p}` === key);
const bodyOf = (key: string, n = 0) => (calls(key)[n][1] as { body: Record<string, unknown> }).body;

beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  status = REMOTE;
});

const openDraft = async () => { await userEvent.click(await screen.findByRole("button", { name: "Draft layout with AI" })); return screen.findByRole("dialog", { name: "Draft layout with AI" }); };
const describeIt = async (dlg: HTMLElement, text = "A simple plan") => userEvent.type(within(dlg).getByLabelText(/What should it show/), text);

describe("AI draft from the start view", () => {
  it("names the remote service and says text leaves this computer before anything is sent", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    expect(await within(dlg).findByText(/This will be sent to model-x at api.example.com \(Example\)\. That service is not on this computer, so the text of your instructions and the design-system summary leaves this computer/)).toBeInTheDocument();
    expect(calls("POST /design-documents/draft")).toHaveLength(0);
  });

  it("says a local service keeps text on this computer", async () => {
    status = LOCAL;
    setup();
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    expect(await within(dlg).findByText(/runs on this computer\. Nothing leaves it/)).toBeInTheDocument();
  });

  it("cannot be used while the AI is off, and says why", async () => {
    status = OFF;
    setup();
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    expect(await within(dlg).findByText(/turned off/)).toBeInTheDocument();
    await describeIt(dlg);
    expect(within(dlg).getByRole("button", { name: "Draft layout" })).toBeDisabled();
  });

  it("sends the instructions, design system, size and the full-text choice, then opens an unsaved, labelled draft with assumptions", async () => {
    setup({ "POST /design-documents/draft": () => draftResult() });
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    const full = within(dlg).getByLabelText(/Include the full design-system text/);
    expect(full).not.toBeChecked();
    expect(full).toBeDisabled(); // no design system yet
    await describeIt(dlg);
    await userEvent.selectOptions(within(dlg).getByLabelText("Design system"), "ds1");
    await userEvent.click(full);
    await userEvent.selectOptions(within(dlg).getByLabelText("Screen size"), "tablet");
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    const banner = await screen.findByRole("region", { name: "AI draft — awaiting review" });
    expect(bodyOf("POST /design-documents/draft")).toEqual({ instructions: "A simple plan", design_system_id: "ds1", viewport: "tablet", include_full_markdown: true });
    expect(within(banner).getByText(/The heading wording is invented/)).toBeInTheDocument();
    expect(within(banner).getByText(/Repaired: one id was shortened/)).toBeInTheDocument();
    expect(within(banner).getByText(/not saved until you choose Keep/)).toBeInTheDocument();
    expect(screen.getByTestId("save-state")).toHaveTextContent("nothing is stored until you choose Keep");
    expect(screen.getByLabelText("Prototype name (7 / 120)")).toHaveValue("AI plan");
    expect(calls("POST /design-documents")).toHaveLength(0);
    // the assumed node is marked in the outline and in its properties
    const marked = screen.getByRole("treeitem", { name: /Heading: Welcome, assumed by the AI/ });
    expect(within(marked).getByText("assumed")).toBeInTheDocument();
    expect(screen.getByRole("treeitem", { name: /Text: Invented copy$/ })).toBeInTheDocument();
    await userEvent.click(within(marked).getAllByText(/./)[0]);
    expect(await screen.findByText(/The heading wording is invented\. Check this/)).toBeInTheDocument();
  });

  it("is stored only when the owner chooses Keep, and the label then goes", async () => {
    setup({
      "POST /design-documents/draft": () => draftResult(),
      "POST /design-documents": () => fullDoc({ id: "new1", name: "AI plan", spec: DRAFT_SPEC }),
    });
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    await describeIt(dlg);
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    await screen.findByRole("region", { name: "AI draft — awaiting review" });
    expect(calls("POST /design-documents")).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: /Keep/ }));
    await waitFor(() => expect(calls("POST /design-documents")).toHaveLength(1));
    expect(bodyOf("POST /design-documents").spec).toEqual(DRAFT_SPEC);
    await waitFor(() => expect(screen.queryByRole("region", { name: "AI draft — awaiting review" })).toBeNull());
  });

  it("lists the first 10 problems when the AI's layout is refused, and Try again asks once more", async () => {
    const problems = Array.from({ length: 12 }, (_, i) => ({ path: `screens[0].root.children[${i}]`, message: `Problem number ${i + 1}.` }));
    let n = 0;
    setup({ "POST /design-documents/draft": () => { if (++n === 1) throw new ApiError(422, "ai_invalid_spec", "raw", problems); return draftResult(); } });
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    await describeIt(dlg);
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    const alert = await within(dlg).findByRole("alert");
    expect(alert).toHaveTextContent(/layout was not valid, so nothing was used/);
    expect(within(alert).getAllByRole("listitem")).toHaveLength(10);
    expect(within(alert).getByText(/Problem number 10\./)).toBeInTheDocument();
    expect(within(alert).queryByText(/Problem number 11\./)).toBeNull();
    expect(screen.queryByRole("tree")).toBeNull(); // nothing opened
    await userEvent.click(within(alert).getByRole("button", { name: "Try again" }));
    await screen.findByRole("region", { name: "AI draft — awaiting review" });
    expect(calls("POST /design-documents/draft")).toHaveLength(2);
  });

  it("explains rate-limit and unavailable errors plainly", async () => {
    let n = 0;
    setup({ "POST /design-documents/draft": () => { if (++n === 1) throw new ApiError(429, "rate_limited", "Rate limit reached for tokens."); throw new ApiError(503, "ai_unavailable", "The AI service did not answer."); } });
    renderWithProviders(<Prototypes />);
    const dlg = await openDraft();
    await describeIt(dlg);
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    expect(await within(dlg).findByRole("alert")).toHaveTextContent(/busy or has reached its rate limit\. Wait a minute, then try again/);
    await userEvent.click(within(dlg).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(within(dlg).getByRole("alert")).toHaveTextContent(/could not be reached or refused the request: The AI service did not answer/));
  });

  it("round-trips Copy and paste mode: shows the prompt, then sends the pasted reply as manual_response", async () => {
    status = MANUAL;
    let n = 0;
    setup({ "POST /design-documents/draft": (b) => (++n === 1 ? { needs_manual: true, prompt: "PROMPT TEXT FOR CHAT", label: "x" } : (expect((b as { manual_response: string }).manual_response).toBe("{pasted}"), draftResult())) });
    renderWithProviders(<AIManualProvider><Prototypes /></AIManualProvider>);
    const dlg = await openDraft();
    expect(await within(dlg).findByText(/Copy and paste mode: nothing is sent from here/)).toBeInTheDocument();
    await describeIt(dlg);
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    expect(await screen.findByDisplayValue("PROMPT TEXT FOR CHAT")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Paste the AI answer"), { target: { value: "{pasted}" } });
    await userEvent.click(screen.getByRole("button", { name: "Use this answer" }));
    await screen.findByRole("region", { name: "AI draft — awaiting review" });
    expect(calls("POST /design-documents/draft")).toHaveLength(2);
    expect(bodyOf("POST /design-documents/draft", 1)).toMatchObject({ manual_response: "{pasted}" });
  });
});

// ---------------------------------------------------------------- the editor
const PINS = JSON.stringify({ version: 1, document_title: "Dashboard", created_at: "2026-12-05T10:00:00Z", pins: [
  { n: 1, screen: "home", node_id: "h1", node_type: "heading", text: "Make this shorter", viewport: { w: 1, h: 2 }, theme: "light", state_hash: "#x" },
  { n: 2, screen: "home", node_id: "t1", node_type: "text", text: "Wrong tone" },
] });
const REVISED: Spec = { ...SPEC, title: "Dashboard v2" };
const revisionResult = (): AiResult => ({
  ...draftResult({ spec: REVISED, assumptions: [], warnings: [], label: "AI draft — awaiting review" }),
  changes: { added: 1, removed: 0, changed: 2, descriptions: ["Changed heading 'h1' (Hello): properties text", "Added text 'n2'"], truncated: true },
});
function openEditor() {
  return renderWithProviders(<PrototypeEditor registry={REGISTRY} init={{ id: null, name: "Mine", spec: SPEC, designSystemId: "ds1", designSystemName: null, detached: false, origin: "blank" }} onClose={() => {}} />);
}
const aiTab = async () => { await userEvent.click(screen.getByRole("tab", { name: "AI" })); };
const paste = (text: string) => fireEvent.change(screen.getByLabelText("Feedback JSON"), { target: { value: text } });

describe("parsePins", () => {
  it("accepts the export or a bare list and keeps only the fields that are read", () => {
    const r = parsePins(PINS);
    expect("pins" in r && r.pins).toEqual([
      { n: 1, screen: "home", node_id: "h1", node_type: "heading", text: "Make this shorter" },
      { n: 2, screen: "home", node_id: "t1", node_type: "text", text: "Wrong tone" },
    ]);
    expect("pins" in parsePins('[{"text":"a"}]')).toBe(true);
  });
  it.each([["not json", /not valid JSON/], ['{"a":1}', /needs a “pins” list/], ['{"pins":[]}', /no pins/], ['{"pins":[1]}', /Pin 1 is not an object/],
    ['{"pins":[{"text":5}]}', /“text” must be text/], [JSON.stringify({ pins: [{ text: "x".repeat(501) }] }), /over 500 characters/],
    [JSON.stringify({ pins: Array.from({ length: 101 }, () => ({ text: "a" })) }), /most that can be sent is 100/]])("rejects %s", (text, msg) => {
    const r = parsePins(text);
    expect("problem" in r && r.problem).toMatch(msg);
  });
});

describe("Revise with AI", () => {
  it("explains how to collect pins and keeps Revise off until there is something to send", async () => {
    setup();
    openEditor();
    await aiTab();
    expect(screen.getAllByText(/open Prototype controls → Feedback, click elements/).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Revise with AI" })).toBeDisabled();
    expect(await screen.findByText(/This will be sent to model-x/)).toBeInTheDocument();
  });

  it("rejects bad pasted JSON, imports good pins as a list, and removes pins one by one", async () => {
    setup();
    openEditor();
    await aiTab();
    paste("{ nope");
    await userEvent.click(screen.getByRole("button", { name: "Add these pins" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/not valid JSON/);
    expect(screen.queryByRole("list", { name: "Imported pins" })).toBeNull();
    paste(PINS);
    await userEvent.click(screen.getByRole("button", { name: "Add these pins" }));
    const list = screen.getByRole("list", { name: "Imported pins" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(within(list).getByText("Make this shorter")).toBeInTheDocument();
    expect(within(list).getByText(/home › heading h1/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove pin 1" }));
    expect(within(screen.getByRole("list", { name: "Imported pins" })).getAllByRole("listitem")).toHaveLength(1);
    expect(screen.queryByText("Make this shorter")).toBeNull();
  });

  it("sends the spec, remaining pins and notes; shows the diff; Use replaces the spec and Undo restores it", async () => {
    setup({ "POST /design-documents/revise": () => revisionResult() });
    openEditor();
    await aiTab();
    paste(PINS);
    await userEvent.click(screen.getByRole("button", { name: "Add these pins" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove pin 2" }));
    await userEvent.type(screen.getByLabelText("Notes for the AI"), "Tighten it up");
    await userEvent.click(screen.getByRole("button", { name: "Revise with AI" }));
    const card = await screen.findByRole("region", { name: "Proposed revision" });
    const body = bodyOf("POST /design-documents/revise") as { spec: Spec; pins: { pins: unknown[] }; instructions: string; design_system_id: string };
    expect(body.spec.title).toBe("Dashboard");
    expect(body.pins.pins).toEqual([{ n: 1, screen: "home", node_id: "h1", node_type: "heading", text: "Make this shorter" }]);
    expect(body.instructions).toBe("Tighten it up");
    expect(body.design_system_id).toBe("ds1");
    expect(within(card).getByText("1 added, 0 removed, 2 changed.")).toBeInTheDocument();
    expect(within(card).getByText("Added text 'n2'")).toBeInTheDocument();
    expect(within(card).getByText(/more changes than are listed/)).toBeInTheDocument();
    // nothing changes until Use
    await userEvent.click(screen.getByRole("tab", { name: "Document" }));
    expect(screen.getByLabelText("Title shown in the prototype")).toHaveValue("Dashboard");
    await userEvent.click(screen.getByRole("tab", { name: "AI" }));
    await userEvent.click(screen.getByRole("button", { name: "Use this revision" }));
    await userEvent.click(screen.getByRole("tab", { name: "Document" }));
    expect(screen.getByLabelText("Title shown in the prototype")).toHaveValue("Dashboard v2");
    expect(screen.getByTestId("save-state")).toHaveTextContent("Not kept yet");
    await userEvent.click(screen.getByRole("tab", { name: "AI" }));
    expect(screen.queryByLabelText(/Imported pins/)).toBeNull(); // pins were applied and cleared
    await userEvent.click(screen.getByRole("button", { name: "Undo revision" }));
    await userEvent.click(screen.getByRole("tab", { name: "Document" }));
    expect(screen.getByLabelText("Title shown in the prototype")).toHaveValue("Dashboard");
    await userEvent.click(screen.getByRole("tab", { name: "AI" }));
    expect(screen.queryByRole("button", { name: "Undo revision" })).toBeNull(); // once only
  });

  it("Discard leaves the spec alone", async () => {
    setup({ "POST /design-documents/revise": () => revisionResult() });
    openEditor();
    await aiTab();
    await userEvent.type(screen.getByLabelText("Notes for the AI"), "Change it");
    await userEvent.click(screen.getByRole("button", { name: "Revise with AI" }));
    const card = await screen.findByRole("region", { name: "Proposed revision" });
    await userEvent.click(within(card).getByRole("button", { name: "Discard" }));
    expect(screen.queryByRole("region", { name: "Proposed revision" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Undo revision" })).toBeNull();
  });

  it("shows a refused revision's problems with Try again", async () => {
    setup({ "POST /design-documents/revise": () => { throw new ApiError(422, "ai_invalid_spec", "raw", [{ path: "screens[0]", message: "Bad screen." }]); } });
    openEditor();
    await aiTab();
    await userEvent.type(screen.getByLabelText("Notes for the AI"), "Change it");
    await userEvent.click(screen.getByRole("button", { name: "Revise with AI" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Bad screen.");
    expect(within(alert).getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("drafts inside the editor as a proposal that replaces the layout only when used", async () => {
    setup({ "POST /design-documents/draft": () => draftResult() });
    openEditor();
    await aiTab();
    await userEvent.click(screen.getByRole("button", { name: "Draft layout with AI" }));
    const dlg = await screen.findByRole("dialog", { name: "Draft layout with AI" });
    expect(within(dlg).getByLabelText("Design system")).toHaveValue("ds1");
    await describeIt(dlg, "Plan it");
    await userEvent.click(within(dlg).getByRole("button", { name: "Draft layout" }));
    const card = await screen.findByRole("region", { name: "Proposed draft" });
    expect(screen.queryByRole("region", { name: "AI draft — awaiting review" })).toBeNull();
    await userEvent.click(within(card).getByRole("button", { name: "Use this draft" }));
    expect(await screen.findByRole("region", { name: "AI draft — awaiting review" })).toBeInTheDocument();
    expect(screen.getByRole("treeitem", { name: /assumed by the AI/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Undo draft" }));
    expect(screen.queryByRole("region", { name: "AI draft — awaiting review" })).toBeNull();
  });
});
