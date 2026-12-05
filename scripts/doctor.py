"""Read-only health check of the local workspace (ADR 0019 C4). Exits non-zero when a check fails."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTS = {"web": 3010, "API": 8010, "database": 5433}


def port_open(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def env_has_key(name: str) -> bool:
    env = ROOT / "backend" / ".env"
    if not env.exists():
        return False
    for line in env.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name and value.strip():
            return True  # presence only; the value is never read out
    return False


def results() -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for name, port in PORTS.items():
        out.append(("ok" if port_open(port) else "FAIL", f"{name} on localhost:{port}", "listening" if port_open(port) else "not listening"))
    migrations = subprocess.run(["uv", "run", "alembic", "current"], cwd=ROOT / "backend", capture_output=True, text=True)
    heads = subprocess.run(["uv", "run", "alembic", "heads"], cwd=ROOT / "backend", capture_output=True, text=True)
    current = migrations.stdout.split(" ")[0] if migrations.returncode == 0 and migrations.stdout else ""
    head = heads.stdout.split(" ")[0] if heads.returncode == 0 and heads.stdout else ""
    at_head = bool(current) and current == head
    out.append(("ok" if at_head else "FAIL", "database migrations", f"at head {head}" if at_head else f"current '{current}', head '{head}'"))
    key = env_has_key("AI_API_KEY")
    out.append(("ok" if key else "warn", "AI configuration", "a key is set (value not shown)" if key else "no AI key set; AI features use manual mode"))
    docker = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    names = docker.stdout.split() if docker.returncode == 0 else []
    for container in ("dgs-workspace-db", "dgs-workspace-web"):
        out.append(("ok" if container in names else "FAIL", f"container {container}", "running" if container in names else "not running"))
    dumps = sorted((ROOT / "backups").glob("*.dump")) if (ROOT / "backups").exists() else []
    if not dumps:
        out.append(("warn", "backups", "no backups yet (run make backup)"))
    else:
        age = (time.time() - dumps[-1].stat().st_mtime) / 86400
        out.append(("ok" if age <= 14 else "warn", "backups", f"latest {dumps[-1].name}, {age:.0f} day(s) old"))
    return out


def main() -> int:
    failed = False
    for status, label, detail in results():
        print(f"[{status:>4}] {label}: {detail}")
        failed = failed or status == "FAIL"
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
