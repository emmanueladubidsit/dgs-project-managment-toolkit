"""AI layout draft and revision (ADR 0017 section 5, slice 2c).

Flow: build a small prompt (``ai_prompts``) -> ``complete()`` (Off / Connected / Copy and paste, the
same provider layer as every other AI feature; it writes the audit row with sizes only, never
content) -> parse the first JSON object from the reply -> validate the page spec **strictly** with
the real validator -> return it labelled 'AI draft — awaiting review'.

An invalid reply is refused with the validator's paths (422 ``ai_invalid_spec``). It is never
repaired, never stored and never partly accepted. Nothing here writes to the workspace: the owner
chooses Keep or Discard in the editor, exactly as for a spec they wrote themselves."""

import json
import re

from sqlalchemy.orm import Session

from app.errors import AppError
from app.services.ai.locality import endpoint_host, is_local_endpoint
from app.services.ai.provider import PRESETS, AIError, ManualRequired, complete, load_config
from app.services.design_document import ai_prompts as P
from app.services.design_document.inline import unsafe_text
from app.services.design_document.spec import MAX_SPEC_BYTES, is_too_large, normalise, validate_spec

MAX_ASSUMPTIONS = 100
MAX_NOTE = 300
MAX_DESCRIPTIONS = 20
_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE = re.compile(r"```[A-Za-z0-9_-]*")
_ID_OK = re.compile(r"^[a-z0-9_-]{1,40}$")


# Groq's JSON mode made live drafts worse (a bracket slip becomes a hard 400 and the fallback spends the
# minute's token budget), so drafts do not ask for it. The provider still supports it.
JSON_MODE = False


# ---------------------------------------------------------------- which service, and where it is
def service_info(db: Session) -> dict:
    """Name the service and say whether it is on this computer, so the interface can show it
    *before* anything is sent. This feature sends text only (no image), so there is no confirm
    flag beyond the existing AI behaviour; a remote service is simply named."""
    cfg = load_config(db)
    if cfg.provider == "disabled":
        return {
            "available": False, "mode": "off", "locality": "none", "service_label": None,
            "reason": "The AI assistant is turned off. Choose a provider in Administration.",
        }  # fmt: skip
    if cfg.provider == "manual":
        return {
            "available": True, "mode": "manual", "locality": "manual", "reason": None,
            "service_label": "Copy and paste (a chat tool you choose; nothing is sent from here)",
        }  # fmt: skip
    host = endpoint_host(cfg.base_url)
    if not host or not cfg.model:
        return {
            "available": False, "mode": "connected", "locality": "none", "service_label": None,
            "reason": "Set the AI service address and model in Administration.",
        }  # fmt: skip
    name = PRESETS.get(cfg.preset, {}).get("label")
    label = f"{cfg.model} at {host}" + (f" ({name})" if name and cfg.preset != "custom" else "")
    return {
        "available": True, "mode": "connected", "reason": None, "service_label": label,
        "locality": "loopback" if is_local_endpoint(cfg.base_url) else "remote",
    }  # fmt: skip


def _label_fields(info: dict) -> dict:
    return {"service_label": info["service_label"], "locality": info["locality"]}


# ---------------------------------------------------------------- parsing the reply
def extract_object(text: str) -> dict | None:
    """The first JSON object in the reply that looks like our answer (has ``spec`` or ``screens``).
    Tolerates a code fence, thinking text and prose around the JSON; never repairs broken JSON."""
    cleaned = _FENCE.sub("", _THINK.sub("", text or ""))
    decoder = json.JSONDecoder()
    found: list[dict] = []
    pos = 0
    while True:
        start = cleaned.find("{", pos)
        if start == -1:
            break
        try:
            obj, length = decoder.raw_decode(cleaned[start:])
        except ValueError:
            pos = start + 1
            continue
        if isinstance(obj, dict):
            found.append(obj)
        pos = start + max(length, 1)
    for obj in found:
        if "spec" in obj or "screens" in obj:
            return obj
    return None


def _walk(spec: dict):
    """Yield (path, node) for every component, with paths in the validator's style."""
    stack = [(f"screens[{i}].root", s["root"]) for i, s in enumerate(spec["screens"])]
    stack.reverse()
    while stack:
        path, node = stack.pop()
        yield path, node
        kids = node.get("children") or []
        stack.extend((f"{path}.children[{i}]", k) for i, k in reversed(list(enumerate(kids))))


def _invalid(message: str, issues: list[dict]) -> AppError:
    first = issues[0]
    return AppError(
        422,
        "ai_invalid_spec",
        f"{message} {len(issues)} problem(s); first: {first['path']}: {first['message']}. "
        "Nothing was kept.",
        issues,
    )


