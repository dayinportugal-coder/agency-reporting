"""Recursive, read-only directory scanning with incremental rescans.

The scanner only reads file metadata and contents. It never deletes, moves or modifies scanned files.
"""
from __future__ import annotations

import fnmatch
import hashlib
import logging
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import Config, normalise_ext

log = logging.getLogger("filescanner")


@dataclass
class ScanStats:
    root: str = ""
    scan_id: int = 0
    files_seen: int = 0
    hashed: int = 0
    reused: int = 0
    new: int = 0
    changed: int = 0
    missing: int = 0
    errors: int = 0
    excluded: int = 0
    error_paths: list[str] = field(default_factory=list)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path, chunk_bytes: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(chunk_bytes)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _is_excluded_dir(name: str, patterns: list[str]) -> bool:
    return any(name == p or fnmatch.fnmatch(name, p) for p in patterns)


def iter_files(root: Path, exclude_dirs: list[str], exclude_exts: list[str],
               follow_symlinks: bool, stats: ScanStats):
    """Yield (path, rel_path) for regular files. Directory errors are logged and skipped."""
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError as exc:
            stats.errors += 1
            stats.error_paths.append(str(current))
            log.warning("Cannot list directory %s: %s", current, exc)
            continue
        for entry in sorted(entries, key=lambda e: e.name):
            p = Path(entry.path)
            try:
                if entry.is_symlink() and not follow_symlinks:
                    log.debug("Skipping symlink %s", p)
                    continue
                if entry.is_dir(follow_symlinks=follow_symlinks):
                    if _is_excluded_dir(entry.name, exclude_dirs):
                        stats.excluded += 1
                        log.debug("Excluded directory %s", p)
                        continue
                    stack.append(p)
                    continue
                if not entry.is_file(follow_symlinks=follow_symlinks):
                    continue
            except OSError as exc:
                stats.errors += 1
                stats.error_paths.append(str(p))
                log.warning("Cannot inspect %s: %s", p, exc)
                continue
            if p.suffix.lower() in exclude_exts:
                stats.excluded += 1
                continue
            yield p, p.relative_to(root).as_posix()


def scan(conn: sqlite3.Connection, directory: str | Path, cfg: Config,
         extra_excludes: list[str] | None = None) -> ScanStats:
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")
    root_key = str(root)
    exclude_dirs = list(cfg.exclude_dirs) + [e for e in (extra_excludes or []) if e]
    exclude_exts = [normalise_ext(e) for e in cfg.exclude_extensions]
    stats = ScanStats(root=root_key)
    started = utcnow()
    cur = conn.execute("INSERT INTO scans (root, started_at) VALUES (?, ?)", (root_key, started))
    stats.scan_id = int(cur.lastrowid or 0)

    previous = {
        r["rel_path"]: r
        for r in conn.execute("SELECT rel_path, size, mtime, sha256, status FROM files WHERE root = ?", (root_key,))
    }
    seen: set[str] = set()

    for path, rel in iter_files(root, exclude_dirs, exclude_exts, cfg.follow_symlinks, stats):
        seen.add(rel)
        stats.files_seen += 1
        now = utcnow()
        prev = previous.get(rel)
        try:
            st = path.stat()
            size, mtime = st.st_size, st.st_mtime
            unchanged = (
                prev is not None and prev["status"] == "ok" and prev["sha256"]
                and prev["size"] == size and prev["mtime"] == mtime
            )
            if unchanged:
                digest = prev["sha256"]
                stats.reused += 1
                log.debug("Unchanged, hash reused: %s", rel)
            else:
                digest = sha256_file(path, cfg.hash_chunk_bytes)
                stats.hashed += 1
            if prev is None:
                stats.new += 1
            elif not unchanged:
                stats.changed += 1
            status, error = "ok", None
        except OSError as exc:
            size = prev["size"] if prev else None
            mtime = prev["mtime"] if prev else None
            digest = None
            status, error = "error", f"{type(exc).__name__}: {exc.strerror or exc}"
            stats.errors += 1
            stats.error_paths.append(str(path))
            log.warning("Cannot read %s: %s", path, exc)

        conn.execute(
            """
            INSERT INTO files (root, rel_path, path, name, size, mtime, sha256, status, error,
                               first_seen_at, last_scanned_at, last_scan_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(root, rel_path) DO UPDATE SET
                path = excluded.path, size = excluded.size, mtime = excluded.mtime,
                sha256 = excluded.sha256, status = excluded.status, error = excluded.error,
                last_scanned_at = excluded.last_scanned_at, last_scan_id = excluded.last_scan_id
            """,
            (root_key, rel, str(path), path.name, size, mtime, digest, status, error, now, now, stats.scan_id),
        )

    # Files recorded before but not seen now are marked missing (database rows are kept, nothing on disk is touched).
    for rel, prev in previous.items():
        if rel not in seen and prev["status"] != "missing":
            # Only mark missing if it really is gone; excluded paths stay as they were.
            if not (root / rel).exists():
                conn.execute(
                    "UPDATE files SET status = 'missing', last_scanned_at = ?, last_scan_id = ? WHERE root = ? AND rel_path = ?",
                    (utcnow(), stats.scan_id, root_key, rel),
                )
                stats.missing += 1
                log.info("Previously recorded file no longer found (marked missing): %s", rel)

    conn.execute(
        """UPDATE scans SET finished_at = ?, files_seen = ?, files_hashed = ?, files_reused = ?, files_new = ?,
           files_changed = ?, files_missing = ?, errors = ? WHERE id = ?""",
        (utcnow(), stats.files_seen, stats.hashed, stats.reused, stats.new, stats.changed,
         stats.missing, stats.errors, stats.scan_id),
    )
    conn.commit()
    log.info("Scan #%s of %s finished: %s files, %s hashed, %s reused, %s errors",
             stats.scan_id, root_key, stats.files_seen, stats.hashed, stats.reused, stats.errors)
    return stats
