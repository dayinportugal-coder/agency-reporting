"""Duplicate grouping and JSON / CSV / TXT reports."""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any


def latest_root(conn: sqlite3.Connection, root: str | None = None) -> str | None:
    if root:
        return root
    row = conn.execute("SELECT root FROM scans ORDER BY id DESC LIMIT 1").fetchone()
    return row["root"] if row else None


def duplicate_groups(conn: sqlite3.Connection, root: str) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    rows = conn.execute(
        """SELECT sha256, COUNT(*) AS n, MAX(size) AS size FROM files
           WHERE root = ? AND status = 'ok' AND sha256 IS NOT NULL
           GROUP BY sha256 HAVING n > 1 ORDER BY (n - 1) * MAX(size) DESC, sha256""",
        (root,),
    ).fetchall()
    for r in rows:
        files = [dict(f) for f in conn.execute(
            "SELECT path, rel_path, size, mtime, last_scanned_at FROM files WHERE root = ? AND sha256 = ? AND status = 'ok' ORDER BY rel_path",
            (root, r["sha256"]),
        )]
        groups.append({
            "sha256": r["sha256"],
            "size_bytes": r["size"],
            "copies": r["n"],
            "wasted_bytes": (r["n"] - 1) * (r["size"] or 0),
            "files": files,
        })
    return groups


def build_report(conn: sqlite3.Connection, root: str | None = None) -> dict[str, Any]:
    root = latest_root(conn, root)
    if root is None:
        raise LookupError("No scans recorded yet. Run 'scan <dir>' first.")
    tot = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(size), 0) AS s FROM files WHERE root = ? AND status = 'ok'", (root,)
    ).fetchone()
    errs = conn.execute("SELECT COUNT(*) AS n FROM files WHERE root = ? AND status = 'error'", (root,)).fetchone()["n"]
    missing = conn.execute("SELECT COUNT(*) AS n FROM files WHERE root = ? AND status = 'missing'", (root,)).fetchone()["n"]
    last = conn.execute("SELECT * FROM scans WHERE root = ? ORDER BY id DESC LIMIT 1", (root,)).fetchone()
    groups = duplicate_groups(conn, root)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": root,
        "summary": {
            "total_files": tot["n"],
            "total_size_bytes": tot["s"],
            "duplicate_groups": len(groups),
            "duplicate_files": sum(g["copies"] for g in groups),
            "wasted_bytes": sum(g["wasted_bytes"] for g in groups),
            "files_with_errors": errs,
            "files_missing_since_last_scan": missing,
        },
        "last_scan": dict(last) if last else None,
        "duplicate_groups": groups,
        "errors": [dict(e) for e in conn.execute(
            "SELECT path, error, last_scanned_at FROM files WHERE root = ? AND status = 'error' ORDER BY rel_path", (root,))],
        "note": "Read-only report. The scanner never deletes or modifies scanned files.",
    }


def human_size(n: int | float | None) -> str:
    if n is None:
        return "-"
    units = ["B", "KB", "MB", "GB", "TB"]
    v = float(n)
    for u in units:
        if v < 1024 or u == units[-1]:
            return f"{int(v)} {u}" if u == "B" else f"{v:.2f} {u}"
        v /= 1024
    return f"{v:.2f} TB"


def render(report: dict[str, Any], fmt: str) -> str:
    fmt = fmt.lower()
    if fmt == "json":
        return json.dumps(report, indent=2, ensure_ascii=False)
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["group", "sha256", "copies", "size_bytes", "wasted_bytes", "path", "mtime_utc", "last_scanned_at"])
        for i, g in enumerate(report["duplicate_groups"], 1):
            for f in g["files"]:
                mt = datetime.fromtimestamp(f["mtime"], timezone.utc).isoformat(timespec="seconds") if f["mtime"] else ""
                w.writerow([i, g["sha256"], g["copies"], g["size_bytes"], g["wasted_bytes"], f["path"], mt, f["last_scanned_at"]])
        return buf.getvalue()
    if fmt == "txt":
        s = report["summary"]
        lines = [
            "FILE INTEGRITY SCANNER - REPORT",
            f"Root: {report['root']}",
            f"Generated: {report['generated_at']}",
            "",
            "SUMMARY",
            f"  Total files scanned:          {s['total_files']}",
            f"  Total storage size:           {human_size(s['total_size_bytes'])} ({s['total_size_bytes']} bytes)",
            f"  Duplicate groups:             {s['duplicate_groups']}",
            f"  Files in duplicate groups:    {s['duplicate_files']}",
            f"  Wasted storage (duplicates):  {human_size(s['wasted_bytes'])} ({s['wasted_bytes']} bytes)",
            f"  Files with read errors:       {s['files_with_errors']}",
            f"  Files missing since rescan:   {s['files_missing_since_last_scan']}",
            "",
            "DUPLICATE GROUPS",
        ]
        if not report["duplicate_groups"]:
            lines.append("  (none)")
        for i, g in enumerate(report["duplicate_groups"], 1):
            lines.append(f"  Group {i}: {g['copies']} copies, {human_size(g['size_bytes'])} each, wasted {human_size(g['wasted_bytes'])}")
            lines.append(f"    SHA-256: {g['sha256']}")
            for f in g["files"]:
                lines.append(f"    - {f['path']}")
        if report["errors"]:
            lines += ["", "ERRORS (scan continued)"]
            lines += [f"  - {e['path']}: {e['error']}" for e in report["errors"]]
        lines += ["", report["note"]]
        return "\n".join(lines) + "\n"
    raise ValueError(f"Unknown format: {fmt} (use json, csv or txt)")
