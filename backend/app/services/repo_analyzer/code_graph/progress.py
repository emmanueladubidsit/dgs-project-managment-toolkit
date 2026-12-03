"""Explorer progress. XP and level are computed on the server from what the graph confirms, so a
client can only report which nodes it opened — it can never set XP or level itself.

XP formula (deterministic):
  +5  per distinct visited folder, file or external-package node
  +10 per distinct visited class, function or method node
  +20 per quest step whose node has been visited
  +50 per quest with every step done
  +25 per quiz question answered correctly (first answer only)
Level = 1 + floor(sqrt(xp / 50)); level n+1 starts at 50 * n^2 XP."""

from math import isqrt

XP_FOLDER_FILE, XP_SYMBOL, XP_STEP, XP_QUEST, XP_QUIZ = 5, 10, 20, 50, 25
MAX_VISITED = 20000


def level_for(xp: int) -> int:
    return 1 + isqrt(xp // 50)


def next_level_xp(level: int) -> int:
    return 50 * level * level


def quest_steps_done(quests: list[dict], visited: set[str]) -> dict[str, list[int]]:
    """Which steps of each quest are done: those whose node has been visited."""
    return {
        q["id"]: [i for i, s in enumerate(q["steps"]) if s["node_id"] in visited] for q in quests
    }


def compute(
    nodes_by_id: dict[str, dict], quests: list[dict], visited: set[str], quiz_results: dict
) -> dict:
    node_xp = sum(
        XP_SYMBOL if nodes_by_id[i]["kind"] in {"class", "function", "method"} else XP_FOLDER_FILE
        for i in visited
    )
    steps = quest_steps_done(quests, visited)
    step_xp = XP_STEP * sum(len(v) for v in steps.values())
    finished = [q["id"] for q in quests if len(steps[q["id"]]) == len(q["steps"])]
    quest_xp = XP_QUEST * len(finished)
    quiz_xp = XP_QUIZ * sum(1 for r in quiz_results.values() if r.get("correct"))
    xp = node_xp + step_xp + quest_xp + quiz_xp
    level = level_for(xp)
    return {
        "xp": xp,
        "level": level,
        "next_level_xp": next_level_xp(level),
        "quest_steps": steps,
        "quests_completed": finished,
        "breakdown": {
            "nodes": node_xp,
            "quest_steps": step_xp,
            "quests": quest_xp,
            "quiz": quiz_xp,
        },
    }
