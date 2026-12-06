"""Every numeric threshold used by the review rules, in one place (ADR 0015). They are
documented in docs/REPO_REVIEW_RULES.md, stored with each review and covered by tests."""

# architecture
GOD_FILE_LINES = 1000  # a file longer than this ...
GOD_FILE_SYMBOLS = 60  # ... or defining more symbols than this
GOD_CLASS_LINES = 500
GOD_CLASS_METHODS = 40
FAN_IN_HOTSPOT = 15  # distinct files importing one file
FAN_OUT_HOTSPOT = 20  # distinct files imported by one file
CYCLE_HIGH_SIZE = 5  # an import cycle spanning this many files is rated high, else medium
MAX_CYCLES_REPORTED = 20
ENTRY_POINTS_UNCLEAR = 10  # more entry points than this is "unclear"
# quality
LONG_FUNCTION_LINES = 60
VERY_LONG_FUNCTION_LINES = 150
COMPLEX_FUNCTION = 15  # cyclomatic complexity (1 + decision points)
VERY_COMPLEX_FUNCTION = 30
LARGE_FILE_LINES = 800
VERY_LARGE_FILE_LINES = 2000
TODO_MEDIUM_COUNT = 50  # TODO/FIXME/HACK markers in total
TEST_NAME_RATIO_LOW = 0.30  # share of source files with a same-named test file
DUPLICATE_SYMBOL_MIN_FILES = 3
# operations
README_MIN_BYTES = 500
LOGGING_MIN_SOURCE_FILES = 5  # judge logging only when at least this many source files exist
# agent setup (ADR 0019 B)
AGENT_INSTRUCTION_MAX_TOKENS = 5000  # an always-loaded instruction file above this is large
AGENT_INSTRUCTION_VERY_LARGE_TOKENS = 12000  # ... and above this it is rated medium
AGENT_BYTES_PER_TOKEN = 4  # the estimate is size / 4; no tokeniser is used
AGENT_MAX_FILES = 300  # agent files read per review
AGENT_MAX_TOTAL_BYTES = 4 * 1024 * 1024  # bytes read across all agent files
AGENT_MAX_SECONDS = 20.0  # time budget for reading and evaluating agent files
AGENT_MAX_REFERENCES = 100  # file references checked per agent file
# bounds
MAX_EVIDENCE = 25  # evidence rows kept per finding (the full count is stored as `occurrences`)
SCAN_MAX_FILES = 3000
SCAN_MAX_FILE_BYTES = 512 * 1024
SCAN_MAX_SECONDS = 90.0
SCAN_MAX_SECRET_HITS = 500  # secret-like matches recorded per file
SCAN_MAX_SECRET_SECONDS = 2.0  # per-file budget for the secret patterns, checked per pattern
MAX_SENSITIVE_NAMES = 200


def as_dict() -> dict:
    return {k: v for k, v in globals().items() if k.isupper() and isinstance(v, int | float)}
