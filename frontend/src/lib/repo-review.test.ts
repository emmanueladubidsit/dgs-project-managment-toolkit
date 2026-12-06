import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import { stepperSteps } from "./repo-analysis";
import {
  agentSetupTools, aiMethodText, CATEGORIES, CATEGORY_LABEL, countRows, downloadState, evidenceText, exportErrorMessage, exportFileName, filterFindings, NO_FILTER,
  reviewLoadProblem, severityRank,
} from "./repo-review";
import type { ReviewFinding } from "./types";

const F = (o: Partial<ReviewFinding>): ReviewFinding => ({
  id: "F-001", rule_id: "r", category: "quality", severity: "low", title: "t", explanation: "e",
  evidence: [], occurrences: 0, recommendation: "x", confidence: "confirmed", ...o,
});
const list = [
  F({ id: "F-1", severity: "low", title: "Long function", category: "quality" }),
  F({ id: "F-2", severity: "critical", title: "Secret in file", category: "security", evidence: [{ path: "src/a.py", line: 4 }] }),
  F({ id: "F-3", severity: "high", title: "Import cycle", category: "architecture", confidence: "approximate" }),
  F({ id: "F-4", severity: "weird", title: "Odd" }),
  F({ id: "F-5", severity: "high", title: "No CI", category: "operations" }),
];

describe("stepperSteps by source", () => {
  const keys = (status: string, kind: string) => stepperSteps(status, kind).map((s) => s.key);
  it("never shows Cloning for a local folder", () => {
    expect(keys("analysing", "local")).toEqual(["queued", "analysing", "drafting", "done"]);
    expect(keys("done", "local")).not.toContain("cloning");
    expect(keys("failed", "local")).not.toContain("cloning");
  });
  it("keeps Cloning for GitHub, and defaults to GitHub", () => {
    expect(keys("analysing", "github")).toContain("cloning");
    expect(stepperSteps("queued").map((s) => s.key)).toContain("cloning");
  });
  it("shows Reviewing with Mapping complete before it", () => {
    const steps = stepperSteps("reviewing", "local");
    expect(steps.map((s) => `${s.key}:${s.state}`)).toEqual(["queued:complete", "analysing:complete", "mapping:complete", "reviewing:current", "drafting:upcoming", "done:upcoming"]);
  });
  it("tolerates unknown statuses for local sources", () => {
    expect(stepperSteps("reticulating", "local").at(-1)).toMatchObject({ label: "reticulating", state: "current" });
  });
});

describe("filterFindings", () => {
  it("orders by severity, critical first, unknown last, ties keep server order", () => {
    expect(filterFindings(list, NO_FILTER).map((f) => f.id)).toEqual(["F-2", "F-3", "F-5", "F-1", "F-4"]);
    expect(severityRank("critical")).toBeLessThan(severityRank("low"));
    expect(severityRank("nonsense")).toBeGreaterThan(severityRank("low"));
  });
  it("filters by severity, category and confidence", () => {
    expect(filterFindings(list, { ...NO_FILTER, severity: "high" }).map((f) => f.id)).toEqual(["F-3", "F-5"]);
    expect(filterFindings(list, { ...NO_FILTER, category: "security" }).map((f) => f.id)).toEqual(["F-2"]);
    expect(filterFindings(list, { ...NO_FILTER, confidence: "approximate" }).map((f) => f.id)).toEqual(["F-3"]);
  });
  it("searches title, rule, id and evidence path, ignoring case", () => {
    expect(filterFindings(list, { ...NO_FILTER, query: "SRC/A.PY" }).map((f) => f.id)).toEqual(["F-2"]);
    expect(filterFindings(list, { ...NO_FILTER, query: " cycle " }).map((f) => f.id)).toEqual(["F-3"]);
    expect(filterFindings(list, { ...NO_FILTER, query: "zzz" })).toEqual([]);
  });
  it("combines filters", () => {
    expect(filterFindings(list, { ...NO_FILTER, severity: "high", category: "operations" }).map((f) => f.id)).toEqual(["F-5"]);
  });
});

