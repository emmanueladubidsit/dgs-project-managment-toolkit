"""Patterns for the security and operations scan. Matching works line by line over a bounded
read of source and configuration files. A match records a rule id and a line number only."""

import re
from dataclasses import dataclass

from app.services import privacy

# ------------------------------------------------------------------ secret patterns
# One entry per privacy.SECRET_PATTERNS item, in the same order: (type label, severity,
# confidence). The matched text is never kept.
SECRET_KINDS = (
    ("API key (sk- prefix)", "high", "confirmed"),
    ("AWS access key id", "high", "confirmed"),
    ("GitHub token", "high", "confirmed"),
    ("Slack token", "high", "confirmed"),
    ("Google API key", "high", "confirmed"),
    ("Bearer token", "medium", "approximate"),
    ("Private key block", "critical", "confirmed"),
    ("Stripe live key", "high", "confirmed"),
    ("JSON Web Token", "medium", "confirmed"),
    ("GitLab token", "high", "confirmed"),
    ("npm token", "high", "confirmed"),
    ("GitHub fine-grained token", "high", "confirmed"),
    ("Credentials in a URL", "high", "confirmed"),
    ("Cloud storage key or signature", "high", "approximate"),
    ("Hard-coded credential assignment", "medium", "approximate"),
)
GENERIC_ASSIGNMENT = len(SECRET_KINDS) - 1
UNKNOWN_KIND = ("Secret-like pattern", "medium", "approximate")


def secret_kind(index: int) -> tuple[str, str, str]:
    return SECRET_KINDS[index] if index < len(SECRET_KINDS) else UNKNOWN_KIND


SECRET_PATTERNS = privacy.SECRET_PATTERNS


# ------------------------------------------------------------------ risky constructs
@dataclass(frozen=True)
class RiskyRule:
    rule_id: str
    severity: str
    title: str
    explanation: str
    recommendation: str
    patterns: tuple[re.Pattern, ...]
    confirm_key: str | None = None  # a parse can confirm this construct (Python, JS/TS)
    code_only: bool = True  # False: configuration files are scanned too


def _p(*texts: str) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(t) for t in texts)


