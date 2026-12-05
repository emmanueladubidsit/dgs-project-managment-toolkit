import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import { REGISTRY, SPEC } from "@/test/prototype-fixtures";
import { renderWithProviders } from "@/test/utils";
import { PrototypeEditor, type EditorInit } from "./prototype-editor";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);
const fetchMock = vi.fn();

const REPORT = {
  filename: "sales-dashboard.docx", size_bytes: 40960, charts: "native",
  report: {
    substitutions: [{ node_id: "tabs-1", type: "tabs", message: "Tabs are shown as a strip followed by every panel." }, { node_id: "mod", type: "modal", message: "Dialog shown open." }],
    warnings: ["Word has no rounded corners or shadows."],
  },
};
const wordResponse = (subs = 2, warns = 1) => new Response(new Blob(["PK"]), {
  status: 200, headers: { "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "X-Export-Substitutions": String(subs), "X-Export-Warnings": String(warns) },
});

function setup(extra: Record<string, (body: unknown) => unknown> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { method?: string; body?: unknown }) => {
    const key = `${opts?.method ?? "GET"} ${path}`;
    if (extra[key]) return extra[key](opts?.body);
    if (key === "GET /design-systems") return [];
    if (key === "GET /design-ai/status") return { available: false, mode: "off", reason: "off", service_label: null, locality: "none" };
    if (key === "POST /design-documents/validate") return { ok: true, errors: [] };
    if (key === "POST /design-documents/preview") return { html: "<p>x</p>", warnings: [] };
    if (key === "POST /design-documents/docx-report") return REPORT;
    if (key === "GET /design-documents/d1/docx-report?charts=native&notes=false") return REPORT;
    throw new Error(`unexpected ${key}`);
  }) as never);
}
function openEditor(over: Partial<EditorInit> = {}) {
  const init: EditorInit = { id: null, name: "Sales dashboard!", spec: SPEC, designSystemId: "ds1", designSystemName: null, detached: false, origin: "blank", ...over };
  return renderWithProviders(<PrototypeEditor registry={REGISTRY} init={init} onClose={() => {}} />);
}
let clicked: { download: string }[];
beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  clicked = [];
  URL.createObjectURL = vi.fn(() => "blob:x");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { clicked.push({ download: this.download }); });
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

const download = () => userEvent.click(screen.getByRole("button", { name: "Download Word" }));

describe("Word download", () => {
  it("renders an unsaved prototype with POST render-docx and the chosen options, then shows the header counts", async () => {
    setup();
    fetchMock.mockResolvedValue(wordResponse(2, 1));
    openEditor();
    await userEvent.click(screen.getByLabelText(/Pictures/));
    await userEvent.click(screen.getByLabelText(/Include export notes/));
    await download();
    await waitFor(() => expect(clicked).toEqual([{ download: "sales-dashboard.docx" }]));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/design-documents/render-docx");
    expect(init.method).toBe("POST");
    const body = JSON.parse(init.body);
    expect(body).toMatchObject({ design_system_id: "ds1", charts: "pictures", notes: true });
    expect(body.spec.title).toBe("Dashboard");
    expect(await screen.findByText(/2 things in this prototype appear in a fixed form in Word/)).toBeInTheDocument();
    expect(screen.getByText(/1 warning: choose/)).toBeInTheDocument();
  });

  it("uses GET render for a kept, unchanged prototype with charts and notes in the query", async () => {
    setup();
    fetchMock.mockResolvedValue(wordResponse(0, 0));
    openEditor({ id: "d1" });
    await download();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(fetchMock.mock.calls[0][0]).toBe("/api/design-documents/d1/render?format=docx&charts=native&notes=false");
    expect(fetchMock.mock.calls[0][1]).toBeUndefined();
    expect(await screen.findByText(/Nothing in this prototype needed a fixed form in Word/)).toBeInTheDocument();
  });

  it("falls back to POST once a kept prototype has unsaved edits", async () => {
    setup();
    fetchMock.mockResolvedValue(wordResponse());
    openEditor({ id: "d1" });
    await userEvent.clear(screen.getByLabelText(/Prototype name/));
    await userEvent.type(screen.getByLabelText(/Prototype name/), "Changed");
    await download();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(fetchMock.mock.calls[0][0]).toBe("/api/design-documents/render-docx");
    expect(clicked[0].download).toBe("changed.docx");
  });

  it("shows the server's message when the Word file cannot be made", async () => {
    setup();
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ error: { code: "invalid_spec", message: "The page spec is not valid." } }), { status: 422, headers: { "Content-Type": "application/json" } }));
    openEditor();
    await download();
    expect(await screen.findByRole("alert")).toHaveTextContent("The page spec is not valid.");
    expect(clicked).toHaveLength(0);
  });

  it("says plainly what is and is not known about Word", async () => {
    setup();
    openEditor();
    expect(screen.getByText(/Charts open as editable Word charts/)).toBeInTheDocument();
    expect(screen.getByText(/Opening the file in Microsoft Word has not been checked by this app/)).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(/Pictures/));
    expect(screen.getByText(/Charts are exported as pictures/)).toBeInTheDocument();
  });
});

describe("what changes in Word", () => {
  it("lists substitutions and warnings from the report (POST for an unsaved prototype)", async () => {
    setup();
    openEditor();
    await userEvent.click(screen.getByRole("button", { name: "See what changes in Word" }));
    const dlg = await screen.findByRole("dialog", { name: "What changes in Word" });
    expect(await within(dlg).findByText("Tabs are shown as a strip followed by every panel.")).toBeInTheDocument();
    expect(within(dlg).getByText("tabs-1")).toBeInTheDocument();
    expect(within(dlg).getByText("Shown in a fixed form (2)")).toBeInTheDocument();
    expect(within(dlg).getByText("Word has no rounded corners or shadows.")).toBeInTheDocument();
    const call = apiMock.mock.calls.find(([p]) => p === "/design-documents/docx-report")!;
    expect((call[1] as { body: unknown }).body).toMatchObject({ charts: "native", notes: false, design_system_id: "ds1" });
  });

  it("uses GET docx-report for a kept, unchanged prototype", async () => {
    setup();
    openEditor({ id: "d1" });
    await userEvent.click(screen.getByRole("button", { name: "See what changes in Word" }));
    await screen.findByText("Dialog shown open.");
    expect(apiMock.mock.calls.some(([p]) => p === "/design-documents/d1/docx-report?charts=native&notes=false")).toBe(true);
  });

  it("shows a problem instead of an empty dialog", async () => {
    setup({ "POST /design-documents/docx-report": () => { throw new ApiError(422, "invalid_spec", "The page spec is not valid."); } });
    openEditor();
    await userEvent.click(screen.getByRole("button", { name: "See what changes in Word" }));
    expect(await screen.findByText("The page spec is not valid.")).toBeInTheDocument();
  });
});
