import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { imageProblem, type ImagePromptStatus } from "@/lib/image-prompt";
import { renderWithProviders } from "@/test/utils";
import { ImagePrompt } from "./image-prompt";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);

const TEMPLATES = [{ id: "summarise", name: "Summarise", description: "Short summary." }, { id: "explain", name: "Explain", description: "Explain it." }];
const local: ImagePromptStatus = { local_ocr: true, ai_vision: { available: false, reason: "AI is turned off.", service_label: null, locality: "none" } };
const remote: ImagePromptStatus = { local_ocr: true, ai_vision: { available: true, reason: null, service_label: "Acme AI", locality: "remote" } };
const loop: ImagePromptStatus = { local_ocr: true, ai_vision: { available: true, reason: null, service_label: "Ollama", locality: "loopback" } };
const EXTRACT = {
  engine: "local", text: "Hello\npassword=SECRETVALUE", width: 10, height: 10, description: null, warnings: ["Image was reduced in size."],
  lines: [{ text: "Hello", confidence: 0.99 }, { text: "blurry <b>x</b>", confidence: 0.4 }], secret_hits: [{ line: 2, type: "Password assignment" }],
};

type Handler = (body: unknown, path: string) => unknown;
function setup(status: ImagePromptStatus, extra: Record<string, Handler> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { body?: unknown }) => {
    if (extra[path]) return extra[path](opts?.body, path);
    if (path === "/image-prompt/status") return status;
    if (path === "/image-prompt/templates") return TEMPLATES;
    if (path === "/image-prompt/extract") return EXTRACT;
    if (path === "/image-prompt/build") return { prompt: "BUILT PROMPT", secret_hits: [] };
    throw new Error(`unexpected ${path}`);
  }) as never);
}
const png = (o: Partial<{ name: string; type: string; size: number }> = {}) => {
  const f = new File(["x"], o.name ?? "shot.png", { type: o.type ?? "image/png" });
  if (o.size !== undefined) Object.defineProperty(f, "size", { value: o.size });
  return f;
};
const pick = async (f: File) => { await userEvent.upload(await screen.findByTestId("file-input"), f, { applyAccept: false }); };

beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  if (!URL.createObjectURL) { URL.createObjectURL = () => "blob:x"; URL.revokeObjectURL = () => {}; }
});
afterEach(() => vi.unstubAllGlobals());

describe("imageProblem", () => {
  it("explains each refusal in plain language", () => {
    expect(imageProblem({ name: "a", size: 0, type: "image/png" })).toMatch(/empty/);
    expect(imageProblem({ name: "a", size: 11 * 1024 * 1024, type: "image/png" })).toMatch(/limit is 10 MB/);
    expect(imageProblem({ name: "a.pdf", size: 5, type: "application/pdf" })).toMatch(/PNG, JPEG, WebP, GIF or BMP/);
    expect(imageProblem({ name: "a.png", size: 5, type: "image/png" })).toBeNull();
  });
});

describe("ImagePrompt validation and engine gating", () => {
  it("shows a message for a bad file and keeps Extract disabled", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await pick(png({ name: "doc.pdf", type: "application/pdf" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/not a supported image/);
    expect(screen.getByRole("button", { name: /Extract text/ })).toBeDisabled();
  });
  it("shows name and size for a good file", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    expect(await screen.findByText("shot.png")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Extract text/ })).toBeEnabled();
  });
  it("disables AI vision with the returned reason", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    const radio = await screen.findByRole("radio", { name: /AI vision/ });
    expect(radio).toBeDisabled();
    expect(screen.getByText(/AI is turned off\./)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Local OCR/ })).toBeChecked();
  });
  it("requires the remote confirmation before Extract is enabled", async () => {
    setup(remote);
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(await screen.findByRole("radio", { name: /AI vision/ }));
    const extract = screen.getByRole("button", { name: /Extract text/ });
    expect(extract).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", { name: /This image will be sent to Acme AI/ }));
    expect(extract).toBeEnabled();
    expect(screen.getByRole("checkbox", { name: /Add a description/ })).toBeInTheDocument();
  });
  it("needs no tick for a loopback service", async () => {
    setup(loop);
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(await screen.findByRole("radio", { name: /AI vision/ }));
    expect(screen.queryByRole("checkbox", { name: /will be sent/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Extract text/ })).toBeEnabled();
  });
});

