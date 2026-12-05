import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import type { DocumentSummary, Spec, Starter } from "@/lib/design-document";
import type { DesignSystemSummary } from "@/lib/design-system";
import { REGISTRY, SPEC, fullDoc, summary } from "@/test/prototype-fixtures";
import { renderWithProviders } from "@/test/utils";
import { Prototypes } from "./prototypes";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);

const STARTERS: Starter[] = [
  { id: "dashboard", name: "Dashboard", description: "Side menu, cards and a table.", screens: 2, components: ["stack", "heading"] },
  { id: "landing", name: "Landing page", description: "A hero and a pricing screen.", screens: 2, components: ["stack"] },
];
const DS: DesignSystemSummary[] = [{ id: "ds1", name: "Acme", created_at: "x", updated_at: "x", counts: { stated: 1, default: 1, warnings: 0, extra_colours: 0, has_dark: false } }];
const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v));

type Handler = (body: unknown, method: string) => unknown;
let docs: DocumentSummary[];
let validateIssues: { path: string; message: string }[];
function setup(extra: Record<string, Handler> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { method?: string; body?: unknown }) => {
    const key = `${opts?.method ?? "GET"} ${path}`;
    if (extra[key]) return extra[key](opts?.body, key);
    if (key === "GET /design-components") return REGISTRY;
    if (key === "GET /design-starters") return STARTERS;
    if (key === "GET /design-starters/dashboard") return { id: "dashboard", name: "Dashboard", description: "d", spec: clone(SPEC) };
    if (key === "GET /design-documents") return docs;
    if (key === "GET /design-systems") return DS;
    if (key === "GET /design-ai/status") return { available: true, mode: "connected", reason: null, service_label: "model at localhost", locality: "loopback" };
    if (key === "POST /design-documents/validate") return { ok: validateIssues.length === 0, errors: validateIssues };
    if (key === "POST /design-documents/preview") return { html: "<!doctype html><title>x</title><p>PREVIEW</p>", warnings: ["Spacing was mapped onto the scale."] };
    throw new Error(`unexpected ${key}`);
  }) as never);
}
const calls = (key: string) => apiMock.mock.calls.filter(([p, o]) => `${(o as { method?: string } | undefined)?.method ?? "GET"} ${p}` === key);

const startDashboard = async () => {
  await userEvent.click(await screen.findByRole("button", { name: "New from starter: Dashboard" }));
  await screen.findByRole("tree");
};
const item = (name: RegExp | string) => screen.getByRole("treeitem", { name });
const select = async (name: RegExp | string) => userEvent.click(within(item(name)).getAllByText(/./)[0]);
const field = (label: RegExp | string) => screen.getByLabelText(label);
const combo = (name: RegExp | string) => screen.getByRole("combobox", { name });
const textField = () => screen.getByRole("textbox", { name: /^Text/ });
const outlineBtn = (name: RegExp | string) => within(screen.getByRole("group", { name: /^Actions for/ })).getByRole("button", { name });

beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  docs = [];
  validateIssues = [];
});

describe("start", () => {
  it("lists starters and the saved prototypes with badges, and starting stores nothing", async () => {
    docs = [summary(), summary({ id: "d2", name: "Old", uses_defaults: false, detached: true, design_system_name: "Gone" })];
    setup();
    renderWithProviders(<Prototypes />);
    expect(await screen.findByText("Landing page")).toBeInTheDocument();
    expect(screen.getByText("Side menu, cards and a table.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New blank prototype" })).toBeInTheDocument();
    expect(await screen.findByText("Sales dashboard")).toBeInTheDocument();
    expect(screen.getByText("Uses defaults")).toBeInTheDocument();
    expect(screen.getByText("Detached")).toBeInTheDocument();
    expect(screen.getByText(/uses the frozen theme it last had/)).toBeInTheDocument();
    expect(screen.getAllByText(/2 screens, 10 components/)).toHaveLength(2);
    expect(screen.getByRole("option", { name: "Acme" })).toBeInTheDocument();
    await startDashboard();
    expect(screen.getByRole("heading", { name: "Outline of Home" })).toBeInTheDocument();
    expect(screen.getByTestId("save-state")).toHaveTextContent("nothing is stored until you choose Keep");
    expect(calls("POST /design-documents")).toHaveLength(0);
  });

  it("starts blank with the chosen design system", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await screen.findByRole("option", { name: "Acme" });
    await userEvent.selectOptions(await screen.findByLabelText("Design system to use"), "ds1");
    await userEvent.click(screen.getByRole("button", { name: "New blank prototype" }));
    await screen.findByRole("tree");
    expect(screen.getByLabelText("Design system")).toHaveValue("ds1");
    expect(screen.getByLabelText(/Prototype name/)).toHaveValue("Untitled prototype");
  });
});

