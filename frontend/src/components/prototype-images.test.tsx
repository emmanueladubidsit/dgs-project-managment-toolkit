import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import type { Issue, Spec } from "@/lib/design-document";
import { REGISTRY, SPEC } from "@/test/prototype-fixtures";
import { renderWithProviders } from "@/test/utils";
import { PrototypeEditor, type EditorInit } from "./prototype-editor";
import { Prototypes } from "./prototypes";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
const apiMock = vi.mocked(api);

const IMG = { id: "11111111-1111-4111-8111-111111111111", name: "logo.png", mime: "image/png", width: 640, height: 480, bytes: 20480 };
const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v));
const withImage = (props: Record<string, unknown> = {}): Spec => {
  const s = clone(SPEC);
  s.screens[0].root.children!.push({ id: "pic", type: "image", props });
  return s;
};
const IMAGE_PATH = "screens[0].root.children[9]"; // the image is the tenth child of the first screen

type Handler = (body: unknown) => unknown;
let validateIssues: Issue[];
function setup(extra: Record<string, Handler> = {}) {
  apiMock.mockImplementation((async (path: string, opts?: { method?: string; body?: unknown }) => {
    const key = `${opts?.method ?? "GET"} ${path}`;
    if (extra[key]) return extra[key](opts?.body);
    if (key === "GET /design-systems") return [];
    if (key === "GET /design-ai/status") return { available: false, mode: "off", reason: "off", service_label: null, locality: "none" };
    if (key === "POST /design-documents/validate") return { ok: validateIssues.length === 0, errors: validateIssues };
    if (key === "POST /design-documents/preview") return { html: "<p>x</p>", warnings: [] };
    if (key === `GET /design-images/${IMG.id}`) return IMG;
    throw new Error(`unexpected ${key}`);
  }) as never);
}
const calls = (key: string) => apiMock.mock.calls.filter(([p, o]) => `${(o as { method?: string } | undefined)?.method ?? "GET"} ${p}` === key);

function openEditor(spec: Spec, over: Partial<EditorInit> = {}) {
  const init: EditorInit = { id: null, name: "Pictures", spec, designSystemId: null, designSystemName: null, detached: false, origin: "blank", ...over };
  return renderWithProviders(<PrototypeEditor registry={REGISTRY} init={init} onClose={() => {}} />);
}
const selectPic = async () => userEvent.click(within(screen.getByRole("treeitem", { name: /^Image/ })).getAllByText(/./)[0]);
const fileInput = () => screen.getByLabelText("Image: file") as HTMLInputElement;
const pick = (file: File) => fireEvent.change(fileInput(), { target: { files: [file] } }); // bypasses the accept filter on purpose
const png = (name = "logo.png", size = 100) => new File([new Uint8Array(size)], name, { type: "image/png" });

beforeEach(() => {
  apiMock.mockReset(); // braces: a returned mock would be run as a teardown function
  validateIssues = [];
});