describe("extract, build and copy", () => {
  it("runs the whole flow, warns about secrets without values, and copies", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    setup(local);
    const { container } = renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(screen.getByRole("button", { name: /Extract text/ }));
    const warning = await screen.findByText(/may contain secrets/);
    const alert = warning.closest("[role=alert]")!;
    expect(alert).toHaveTextContent("Line 2: Password assignment");
    expect(alert).not.toHaveTextContent("SECRETVALUE");
    expect(screen.getByText("Note: Image was reduced in size.")).toBeInTheDocument();
    await userEvent.click(screen.getByText(/Line-by-line confidence/));
    expect(screen.getByText("Check this line")).toBeInTheDocument();
    expect(container.querySelector("li b")).toBeNull(); // OCR text is text, not HTML
    await userEvent.type(screen.getByLabelText("Your thoughts"), "Be brief");
    await userEvent.click(screen.getByRole("button", { name: "Build prompt" }));
    const buildCall = apiMock.mock.calls.find((c) => c[0] === "/image-prompt/build")!;
    expect(buildCall[1]).toMatchObject({ method: "POST", body: { template_id: "summarise", thoughts: "Be brief", attach_reminder: true } });
    expect(await screen.findByLabelText(/Prompt \(you can edit it\)/)).toHaveValue("BUILT PROMPT");
    await userEvent.click(screen.getByRole("button", { name: /Copy prompt/ }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("BUILT PROMPT"));
    expect(await screen.findByText("Prompt copied to the clipboard.")).toBeInTheDocument();
  });
  it("sends the upload as multipart form data", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(screen.getByRole("button", { name: /Extract text/ }));
    await screen.findByLabelText(/Extracted text/);
    const body = apiMock.mock.calls.find((c) => c[0] === "/image-prompt/extract")![1]!.body as FormData;
    expect(body).toBeInstanceOf(FormData);
    expect(body.get("engine")).toBe("local");
    expect(body.get("confirm_remote")).toBe("false");
    expect(body.get("file")).toBeInstanceOf(File);
  });
});

describe("refine", () => {
  async function toPrompt() {
    setup(local, { "/image-prompt/refine": () => ({ prompt: "REFINED", label: "AI draft — awaiting review" }) });
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(screen.getByRole("button", { name: /Extract text/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Build prompt" }));
    await screen.findByLabelText(/Prompt \(you can edit it\)/);
    await userEvent.click(screen.getByRole("button", { name: /Refine with AI/ }));
    await screen.findByText("AI draft — awaiting review");
  }
  it("replaces the prompt only when accepted", async () => {
    await toPrompt();
    expect(screen.getByLabelText(/Prompt \(you can edit it\)/)).toHaveValue("BUILT PROMPT");
    await userEvent.click(screen.getByRole("button", { name: "Use this" }));
    expect(screen.getByLabelText(/Prompt \(you can edit it\)/)).toHaveValue("REFINED");
  });
  it("keeps the prompt when discarded", async () => {
    await toPrompt();
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.queryByText("AI draft — awaiting review")).toBeNull();
    expect(screen.getByLabelText(/Prompt \(you can edit it\)/)).toHaveValue("BUILT PROMPT");
  });
});

describe("paste and leaving", () => {
  it("takes an image from the clipboard anywhere on the page", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await screen.findByRole("radio", { name: /Local OCR/ });
    const file = png({ name: "clip.png" });
    const event = new Event("paste", { bubbles: true, cancelable: true }) as Event & { clipboardData: unknown };
    event.clipboardData = { files: [file], items: [] };
    document.body.dispatchEvent(event);
    expect(await screen.findByText("clip.png")).toBeInTheDocument();
    expect(event.defaultPrevented).toBe(true);
  });
  it("ignores plain-text pastes", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await screen.findByRole("radio", { name: /Local OCR/ });
    const event = new Event("paste", { bubbles: true, cancelable: true }) as Event & { clipboardData: unknown };
    event.clipboardData = { files: [], items: [{ kind: "string", type: "text/plain" }] };
    document.body.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(false);
  });
  it("warns before leaving once there is text", async () => {
    setup(local);
    renderWithProviders(<ImagePrompt />);
    await pick(png());
    await userEvent.click(screen.getByRole("button", { name: /Extract text/ }));
    await screen.findByLabelText(/Extracted text/);
    const e = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
  });
});
