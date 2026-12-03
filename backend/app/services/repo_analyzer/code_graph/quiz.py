"""Deterministic quiz built only from graph facts. Distractors come from the same graph. The
random choices are seeded from the graph itself, so the same graph gives the same quiz.
Answers stay on the server; the API reveals them only through the answer endpoint."""

import hashlib
import random
from collections import defaultdict

MIN_QUESTIONS, MAX_QUESTIONS, PER_KIND = 5, 20, 4
CHOICES = 4


def _seed(nodes: list[dict]) -> int:
    digest = hashlib.sha256("|".join(sorted(n["id"] for n in nodes)).encode()).hexdigest()
    return int(digest[:12], 16)


def _question(rng: random.Random, kind: str, prompt: str, correct: str, pool: list[str],
              explanation: str, node_ids: list[str]) -> dict | None:  # fmt: skip
    distractors = sorted({p for p in pool if p != correct})
    if len(distractors) < CHOICES - 1:
        return None
    choices = [*rng.sample(distractors, CHOICES - 1), correct]
    rng.shuffle(choices)
    return {
        "kind": kind, "prompt": prompt, "choices": choices, "answer": choices.index(correct),
        "explanation": explanation, "node_ids": node_ids,
    }  # fmt: skip


def generate_quiz(nodes: list[dict], edges: list[dict]) -> list[dict]:
    rng = random.Random(_seed(nodes))
    by_id = {n["id"]: n for n in nodes}
    files = sorted((n for n in nodes if n["kind"] == "file" and not n.get("is_test")),
                   key=lambda n: n["path"])  # fmt: skip
    file_paths = [f["path"] for f in files]
    importers: dict[str, set[str]] = defaultdict(set)
    for e in edges:
        if e["kind"] == "imports" and e["source"] in by_id and e["target"] in by_id:
            importers[e["target"]].add(e["source"])
    pools: dict[str, list[dict]] = defaultdict(list)

    # 1. Which file imports X?
    for tid in sorted(importers, key=lambda t: (-len(importers[t]), t)):
        target = by_id[tid]
        if target["kind"] not in {"file", "external"}:
            continue
        imp_ids = importers[tid]
        non = [f["path"] for f in files if f["id"] not in imp_ids and f["id"] != tid]
        correct = by_id[sorted(imp_ids)[0]]
        label = target["path"] if target["kind"] == "file" else target["name"]
        q = _question(
            rng, "imports", f"Which file imports {label}?", correct["path"], non,
            f"{correct['path']} imports {label}.", [correct["id"], tid],
        )  # fmt: skip
        if q:
            pools["imports"].append(q)

    # 2. What does class C extend?
    classes = sorted((n for n in nodes if n["kind"] == "class"), key=lambda n: n["id"])
    all_names = sorted({c["name"] for c in classes})
    for c in classes:
        for base in c.get("bases", [])[:1]:
            short = base.split(".")[-1]
            if short and short != c["name"]:
                q = _question(
                    rng, "extends", f"What does the class {c['qname']} extend?", short,
                    [n for n in all_names if n not in c["bases"]] + ["object", "Exception", "Base"],
                    f"{c['qname']} in {c['path']} is declared with {short} as a base.", [c["id"]],
                )  # fmt: skip
                if q:
                    pools["extends"].append(q)

    # 3. Which file defines Y?
    names: dict[str, list[dict]] = defaultdict(list)
    for n in nodes:
        if n["kind"] in {"class", "function"}:
            names[n["name"]].append(n)
    for name, defs in sorted(names.items()):
        if len(defs) == 1 and not defs[0]["path"].startswith(("test", "tests")) and len(name) > 3:
            d = defs[0]
            where = f"{name} is defined in {d['path']} (line {d['line_start']})."
            q = _question(
                rng, "defines", f"Which file defines {d['kind']} {name}?", d["path"],
                file_paths, where, [d["id"]],
            )  # fmt: skip
            if q:
                pools["defines"].append(q)

    # 4. Which module is most depended on?
    ranked = sorted(
        (f for f in files if len(importers.get(f["id"], ())) > 0),
        key=lambda f: (-len(importers[f["id"]]), f["path"]),
    )
    if len(ranked) >= 2 and len(importers[ranked[0]["id"]]) > len(importers[ranked[1]["id"]]):
        top = ranked[0]
        q = _question(
            rng, "most_used", "Which module is imported by the most other files?", top["path"],
            [f["path"] for f in files if f["id"] != top["id"]],
            f"{top['path']} is imported by {len(importers[top['id']])} files, more than any other.",
            [top["id"]],
        )  # fmt: skip
        if q:
            pools["most_used"].append(q)

    # 5. Which function handles route R?
    routed = [n for n in nodes if n.get("route")]
    for n in sorted(routed, key=lambda n: n["id"]):
        q = _question(
            rng, "route", f"Which function handles {n['route']}?", n["qname"],
            [m["qname"] for m in nodes if m["kind"] in {"function", "method"}][:200],
            f"{n['qname']} in {n['path']} is declared for {n['route']}.", [n["id"]],
        )  # fmt: skip
        if q:
            pools["route"].append(q)

    # 6. Which file tests F?
    tests = [e for e in edges if e["kind"] == "tests_for" and e["source"] in by_id]
    test_paths = sorted({by_id[e["source"]]["path"] for e in tests})
    for e in sorted(tests, key=lambda e: (e["target"], e["source"])):
        src, tgt = by_id[e["source"]], by_id[e["target"]]
        q = _question(
            rng, "tested_by", f"Which file tests {tgt['path']}?", src["path"],
            test_paths + [p for p in file_paths if p != tgt["path"]][:6],
            f"{src['path']} is named after {tgt['path']} and tests it.", [src["id"], tgt["id"]],
        )  # fmt: skip
        if q:
            pools["tested_by"].append(q)

    chosen: list[dict] = []
    for kind in ("imports", "extends", "defines", "most_used", "route", "tested_by"):
        pool = pools[kind]
        rng.shuffle(pool)
        chosen.extend(pool[:PER_KIND])
    rng.shuffle(chosen)
    chosen = chosen[:MAX_QUESTIONS]
    for i, q in enumerate(chosen, start=1):
        q["id"] = f"q{i}"
    return chosen