describe("outline and constraints", () => {
  it("adds only allowed components, moves, indents and deletes", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await select(/^Stack/);
    const inside = field("Add inside the selected item");
    const options = within(inside).getAllByRole("option").map((o) => o.textContent);
    expect(options).toContain("Heading");
    expect(options).not.toContain("Tab"); // only valid inside tabs
    await userEvent.selectOptions(inside, "heading");
    await userEvent.click(screen.getAllByRole("button", { name: "Add" })[0]);
    expect(screen.getAllByRole("treeitem", { name: /^Heading/ })).toHaveLength(2);

    // a heading holds nothing: no "add inside" control, only a reason
    await select(/^Heading: Hello/);
    expect(screen.getByText("Heading cannot hold anything else.")).toBeInTheDocument();
    // move down puts it below the text
    await userEvent.click(outlineBtn(/Move down/));
    const order = screen.getAllByRole("treeitem").map((e) => e.getAttribute("data-node-id"));
    expect(order.indexOf("h1")).toBeGreaterThan(order.indexOf("t1"));
    // outdent is refused with a reason at the first level
    expect(outlineBtn(/Outdent/)).toBeDisabled();
    expect(screen.getByText(/Outdent: It is already directly inside/)).toBeInTheDocument();

    // delete a leaf: no confirmation; a node with children asks first
    await select(/^Text: Body copy/);
    await userEvent.click(outlineBtn(/^Delete$/));
    expect(screen.queryByRole("treeitem", { name: /Body copy/ })).toBeNull();
    await select(/^Dialog/);
    await userEvent.click(outlineBtn(/^Delete$/));
    expect(await screen.findByRole("alertdialog")).toHaveTextContent(/and what is inside it/);
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(item(/^Dialog/)).toBeInTheDocument();
    await userEvent.click(outlineBtn(/^Delete$/));
    await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete" }));
    expect(screen.queryByRole("treeitem", { name: /^Dialog/ })).toBeNull();
  });

  it("supports tree keyboard navigation and Delete only confirms for a node with children", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    expect(item(/^Stack/)).toHaveAttribute("aria-expanded", "true");
    act(() => item(/^Stack/).focus());
    await userEvent.keyboard("{ArrowDown}");
    expect(item(/^Heading: Hello/)).toHaveAttribute("aria-selected", "true");
    expect(item(/^Heading: Hello/)).toHaveFocus();
    await userEvent.keyboard("{ArrowUp}{ArrowLeft}");
    expect(item(/^Stack/)).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("treeitem", { name: /Hello/ })).toBeNull();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(item(/^Heading: Hello/)).toHaveFocus();
    await userEvent.keyboard("{Delete}"); // leaf: removed at once
    expect(screen.queryByRole("treeitem", { name: /Hello/ })).toBeNull();
    await userEvent.keyboard("{End}");
    expect(item(/^Text: Inside/)).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(item(/^Dialog/)).toHaveFocus();
    await userEvent.keyboard("{Delete}");
    expect(await screen.findByRole("alertdialog")).toBeInTheDocument();
  });
});