describe("AI-agent setup category (ADR 0019 B)", () => {
  it("is a listed category with a plain label, filterable like the others", () => {
    expect(CATEGORIES).toContain("agent_setup");
    expect(CATEGORY_LABEL.agent_setup).toBe("AI-agent setup");
    const withAgent = [...list, F({ id: "F-6", category: "agent_setup", rule_id: "agent_setup.permission_wildcard", severity: "high" })];
    expect(filterFindings(withAgent, { ...NO_FILTER, category: "agent_setup" }).map((f) => f.id)).toEqual(["F-6"]);
    expect(countRows({ agent_setup: 2 }, CATEGORIES).find((r) => r.key === "agent_setup")?.count).toBe(2);
  });
  it("reads the detected tools and ignores a review stored before the category existed", () => {
    expect(agentSetupTools({})).toEqual([]);
    expect(agentSetupTools(undefined)).toEqual([]);
    expect(agentSetupTools({ agent_setup: { tools: "nope" } })).toEqual([]);
    const tool = { tool: "gemini", label: "Gemini CLI", scope: "instructions", scope_text: "x", files: 2, not_evaluated: 1 };
    expect(agentSetupTools({ agent_setup: { tools: [tool, null, { label: 3 }] } })).toEqual([tool]);
  });
});

describe("counts and evidence", () => {
  it("lists every key, zero when missing, and has no score", () => {
    expect(countRows({ high: 2 }, ["critical", "high"])).toEqual([{ key: "critical", count: 0 }, { key: "high", count: 2 }]);
  });
  it("formats evidence as path:line, or the path alone", () => {
    expect(evidenceText({ path: "a/b.py", line: 12 })).toBe("a/b.py:12");
    expect(evidenceText({ path: "a/b.py", line: null })).toBe("a/b.py");
  });
});

describe("downloadState", () => {
  it("is enabled only for a finished analysis with a ready review", () => {
    expect(downloadState({ status: "done", review_status: "ready" })).toEqual({ enabled: true, reason: null });
  });
  it("explains each disabled case", () => {
    expect(downloadState(undefined).enabled).toBe(false);
    expect(downloadState({ status: "reviewing", review_status: "pending" }).reason).toMatch(/finished/);
    expect(downloadState({ status: "failed", review_status: "pending" }).reason).toMatch(/failed/);
    expect(downloadState({ status: "done", review_status: "unavailable" }).reason).toMatch(/could not be completed/);
    expect(downloadState({ status: "done", review_status: "pending" }).reason).toMatch(/not ready/);
    expect(downloadState({ status: "done", review_status: "ready" }, true).enabled).toBe(false);
  });
});

describe("error mapping", () => {
  it("maps review load failures", () => {
    expect(reviewLoadProblem(new ApiError(409, "review_not_ready", "x")).kind).toBe("not_ready");
    expect(reviewLoadProblem(new ApiError(409, "review_unavailable", "It failed.")))
      .toEqual({ kind: "unavailable", message: "It failed." });
    expect(reviewLoadProblem(new ApiError(404, "not_found", "x")).kind).toBe("not_found");
    expect(reviewLoadProblem(new ApiError(500, "unavailable", "Down.")).kind).toBe("error");
    expect(reviewLoadProblem(new Error("boom")).message).toBe("boom");
  });
  it("maps export failures", () => {
    expect(exportErrorMessage(new ApiError(409, "review_not_ready", "Wait for the analysis to finish before exporting."))).toMatch(/Wait for the analysis/);
    expect(exportErrorMessage(new ApiError(409, "review_not_ready", ""))).toMatch(/not ready/);
    expect(exportErrorMessage(new ApiError(404, "not_found", "x"))).toMatch(/no longer exists/);
    expect(exportErrorMessage(new ApiError(422, "validation_error", "x"))).toMatch(/not supported/);
    expect(exportErrorMessage(new ApiError(500, "export_failed", "The review document could not be generated."))).toBe("The review document could not be generated.");
  });
});

describe("exportFileName", () => {
  it("uses the server's name, else the label, and never a path", () => {
    expect(exportFileName('attachment; filename="my-repo-repository-review.docx"', "x", "docx")).toBe("my-repo-repository-review.docx");
    expect(exportFileName(null, "my-repo", "pptx")).toBe("my-repo-repository-review.pptx");
    expect(exportFileName(null, null, "pdf")).toBe("repository-repository-review.pdf");
    expect(exportFileName('attachment; filename="../../etc/passwd"', null, "md")).not.toMatch(/[\\/]/);
  });
});

describe("aiMethodText", () => {
  it("says honestly whether AI was used", () => {
    expect(aiMethodText({ ai_allowed: false, ai_mode: "off", ai_host: null, source_kind: "local" })).toMatch(/No AI was used/);
    expect(aiMethodText({ ai_allowed: true, ai_mode: "remote", ai_host: "api.example.com", source_kind: "local" })).toMatch(/remote service \(api.example.com\)/);
    expect(aiMethodText({ ai_allowed: true, ai_mode: "disabled", ai_host: null, source_kind: "local" })).toMatch(/no AI was used/);
  });
});