def parse_problem(text: str) -> str:
    """Why the reply holds no usable page spec: cut off, not valid JSON (and where), or no 'spec'."""
    cleaned = _FENCE.sub("", _THINK.sub("", text or ""))
    start = cleaned.find("{")
    if start == -1:
        return "The reply contained no JSON object."
    try:
        json.JSONDecoder().raw_decode(cleaned[start:])
    except ValueError as e:
        return f"The reply is not valid JSON ({getattr(e, 'msg', 'syntax error')} at character {getattr(e, 'pos', 0)})."
    return "The reply is JSON but has no 'spec' (or 'screens') key."


def _spec_from(obj: dict | None, text: str = "", finish: str | None = None) -> tuple[dict, object]:
    if obj is None:
        if finish == "length":
            message = (
                "The AI reply was cut off at the reply limit before the JSON was complete: try a "
                "shorter request, or a model with a longer reply limit."
            )
        else:
            message = f"The AI reply did not contain a usable page spec. {parse_problem(text)}"
        raise _invalid(message, [{"path": "$", "message": parse_problem(text)}])
    if "spec" in obj:
        return obj["spec"], obj.get("assumptions")
    return obj, None  # the model returned the bare spec


def validate_reply_spec(spec) -> dict:
    """The normalised spec when the validator accepts it (plus the AI-only rule: no image ids)."""
    if not isinstance(spec, dict):
        raise _invalid(
            "The AI reply is not a valid page spec.",
            [{"path": "spec", "message": "The 'spec' must be a JSON object."}],
        )
    if is_too_large(spec):
        raise _invalid(
            "The AI reply is not a valid page spec.",
            [{"path": "$", "message": f"The spec is over the {MAX_SPEC_BYTES // 1024} KB limit."}],
        )
    issues = validate_spec(spec)
    if not issues:
        for path, node in _walk(spec):
            if isinstance(node.get("props"), dict) and "image_id" in node["props"]:
                issues.append({
                    "path": f"{path}.props.image_id",
                    "message": "An AI reply cannot refer to uploaded pictures; add them yourself.",
                })  # fmt: skip
    if issues:
        raise _invalid("The AI reply is not a valid page spec.", issues)
    return normalise(spec)


