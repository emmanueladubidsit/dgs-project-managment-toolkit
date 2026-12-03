import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import {
  firstUnanswered, gainAnnouncement, levelTitle, questViews, quizSummary, saveErrorMessage, truncationNotes, withVisits, xpDisplay,
} from "./code-progress";
import type { CodeQuest, CodeQuizQuestion } from "./types";

describe("xpDisplay", () => {
  it("lays out the server's numbers without recomputing level or XP", () => {
    const x = xpDisplay({ xp: 120, level: 2, next_level_xp: 200 });
    expect(x).toMatchObject({ xp: 120, level: 2, title: "Scout", floor: 50, ceiling: 200, remaining: 80, percent: 47 });
    expect(xpDisplay({ xp: 0, level: 1, next_level_xp: 50 })).toMatchObject({ percent: 0, floor: 0, title: "Newcomer" });
  });
  it("keeps the bar within 0 to 100 and has a title for any level", () => {
    expect(xpDisplay({ xp: 9999, level: 2, next_level_xp: 200 }).percent).toBe(100);
    expect(levelTitle(99)).toBe("Maintainer");
    expect(levelTitle(0)).toBe("Newcomer");
  });
});

describe("gainAnnouncement", () => {
  it("announces gains and level-ups, and stays silent otherwise", () => {
    expect(gainAnnouncement(null, { xp: 5, level: 1 })).toBeNull();
    expect(gainAnnouncement({ xp: 5, level: 1 }, { xp: 5, level: 1 })).toBeNull();
    expect(gainAnnouncement({ xp: 5, level: 1 }, { xp: 15, level: 1 })).toBe("Gained 10 XP.");
    expect(gainAnnouncement({ xp: 45, level: 1 }, { xp: 60, level: 2 })).toMatch(/^Level up\. You are now level 2, Scout\. Gained 15 XP\.$/);
  });
});

describe("withVisits", () => {
  it("adds only new ids, keeps order and returns the same array when nothing changes", () => {
    const a = ["x"];
    expect(withVisits(a, "x")).toBe(a);
    expect(withVisits(a, "y", "y", "x", "z")).toEqual(["x", "y", "z"]);
  });
});

describe("saveErrorMessage", () => {
  it("explains network, conflict and validation failures", () => {
    expect(saveErrorMessage(new ApiError(0, "network_error", "x"))).toMatch(/visits are kept/);
    expect(saveErrorMessage(new ApiError(409, "code_map_unavailable", "x"))).toMatch(/unavailable/);
    expect(saveErrorMessage(new ApiError(422, "validation_error", "Unknown node"))).toMatch(/Unknown node/);
    expect(saveErrorMessage("weird")).toBe("Progress could not be saved.");
  });
});

describe("truncationNotes", () => {
  it("lists only what was cut", () => {
    expect(truncationNotes(null)).toEqual([]);
    expect(truncationNotes({ symbols: true, edges: true, files: false, limits: { files: 3000, symbols: 5000, edges: 15000, file_bytes: 1 } }))
      .toEqual(["Only the 5000 most-connected classes, functions and methods are shown.", "Only the 15000 most-connected links are shown."]);
  });
});

const quest: CodeQuest = { id: "q1", title: "Q", summary: "s", steps: [{ node_id: "a", instruction: "i" }, { node_id: "b", instruction: "j" }] };
const questions: CodeQuizQuestion[] = ["1", "2", "3"].map((id) => ({ id, kind: "k", prompt: id, choices: ["a", "b", "c", "d"], node_ids: [] }));

describe("questViews", () => {
  it("reads done steps and completion from the server's progress only", () => {
    expect(questViews([quest], { quest_steps: { q1: [0] }, quests_completed: [] })[0]).toMatchObject({ done: [0], total: 2, complete: false });
    expect(questViews([quest], { quest_steps: { q1: [0, 1] }, quests_completed: ["q1"] })[0].complete).toBe(true);
    expect(questViews([quest], null)[0]).toMatchObject({ done: [], complete: false });
  });
});

describe("quiz state", () => {
  it("summarises answered, correct and remaining", () => {
    const r = { "1": { choice: 0, correct: true }, "2": { choice: 1, correct: false } };
    expect(quizSummary(questions, r)).toEqual({ total: 3, answered: 2, correct: 1, remaining: 1, finished: false });
    expect(quizSummary(questions, { ...r, "3": { choice: 2, correct: true } }).finished).toBe(true);
    expect(quizSummary([], undefined).finished).toBe(false);
  });
  it("starts at the first unanswered question, or the last when all are answered", () => {
    expect(firstUnanswered(questions, { "1": { choice: 0, correct: true } })).toBe(1);
    expect(firstUnanswered(questions, undefined)).toBe(0);
    expect(firstUnanswered(questions, { "1": { choice: 0, correct: true }, "2": { choice: 0, correct: true }, "3": { choice: 0, correct: true } })).toBe(2);
  });
});
