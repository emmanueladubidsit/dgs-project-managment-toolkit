import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { RepoAnalysis } from "@/lib/types";
import { renderWithProviders } from "@/test/utils";
import { StatusStepper } from "./repo-analyzer";
import { AiSection, FolderTree, PromptPack, ReportTab } from "./repo-report";

const pasteMutate = vi.fn();
vi.mock("@/lib/queries-library", async (orig) => ({
  ...(await orig<typeof import("@/lib/queries-library")>()),
  usePasteRepoAnswer: () => ({ mutate: pasteMutate, isPending: false }),
}));
afterEach(() => pasteMutate.mockReset());

const base: RepoAnalysis = {
  id: "a1", url: "https://github.com/o/r", owner: "o", repo: "r", commit_sha: "0123456789", status: "done", error: null, source_kind: "github", source_label: null, review_status: "ready", ai_consent: false,
  created_at: "2026-12-03T09:00:00Z", finished_at: "2026-12-03T09:01:00Z",
  facts: {
    totals: { files: 3, bytes: 1200 }, truncated: { reason: "files", note: "Only part was examined." },
    tree: { folders: [{ path: "<img src=x onerror=alert(1)>", files: 2, children: [{ path: "<img src=x onerror=alert(1)>/inner", files: 1 }] }], root_files: ["README.md"] },
    languages: [{ language: "Python", files: 2, bytes: 900, share_percent: 75 }],
    manifests: [{ path: "package.json", type: "npm", dependencies: [{ name: "react", version: "^19", dev: false }, { name: "vitest", version: "^4", dev: true }] }],
    frameworks: ["React"], tools: [], ci: [], entry_points: ["main.py"], licence: null,
  },
  sections: {
    problem_statement: { text: "<b>Solves things</b>", source: "ai_draft" },
    architecture_high_level: { text: "Copy the prompt…", source: "prompt_only" },
    architecture_technical: { text: "The AI assistant is turned off.", source: "unavailable" },
    adoption_integration: { text: "x", source: "unavailable" },
  },
  integration_hints: [{ source: "rule", rule: "no_licence", evidence: "no licence file found", hint: "Confirm the terms." }],
  prompt_pack: null,
};

describe("StatusStepper", () => {
  it("announces the status politely and shows the safe error on failure", () => {
    renderWithProviders(<StatusStepper status="failed" error="The repository could not be fetched." />);
    expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
    expect(screen.getByRole("alert")).toHaveTextContent("The repository could not be fetched.");
  });
  it("copes with a status it does not know", () => {
    renderWithProviders(<StatusStepper status="reticulating" />);
    expect(screen.getByRole("status")).toHaveTextContent("Status: reticulating");
  });
});

describe("AiSection", () => {
  it("labels each source and links to AI settings when AI is off", () => {
    renderWithProviders(<><AiSection title="A" section={base.sections.problem_statement} /><AiSection title="B" section={base.sections.architecture_high_level} /><AiSection title="C" section={base.sections.architecture_technical} /></>);
    expect(screen.getByText("AI draft — awaiting review")).toBeInTheDocument();
    expect(screen.getByText("Prompt ready — paste the answer")).toBeInTheDocument();
    expect(screen.getByText("Not available — AI is off")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /AI assistant/ })).toHaveAttribute("href", "/admin");
  });
  it("never renders AI text as HTML", () => {
    const { container } = renderWithProviders(<AiSection title="A" section={base.sections.problem_statement} />);
    expect(container.querySelector("b")).toBeNull();
    expect(container).toHaveTextContent("<b>Solves things</b>");
  });
});

describe("FolderTree", () => {
  it("is keyboard operable and renders names as text, not markup", async () => {
    const { container } = renderWithProviders(<FolderTree folders={base.facts.tree!.folders} rootFiles={[]} />);
    expect(container.querySelector("img")).toBeNull();
    const item = screen.getByRole("treeitem");
    expect(item).toHaveAttribute("aria-expanded", "false");
    item.focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getAllByRole("treeitem")).toHaveLength(2);
    expect(screen.getAllByRole("treeitem")[0]).toHaveAttribute("aria-expanded", "true");
    await userEvent.keyboard("{ArrowDown}");
    expect(screen.getAllByRole("treeitem")[1]).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getAllByRole("treeitem")[0]).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getAllByRole("treeitem")).toHaveLength(1);
  });
});

describe("ReportTab", () => {
  it("shows truncation, rule-based hints and a searchable dependency table", async () => {
    renderWithProviders(<ReportTab analysis={base} />);
    expect(screen.getByText(/Partial analysis: Only part was examined/)).toBeInTheDocument();
    expect(screen.getByText("Rule-based")).toBeInTheDocument();
    expect(screen.getByText("Confirm the terms.")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Search dependencies"), "vite");
    expect(screen.getByText("Showing 1 of 2 dependencies")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Languages by share of file size" })).toBeInTheDocument();
  });
});

describe("PromptPack", () => {
  const withPack = { ...base, prompt_pack: { system: "s", user: "u", prompt: "THE PROMPT", expected_format: "A JSON object." } };
  it("shows the stored prompt and posts the pasted answer", async () => {
    renderWithProviders(<PromptPack analysis={withPack} />);
    expect(screen.getByLabelText("Prompt to copy")).toHaveValue("THE PROMPT");
    expect(screen.getByRole("button", { name: "Use this answer" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Paste the AI answer"), "ok");
    await userEvent.click(screen.getByRole("button", { name: "Use this answer" }));
    expect(pasteMutate).toHaveBeenCalledWith("ok", expect.any(Object));
  });
  it("explains a malformed answer (422 ai_format)", async () => {
    pasteMutate.mockImplementation((_v, o) => o.onError(new ApiError(422, "ai_format", "The answer was not valid JSON.")));
    renderWithProviders(<PromptPack analysis={withPack} />);
    await userEvent.type(screen.getByLabelText("Paste the AI answer"), "nope");
    await userEvent.click(screen.getByRole("button", { name: "Use this answer" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/not valid JSON\. Ask the AI to reply with only the JSON/));
  });
  it("explains a 409 conflict", async () => {
    pasteMutate.mockImplementation((_v, o) => o.onError(new ApiError(409, "no_prompt_pending", "x")));
    renderWithProviders(<PromptPack analysis={withPack} />);
    await userEvent.type(screen.getByLabelText("Paste the AI answer"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Use this answer" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/no longer waiting/));
  });
});
