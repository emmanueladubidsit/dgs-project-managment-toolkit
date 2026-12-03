import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RepoAnalysisPage from "@/app/repo-analyzer/[id]/page";
import { ApiError, api } from "@/lib/api";
import type { RepoAnalysis, RepoAnalysisSummary } from "@/lib/types";
import { renderWithProviders } from "@/test/utils";
import { AnalysisHistory, NewAnalysisForm } from "./repo-analyzer";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
const apiMock = vi.mocked(api);
const created = (o: Partial<RepoAnalysis> = {}) => ({
  id: "n1", url: "", owner: "local", repo: "my-repo", commit_sha: null, status: "queued", error: null,
  created_at: "2026-12-03T09:00:00Z", finished_at: null, source_kind: "local", source_label: "my-repo",
  review_status: "pending", ai_consent: false, facts: {}, sections: {}, integration_hints: [], prompt_pack: null, ...o,
}) as RepoAnalysis;

const params = Object.assign(Promise.resolve({ id: "n1" }), { status: "fulfilled", value: { id: "n1" } });
beforeEach(() => { apiMock.mockReset(); }); // braces: a returned mock would be run as a teardown function

describe("NewAnalysisForm", () => {
  const openLocal = async () => {
    renderWithProviders(<NewAnalysisForm />);
    await userEvent.click(screen.getByRole("radio", { name: "Local folder" }));
  };
  it("has a labelled source switch in a fieldset, GitHub by default", () => {
    renderWithProviders(<NewAnalysisForm />);
    expect(screen.getByRole("group", { name: "Source" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "GitHub link" })).toBeChecked();
    expect(screen.getByLabelText("GitHub repository link")).toBeInTheDocument();
  });
  it("local mode explains the folder, and AI consent is off by default", async () => {
    await openLocal();
    expect(screen.getByLabelText("Folder path")).toBeInTheDocument();
    expect(screen.getByText(/Read in place; nothing is copied, changed or run\./)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Allow AI drafts for this run" })).not.toBeChecked();
    expect(screen.getByText(/never code — go to the configured AI service/)).toBeInTheDocument();
    expect(screen.getByText(/exports are marked Confidential/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Review folder/ })).toBeDisabled();
  });
  it("posts a local source with allow_ai false by default, and without AI shows no notice", async () => {
    apiMock.mockResolvedValue(created({ ai_notice: { allowed: false, mode: "off", host: null, remote: false, sends: null, message: "No AI is used for this run." } }));
    await openLocal();
    await userEvent.type(screen.getByLabelText("Folder path"), "/Users/me/code/my-repo");
    await userEvent.click(screen.getByRole("button", { name: /Review folder/ }));
    await waitFor(() => expect(apiMock).toHaveBeenCalledWith("/repo-analyses", { method: "POST", body: { source: "local", path: "/Users/me/code/my-repo", allow_ai: false } }));
    expect(screen.queryByRole("status", { name: "AI use for this run" })).toBeNull();
  });
  it("shows the server's ai_notice, with stronger wording for a remote host, and it can be dismissed", async () => {
    apiMock.mockResolvedValue(created({ ai_consent: true, ai_notice: { allowed: true, mode: "remote", host: "api.example.com", remote: true, sends: "names", message: "Names, signatures and docstring first lines will be sent to the remote service at api.example.com." } }));
    await openLocal();
    await userEvent.type(screen.getByLabelText("Folder path"), "/Users/me/code/my-repo");
    await userEvent.click(screen.getByRole("checkbox", { name: "Allow AI drafts for this run" }));
    await userEvent.click(screen.getByRole("button", { name: /Review folder/ }));
    const notice = await screen.findByRole("status", { name: "AI use for this run" });
    expect(notice).toHaveTextContent("sent to the remote service at api.example.com");
    expect(notice).toHaveTextContent("data leaves this computer");
    expect(apiMock).toHaveBeenCalledWith("/repo-analyses", { method: "POST", body: expect.objectContaining({ allow_ai: true }) });
    await userEvent.click(screen.getByRole("button", { name: "Dismiss the AI notice" }));
    expect(screen.queryByRole("status", { name: "AI use for this run" })).toBeNull();
  });
  it("shows a 422 path error inline and keeps the typed path", async () => {
    apiMock.mockImplementation(async () => { throw new ApiError(422, "validation_error", "That folder is not allowed: system areas are refused."); });
    await openLocal();
    await userEvent.type(screen.getByLabelText("Folder path"), "/etc");
    await userEvent.click(screen.getByRole("button", { name: /Review folder/ }));
    expect(await screen.findByText("That folder is not allowed: system areas are refused.")).toBeInTheDocument();
    expect(screen.getByLabelText("Folder path")).toHaveValue("/etc");
    expect(screen.getByLabelText("Folder path")).toHaveAttribute("aria-invalid", "true");
  });
});

describe("history list", () => {
  it("badges the source and shows the display name only, never the full path", async () => {
    const row = (o: Partial<RepoAnalysisSummary>): RepoAnalysisSummary => ({
      id: "x", url: "", owner: "o", repo: "r", commit_sha: null, status: "done", error: null, created_at: "2026-12-03T09:00:00Z",
      finished_at: null, source_kind: "github", source_label: null, review_status: "ready", ai_consent: false, ...o,
    });
    apiMock.mockResolvedValue([row({ id: "1", source_kind: "local", source_label: "my-repo", owner: "local", repo: "my-repo" }), row({ id: "2", owner: "octo", repo: "cat" })]);
    const { container } = renderWithProviders(<AnalysisHistory />);
    expect(await screen.findByRole("link", { name: "my-repo" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "octo/cat" })).toBeInTheDocument();
    expect(screen.getByText("Local")).toBeInTheDocument();
    expect(screen.getByText("GitHub")).toBeInTheDocument();
    expect(container.textContent).not.toContain("/Users");
  });
});

describe("detail page for a local analysis", () => {
  it("shows the path with a copy button, the AI notice and no Cloning step, and offers a Review tab", async () => {
    const detail = created({ status: "done", review_status: "ready", ai_consent: true, local_path: "/Users/me/code/my-repo",
      ai_notice: { allowed: true, mode: "local", host: "localhost", remote: false, sends: "names", message: "Names, signatures and docstring first lines will be sent to localhost (this computer)." } });
    apiMock.mockResolvedValue(detail);
    renderWithProviders(<RepoAnalysisPage params={params} />);
    expect(await screen.findByText("/Users/me/code/my-repo")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy the folder path" })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "AI use for this run" })).toHaveTextContent("localhost");
    expect(screen.queryByText("Fetching")).toBeNull();
    expect(screen.getByRole("tab", { name: "Review" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download review" })).toBeEnabled();
    expect(apiMock).not.toHaveBeenCalledWith("/repo-analyses/n1/review");
  });
  it("does not offer the Review tab or downloads while reviewing, and shows the Reviewing step", async () => {
    apiMock.mockResolvedValue(created({ status: "reviewing", local_path: "/Users/me/code/my-repo" }));
    renderWithProviders(<RepoAnalysisPage params={params} />);
    expect((await screen.findAllByText("Reviewing")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("tab", { name: "Review" })).toBeNull();
    expect(screen.getByRole("button", { name: "Download review" })).toBeDisabled();
  });
});
