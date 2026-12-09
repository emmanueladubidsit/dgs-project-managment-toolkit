import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SystemDesignPage from "@/app/system-design/page";
import { api } from "@/lib/api";
import type { DesignReport } from "@/lib/system-design";
import { renderWithProviders } from "@/test/utils";

vi.mock("next/navigation", () => ({ usePathname: () => "/system-design" }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), api: vi.fn() }));
vi.mock("@/components/system-design-diagram", () => ({ default: () => <div data-testid="diagram" /> }));
const apiMock = vi.mocked(api);

const finding = {
  id: "D-001", rule_id: "design.no_authentication", effect: "policy", tier: "provisional", key: "k1", severity: "medium",
  title: "No authentication found", explanation: "It may be intended.", recommendation: "State the exposure.", trade_off: "Sessions or tokens.",
  evidence: [{ path: "app/main.py", line: 4 }], confidence: "approximate",
};
const REPORT: DesignReport = {
  source: { kind: "project", id: "p1", label: "Demo" }, generated_at: "2026-12-09T10:00:00Z",
  model: { elements: [], route_count: 3, files_read: 12 },
  checklist: [
    { id: "authentication", chapter: "Authentication", title: "Who is calling", status: "missing", summary: "No authentication library or marker was found.", basis: "stated", evidence: [], findings: [finding], owner_to_state: "Who can reach this service?" },
    { id: "load_balancing", chapter: "Load balancing", title: "Traffic", status: "not_determinable", summary: "May exist in the platform.", basis: "unknown", evidence: [], findings: [], owner_to_state: "Is there a load balancer?" },
    { id: "health_checks", chapter: "Health checks", title: "Liveness", status: "present", summary: "Found: health endpoint.", basis: "stated", evidence: [{ path: "app/main.py", line: 9 }], findings: [], owner_to_state: "" },
  ],
  findings: [finding],
  trade_offs: [{ id: "async", title: "Synchronous calls or a queue", detected: "A queue is present.", reading: "Make tasks safe to run twice.", basis: "inferred", evidence: [], options: [{ name: "Queue", favours: "Absorbs bursts.", costs: "Results arrive later." }, { name: "Synchronous call", favours: "Simple.", costs: "Caller waits." }] }],
  diagram: { nodes: [{ id: "app", label: "Application", kind: "application", tier: 2, basis: "inferred" }, { id: "db", label: "PostgreSQL", kind: "data store", tier: 3, basis: "stated" }], edges: [{ source: "app", target: "db", kind: "sync", label: "reads and writes", basis: "inferred" }], note: "Drawn from what was found." },
  verdict: { verdict: "REVIEW_REQUIRED", reasons: [{ rule_id: "design.no_authentication", id: "D-001", title: "No authentication found" }], open_driving: 1, waived: 0 },
  summary: { by_status: { present: 1, partial: 0, missing: 1, not_determinable: 1 }, findings: 1 },
  constraints: { availability_target_percent: 99.9 },
  availability: { target_percent: 99.9, allowed_downtime_per_year: "8.8 hours", single_points: ["database instance"], combined_percent_in_series: 99.8, combined_downtime_per_year: "17.5 hours", note: "Illustration, not a measurement." },
  limitations: ["Static analysis only."],
};

function mockApi(report: DesignReport | Error = REPORT) {
  apiMock.mockImplementation(async (path: string) => {
    if (path === "/system-design/analyse") { if (report instanceof Error) throw report; return report; }
    if (path === "/connections") return [{ project_id: "p1", project_name: "Demo", available: true }];
    return [];
  });

}

beforeEach(() => apiMock.mockReset());

async function run(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByRole("option", { name: "Demo" });
  await user.selectOptions(screen.getByLabelText("Project to analyse"), "project:p1");
  await user.click(screen.getByRole("button", { name: /Analyse design/ }));
}

describe("system design page", () => {
  it("explains itself and is empty before an analysis", async () => {
    mockApi();
    renderWithProviders(<SystemDesignPage />);
    expect(screen.getByRole("heading", { name: "System design" })).toBeInTheDocument();
    expect(screen.getByText("No analysis yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Analyse design/ })).toBeDisabled();
  });

  it("sends the source and the typed constraints, then shows status as words and the decision finding", async () => {
    mockApi();
    const user = userEvent.setup();
    renderWithProviders(<SystemDesignPage />);
    await screen.findByRole("option", { name: "Demo" });
    await user.type(screen.getByLabelText("Availability target (%)"), "99.9");
    await user.type(screen.getByLabelText("Requests per second"), "250");
    await run(user);
    await screen.findByText("Review required.");
    expect(apiMock).toHaveBeenCalledWith("/system-design/analyse", { method: "POST", body: { source: { kind: "project", id: "p1" }, constraints: { requests_per_second: 250, availability_target_percent: 99.9 } } });
    expect(screen.getByText("Not determinable", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Missing", { selector: "span" })).toBeInTheDocument();
    expect(screen.getAllByText(/Only you can say:/)).toHaveLength(2);
    expect(screen.getByText(/needs your decision/)).toBeInTheDocument();
    expect(screen.getByText("Synchronous calls or a queue")).toBeInTheDocument();
    expect(screen.getByText(/8.8 hours/)).toBeInTheDocument();
    expect(await screen.findByTestId("diagram")).toBeInTheDocument();
    expect(screen.getByText(/There is no overall score/)).toBeInTheDocument();
  });

  it("offers the diagram as a text list", async () => {
    mockApi();
    const user = userEvent.setup();
    renderWithProviders(<SystemDesignPage />);
    await run(user);
    await user.click(await screen.findByRole("button", { name: "List" }));
    expect(screen.getByText(/Application → PostgreSQL: reads and writes, synchronous/)).toBeInTheDocument();
    expect(screen.queryByTestId("diagram")).not.toBeInTheDocument();
  });

  it("refuses a bad number before calling the server", async () => {
    mockApi();
    const user = userEvent.setup();
    renderWithProviders(<SystemDesignPage />);
    await screen.findByRole("option", { name: "Demo" });
    await user.type(screen.getByLabelText("Users"), "1.5");
    await run(user);
    await screen.findByText(/Users must be a positive number/);
    expect(screen.getAllByRole("alert").some((a) => /Users must be a positive number/.test(a.textContent ?? ""))).toBe(true);
    expect(apiMock).not.toHaveBeenCalledWith("/system-design/analyse", expect.anything());
  });

  it("shows a server error", async () => {
    mockApi(new Error("Folder not found"));
    const user = userEvent.setup();
    renderWithProviders(<SystemDesignPage />);
    await run(user);
    await waitFor(() => expect(screen.getAllByRole("alert").some((a) => /Folder not found/.test(a.textContent ?? ""))).toBe(true));
  });
});
