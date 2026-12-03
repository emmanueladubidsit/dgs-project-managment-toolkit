import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import { safeColour, safeFontFamily, sizeProblem, type Analysis, type DesignSystem, type DesignSystemSummary, type Token } from "@/lib/design-system";
import { renderWithProviders } from "@/test/utils";
import { DesignSystems } from "./design-systems";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);

const st = <T,>(value: T, line: number | null = 3): Token<T> => ({ value, source: "stated", line });
const df = <T,>(value: T): Token<T> => ({ value, source: "default", line: null });
const ROLES = ["primary", "secondary", "accent", "background", "surface", "text", "muted_text", "border", "success", "warning", "danger", "info"];
const light = Object.fromEntries(ROLES.map((r) => [r, df("#112233")]));
light.primary = st("#1a73e8", 7);

function analysis(over: Partial<Analysis["theme"]> = {}, warnings: Analysis["report"]["warnings"] = []): Analysis {
  return {
    theme: {
      version: 1,
      colors: { light, dark: null, extra: [{ name: "Teal 500", value: "#00897b", mode: "light", source: "stated", line: 19 }] },
      typography: {
        fonts: {
          heading: { ...st("Montserrat", 23), stack: ["Montserrat"], generic: "sans-serif" },
          body: { ...df("Arial"), stack: ["Arial"], generic: "sans-serif" },
          mono: { ...df("Courier New"), stack: ["Courier New"], generic: "monospace" },
        },
        sizes: { h1: { ...st(40, 29), note: "Converted from 2.5rem (base 16 px)." }, body: df(16) },
        weights: { h1: st(700, 29), body: df(400) }, weight_scale: { regular: df(400) },
        line_heights: { h1: st(1.2, 29), body: df(1.5) }, letter_spacing: { h1: df(0), body: df(0) },
      },
      spacing: { xs: st(4, 35) }, radii: { sm: st(4, 40) }, border_widths: { thin: df(1) },
      shadows: { sm: df("0px 1px 2px 0px #0000001a") }, breakpoints: { sm: df(640) },
      content_width: st(1100, 50),
      components: { button: { height: st(44, 44) }, table: { striped: st(true, 48) } },
      ...over,
    },
    report: {
      coverage: { stated: 7, default: 13, total: 20, percent_stated: 35, groups: { colors: { stated: 1, default: 11, total: 12 }, fonts: { stated: 1, default: 2, total: 3 } } },
      warnings,
      contrast: [
        { foreground: "text", background: "background", foreground_value: "#202124", background_value: "#ffffff", mode: "light", ratio: 16.1, passes_aa: true, passes_aaa: true },
        { foreground: "muted_text", background: "background", foreground_value: "#80868b", background_value: "#ffffff", mode: "light", ratio: 3.68, passes_aa: false, passes_aaa: false },
      ],
      stats: { lines: 5 },
    },
  };
}
const SUMMARY: DesignSystemSummary = {
  id: "ds1", name: "Acme", created_at: "2026-12-03T09:00:00Z", updated_at: "2026-12-03T09:00:00Z",
  counts: { stated: 7, default: 13, warnings: 2, extra_colours: 1, has_dark: false },
};
const saved = (over: Partial<DesignSystem> = {}): DesignSystem => ({
  id: "ds1", name: "Acme", source_markdown: "# Acme\nPrimary: #1a73e8", created_at: SUMMARY.created_at, updated_at: SUMMARY.updated_at, ...analysis(), ...over,
});

type Handler = (body: unknown, method: string) => unknown;
let list: DesignSystemSummary[];
function setup(extra: Record<string, Handler> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { method?: string; body?: unknown }) => {
    const key = `${opts?.method ?? "GET"} ${path}`;
    if (extra[key]) return extra[key](opts?.body, key);
    if (key === "GET /design-systems") return list;
    if (key === "GET /design-systems/ds1") return saved();
    throw new Error(`unexpected ${key}`);
  }) as never);
}
const calls = (key: string) => apiMock.mock.calls.filter(([p, o]) => `${(o as { method?: string } | undefined)?.method ?? "GET"} ${p}` === key);
const paste = async (text = "# Acme\nPrimary: #1a73e8", name = "Acme") => {
  if (name) await userEvent.type(await screen.findByLabelText("Name"), name);
  await userEvent.click(screen.getByLabelText("Design system Markdown"));
  await userEvent.paste(text);
};
const readIt = () => userEvent.click(screen.getByRole("button", { name: "Read design system" }));

beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  list = [];
});

describe("helpers", () => {
  it("allow-lists colours and font families", () => {
    expect(safeColour("#1a73e8")).toBe("#1a73e8");
    expect(safeColour("red; background:url(x)")).toBeUndefined();
    expect(safeFontFamily({ ...st("<script>"), stack: ["<script>alert(1)</script>"], generic: "evil" })).toBe("sans-serif");
    expect(safeFontFamily({ ...st("Inter"), stack: ["Inter", "x;y"], generic: "serif" })).toBe('"Inter", serif');
  });
  it("matches the server wording over 200 KB", () => {
    expect(sizeProblem("a")).toBeNull();
    expect(sizeProblem("a".repeat(205 * 1024))).toMatch(/is 205 KB; the limit is 200 KB/);
  });
});

describe("preview, keep and discard", () => {
  it("previews without storing anything, then Keep creates exactly once", async () => {
    setup({
      "POST /design-systems/preview": () => analysis(),
      "POST /design-systems": () => saved(),
    });
    renderWithProviders(<DesignSystems />);
    await paste();
    expect(screen.getByRole("button", { name: "Read design system" })).toBeEnabled();
    await readIt();
    expect(await screen.findByTestId("token-preview")).toBeInTheDocument();
    expect(screen.getByText(/Nothing is saved until you choose Keep/)).toBeInTheDocument();
    expect(calls("POST /design-systems/preview")).toHaveLength(1);
    expect(calls("POST /design-systems")).toHaveLength(0);

    await userEvent.click(screen.getByRole("button", { name: "Keep" }));
    await waitFor(() => expect(calls("POST /design-systems")).toHaveLength(1));
    expect(calls("POST /design-systems")[0][1]).toMatchObject({ body: { name: "Acme", markdown: "# Acme\nPrimary: #1a73e8" } });
    // the kept design system opens in its saved view; the unsaved paste area is cleared
    await waitFor(() => expect(screen.getByLabelText("Design system Markdown")).toHaveValue(""));
    expect(await screen.findByText("Saved: Acme")).toBeInTheDocument();
  });

  it("Discard clears the paste and stores nothing", async () => {
    setup({ "POST /design-systems/preview": () => analysis() });
    renderWithProviders(<DesignSystems />);
    await paste();
    await readIt();
    await screen.findByTestId("token-preview");
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.queryByTestId("token-preview")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Design system Markdown")).toHaveValue("");
    expect(screen.getByRole("status")).toHaveTextContent(/Nothing was saved/);
    expect(calls("POST /design-systems")).toHaveLength(0);
  });

  it("needs a name before Keep", async () => {
    setup({ "POST /design-systems/preview": () => analysis() });
    renderWithProviders(<DesignSystems />);
    await paste(undefined, "");
    await readIt();
    await screen.findByTestId("token-preview");
    expect(screen.getByRole("button", { name: "Keep" })).toBeDisabled();
    expect(screen.getByText(/Give it a name to keep it/)).toBeInTheDocument();
  });

  it("clears a stale result when the text is edited", async () => {
    setup({ "POST /design-systems/preview": () => analysis() });
    renderWithProviders(<DesignSystems />);
    await paste();
    await readIt();
    await screen.findByTestId("token-preview");
    await userEvent.type(screen.getByLabelText("Design system Markdown"), "x");
    expect(screen.queryByTestId("token-preview")).not.toBeInTheDocument();
  });

  it("shows server 413 and 422 messages plainly", async () => {
    let n = 0;
    setup({
      "POST /design-systems/preview": () => {
        throw n++ === 0
          ? new ApiError(413, "markdown_too_large", "The Markdown is 300 KB; the limit is 200 KB. Remove sections you do not need and try again.")
          : new ApiError(422, "invalid_markdown", "The text contains binary data (NUL characters).");
      },
    });
    renderWithProviders(<DesignSystems />);
    await paste();
    await readIt();
    expect(await screen.findByRole("alert")).toHaveTextContent("The Markdown is 300 KB; the limit is 200 KB.");
    await readIt();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/binary data/));
  });

  it("blocks over-size text before sending", async () => {
    setup();
    renderWithProviders(<DesignSystems />);
    await userEvent.type(await screen.findByLabelText("Name"), "Big");
    const area = screen.getByLabelText("Design system Markdown");
    // typing 200 KB is too slow; set the value directly
    const { fireEvent } = await import("@testing-library/react");
    fireEvent.change(area, { target: { value: "a".repeat(201 * 1024) } });
    expect(await screen.findByRole("alert")).toHaveTextContent(/limit is 200 KB/);
    expect(screen.getByRole("button", { name: "Read design system" })).toBeDisabled();
    expect(calls("POST /design-systems/preview")).toHaveLength(0);
  });

  it("warns before leaving with an unkept paste, and not otherwise", async () => {
    setup();
    renderWithProviders(<DesignSystems />);
    const fire = () => { const e = new Event("beforeunload", { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; };
    await screen.findByLabelText("Name");
    expect(fire()).toBe(false);
    await paste("# something", "");
    expect(fire()).toBe(true);
    await userEvent.clear(screen.getByLabelText("Design system Markdown"));
    expect(fire()).toBe(false);
  });
});

