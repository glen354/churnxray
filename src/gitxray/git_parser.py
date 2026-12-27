"""Safe, zero-dependency wrapper around `git log` for repository history extraction."""

from __future__ import annotations

import fnmatch
import os
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple


RECORD_SEP = "\x1e"
FIELD_SEP = "\x1f"


class GitError(RuntimeError):
    """Raised when git is missing or the target path is not a valid repository."""


@dataclass
class CommitRecord:
    sha: str
    author: str
    timestamp: datetime
    subject: str
    files: Dict[str, Tuple[int, int]] = field(default_factory=dict)  # path -> (added, deleted)


def _run_git(repo_path: str, args: Sequence[str]) -> str:
    # Disable core.quotepath so non-ASCII (e.g. Turkish) filenames are returned verbatim.
    cmd = ["git", "-c", "core.quotepath=false", "-C", repo_path, *args]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError("git executable not found on PATH.") from exc

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(err or f"git command failed: {' '.join(args)}")

    return proc.stdout.decode("utf-8", errors="replace")


def verify_repo(repo_path: str) -> str:
    """Return canonical repository root path or raise GitError."""
    if not os.path.isdir(repo_path):
        raise GitError(f"Directory does not exist: {repo_path}")
    root = _run_git(repo_path, ["rev-parse", "--show-toplevel"]).strip()
    if not root:
        raise GitError(f"Not a git repository: {repo_path}")
    return root


def _normalize_rename(raw_path: str) -> str:
    """Normalize git numstat rename notation like 'src/{old => new}/a.py' to its new path."""
    if " => " not in raw_path:
        return raw_path
    if "{" in raw_path and "}" in raw_path:
        prefix, rest = raw_path.split("{", 1)
        inside, suffix = rest.split("}", 1)
        _, new_part = inside.split(" => ", 1)
        joined = f"{prefix}{new_part}{suffix}"
        while "//" in joined:
            joined = joined.replace("//", "/")
        return joined
    _, new_path = raw_path.split(" => ", 1)
    return new_path.strip()


def _is_excluded(path: str, patterns: Sequence[str]) -> bool:
    for pattern in patterns:
        if fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(os.path.basename(path), pattern):
            return True
    return False


def parse_commits(
    repo_root: str,
    since: Optional[str] = None,
    exclude_patterns: Sequence[str] = (),
    max_commits: Optional[int] = None,
) -> List[CommitRecord]:
    """Parse non-merge commits with per-file numstat churn."""
    fmt = f"{RECORD_SEP}%H{FIELD_SEP}%aN{FIELD_SEP}%aI{FIELD_SEP}%s"
    args = [
        "log",
        "--no-merges",
        "--numstat",
        "-M",
        f"--pretty=format:{fmt}",
    ]
    if since:
        args.append(f"--since={since}")
    if max_commits is not None and max_commits > 0:
        args.append(f"-n{max_commits}")

    try:
        output = _run_git(repo_root, args)
    except GitError as exc:
        if "does not have any commits yet" in str(exc):
            return []
        raise

    commits: List[CommitRecord] = []
    for chunk in output.split(RECORD_SEP):
        chunk = chunk.strip()
        if not chunk:
            continue
        lines = chunk.splitlines()
        header_parts = lines[0].split(FIELD_SEP, 3)
        if len(header_parts) < 4:
            continue
        sha, author, iso_date, subject = header_parts
        try:
            timestamp = datetime.fromisoformat(iso_date)
        except ValueError:
            timestamp = datetime.now().astimezone()

        file_stats: Dict[str, Tuple[int, int]] = {}
        for line in lines[1:]:
            if not line.strip():
                continue
            parts = line.split("\t", 2)
            if len(parts) != 3:
                continue
            added_raw, deleted_raw, raw_path = parts
            path = _normalize_rename(raw_path.strip())
            if not path or _is_excluded(path, exclude_patterns):
                continue
            # Binary files report '-' for added/deleted.
            added = int(added_raw) if added_raw.isdigit() else 0
            deleted = int(deleted_raw) if deleted_raw.isdigit() else 0
            prev_add, prev_del = file_stats.get(path, (0, 0))
            file_stats[path] = (prev_add + added, prev_del + deleted)

        commits.append(
            CommitRecord(
                sha=sha,
                author=author.strip() or "Unknown",
                timestamp=timestamp,
                subject=subject.strip(),
                files=file_stats,
            )
        )
    return commits


def get_tracked_files_loc(
    repo_root: str,
    exclude_patterns: Sequence[str] = (),
) -> Dict[str, int]:
    """Return current line count (proxy for size/complexity) of tracked text files."""
    output = _run_git(repo_root, ["ls-files"])
    loc_map: Dict[str, int] = {}
    for rel in output.splitlines():
        rel = rel.strip()
        if not rel or _is_excluded(rel, exclude_patterns):
            continue
        full_path = os.path.join(repo_root, rel)
        if not os.path.isfile(full_path):
            continue
        try:
            if os.path.getsize(full_path) > 2 * 1024 * 1024:
                continue
            with open(full_path, "rb") as fh:
                data = fh.read()
            if b"\x00" in data[:4096]:
                continue
            lines = data.count(b"\n")
            if data and not data.endswith(b"\n"):
                lines += 1
            loc_map[rel] = lines
        except OSError:
            continue
    return loc_map


def get_repo_name(repo_root: str) -> str:
    return os.path.basename(os.path.normpath(repo_root)) or repo_root