describe("properties form generated from the registry", () => {
  it("renders a control per prop kind and writes values to the spec", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    // text with required marker and counter, number, enum
    await select(/^Heading: Hello/);
    const text = textField();
    expect(text).toHaveValue("Hello");
    expect(screen.getByText("5 / 20")).toBeInTheDocument();
    expect(screen.getAllByText("(required)", { exact: false }).length).toBeGreaterThan(0);
    await userEvent.clear(text);
    await userEvent.type(text, "A heading that is far too long");
    expect(screen.getByText(/30 \/ 20 \(too long\)/)).toBeInTheDocument();
    expect(field("Level")).toHaveAttribute("type", "number");
    expect(field("Level")).toHaveAttribute("max", "6");
    await userEvent.selectOptions(field("Align"), "center");

    // multiline text with help
    await select(/^Text: Body copy/);
    expect(textField().tagName).toBe("TEXTAREA");
    expect(screen.getByText("Supports **bold**.")).toBeInTheDocument();

    // bool switch
    await select(/^Button/);
    const sw = screen.getByRole("switch", { name: "Full width" });
    expect(sw).toHaveAttribute("aria-checked", "false");
    await userEvent.click(sw);
    expect(sw).toHaveAttribute("aria-checked", "true");

    // list of objects with item fields and screen-ref, add/remove rows, max_items
    await select(/^Top navigation bar/);
    expect(field(/^Label/)).toHaveValue("Home");
    expect(within(combo(/^Screen/)).getAllByRole("option").map((o) => o.textContent)).toEqual(["None", "Home (home)", "Other (other)"]);
    await userEvent.click(screen.getByRole("button", { name: "Add link" }));
    expect(screen.getByRole("button", { name: "Add link" })).toBeDisabled(); // max 2
    expect(screen.getByText("The most this allows is 2.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove Links item 2" }));
    expect(screen.getByRole("button", { name: "Add link" })).toBeEnabled();

    // plain-string list
    await select(/^List/);
    expect(field("Items item 2")).toHaveValue("Two");
    await userEvent.click(screen.getByRole("button", { name: "Add item" }));
    expect(field("Items item 3")).toHaveValue("New item");

    // node-ref lists only valid targets
    await select(/^Input: Email/);
    const refs = within(field("Must match input")).getAllByRole("option").map((o) => o.textContent);
    expect(refs).toEqual(["None"]); // the only input is itself

    // table-data editor: one cell per column
    await select(/^Table/);
    expect(field("Row 1, Name")).toHaveValue("Ann");
    expect(field("Row 1, Age")).toHaveValue("31");
    await userEvent.click(screen.getByRole("button", { name: "Add row" }));
    expect(field("Row 2, Age")).toHaveValue("");
    await userEvent.click(screen.getByRole("button", { name: "Add column" }));
    expect(screen.getByLabelText("Row 1, New")).toBeInTheDocument(); // rows follow the columns

    // chart-data editor
    await select(/^Chart/);
    expect(field("Category 2")).toHaveValue("B");
    expect(field("Series 1, B")).toHaveValue(2);
    await userEvent.click(screen.getByRole("button", { name: "Add category" }));
    expect(field("Series 1, Category 3")).toHaveValue(0);
    await userEvent.selectOptions(field("Chart type"), "donut");
    expect(field("Chart type")).toHaveValue("donut");
  });

  it("shows enums, colour roles and spacing as selects with the registry's options", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await select(/^Stack/);
    expect(within(field("Gap")).getAllByRole("option").map((o) => o.textContent)).toEqual(["Not set", "none", "xs", "sm", "md", "lg", "xl", "2xl"]);
    expect(within(field("Background")).getAllByRole("option")).toHaveLength(13);
    expect(within(field("Align items")).getByRole("option", { name: "stretch" })).toBeInTheDocument();
  });
});

