"""Opt-in AI for local folders (ADR 0015): what would receive data, and the 'not allowed' text.
A local analysis calls no AI unless the run asked for it; a remote endpoint is named."""

from sqlalchemy.orm import Session

from app.services.ai.locality import endpoint_host, is_loopback_host
from app.services.ai.provider import load_config

AI_NOT_ALLOWED = "AI not allowed for this run"
SENDS = "names, signatures and the first line of docstrings (never code bodies)"
BEST_EFFORT = (
    " Secret redaction is best-effort: it removes common key and password formats but cannot "
    "catch every secret, so check what is sent."
)


def ai_notice(db: Session, allowed: bool) -> dict:
    """What an allowed run would send and where; shown when a run is created."""
    if not allowed:
        return {"allowed": False, "mode": "off", "host": None, "remote": False,
                "sends": None, "message": "No AI is used for this run."}  # fmt: skip
    cfg = load_config(db)
    if cfg.provider == "disabled":
        return {"allowed": True, "mode": "disabled", "host": None, "remote": False, "sends": None,
                "message": "AI drafts were allowed, but the AI assistant is turned off, so "
                "nothing is sent."}  # fmt: skip
    if cfg.provider == "manual":
        return {"allowed": True, "mode": "manual", "host": None, "remote": False, "sends": SENDS,
                "message": "Copy-and-paste mode: prompts containing " + SENDS + " are shown to "
                "you; you choose where to paste them." + BEST_EFFORT}  # fmt: skip
    host = endpoint_host(cfg.base_url)
    local = is_loopback_host(host)
    shown = host or "an unrecognised address"
    message = (
        f"Names, signatures and docstring first lines will be sent to {shown} (this computer)."
        if local
        else f"Names, signatures and docstring first lines will be sent to the remote "
        f"service at {shown}."
    )
    message += BEST_EFFORT
    return {"allowed": True, "mode": "local" if local else "remote", "host": host,
            "remote": not local, "sends": SENDS, "message": message}  # fmt: skip