describe("token preview", () => {
  const show = async (a: Analysis) => {
    setup({ "POST /design-systems/preview": () => a });
    renderWithProviders(<DesignSystems />);
    await paste();
    await readIt();
    return screen.findByTestId("token-preview");
  };

  it("shows coverage as text and a bar, and labels stated versus default", async () => {
    const view = await show(analysis());
    expect(within(view).getByTestId("coverage-summary")).toHaveTextContent("7 stated, 13 default, 20 in total — 35% stated");
    expect(within(view).getByRole("progressbar", { name: "35% of values were stated" })).toBeInTheDocument();
    const primary = within(view).getByText("Primary").closest("li")!;
    expect(within(primary).getByText("stated")).toBeInTheDocument();
    expect(within(primary).getByText("line 7")).toBeInTheDocument();
    expect(within(primary).getByText("#1a73e8")).toBeInTheDocument();
    const secondary = within(view).getByText("Secondary").closest("li")!;
    expect(within(secondary).getByText("default")).toBeInTheDocument();
    expect(within(secondary).queryByText("stated")).not.toBeInTheDocument();
    expect(within(secondary).queryByText(/line/)).not.toBeInTheDocument();
    expect(within(view).getByText("Teal 500 (light)")).toBeInTheDocument();
    expect(within(view).getByText(/No dark colour set was stated/)).toBeInTheDocument();
  });

  it("shows a dark set when present", async () => {
    const view = await show(analysis({ colors: { light, dark: { ...light, primary: st("#60a5fa", 12) }, extra: [] } }));
    expect(within(view).getByRole("list", { name: "Dark colours" })).toBeInTheDocument();
  });

  it("sets font samples in the theme's family with a generic fallback", async () => {
    const view = await show(analysis());
    const sample = within(view).getAllByText(/The quick brown fox/)[0];
    expect(sample.style.fontFamily).toBe('Montserrat, sans-serif');
    const mono = within(view).getAllByText(/The quick brown fox/)[2];
    expect(mono.style.fontFamily).toContain("monospace");
    expect(within(view).getByText(/Converted from 2.5rem/)).toBeInTheDocument();
  });

  it("shows the contrast table with text pass and fail labels", async () => {
    const view = await show(analysis());
    const table = within(view).getByRole("table", { name: /Contrast ratio/ });
    expect(within(table).getByText("16.1:1")).toBeInTheDocument();
    expect(within(table).getAllByText("AA pass")).toHaveLength(1);
    expect(within(table).getAllByText("AA fail")).toHaveLength(1);
    expect(within(table).getAllByText("AAA fail")).toHaveLength(1);
  });

  it("lists warnings with severity text and source line", async () => {
    const view = await show(analysis({}, [
      { code: "a", severity: "warning", message: "No primary colour was stated.", line: null },
      { code: "b", severity: "info", message: "Font is a web font.", line: 23 },
    ]));
    expect(within(view).getByText("Warning:")).toBeInTheDocument();
    expect(within(view).getByText("Note:")).toBeInTheDocument();
    expect(within(view).getByText("(line 23)")).toBeInTheDocument();
  });

  it("renders hostile strings as text and never into styles", async () => {
    const bad = "<script>alert(1)</script>";
    const hostile = analysis({
      typography: {
        ...analysis().theme.typography,
        fonts: {
          heading: { ...st(bad, 2), stack: [bad], generic: "url(x)", note: `<img src=x onerror=alert(1)>` },
          body: { ...df("Arial"), stack: ["Arial"], generic: "sans-serif" },
          mono: { ...df("Courier New"), stack: ["Courier New"], generic: "monospace" },
        },
      },
      colors: { light: { ...light, primary: st("red;background:url(//evil)", 4) }, dark: null, extra: [{ name: bad, value: "#00897b", mode: "light", source: "stated", line: 1 }] },
      shadows: { sm: st("0 0 0 red; background:url(x)") },
    }, [{ code: "x", severity: "warning", message: bad, line: 1 }]);
    const view = await show(hostile);
    expect(view.querySelector("script")).toBeNull();
    expect(view.querySelector("img")).toBeNull();
    expect(within(view).getAllByText(new RegExp(bad.replace(/[()<>/]/g, "\\$&"))).length).toBeGreaterThan(0);
    expect(within(view).getByText(/<img src=x onerror=alert\(1\)>/)).toBeInTheDocument();
    const sample = within(view).getAllByText(/The quick brown fox/)[0];
    expect(sample.style.fontFamily).toBe("sans-serif");
    expect(view.innerHTML).not.toMatch(/style="[^"]*(evil|url\()/);
    expect(within(view).getByText(/not a usable colour/)).toBeInTheDocument();
  });
});

