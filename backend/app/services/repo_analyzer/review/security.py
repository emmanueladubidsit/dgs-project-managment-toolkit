"""Security hygiene rules. Secret-pattern hits report PATH, LINE and TYPE only — the matched
value is never stored, printed or exported, not even masked. Secret-looking files are listed by
name and never opened. Risky constructs are pattern matches, 'approximate' unless a parse
confirms them."""

from collections import defaultdict

from app.services.repo_analyzer.review import patterns as P
from app.services.repo_analyzer.review.model import SEVERITIES, Context, finding, is_test_path

CATEGORY = "security"
FILE_RULES = {
    "env": (
        "security.env_file_present",
        "high",
        "Environment file present in the repository folder",
        "A file named like an environment file (.env, .env.local…) exists. Such files usually "
        "hold passwords and keys. Its contents were NOT read. For a local folder it may be "
        "git-ignored; check that it is not committed.",
        "Keep real environment files out of version control; commit only a .env.example with "
        "placeholders, and rotate anything that was ever committed.",
    ),
    "key": (
        "security.key_file_present",
        "high",
        "Key or certificate file present",
        "A file with a key or certificate extension (.pem, .key, .p12, .pfx, .jks, id_rsa…) "
        "exists. Its contents were NOT read, so whether it holds a private key is unknown.",
        "Do not keep private keys in the repository; use a secret store and rotate any key "
        "that was committed.",
    ),
    "credential": (
        "security.credential_file_present",
        "medium",
        "File named like a credential store",
        "A file whose name suggests credentials (.netrc, .npmrc, credentials, secrets…) "
        "exists. Its contents were NOT read.",
        "Check what it holds; keep credentials out of version control.",
    ),
}


def _drop(severity: str) -> str:
    return SEVERITIES[min(SEVERITIES.index(severity) + 1, len(SEVERITIES) - 1)]


def secret_patterns(ctx: Context) -> list[dict]:
    groups: dict[tuple[str, str, str], list[tuple[str, int]]] = defaultdict(list)
    for path, scan in sorted(ctx.scans.items()):
        for line, label, severity, confidence in scan.secrets:
            groups[(label, severity, confidence)].append((path, line))
    out = []
    for (label, severity, confidence), rows in sorted(groups.items()):
        if all(is_test_path(p) for p, _l in rows):
            severity, confidence = _drop(severity), "approximate"  # likely test fixtures
        out.append(
            finding(
                "security.secret_pattern",
                CATEGORY,
                severity,
                f"Possible hard-coded secret: {label} ({len(rows)} location(s))",
                "Text matching a secret pattern was found at the listed locations. Only the "
                "location and type are recorded; the value is never stored or shown.",
                "Remove the value from the source, load it from the environment or a secret "
                "store, and revoke or rotate it if it is real (deleting it from the latest "
                "commit is not enough; it stays in history).",
                rows,
                confidence=confidence,
                occurrences=len(rows),
            )
        )
    return out


def sensitive_files(ctx: Context) -> list[dict]:
    by_kind: dict[str, list[str]] = defaultdict(list)
    for path, kind in ctx.sensitive:
        by_kind[kind].append(path)
    out = []
    for kind, paths in by_kind.items():
        rule, severity, title, why, how = FILE_RULES[kind]
        out.append(
            finding(
                rule,
                CATEGORY,
                severity,
                f"{title} ({len(paths)})",
                why,
                how,
                [(p, None) for p in sorted(paths)],
                confidence="approximate",
                occurrences=len(paths),
            )
        )
    return out


def risky_constructs(ctx: Context) -> list[dict]:
    out = []
    for rule in P.RISKY_RULES:
        rows: list[tuple[str, int]] = []
        confirmed = 0
        for path, scan in sorted(ctx.scans.items()):
            for line, confidence in scan.risky.get(rule.rule_id, []):
                rows.append((path, line))
                confirmed += confidence == "confirmed"
        if rows:
            out.append(
                finding(
                    rule.rule_id,
                    CATEGORY,
                    rule.severity,
                    f"{rule.title} ({len(rows)} location(s))",
                    rule.explanation
                    + (
                        f" {confirmed} of {len(rows)} confirmed by the parse; the rest are "
                        "pattern matches to verify."
                        if rule.confirm_key
                        else " Matched by pattern only; verify each location."
                    ),
                    rule.recommendation,
                    rows,
                    confidence="confirmed" if confirmed == len(rows) else "approximate",
                    occurrences=len(rows),
                )
            )
    return out


def run(ctx: Context) -> list[dict]:
    return secret_patterns(ctx) + sensitive_files(ctx) + risky_constructs(ctx)