describe("actions editor", () => {
  it("adds an action using the component's allowed events and the registry's parameters", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await select(/^Button/);
    await userEvent.click(screen.getByRole("tab", { name: /Actions/ }));
    expect(screen.getByText("Action 1")).toBeInTheDocument();
    expect(combo(/^Screen/)).toHaveValue("other");
    expect(within(field("Do")).getAllByRole("option").map((o) => o.textContent)).toEqual(["Go to screen", "Open dialog", "Show message"]);
    await userEvent.click(screen.getByRole("button", { name: "Add action" }));
    expect(screen.getByText("Action 2")).toBeInTheDocument();
    const dos = screen.getAllByLabelText("Do");
    await userEvent.selectOptions(dos[1], "open_modal");
    expect(screen.getByRole("combobox", { name: /^Dialog/ })).toBeInTheDocument(); // the node-ref parameter
    expect(within(screen.getByRole("combobox", { name: /^Dialog/ })).getByRole("option", { name: /Dialog: Dialog \(mod\)/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove action 2" }));
    expect(screen.queryByText("Action 2")).toBeNull();
    // a component with no events says so
    await select(/^Heading: Hello/);
    expect(screen.getByText(/has no events/)).toBeInTheDocument();
  });
});

describe("validation errors", () => {
  it("shows the server's message next to the offending prop and marks the node in the outline", async () => {
    validateIssues = [
      { path: "screens[0].root.children[0].props.text", message: "Text must be at most 20 characters." },
      { path: "screens[0].root.children[3].props.items[0].label", message: "Label is required." },
      { path: "screens[0].root.children[2].actions[0].screen", message: "Unknown screen 'other'." },
    ];
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    expect(await screen.findByText("3 problems to fix", { exact: false }, { timeout: 3000 })).toBeInTheDocument();
    expect(item(/^Heading: Hello, 1 problem/)).toBeInTheDocument();
    await select(/^Heading/);
    const prop = document.querySelector('[data-prop="text"]') as HTMLElement;
    expect(within(prop).getByText("Text must be at most 20 characters.")).toBeInTheDocument();
    expect(textField()).toHaveAttribute("aria-invalid", "true");
    // nested list error sits at the item field
    await select(/^Top navigation bar/);
    const label = field(/^Label/);
    expect(label.closest("[data-prop=label]")).toHaveTextContent("Label is required.");
    // action error sits at the action's parameter
    await select(/^Button/);
    await userEvent.click(screen.getByRole("tab", { name: /Actions/ }));
    expect(combo(/^Screen/).closest("[data-prop=screen]")).toHaveTextContent("Unknown screen 'other'.");
    // "Go to it" selects the node
    await userEvent.click(screen.getAllByRole("button", { name: "Go to it" })[0]);
    expect(item(/^Heading/)).toHaveAttribute("aria-selected", "true");
  });

  it("shows the server's details when Keep is refused", async () => {
    setup({
      "POST /design-documents": () => { throw new ApiError(422, "invalid_spec", "The page spec has 1 problem(s).", [{ path: "screens[0].root.children[0].props.text", message: "Refused text." }]); },
    });
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await userEvent.click(screen.getByRole("button", { name: "Keep" }));
    expect(await screen.findByText("Refused text.", { exact: false })).toBeInTheDocument();
    expect(screen.getByTestId("save-state")).toHaveTextContent("Not kept yet");
  });
});

describe("preview", () => {
  it("posts the spec and design system, and renders only a sandboxed srcdoc iframe", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await screen.findByRole("option", { name: "Acme" });
    await userEvent.selectOptions(await screen.findByLabelText("Design system to use"), "ds1");
    await startDashboard();
    const frame = await screen.findByTitle(/Preview of Dashboard/, undefined, { timeout: 3000 });
    expect(frame.tagName).toBe("IFRAME");
    expect(frame.getAttribute("sandbox")).toBe("allow-scripts");
    expect(frame.getAttribute("sandbox")).not.toMatch(/allow-same-origin|allow-forms|allow-popups|allow-top-navigation/);
    expect(frame).toHaveAttribute("srcdoc", expect.stringContaining("PREVIEW"));
    expect(frame).not.toHaveAttribute("src");
    const [, opts] = calls("POST /design-documents/preview")[0];
    expect((opts as { body: { spec: Spec; design_system_id: string } }).body.design_system_id).toBe("ds1");
    expect((opts as { body: { spec: Spec } }).body.spec.title).toBe("Dashboard");
    expect(calls("POST /design-documents")).toHaveLength(0); // previewing stores nothing
    expect(screen.getByText("Spacing was mapped onto the scale.")).toBeInTheDocument();
    // width presets change the iframe width; no "open in new tab"
    await userEvent.click(screen.getByRole("button", { name: /Phone/ }));
    expect(frame).toHaveStyle({ width: "390px" });
    expect(screen.queryByText(/open in new tab/i, { selector: "button, a" })).toBeNull();
    expect(screen.getByRole("button", { name: "Download Word" })).toBeEnabled();
    expect(screen.getByText(/To gather comments: in the preview open Prototype controls → Feedback/)).toBeInTheDocument();
  });

  it("keeps the last good preview and explains when the spec is invalid", async () => {
    let calls1 = 0;
    setup({
      "POST /design-documents/preview": () => {
        if (++calls1 > 1) throw new ApiError(422, "invalid_spec", "The page spec has 1 problem(s); first: x", []);
        return { html: "<p>FIRST</p>", warnings: [] };
      },
    });
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await screen.findByTitle(/Preview of/, undefined, { timeout: 3000 });
    await select(/^Heading: Hello/);
    await userEvent.type(textField(), "!");
    expect(await screen.findByText(/The preview below is the last version that worked/, undefined, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getByTitle(/Preview of/)).toHaveAttribute("srcdoc", "<p>FIRST</p>");
  });

  it("downloads an unkept prototype from the preview HTML with a safe filename", async () => {
    setup();
    const created = vi.fn(() => "blob:x");
    URL.createObjectURL = created as never; URL.revokeObjectURL = vi.fn();
    const names: string[] = [];
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { names.push(this.download); });
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await screen.findByTitle(/Preview of/, undefined, { timeout: 3000 });
    await userEvent.clear(field(/^Prototype name/));
    await userEvent.type(field(/^Prototype name/), "My <b>Plan</b>");
    await waitFor(() => expect(screen.getByRole("button", { name: "Download HTML" })).toBeEnabled(), { timeout: 3000 });
    await userEvent.click(screen.getByRole("button", { name: "Download HTML" }));
    expect(names).toEqual(["my-b-plan-b.html"]);
    expect(created).toHaveBeenCalledTimes(1);
    click.mockRestore();
  });
});

describe("keep and discard", () => {
  it("Keep creates exactly once and then offers Save changes", async () => {
    setup({ "POST /design-documents": () => fullDoc({ id: "new1", name: "Dashboard", design_system_id: null }) });
    renderWithProviders(<Prototypes />);
    await startDashboard();
    expect(calls("POST /design-documents")).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Keep" }));
    await waitFor(() => expect(calls("POST /design-documents")).toHaveLength(1));
    const body = (calls("POST /design-documents")[0][1] as { body: { name: string; spec: Spec } }).body;
    expect(body.name).toBe("Dashboard");
    expect(body.spec.screens).toHaveLength(2);
    expect(await screen.findByRole("button", { name: "Save changes" })).toBeDisabled(); // not dirty
    expect(screen.getByTestId("save-state")).toHaveTextContent("Saved");
    expect(screen.queryByRole("button", { name: "Keep" })).toBeNull();
    // editing makes it dirty and Save patches rather than creates
    await select(/^Heading: Hello/);
    await userEvent.type(textField(), "!");
    expect(screen.getByTestId("save-state")).toHaveTextContent("Unsaved changes");
  });

  it("Discard asks, stores nothing and returns to the list", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Discard" }));
    expect(await screen.findByText("Saved prototypes")).toBeInTheDocument();
    expect(calls("POST /design-documents")).toHaveLength(0);
    const writes = apiMock.mock.calls.filter(([p, o]) => { const m = (o as { method?: string } | undefined)?.method; return m === "PATCH" || m === "DELETE" || (m === "POST" && p === "/design-documents"); });
    expect(writes).toHaveLength(0);
  });

  it("Save changes patches a kept document", async () => {
    docs = [summary()];
    setup({
      "GET /design-documents/d1": () => fullDoc(),
      "PATCH /design-documents/d1": (b) => fullDoc({ name: (b as { name: string }).name, spec: (b as { spec: Spec }).spec }),
    });
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Open Sales dashboard" }));
    await screen.findByRole("tree");
    expect(screen.getByRole("button", { name: "Save changes" })).toBeDisabled();
    await select(/^Heading: Hello/);
    await userEvent.type(textField(), "!");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(calls("PATCH /design-documents/d1")).toHaveLength(1));
    const body = (calls("PATCH /design-documents/d1")[0][1] as { body: Record<string, unknown> }).body;
    expect(Object.keys(body).sort()).toEqual(["name", "spec"]);
    await waitFor(() => expect(screen.getByTestId("save-state")).toHaveTextContent("Saved"));
  });
});