def clean_assumptions(raw, spec: dict, warnings: list[str]) -> list[dict]:
    """The model's own list of what it invented, kept only where it is well formed."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        warnings.append("The AI's list of assumptions was not a list and was ignored.")
        return []
    ids = {n["id"] for _, n in _walk(spec)} | {s["id"] for s in spec["screens"]}
    out: list[dict] = []
    dropped = 0
    for item in raw[:MAX_ASSUMPTIONS]:
        node_id = item.get("node_id") if isinstance(item, dict) else None
        note = item.get("note") if isinstance(item, dict) else None
        if not (isinstance(note, str) and note.strip()) or (
            node_id is not None and not (isinstance(node_id, str) and node_id in ids)
        ):
            dropped += 1
            continue
        note = re.sub(r"\s+", " ", note).strip()[:MAX_NOTE]
        if unsafe_text(note):
            dropped += 1
            continue
        out.append({"node_id": node_id, "note": note})
    dropped += max(0, len(raw) - MAX_ASSUMPTIONS)
    if dropped:
        warnings.append(
            f"{dropped} assumption(s) from the AI were malformed or named an unknown component and were ignored."
        )  # noqa: E501
    return out


# ---------------------------------------------------------------- what changed
def _index(spec: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for scr in spec["screens"]:
        stack = [(scr["root"], None, 0)]
        while stack:
            node, parent, pos = stack.pop()
            out[node["id"]] = {
                "type": node["type"], "props": node.get("props", {}),
                "actions": node.get("actions") or [], "parent": parent, "pos": pos,
                "screen": scr["id"],
            }  # fmt: skip
            for j, kid in enumerate(node.get("children") or []):
                stack.append((kid, node["id"], j))
    return out


def _describe(node_id: str, info: dict) -> str:
    props = info["props"]
    hint = next(
        (
            props[k]
            for k in ("title", "label", "text", "caption", "brand", "name", "alt")
            if isinstance(props.get(k), str)
        ),
        None,
    )
    return f"{info['type']} '{node_id}'" + (f" ({hint[:40]})" if hint else "")


def diff_specs(old: dict, new: dict) -> dict:
    """Counts and the first 20 descriptions of what a revision added, removed or changed."""
    a, b = _index(old), _index(new)
    details: list[str] = []
    old_screens = {s["id"]: s["name"] for s in old["screens"]}
    new_screens = {s["id"]: s["name"] for s in new["screens"]}
    added_s = [s for s in new_screens if s not in old_screens]
    removed_s = [s for s in old_screens if s not in new_screens]
    renamed = [s for s in new_screens if s in old_screens and old_screens[s] != new_screens[s]]
    for s in added_s:
        details.append(f"Added screen '{s}' ({new_screens[s]})")
    for s in removed_s:
        details.append(f"Removed screen '{s}' ({old_screens[s]})")
    for s in renamed:
        details.append(f"Renamed screen '{s}' to '{new_screens[s]}'")
    if old.get("title") != new.get("title"):
        details.append("Changed the document title")
    if old.get("settings") != new.get("settings"):
        details.append("Changed the page settings")
    added = [i for i in b if i not in a]
    removed = [i for i in a if i not in b]
    changed: list[str] = []
    for i in b:
        if i not in a:
            continue
        x, y = a[i], b[i]
        what = []
        if x["type"] != y["type"]:
            what.append(f"type {x['type']} to {y['type']}")
        keys = sorted(
            k for k in {*x["props"], *y["props"]} if x["props"].get(k) != y["props"].get(k)
        )
        if keys:
            what.append("properties " + ", ".join(keys[:5]) + ("…" if len(keys) > 5 else ""))
        if x["actions"] != y["actions"]:
            what.append("actions")
        if (x["parent"], x["screen"]) != (y["parent"], y["screen"]) or x["pos"] != y["pos"]:
            what.append("position")
        if what:
            changed.append(i)
            details.append(f"Changed {_describe(i, y)}: " + "; ".join(what))
    details = (
        [f"Added {_describe(i, b[i])}" for i in added]
        + [f"Removed {_describe(i, a[i])}" for i in removed]
        + details
    )
    counts = {
        "added": len(added) + len(added_s),
        "removed": len(removed) + len(removed_s),
        "changed": len(changed) + len(renamed),
    }
    return {
        **counts,
        "descriptions": details[:MAX_DESCRIPTIONS],
        "truncated": len(details) > MAX_DESCRIPTIONS,
    }


# ---------------------------------------------------------------- feedback
def feedback_items(feedback: list, pins) -> list[dict]:
    """One list from typed feedback and exported pins ({pins: [{n, screen, node_id, node_type,
    text, ...}]}), each ``{screen?, node_id?, text}``, text only."""
    items = [
        {"screen": f.screen, "node_id": f.node_id, "text": f.text.strip()}
        for f in feedback
        if f.text.strip()
    ]
    for pin in pins or []:
        text = (pin.text or "").strip()
        if text:
            where = f" (pin {pin.n})" if pin.n is not None else ""
            items.append({"screen": pin.screen, "node_id": pin.node_id, "text": text + where})
    return items


# ---------------------------------------------------------------- the two operations
_TOO_LARGE = re.compile(
    r"Request too large.*?\((?:O?TPM)\).*?Limit\s+(\d[\d,]*),\s*Requested\s+(\d[\d,]*)", re.S | re.I
)
RETRY_MARGIN = 50
MIN_USEFUL_REPLY = 550  # below this a page layout cannot fit in one reply


def _number(text: str) -> int:
    return int(text.replace(",", ""))


class Reply(str):
    """The reply text, carrying how the service says it stopped ('length' = hit the reply limit)."""

    finish_reason: str | None = None


def _complete(db, feature, system, user, manual, max_tokens):
    meta: dict = {}
    out = Reply(
        complete(
            db,
            feature,
            system,
            user,
            manual_response=manual,
            max_tokens=max_tokens,
            reasoning_effort="low",
            meta=meta,
            json_mode=JSON_MODE,
        )
    )
    out.finish_reason = meta.get("finish_reason")
    return out


def _run(db: Session, feature: str, system: str, user: str, manual: str | None, max_tokens: int):
    """One completion. A 'Request too large ... tokens per minute: Limit N, Requested M' refusal is
    retried once with a reply limit that fits; a limit too small for any page is explained."""
    try:
        return _complete(db, feature, system, user, manual, max_tokens)
    except ManualRequired as m:
        return m
    except AIError as e:
        found = _TOO_LARGE.search(str(e))
        if not found:
            raise AppError(503, "ai_unavailable", str(e)) from e
        limit, requested = _number(found.group(1)), _number(found.group(2))
        smaller = max_tokens - max(0, requested - limit) - RETRY_MARGIN
        if smaller < MIN_USEFUL_REPLY:
            raise AppError(
                503,
                "ai_unavailable",
                f"The chosen model's free-tier limit ({limit:,} tokens per minute) is too small "
                "for page layouts, which need several thousand. Choose a different model in "
                "Administration, or use Copy and paste mode.",
            ) from e
    try:
        return _complete(db, feature, system, user, manual, smaller)
    except AIError as e:
        raise AppError(503, "ai_unavailable", str(e)) from e


def _manual_result(reply: ManualRequired, info: dict) -> dict:
    return {
        "needs_manual": True,
        "prompt": reply.prompt,
        "label": P.LABEL,
        **_label_fields(info),
    }


def _result(
    text: str, info: dict, *, original: dict | None, extra_warnings: list[str] | None = None
) -> dict:
    obj = extract_object(text)
    raw_spec, raw_assumptions = _spec_from(obj, text, getattr(text, "finish_reason", None))
    spec = validate_reply_spec(raw_spec)
    warnings: list[str] = list(extra_warnings or [])
    assumptions = clean_assumptions(raw_assumptions, spec, warnings)
    if not assumptions:
        warnings.append(
            "The AI listed no assumptions. Check all copy, figures and behaviour yourself: nothing here is confirmed."
        )  # noqa: E501
    out = {
        "spec": spec, "assumptions": assumptions, "warnings": warnings, "label": P.LABEL,
        "repaired": bool(extra_warnings), "attempts": 2 if extra_warnings else 1,
        **_label_fields(info),
    }  # fmt: skip
    if original is not None:
        out["changes"] = diff_specs(normalise(original), spec)
        if (
            not any(out["changes"][k] for k in ("added", "removed", "changed"))
            and not out["changes"]["descriptions"]
        ):
            warnings.append("The revised page is identical to the current one.")
    return out


def _generate(
    db: Session,
    feature: str,
    system: str,
    user: str,
    manual: str | None,
    max_tokens: int,
    info: dict,
    *,
    original: dict | None,
) -> dict:
    """Ask once; if the reply is JSON that the checker refuses, ask once more with the checker's
    complaints (connected mode only, and only if that request fits the token budget). The checker
    decides each time; nothing here edits the AI's spec or stores anything."""
    reply = _run(db, feature, system, user, manual, max_tokens)
    if isinstance(reply, ManualRequired):
        return _manual_result(reply, info)
    try:
        return _result(reply, info, original=original)
    except AppError as first:
        obj = extract_object(reply)
        issues = first.details if isinstance(first.details, list) else []
        cut = getattr(reply, "finish_reason", None) == "length"
        if first.code != "ai_invalid_spec" or manual is not None or cut:
            raise
        if obj is None:
            if "{" not in reply:
                raise
            # not parseable: the model is shown its own text and the exact JSON error
            previous = _FENCE.sub("", _THINK.sub("", reply)).strip()
        else:
            previous = obj
        again = P.repair_user(previous, issues)
        used = P.estimate_tokens(system + again)
        if not issues or used > P.REPAIR_MAX_PROMPT_TOKENS:
            raise
        retry_tokens = max(1500, min(P.REPLY_TOKENS, P.TOKENS_PER_MINUTE - used))
        try:
            second = _run(db, feature, system, again, None, retry_tokens)
        except AppError as failed:
            # the repair could not run; the first refusal stands, with the reason
            first.message += f" The automatic correction could not run: {failed.message}"
            raise first from None
        note = f"The first reply had {len(issues)} problems; the AI corrected them."
        try:
            return _result(second, info, original=original, extra_warnings=[note])
        except AppError as last:
            if last.code == "ai_invalid_spec":
                last.message = last.message.replace(
                    "Nothing was kept.", "Nothing was kept (after 2 attempts)."
                )
            raise


