"""Fixture repositories for the review tests (ADR 0015). They live inside the repository's
git-ignored `tests/_tmp_*` area, under the home folder, because the folder-validation rules
refuse system areas such as /private/var (where pytest's tmp_path lives on macOS)."""

import shutil
import uuid
from pathlib import Path

from tests.test_repo_analyzer import _git, _write

ROOT = Path(__file__).parent / "_tmp_review"

FAKE_SECRET = "sk-FAKEFAKEFAKEFAKEFAKE123456"
ENV_MARKER = "ENV_FILE_SECRET_MARKER_91823"
KEY_MARKER = "KEY_FILE_SECRET_MARKER_55512"
CRED_MARKER = "CREDENTIAL_FILE_MARKER_77310"
BODY_MARKER = "UNIQUE_BODY_MARKER_48213"
COMMENT_MARKER = "COMMENT_TEXT_MARKER_20931"
OUTSIDE_MARKER = "outside_function_marker_81726"
ALL_MARKERS = (
    FAKE_SECRET, ENV_MARKER, KEY_MARKER, CRED_MARKER, BODY_MARKER, COMMENT_MARKER, OUTSIDE_MARKER,
)  # fmt: skip


def _god_class() -> str:
    methods = "\n".join(f"    def m{i}(self):\n        return {i}\n" for i in range(45))
    return f'class God:\n    """Does everything."""\n\n{methods}'


def _long_function() -> str:
    ifs = "\n".join(f"    if x == {i}:\n        total += {i}" for i in range(160))
    return "def big(x):\n    total = 0\n" + ifs + f'\n    return total, "{BODY_MARKER}"\n'


SOURCE = {
    "README.md": "# Demo\n",
    "pyproject.toml": (
        '[project]\nname = "demo"\nversion = "0.1.0"\nlicense = "MIT"\n'
        'dependencies = ["fastapi>=0.100", "requests", "pydantic"]\n'
    ),
    "web/package.json": (
        '{"name": "web", "dependencies": {"lodash": "*", "react": "latest", "next": "16.0.0"}}'
    ),
    ".env": f"API_KEY={ENV_MARKER}\n",
    "certs/id_rsa": f"-----BEGIN KEY-----\n{KEY_MARKER}\n",
    "certs/server.pem": f"{KEY_MARKER}\n",
    "config/credentials.json": f'{{"k": "{CRED_MARKER}"}}',
    "app/__init__.py": "",
    "app/a.py": "from app import b\n\n\ndef fa():\n    return b.fb()\n",
    "app/b.py": "from app import a\n\n\ndef fb():\n    return a.fa()\n",
    "app/god.py": _god_class(),
    "app/big.py": _long_function(),
    "app/lonely.py": "def nobody_calls_me():\n    return 1\n",
    "app/api/__init__.py": "",
    "app/api/routes.py": "def handler():\n    return 1\n",
    "app/models/__init__.py": "",
    "app/models/user.py": (
        "from app.api import routes\n\n\nclass User:\n    name = routes.handler\n"
    ),
    "app/main.py": "from app import a\n\nprint(a.fa)\n",
    "app/risky.py": (
        "import os\nimport subprocess\n\nimport requests\n\n"
        f'API_KEY = "{FAKE_SECRET}"\n'
        "DEBUG = True\n"
        'HOST = "0.0.0.0"\n'
        "ALLOW = dict(allow_origins=['*'])\n\n\n"
        "def run(cmd, db, ident):\n"
        f"    # TODO: tidy this up {COMMENT_MARKER}\n"
        "    eval(cmd)\n"
        "    subprocess.run(cmd, shell=True)\n"
        "    requests.get('https://example.invalid', verify=False)\n"
        "    db.execute('SELECT * FROM t WHERE id=' + ident)\n"
        "    os.system(cmd)\n"
        "    # FIXME later\n"
        "    return 1\n"
    ),
    "tests/test_a.py": "from app import a\n\n\ndef test_fa():\n    assert a.fa\n",
}


def build(name: str | None = None, *, ci: bool = False, git: bool = True, extra=None) -> Path:
    root = ROOT / (name or uuid.uuid4().hex[:10])
    root.mkdir(parents=True, exist_ok=False)
    files = dict(SOURCE)
    if ci:
        files[".github/workflows/ci.yml"] = "name: ci\n"
    files.update(extra or {})
    for rel, text in files.items():
        _write(root, rel, text)
    if git:
        _git(root, "init", "-q")
        _git(root, "add", "-A", "-f")
        _git(root, "commit", "-q", "-m", "init")
    return root


def remove(root: Path) -> None:
    shutil.rmtree(root, ignore_errors=True)