describe("delete, duplicate, detached", () => {
  it("asks before deleting and then deletes", async () => {
    docs = [summary()];
    setup({ "DELETE /design-documents/d1": () => undefined });
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Delete Sales dashboard" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("permanently deletes the saved prototype");
    expect(calls("DELETE /design-documents/d1")).toHaveLength(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Delete prototype" }));
    await waitFor(() => expect(calls("DELETE /design-documents/d1")).toHaveLength(1));
  });
  it("duplicates", async () => {
    docs = [summary()];
    setup({ "POST /design-documents/d1/duplicate": () => fullDoc({ id: "d2" }) });
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Duplicate Sales dashboard" }));
    await waitFor(() => expect(calls("POST /design-documents/d1/duplicate")).toHaveLength(1));
  });
  it("shows the detached note in the editor and re-attaches with PATCH design_system_id", async () => {
    docs = [summary({ detached: true, uses_defaults: false, design_system_name: "Gone" })];
    setup({
      "GET /design-documents/d1": () => fullDoc({ detached: true, uses_defaults: false, design_system_name: "Gone" }),
      "PATCH /design-documents/d1": () => fullDoc({ detached: false, uses_defaults: false, design_system_id: "ds1", design_system_name: "Acme" }),
    });
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Open Sales dashboard" }));
    expect(await screen.findByRole("note")).toHaveTextContent(/Its design system “Gone” was deleted/);
    expect(screen.queryByLabelText("Design system")).toBeNull();
    expect(screen.getByRole("button", { name: "Re-attach" })).toBeDisabled();
    await userEvent.selectOptions(field("Re-attach to"), "ds1");
    await userEvent.click(screen.getByRole("button", { name: "Re-attach" }));
    await waitFor(() => expect(calls("PATCH /design-documents/d1")).toHaveLength(1));
    expect((calls("PATCH /design-documents/d1")[0][1] as { body: unknown }).body).toEqual({ design_system_id: "ds1" });
    await waitFor(() => expect(screen.queryByRole("note")).toBeNull());
    expect(screen.getByLabelText("Design system")).toHaveValue("ds1");
    expect(screen.getByTestId("save-state")).toHaveTextContent("Saved"); // re-attaching does not mark the spec dirty
  });
});

describe("JSON view and import", () => {
  const goJson = async () => { await startDashboard(); await userEvent.click(screen.getByRole("tab", { name: "JSON" })); };
  it("shows the spec read-only and copies it", async () => {
    setup();
    const write = vi.fn(async () => undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
    renderWithProviders(<Prototypes />);
    await goJson();
    const box = screen.getByRole("textbox", { name: /Page spec/ });
    expect(box).toHaveAttribute("readonly");
    expect((box as HTMLTextAreaElement).value).toContain('"title": "Dashboard"');
    await userEvent.click(screen.getByRole("button", { name: /Copy JSON/ }));
    expect(write).toHaveBeenCalledWith(expect.stringContaining('"screens"'));
    expect(await screen.findByText("Copied to the clipboard.")).toBeInTheDocument();
  });
  it("rejects bad JSON and invalid specs without changing anything", async () => {
    setup({ "POST /design-documents/validate": (b) => (JSON.stringify(b).includes("Evil")
      ? { ok: false, errors: [{ path: "screens[0].root.type", message: "Unknown component 'blink'." }] } : { ok: true, errors: [] }) });
    renderWithProviders(<Prototypes />);
    await goJson();
    const paste = screen.getByLabelText("JSON to import");
    fireEvent.change(paste, { target: { value: "{ nope" } });
    await userEvent.click(screen.getByRole("button", { name: "Check JSON" }));
    expect(await screen.findByText(/That is not valid JSON/)).toBeInTheDocument();
    fireEvent.change(paste, { target: { value: '{"version":1,"title":"Evil","screens":[]}' } });
    await userEvent.click(screen.getByRole("button", { name: "Check JSON" }));
    expect(await screen.findByText(/Not imported\. 1 problem/)).toBeInTheDocument();
    expect(screen.getByText(/Unknown component 'blink'/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Replace the current prototype" })).toBeNull();
    expect((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value).toContain('"title": "Dashboard"');
  });
  it("replaces the spec only after it validates and the owner chooses Replace", async () => {
    const next: Spec = { version: 1, title: "Imported", screens: [{ id: "only", name: "Only", root: { id: "r", type: "stack" } }] };
    setup();
    renderWithProviders(<Prototypes />);
    await goJson();
    fireEvent.change(screen.getByLabelText("JSON to import"), { target: { value: JSON.stringify(next) } });
    await userEvent.click(screen.getByRole("button", { name: "Check JSON" }));
    expect(await screen.findByText(/Valid: 1 screen, 1 components/)).toBeInTheDocument();
    expect((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value).toContain('"title": "Dashboard"');
    await userEvent.click(screen.getByRole("button", { name: "Replace the current prototype" }));
    expect((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value).toContain('"title": "Imported"');
    expect(screen.getByRole("heading", { name: "Outline of Only" })).toBeInTheDocument();
  });
});

describe("document settings", () => {
  it("edits title, viewport and flags, with a plain note about web fonts", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await userEvent.click(screen.getByRole("tab", { name: "Document" }));
    const title = field("Title shown in the prototype");
    await userEvent.clear(title);
    await userEvent.type(title, "New title");
    expect(title).toHaveValue("New title");
    await userEvent.selectOptions(field("Preview width preset"), "phone");
    expect(field("Preview width preset")).toHaveValue("phone");
    const fonts = screen.getByRole("switch", { name: "Load web fonts (Google Fonts)" });
    expect(fonts).toHaveAttribute("aria-checked", "false");
    await userEvent.click(fonts);
    expect(fonts).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText(/asks Google Fonts for the named fonts each time the file is viewed/)).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Show the prototype controls bar" })).toHaveAttribute("aria-checked", "true");
  });
});

describe("screens", () => {
  it("adds, renames, reorders, duplicates and deletes screens", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    await userEvent.type(screen.getByLabelText("Name", { selector: "input" }), "Pricing page");
    expect(screen.getByLabelText("Id")).toHaveValue("pricing-page");
    await userEvent.clear(screen.getByLabelText("Id"));
    await userEvent.type(screen.getByLabelText("Id"), "Bad Id!");
    expect(screen.getByText(/Use lower-case letters/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add screen" })).toBeDisabled();
    await userEvent.clear(screen.getByLabelText("Id"));
    await userEvent.type(screen.getByLabelText("Id"), "other");
    expect(screen.getByText("A screen with this id already exists.")).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Id"));
    await userEvent.type(screen.getByLabelText("Id"), "pricing");
    await userEvent.click(screen.getByRole("button", { name: "Add screen" }));
    expect(screen.getByRole("heading", { name: "Outline of Pricing page" })).toBeInTheDocument();
    // rename
    const rename = screen.getByLabelText(/^Screen name/);
    await userEvent.clear(rename);
    await userEvent.type(rename, "Plans");
    expect(screen.getByRole("heading", { name: "Outline of Plans" })).toBeInTheDocument();
    // reorder, duplicate
    await userEvent.click(screen.getByRole("button", { name: /Move earlier/ }));
    const names = () => within(screen.getByRole("list", { name: "Screens" })).getAllByRole("button").map((b) => b.textContent);
    expect(names()).toEqual(["Home", "Other", "Plans"].map((n, i) => (i === 1 ? "Plans" : i === 2 ? "Other" : n)));
    await userEvent.click(screen.getAllByRole("button", { name: /^Duplicate$/ })[0]);
    expect(names()).toContain("Plans (copy)");
    // delete asks first
    await userEvent.click(screen.getAllByRole("button", { name: /^Delete$/ })[0]);
    await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete screen" }));
    expect(names()).not.toContain("Plans (copy)");
  });
});

describe("unsaved work", () => {
  it("warns on beforeunload only once something changed", async () => {
    setup();
    renderWithProviders(<Prototypes />);
    await startDashboard();
    const clean = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    await select(/^Heading: Hello/);
    await userEvent.type(textField(), "!");
    const dirty = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(dirty);
    expect(dirty.defaultPrevented).toBe(true);
  });
  it("asks before following an in-app link while there are unsaved changes", async () => {
    setup();
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    // eslint-disable-next-line @next/next/no-html-link-for-pages -- a plain anchor stands in for the shell's Link
    renderWithProviders(<><a href="/projects">Projects</a><Prototypes /></>);
    await startDashboard();
    await select(/^Heading: Hello/);
    await userEvent.type(textField(), "!");
    await userEvent.click(screen.getByRole("link", { name: "Projects" }));
    expect(confirm).toHaveBeenCalledTimes(1);
    confirm.mockRestore();
  });
});

describe("text from the spec is never HTML", () => {
  it("renders hostile text as text", async () => {
    const evil = clone(SPEC);
    evil.screens[0].root.children![0].props = { text: "<img src=x onerror=alert(1)>", level: 2 };
    docs = [summary()];
    setup({ "GET /design-documents/d1": () => fullDoc({ spec: evil }) });
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Open Sales dashboard" }));
    await screen.findByRole("tree");
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText(/<img src=x onerror=alert\(1\)>/, { selector: "span" })).toBeInTheDocument();
  });
});
