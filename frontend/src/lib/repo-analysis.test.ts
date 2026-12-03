import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import {
  createErrorMessage, dependencyRows, filterDependencies, githubLinkProblem, pasteErrorMessage, pollInterval,
  sectionSourceLabel, shortSha, stepperSteps, visibleTreeRows,
} from "./repo-analysis";

const states = (status: string) => stepperSteps(status).map((s) => `${s.key}:${s.state}`);

describe("stepperSteps", () => {
  it("marks earlier steps complete and the current one in progress, hiding mapping when not reported", () => {
    expect(states("analysing")).toEqual(["queued:complete", "cloning:complete", "analysing:current", "drafting:upcoming", "done:upcoming"]);
  });
  it("shows the mapping step once the server reports it", () => {
    expect(states("mapping")).toContain("mapping:current");
  });
  it("marks everything complete when done", () => {
    expect(stepperSteps("done").every((s) => s.state === "complete")).toBe(true);
  });
  it("ends in a failed step on failure", () => {
    const steps = stepperSteps("failed");
    expect(steps.at(-1)).toMatchObject({ key: "failed", state: "failed" });
  });
  it("tolerates an unknown status as a single current step", () => {
    const steps = stepperSteps("reticulating");
    expect(steps.at(-1)).toMatchObject({ label: "reticulating", state: "current" });
  });
});

describe("polling", () => {
  it("polls only while the analysis is active", () => {
    expect(pollInterval("cloning")).toBe(2000);
    expect(pollInterval("mapping")).toBe(2000);
    expect(pollInterval("done")).toBe(false);
    expect(pollInterval("failed")).toBe(false);
    expect(pollInterval(undefined)).toBe(false);
  });
});

describe("githubLinkProblem (convenience only)", () => {
  it.each(["https://github.com/octocat/hello-world", "https://github.com/octocat/hello.world.git", "https://github.com/octocat/hello/"])("accepts %s", (u) => {
    expect(githubLinkProblem(u)).toBeNull();
  });
  it.each(["http://github.com/a/b", "https://gitlab.com/a/b", "https://github.com/a/b/tree/main", "https://user:pw@github.com/a/b", "github.com/a/b", "https://github.com/a"])("flags %s", (u) => {
    expect(githubLinkProblem(u)).toMatch(/public GitHub repository link/);
  });
  it("says nothing for an empty box", () => expect(githubLinkProblem("  ")).toBeNull());
});

describe("labels and messages", () => {
  it("labels each section source", () => {
    expect(sectionSourceLabel("ai_draft")).toBe("AI draft — awaiting review");
    expect(sectionSourceLabel("prompt_only")).toBe("Prompt ready — paste the answer");
    expect(sectionSourceLabel("unavailable")).toBe("Not available — AI is off");
    expect(sectionSourceLabel("mystery")).toBe("Source unknown");
  });
  it("shortens a commit SHA", () => {
    expect(shortSha("0123456789abcdef")).toBe("0123456");
    expect(shortSha(null)).toBeNull();
  });
  it("maps create errors", () => {
    expect(createErrorMessage(new ApiError(409, "analysis_running", "x"))).toMatch(/still running/);
    expect(createErrorMessage(new ApiError(403, "repo_analyzer_disabled", "x"))).toMatch(/switched off/);
    expect(createErrorMessage(new ApiError(422, "validation_error", "Bad link."))).toBe("Bad link.");
  });
  it("maps paste-back errors", () => {
    expect(pasteErrorMessage(new ApiError(409, "no_prompt_pending", "x"))).toMatch(/no longer waiting/);
    expect(pasteErrorMessage(new ApiError(422, "ai_format", "Not JSON."))).toMatch(/Not JSON\. Ask the AI to reply with only the JSON/);
    expect(pasteErrorMessage(new ApiError(500, "error", "Boom"))).toBe("Boom");
  });
});

describe("tree and dependencies", () => {
  const tree = [{ path: "src", files: 3, children: [{ path: "src/app", files: 2 }] }, { path: "docs", files: 1 }];
  it("shows children only for expanded folders", () => {
    expect(visibleTreeRows(tree, new Set()).map((r) => r.node.path)).toEqual(["src", "docs"]);
    expect(visibleTreeRows(tree, new Set(["src"])).map((r) => [r.node.path, r.depth])).toEqual([["src", 0], ["src/app", 1], ["docs", 0]]);
  });
  it("filters dependencies by name or manifest", () => {
    const rows = dependencyRows([{ path: "package.json", dependencies: [{ name: "react", version: "^19", dev: false }, { name: "vitest", version: "^4", dev: true }] }]);
    expect(filterDependencies(rows, "REA").map((r) => r.name)).toEqual(["react"]);
    expect(filterDependencies(rows, "package").length).toBe(2);
    expect(filterDependencies(rows, "").length).toBe(2);
  });
});
