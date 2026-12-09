import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProgressSection } from "@/components/standards-progress";
import { ApiError, api } from "@/lib/api";
import type { ProgressResult } from "@/lib/standards";
import { renderWithProviders } from "@/test/utils";

vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
const apiMock = vi.mocked(api);
const SOURCE = { kind: "project" as const, id: "p1" };

const RESULT: ProgressResult = {
  source: { ...SOURCE, label: "Demo" }, folder_name: "engineering-standards", reviewed_at: "2026-12-09T10:00:00Z",
  comparison: {
    counts: { fixed: 2, still_open: 1, new: 1 },
    fixed: [{ rule_id: "operations.no_licence", path: null }, { rule_id: "operations.no_docs", path: null }],
    still_open: [{ rule_id: "quality.no_tests", path: "app/a.py" }], new: [{ rule_id: "security.shell_exec", path: "app/extra.py" }],
    shown_limit: 40, baseline_truncated: false, baseline_generated_at: "2026-12-01T10:00:00Z",
  },
  steps: [
    { number: 1, title: "Confirm the starting point", recommendation_id: null, status: "not_readable", note: "The review cannot see this step." },
    { number: 2, title: "Choose a licence", recommendation_id: "std.add_licence", status: "resolved", note: "The review no longer recommends this." },
    { number: 3, title: "Add a test baseline", recommendation_id: "std.tests_baseline", status: "open", note: "The review still recommends this." },
  ],
  kit: { files: 9, changed: ["engineering-standards/README.md"], missing: [] },
  limitations: ["A fresh read-only review was run."],
};

beforeEach(() => apiMock.mockReset());

describe("ProgressSection", () => {
  it("is disabled until the folder name is valid", () => {
    renderWithProviders(<ProgressSection source={SOURCE} folder="" problem="Enter a valid folder name above first." />);
    expect(screen.getByRole("button", { name: /Re-review against the baseline/ })).toBeDisabled();
    expect(screen.getByText("Enter a valid folder name above first.")).toBeInTheDocument();
  });

  it("shows fixed, new and still open findings and the plan steps as words", async () => {
    apiMock.mockResolvedValue(RESULT);
    const user = userEvent.setup();
    renderWithProviders(<ProgressSection source={SOURCE} folder="engineering-standards" problem={null} />);
    await user.click(screen.getByRole("button", { name: /Re-review against the baseline/ }));
    expect(await screen.findByText("2 fixed, 1 still open, 1 new.")).toBeInTheDocument();
    expect(apiMock).toHaveBeenCalledWith("/standards/progress", { method: "POST", body: { source: SOURCE, folder_name: "engineering-standards" } });
    expect(screen.getByText("security.shell_exec")).toBeInTheDocument();
    expect(screen.getByText(/Step 2: Choose a licence/)).toBeInTheDocument();
    expect(screen.getByText(/No longer recommended/)).toBeInTheDocument();
    expect(screen.getByText(/Still recommended/)).toBeInTheDocument();
    expect(screen.getByText(/Not visible to the review/)).toBeInTheDocument();
    expect(screen.getByText(/Standards files edited since they were added: 1/)).toBeInTheDocument();
  });

  it("explains a refusal in plain words", async () => {
    apiMock.mockImplementation(async (path: string) => { if (path === "/standards/progress") throw new ApiError(422, "baseline_invalid", "raw server text"); return []; });
    renderWithProviders(<ProgressSection source={SOURCE} folder="engineering-standards" problem={null} />);
    await userEvent.click(screen.getByRole("button", { name: /Re-review against the baseline/ }));
    const alert = screen.getByRole("alert");
    await waitFor(() => expect(alert).toHaveTextContent(/review-baseline.json is missing or damaged/));
    expect(alert).not.toHaveTextContent("raw server text");
  });
});