describe("saved design systems", () => {
  it("shows the empty state, and loading/error states", async () => {
    setup();
    renderWithProviders(<DesignSystems />);
    expect(await screen.findByText("No design systems kept yet")).toBeInTheDocument();
  });

  it("shows an error when the list cannot be loaded", async () => {
    setup({ "GET /design-systems": () => { throw new ApiError(500, "unavailable", "The workspace server is unavailable."); } });
    renderWithProviders(<DesignSystems />);
    expect(await screen.findByText(/workspace server is unavailable/)).toBeInTheDocument();
  });

  it("opens a saved design system and renames it", async () => {
    list = [SUMMARY];
    setup({ "PATCH /design-systems/ds1": () => saved({ name: "Acme 2" }) });
    renderWithProviders(<DesignSystems />);
    expect(await screen.findByText(/7 stated, 13 default, 2 warnings/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Open Acme/ }));
    const panel = (await screen.findByText("Saved: Acme")).closest("section")!;
    expect(await within(panel).findByTestId("token-preview")).toBeInTheDocument();
    const rename = within(panel).getByRole("button", { name: "Rename" });
    expect(rename).toBeDisabled();
    const input = within(panel).getByLabelText("Name");
    await userEvent.clear(input);
    await userEvent.type(input, "Acme 2");
    await userEvent.click(rename);
    await waitFor(() => expect(calls("PATCH /design-systems/ds1")).toHaveLength(1));
    expect(calls("PATCH /design-systems/ds1")[0][1]).toMatchObject({ body: { name: "Acme 2" } });
  });

  it("edits Markdown with a preview before saving", async () => {
    list = [SUMMARY];
    setup({ "POST /design-systems/preview": () => analysis(), "PATCH /design-systems/ds1": () => saved() });
    renderWithProviders(<DesignSystems />);
    await userEvent.click(await screen.findByRole("button", { name: /Open Acme/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Edit Markdown" }));
    const area = screen.getByLabelText("Markdown");
    expect(area).toHaveValue("# Acme\nPrimary: #1a73e8");
    await userEvent.type(area, "\nSecondary: #000000");
    await userEvent.click(screen.getByRole("button", { name: "Read changes" }));
    await screen.findAllByTestId("token-preview");
    expect(calls("PATCH /design-systems/ds1")).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(calls("PATCH /design-systems/ds1")).toHaveLength(1));
    expect(calls("PATCH /design-systems/ds1")[0][1]).toMatchObject({ body: { markdown: "# Acme\nPrimary: #1a73e8\nSecondary: #000000" } });
  });

  it("confirms before deleting, and states what happens to documents", async () => {
    list = [SUMMARY];
    setup({ "DELETE /design-systems/ds1": () => undefined });
    renderWithProviders(<DesignSystems />);
    await userEvent.click(await screen.findByRole("button", { name: /Delete Acme/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent(/frozen copy of the theme they last used/);
    expect(calls("DELETE /design-systems/ds1")).toHaveLength(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(calls("DELETE /design-systems/ds1")).toHaveLength(0);
    await userEvent.click(await screen.findByRole("button", { name: /Delete Acme/ }));
    await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete design system" }));
    await waitFor(() => expect(calls("DELETE /design-systems/ds1")).toHaveLength(1));
  });
});