def draft(
    db: Session,
    instructions: str,
    theme: dict | None,
    *,
    viewport: str | None = None,
    markdown: str | None = None,
    manual_response: str | None = None,
) -> dict:
    info = service_info(db)
    system = P.system_prompt()
    user = P.draft_user(instructions, theme, viewport, markdown)
    return _generate(
        db, "design_draft", system, user, manual_response, P.REPLY_TOKENS, info, original=None
    )


def revise(
    db: Session,
    spec: dict,
    feedback: list[dict],
    instructions: str | None,
    theme: dict | None,
    *,
    manual_response: str | None = None,
) -> dict:
    """``spec`` must already be validated and normalised by the caller."""
    info = service_info(db)
    system = P.system_prompt()
    user = P.revise_user(spec, feedback, instructions, theme)
    used = P.estimate_tokens(system + user)
    max_tokens = P.REPLY_TOKENS
    if info["mode"] != "manual" and manual_response is None:
        if used > P.REVISE_MAX_PROMPT_TOKENS:
            raise AppError(
                413,
                "ai_prompt_too_large",
                f"The page and feedback make a request of about {used:,} tokens; the limit for one "
                f"revision is {P.REVISE_MAX_PROMPT_TOKENS:,}. Revise fewer screens at a time, or use "
                "Copy and paste mode with a chat tool that accepts longer text.",
            )
        max_tokens = max(1500, min(P.REPLY_TOKENS, P.TOKENS_PER_MINUTE - used))
    return _generate(
        db, "design_revise", system, user, manual_response, max_tokens, info, original=spec
    )
