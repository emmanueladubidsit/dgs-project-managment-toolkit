// Pure helpers for explorer progress, XP display, the quiz and plain-English messages (ADR 0014).
// The server is the only place XP, level and quest steps are computed; nothing here derives them.
import { ApiError } from "./api";
import type { CodeQuest, CodeQuizQuestion, CodeTruncation, ExplorerProgress } from "./types";

// ------------------------------------------------------------------ XP display
// Level titles are presentation only; the level number itself always comes from the server.
export const LEVEL_TITLES = ["Newcomer", "Scout", "Navigator", "Cartographer", "Architect", "Maintainer"] as const;
export const levelTitle = (level: number) => LEVEL_TITLES[Math.min(Math.max(level, 1), LEVEL_TITLES.length) - 1];

export interface XpDisplay { xp: number; level: number; title: string; floor: number; ceiling: number; percent: number; remaining: number }

/** Lays out the server's numbers for the bar. `level n` begins at 50 x (n-1)^2 XP and the server sends the next boundary. */
export function xpDisplay(p: Pick<ExplorerProgress, "xp" | "level" | "next_level_xp">): XpDisplay {
  const floor = 50 * (p.level - 1) ** 2;
  const span = Math.max(1, p.next_level_xp - floor);
  const percent = Math.min(100, Math.max(0, Math.round(((p.xp - floor) / span) * 100)));
  return { xp: p.xp, level: p.level, title: levelTitle(p.level), floor, ceiling: p.next_level_xp, percent, remaining: Math.max(0, p.next_level_xp - p.xp) };
}

/** Sentence announced when XP or the level changes; null when nothing changed. */
export function gainAnnouncement(before: Pick<ExplorerProgress, "xp" | "level"> | null, after: Pick<ExplorerProgress, "xp" | "level">): string | null {
  if (!before || after.xp <= before.xp) return null;
  const gained = after.xp - before.xp;
  return after.level > before.level
    ? `Level up. You are now level ${after.level}, ${levelTitle(after.level)}. Gained ${gained} XP.`
    : `Gained ${gained} XP.`;
}

// ------------------------------------------------------------------ visits and saving
export type SaveState = "idle" | "pending" | "saving" | "saved" | "error";

/** Adds ids to the visited list without duplicates, keeping order. Returns the same array when nothing is new. */
export function withVisits(current: readonly string[], ...ids: string[]): string[] {
  const have = new Set(current);
  const fresh = ids.filter((id) => !have.has(id));
  return fresh.length ? [...current, ...new Set(fresh)] : (current as string[]);
}

export function saveErrorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 0) return "Could not reach the workspace server. Your visits are kept on this page; retry when it is back.";
    if (e.status === 409) return "The code map is unavailable, so progress cannot be saved.";
    if (e.status === 422) return `The server did not accept the visited list: ${e.message}`;
    return e.message;
  }
  return e instanceof Error ? e.message : "Progress could not be saved.";
}

export const SAVE_TEXT: Record<SaveState, string> = {
  idle: "Progress is up to date.", pending: "Changes not saved yet.", saving: "Saving progress…", saved: "Progress saved.", error: "Progress was not saved.",
};

// ------------------------------------------------------------------ legacy / unavailable states
export const LEGACY_MESSAGE = "This analysis was created before the code map existed, so there is no map for it. Analyse the repository again to get one.";
export const UNAVAILABLE_FALLBACK = "The code map could not be built for this repository.";

export function truncationNotes(t: CodeTruncation | null | undefined): string[] {
  if (!t) return [];
  const notes: string[] = [];
  const l = t.limits;
  if (t.files) notes.push(`Only the first ${l?.files ?? "few"} source files were parsed.`);
  if (t.symbols) notes.push(`Only the ${l?.symbols ?? "most"} most-connected classes, functions and methods are shown.`);
  if (t.edges) notes.push(`Only the ${l?.edges ?? "most"} most-connected links are shown.`);
  if (t.time) notes.push("Parsing stopped at the time limit, so the map is partial.");
  if (t.walk) notes.push("The repository was too large to read fully.");
  return notes;
}

// ------------------------------------------------------------------ quests
export interface QuestView { quest: CodeQuest; done: number[]; total: number; complete: boolean }
export function questViews(quests: readonly CodeQuest[], p: Pick<ExplorerProgress, "quest_steps" | "quests_completed"> | null | undefined): QuestView[] {
  return quests.map((quest) => ({
    quest, total: quest.steps.length, done: p?.quest_steps?.[quest.id] ?? [],
    complete: !!p?.quests_completed?.includes(quest.id),
  }));
}

// ------------------------------------------------------------------ quiz
export interface QuizSummary { total: number; answered: number; correct: number; remaining: number; finished: boolean }
export function quizSummary(questions: readonly CodeQuizQuestion[], results: ExplorerProgress["quiz_results"] | undefined): QuizSummary {
  const known = questions.filter((q) => results?.[q.id]);
  const correct = known.filter((q) => results![q.id].correct).length;
  return { total: questions.length, answered: known.length, correct, remaining: questions.length - known.length, finished: questions.length > 0 && known.length === questions.length };
}
/** The question to show next: the first unanswered one, or the last when everything is answered. */
export function firstUnanswered(questions: readonly CodeQuizQuestion[], results: ExplorerProgress["quiz_results"] | undefined): number {
  const i = questions.findIndex((q) => !results?.[q.id]);
  return i === -1 ? Math.max(0, questions.length - 1) : i;
}
export function answerErrorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 404) return "That question no longer exists. Reload the page.";
    if (e.status === 409) return "The code map is unavailable, so the quiz cannot be scored.";
    return e.message;
  }
  return e instanceof Error ? e.message : "The answer could not be sent.";
}
export const CHOICE_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