describe("image property", () => {
  it("uploads as multipart, shows the thumbnail, size and details, and sets the image id", async () => {
    setup({ "POST /design-images": () => IMG });
    openEditor(withImage());
    await selectPic();
    expect(screen.getByRole("button", { name: /Choose a picture/ })).toBeInTheDocument();
    pick(png());
    expect(await screen.findByText(/640 × 480 pixels, 20 KB/)).toBeInTheDocument();
    const [, opts] = calls("POST /design-images")[0];
    const body = (opts as { body: FormData }).body;
    expect(body).toBeInstanceOf(FormData);
    expect((body.get("file") as File).name).toBe("logo.png");
    const img = screen.getByRole("img", { name: "Selected picture" });
    expect(img).toHaveAttribute("src", `/api/design-images/${IMG.id}/raw`);
    expect(screen.getByRole("button", { name: "Replace" })).toBeInTheDocument();
    // the id is in the spec JSON, so it is saved with the prototype
    await userEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expect((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value).toContain(`"image_id": "${IMG.id}"`);
  });

  it("uses the alt text from the form for the thumbnail, and an empty alt when decorative", async () => {
    setup();
    openEditor(withImage({ image_id: IMG.id, alt: "Company logo" }));
    await selectPic();
    expect(await screen.findByRole("img", { name: "Company logo" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("switch", { name: "Decorative (no alt text needed)" }));
    expect(document.querySelector('img[src$="/raw"]')).toHaveAttribute("alt", "");
  });

  it("checks type and size in the browser before uploading", async () => {
    setup({ "POST /design-images": () => IMG });
    openEditor(withImage());
    await selectPic();
    pick(new File(["x"], "notes.pdf", { type: "application/pdf" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/PNG, JPEG, WebP, GIF or BMP/);
    pick(png("big.png", 10 * 1024 * 1024 + 1));
    expect(await screen.findByRole("alert")).toHaveTextContent(/The most allowed is 10 MB/);
    expect(calls("POST /design-images")).toHaveLength(0);
  });

  it.each([
    [415, "unsupported_image_type", /not a picture this tool can use/],
    [413, "image_too_large", /too large.*10 MB.*2 MB/],
    [400, "unreadable_image", /could not be read as a picture/],
    [400, "invalid_image", /empty or is not a picture/],
  ])("explains upload error %i %s in plain words", async (status, code, text) => {
    setup({ "POST /design-images": () => { throw new ApiError(status, code, "raw server text"); } });
    openEditor(withImage());
    await selectPic();
    pick(png());
    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(screen.getByRole("button", { name: /Choose a picture/ })).toBeInTheDocument(); // nothing was attached
  });

  it("accepts a dropped file", async () => {
    setup({ "POST /design-images": () => IMG });
    openEditor(withImage());
    await selectPic();
    const zone = screen.getByRole("button", { name: /Choose a picture/ }).closest("div")!;
    fireEvent.drop(zone, { dataTransfer: { files: [png()] } });
    expect(await screen.findByText(/640 × 480 pixels/)).toBeInTheDocument();
  });

  it("asks for alt text unless decorative, and shows the validator's alt error on the field", async () => {
    validateIssues = [{ path: `${IMAGE_PATH}.props.alt`, message: "Alt text is required unless the image is decorative." }];
    setup();
    openEditor(withImage({ image_id: IMG.id }));
    await selectPic();
    expect(screen.getByRole("note")).toHaveTextContent(/Describe what the picture shows in “Alt text”/);
    expect((await screen.findAllByText(/Alt text is required unless the image is decorative/)).length).toBeGreaterThan(0);
    await userEvent.type(screen.getByLabelText("Alt text"), "A logo");
    await waitFor(() => expect(screen.queryByRole("note")).toBeNull());
  });

  it("offers fit, width and caption from the registry", async () => {
    setup();
    openEditor(withImage({ image_id: IMG.id, alt: "x" }));
    await selectPic();
    for (const l of ["Fit", "Width", "Caption"]) expect(screen.getByLabelText(l)).toBeInTheDocument();
  });

  it("Remove only detaches the picture; deleting the file is a separate, explicit step", async () => {
    setup({ [`DELETE /design-images/${IMG.id}`]: () => undefined });
    openEditor(withImage({ image_id: IMG.id, alt: "Logo" }));
    await selectPic();
    await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
    expect(calls(`DELETE /design-images/${IMG.id}`)).toHaveLength(0);
    expect(screen.getByRole("button", { name: /Choose a picture/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Delete the picture file/ }));
    await waitFor(() => expect(calls(`DELETE /design-images/${IMG.id}`)).toHaveLength(1));
    expect(await screen.findByText("The picture file was deleted.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expect((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value).not.toContain("image_id");
  });

  it("explains a 409 image_in_use when deleting a picture the saved prototype still uses", async () => {
    setup({ [`DELETE /design-images/${IMG.id}`]: () => { throw new ApiError(409, "image_in_use", "This image is used in a document."); } });
    openEditor(withImage({ image_id: IMG.id, alt: "Logo" }));
    await selectPic();
    await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
    await userEvent.click(screen.getByRole("button", { name: /Delete the picture file/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/still used by the saved version.*Save your changes first/);
  });

  it("Replace uploads another picture and offers to delete the old file", async () => {
    const NEXT = { ...IMG, id: "22222222-2222-4222-8222-222222222222", name: "b.png" };
    setup({ "POST /design-images": () => NEXT, [`GET /design-images/${NEXT.id}`]: () => NEXT });
    openEditor(withImage({ image_id: IMG.id, alt: "Logo" }));
    await selectPic();
    await screen.findByText(/640 × 480/);
    pick(png("b.png"));
    await waitFor(() => expect(screen.getByRole("img", { name: "Logo" })).toHaveAttribute("src", `/api/design-images/${NEXT.id}/raw`));
    expect(screen.getByRole("button", { name: /Delete the picture file/ })).toBeInTheDocument();
  });
});

describe("saving pictures", () => {
  it("shows unknown_image at the image component", async () => {
    setup({
      "POST /design-documents": () => { throw new ApiError(422, "unknown_image", "A picture in the page no longer exists.", [{ path: `${IMAGE_PATH}.props.image_id`, message: "This picture does not exist. Choose it again." }]); },
    });
    openEditor(withImage({ image_id: IMG.id, alt: "Logo" }));
    await userEvent.click(screen.getByRole("button", { name: /Keep/ }));
    await selectPic();
    await screen.findAllByText(/This picture does not exist/);
    const field = within(document.querySelector('[data-prop="image_id"]') as HTMLElement);
    expect(field.getByText(/This picture does not exist. Choose it again./)).toBeInTheDocument();
  });

  it("states a document-wide picture limit", async () => {
    setup({ "POST /design-documents": () => { throw new ApiError(413, "document_images_too_large", "The pictures in this document are too large."); } });
    openEditor(withImage({ image_id: IMG.id, alt: "Logo" }));
    await userEvent.click(screen.getByRole("button", { name: /Keep/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at most 8 MB/);
  });
});

describe("tidy unused pictures", () => {
  const startView = () => {
    apiMock.mockImplementation((async (path: string, opts?: { method?: string }) => {
      const key = `${opts?.method ?? "GET"} ${path}`;
      if (key === "GET /design-components") return REGISTRY;
      if (key === "GET /design-starters") return [];
      if (key === "GET /design-documents") return [];
      if (key === "GET /design-systems") return [];
      if (key === "POST /design-images/purge") return { purged: 3, freed_bytes: 2_621_440 };
      throw new Error(`unexpected ${key}`);
    }) as never);
  };
  it("reports what was removed in plain words", async () => {
    startView();
    renderWithProviders(<Prototypes />);
    await userEvent.click(await screen.findByRole("button", { name: "Tidy unused pictures" }));
    expect(await screen.findByText("Removed 3 unused pictures and freed 2.5 MB.")).toBeInTheDocument();
  });
  it("says so when there is nothing to remove", async () => {
    startView();
    apiMock.mockImplementationOnce((async () => REGISTRY) as never);
    renderWithProviders(<Prototypes />);
    await screen.findByRole("button", { name: "Tidy unused pictures" });
    const orig = apiMock.getMockImplementation()!;
    apiMock.mockImplementation(((path: string, opts?: { method?: string }) => path === "/design-images/purge" ? Promise.resolve({ purged: 0, freed_bytes: 0 }) : orig(path, opts as never)) as never);
    await userEvent.click(screen.getByRole("button", { name: "Tidy unused pictures" }));
    expect(await screen.findByText(/Nothing to tidy/)).toBeInTheDocument();
  });
});

describe("document settings for Word", () => {
  it("shows page size, orientation and margins with the Word-only note, and stores a choice", async () => {
    setup();
    openEditor(withImage());
    await userEvent.click(screen.getByRole("tab", { name: "Document" }));
    expect(screen.getByRole("note")).toHaveTextContent(/apply to the Word download only/);
    expect(screen.getByLabelText("Word page size")).toHaveValue("A4");
    expect(screen.getByLabelText("Word page orientation")).toHaveValue("portrait");
    expect(screen.getByLabelText("Word page margins")).toHaveValue("normal");
    await userEvent.selectOptions(screen.getByLabelText("Word page size"), "Letter");
    await userEvent.selectOptions(screen.getByLabelText("Word page orientation"), "landscape");
    await userEvent.selectOptions(screen.getByLabelText("Word page margins"), "wide");
    await userEvent.click(screen.getByRole("tab", { name: "JSON" }));
    const json = JSON.parse((screen.getByRole("textbox", { name: /Page spec/ }) as HTMLTextAreaElement).value) as Spec;
    expect(json.settings).toMatchObject({ page_size: "Letter", orientation: "landscape", margins: "wide" });
  });
});
