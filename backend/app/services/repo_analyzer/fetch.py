"""Shallow, hardened `git clone` of a public GitHub repository (ADR 0013).

Nothing from the repository is executed: no hooks, no submodules, no LFS, no symlink creation,
no credential prompts, https only. The temporary folder is always removed by the caller."""

import logging
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from app.config import get_settings
from app.services.repo_analyzer.url import RepoAnalyzerError

log = logging.getLogger("app.repo_analyzer")

# A cloner takes (https clone url, empty destination) and fills the destination.
# Tests inject one that clones a local repository instead of using the network.
Cloner = Callable[[str, Path], None]

NOT_FOUND_MESSAGE = " ".join(
    [
        "The repository was not found, or it is private.",
        "Only public GitHub repositories can be analysed.",
    ]
)


def build_clone_command(clone_url: str, dest: Path) -> list[str]:
    """Fixed argument list (never a shell string). The URL is validated before this point."""
    return [
        "git",
        "-c", "core.hooksPath=/dev/null",
        "-c", "core.symlinks=false",
        "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always",
        "-c", "http.followRedirects=false",
        "-c", "http.lowSpeedLimit=1000",  # abort a connection that stalls below 1 KB/s ...
        "-c", "http.lowSpeedTime=30",  # ... for 30 seconds
        "clone", "--quiet", "--depth", "1", "--single-branch", "--no-tags",
        "--no-recurse-submodules", "--",
        clone_url, str(dest),
    ]  # fmt: skip


def git_environment(home: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_ALLOW_PROTOCOL": "https",
        "LC_ALL": "C",
    }


def map_git_failure(stderr: str) -> str:
    low = stderr.lower()
    if any(
        s in low
        for s in ("not found", "could not read username", "authentication", "terminal prompts")
    ):
        return NOT_FOUND_MESSAGE
    if "could not resolve host" in low or "unable to access" in low or "connect" in low:
        return "GitHub could not be reached. Check the internet connection and try again."
    return "Git could not fetch the repository."


def _tree_bytes(path: Path) -> int:
    total = 0
    for dirpath, _dirs, files in os.walk(path, followlinks=False):
        for name in files:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                continue
    return total


def _kill_group(proc: subprocess.Popen) -> None:
    """Kill git and everything it started (remote helpers, ssh, ...). Safe to call twice."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # already gone
    try:
        proc.kill()
    except OSError:
        pass


def git_clone(clone_url: str, dest: Path) -> None:
    """The real cloner: runs git with a time limit and a size limit, raising safe errors."""
    s = get_settings()
    cmd = build_clone_command(clone_url, dest)
    env = git_environment(dest.parent)
    max_bytes = s.repo_analyzer_max_mb * 1024 * 1024
    try:
        proc = subprocess.Popen(  # noqa: S603 — fixed argument list, no shell
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,  # its own process group, so a timeout can stop helpers too
        )
    except OSError as e:
        raise RepoAnalyzerError("Git is not available on this computer.") from e
    started = time.monotonic()
    try:
        while proc.poll() is None:
            if time.monotonic() - started > s.repo_analyzer_clone_timeout:
                _kill_group(proc)
                raise RepoAnalyzerError(
                    f"Fetching the repository took longer than {s.repo_analyzer_clone_timeout} "
                    "seconds, so it was stopped."
                )
            if dest.exists() and _tree_bytes(dest) > max_bytes:
                _kill_group(proc)
                raise RepoAnalyzerError(
                    f"The repository is larger than the {s.repo_analyzer_max_mb} MB limit."
                )
            time.sleep(0.5)
        stderr = proc.stderr.read() if proc.stderr else ""
    finally:
        _kill_group(proc)
        proc.wait()
        if proc.stderr:
            proc.stderr.close()
    if proc.returncode != 0:
        log.warning("git clone failed (exit %s): %s", proc.returncode, stderr[:300])
        raise RepoAnalyzerError(map_git_failure(stderr))
    if _tree_bytes(dest) > max_bytes:
        raise RepoAnalyzerError(
            f"The repository is larger than the {s.repo_analyzer_max_mb} MB limit."
        )


def read_commit_sha(repo_dir: Path) -> str | None:
    try:
        out = subprocess.run(  # noqa: S603 — fixed argument list, no shell
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo_dir), "rev-parse", "HEAD"],
            env=git_environment(repo_dir.parent),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    sha = out.stdout.strip()
    return sha if out.returncode == 0 and len(sha) in (40, 64) else None


@contextmanager
def temp_checkout(clone_url: str, cloner: Cloner | None = None) -> Iterator[tuple[Path, Path]]:
    """Clone into a fresh temporary folder under the work folder; always deletes it afterwards.
    Yields (temporary folder, repository folder)."""
    workdir = Path(get_settings().repo_analyzer_workdir).expanduser()
    workdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="repo-", dir=workdir)).resolve()
    try:
        dest = tmp / "repo"
        (cloner or git_clone)(clone_url, dest)
        if not dest.is_dir():
            raise RepoAnalyzerError("Git could not fetch the repository.")
        yield tmp, dest
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def sweep_orphans(older_than: timedelta | None = None) -> int:
    """Delete `repo-*` folders left in the work folder by a crashed run. Only direct children
    of the work folder are considered, symbolic links are never followed or removed, and only
    folders not touched for longer than the stale threshold go. Returns how many were removed."""
    settings = get_settings()
    workdir = Path(settings.repo_analyzer_workdir).expanduser()
    if older_than is None:
        older_than = timedelta(minutes=settings.repo_analyzer_stale_minutes)
    try:
        entries = list(os.scandir(workdir))
    except OSError:
        return 0
    cutoff = time.time() - older_than.total_seconds()
    removed = 0
    for entry in entries:
        if not entry.name.startswith("repo-"):
            continue
        try:
            if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                continue
            if entry.stat(follow_symlinks=False).st_mtime > cutoff:
                continue
        except OSError:
            continue
        shutil.rmtree(entry.path, ignore_errors=True)  # does not follow links inside
        removed += 1
    return removed