RISKY_RULES = (
    RiskyRule(
        "security.eval_exec",
        "high",
        "Dynamic code execution (eval / exec)",
        "eval, exec or new Function run text as code. If any part of that text can be influenced "
        "by a user or a file, an attacker can run their own code.",
        "Replace dynamic evaluation with explicit parsing or a lookup table; if it must stay, "
        "restrict and document its inputs.",
        _p(r"(?<![\w.$])(?:eval|exec)\s*\(", r"\bnew\s+Function\s*\("),
        confirm_key="eval_exec",
    ),
    RiskyRule(
        "security.shell_exec",
        "high",
        "Shell command execution",
        "shell=True, os.system and similar start a shell. Text that reaches the command line "
        "can inject extra commands.",
        "Pass an argument list without a shell; validate or avoid any user-supplied part.",
        _p(
            r"\bshell\s*=\s*True\b",
            r"\bos\.(?:system|popen)\s*\(",
            r"\bexecSync\s*\(",
            r"\bchild_process\b.*\bexec\s*\(",
            r"\bRuntime\.getRuntime\(\)\.exec\s*\(",
            r"\bexec\.Command\(\s*[\"'](?:sh|bash|cmd)[\"']",
        ),
        confirm_key="shell",
    ),
    RiskyRule(
        "security.sql_concatenation",
        "high",
        "SQL built by string formatting or concatenation",
        "A SQL statement assembled from text can be changed by its inputs (SQL injection).",
        "Use parameterised queries or the query builder's bind parameters.",
        _p(
            r"(?i)[\"']\s*(?:select\s.+\sfrom|insert\s+into|update\s+\w+\s+set|delete\s+from)\b"
            r"[^\"']*[\"']\s*(?:\+|%\s*[\w(]|\.format\()",
            r"(?i)\bf[\"']\s*(?:select\s.+\sfrom|insert\s+into|update\s+\w+\s+set|delete\s+from)"
            r"\b[^\"']*\{",
            r"(?i)`\s*(?:select\s.+\sfrom|insert\s+into|update\s+\w+\s+set|delete\s+from)\b"
            r"[^`]*\$\{",
        ),
    ),
    RiskyRule(
        "security.tls_verification_disabled",
        "high",
        "TLS certificate verification disabled",
        "Turning off certificate checks lets anyone on the network impersonate the server.",
        "Keep verification on; trust a private certificate authority explicitly instead.",
        _p(
            r"\bverify\s*=\s*False\b",
            r"\brejectUnauthorized\s*:\s*false\b",
            r"NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*[\"']?0",
            r"\bInsecureSkipVerify\s*:\s*true\b",
            r"\bssl\._create_unverified_context\b",
            r"\bCERT_NONE\b",
        ),
        confirm_key="tls",
    ),
    RiskyRule(
        "security.permissive_cors",
        "medium",
        "Permissive CORS (any origin)",
        "Allowing every origin lets any web page call the service from a visitor's browser.",
        "List the specific origins that need access.",
        _p(
            r"\ballow_origins\s*=\s*\[\s*[\"']\*[\"']",
            r"Access-Control-Allow-Origin[\"']?\s*[:,]\s*[\"']\*",
            r"\borigin\s*:\s*[\"']\*[\"']",
            r"\bCORS_ALLOW_ALL_ORIGINS\s*=\s*True\b",
            r"\bCORS_ORIGIN_ALLOW_ALL\s*=\s*True\b",
        ),
        code_only=False,
    ),
    RiskyRule(
        "security.debug_enabled",
        "medium",
        "Debug mode enabled in configuration",
        "Debug mode can expose stack traces, internal state or an interactive console.",
        "Turn debug off by default and enable it only through local, untracked settings.",
        _p(
            r"\bDEBUG\s*=\s*True\b",
            r"\bdebug\s*=\s*True\b",
            r"\bdebug\s*:\s*bool\s*=\s*True\b",
            r"\bFLASK_DEBUG\s*=\s*[\"']?1",
            r"(?i)^\s*debug\s*:\s*true\b",
            r"[\"']debug[\"']\s*:\s*true\b",
        ),
        code_only=False,
    ),
    RiskyRule(
        "security.bind_all_interfaces",
        "low",
        "Hard-coded bind to all network interfaces (0.0.0.0)",
        "Binding to 0.0.0.0 exposes the service on every network the machine is attached to.",
        "Bind to 127.0.0.1 by default and make wider exposure an explicit deployment setting.",
        _p(r"[\"']0\.0\.0\.0[\"']", r"--host[ =]0\.0\.0\.0\b", r"\b0\.0\.0\.0:\d{2,5}\b"),
        code_only=False,
    ),
)
CONFIRMABLE = {r.confirm_key for r in RISKY_RULES if r.confirm_key}

TODO_RE = re.compile(r"(?:#|//|/\*|^\s*\*|--|<!--)[^\n]*?\b(?:TODO|FIXME|HACK)\b")
LOGGING_RE = re.compile(
    r"\b(?:logging\.|getLogger|logger\.|console\.(?:log|error|warn)|winston|pino|slog\.|"
    r"log\.(?:Printf|Println)|zap\.|slf4j|log4j|structlog)"
)
HEALTH_RE = re.compile(
    r"(?i)(?:/health(?:z|check)?\b|/ready(?:z)?\b|/livez?\b|\bHEALTHCHECK\b|actuator/health)"
)
COMMENT_STARTS = ("#", "//", "*", "/*", "--", "<!--")
DEFINITION_STARTS = ("def ", "async def ", "function ", "func ", "class ")
MAX_LINE_CHARS = 2000  # longer lines (minified or generated) are not pattern-matched
