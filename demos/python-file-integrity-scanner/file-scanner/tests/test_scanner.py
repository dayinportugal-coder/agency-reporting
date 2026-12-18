from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path

import pytest

from filescanner.cli import main
from filescanner.config import load_config
from filescanner.db import connect
from filescanner.report import build_report, render
from filescanner.scanner import scan, sha256_file

IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def run_scan(root: Path, cfg_file: Path, *extra: str) -> int:
    return main(["--config", str(cfg_file), "scan", str(root), *extra])


def db(cfg_file: Path) -> sqlite3.Connection:
    return connect(cfg_file.parent / "test.db")


def test_normal_scan_records_metadata(sample_tree, cfg_file, capsys):
    assert run_scan(sample_tree, cfg_file) == 0
    conn = db(cfg_file)
    rows = {r["rel_path"]: r for r in conn.execute("SELECT * FROM files")}
    assert "a.txt" in rows and "docs/a_copy.txt" in rows
    r = rows["a.txt"]
    assert r["size"] == 11
    assert r["sha256"] == hashlib.sha256(b"hello world").hexdigest()
    assert r["mtime"] == pytest.approx((sample_tree / "a.txt").stat().st_mtime)
    assert r["last_scanned_at"]
    out = capsys.readouterr().out
    assert "No files were modified or deleted." in out


def test_exclusions_from_config_and_cli(sample_tree, cfg_file):
    run_scan(sample_tree, cfg_file, "--exclude", "backup")
    rels = {r["rel_path"] for r in db(cfg_file).execute("SELECT rel_path FROM files")}
    assert "cache/cached.txt" not in rels          # excluded folder from config
    assert "debug.log" not in rels                 # excluded extension from config
    assert not any(r.startswith("backup/") for r in rels)  # --exclude on CLI


def test_duplicate_detection_groups_by_sha256(sample_tree, cfg_file):
    run_scan(sample_tree, cfg_file)
    rep = build_report(db(cfg_file))
    s = rep["summary"]
    assert s["total_files"] == 6
    assert s["duplicate_groups"] == 2
    groups = {g["copies"]: g for g in rep["duplicate_groups"]}
    assert groups[3]["wasted_bytes"] == 2 * len(b"hello world")
    assert groups[2]["wasted_bytes"] == len(b"%PDF-1.4 sample content")
    assert s["wasted_bytes"] == 22 + len(b"%PDF-1.4 sample content")


def test_empty_directory(tmp_path, cfg_file):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run_scan(empty, cfg_file) == 0
    rep = build_report(db(cfg_file))
    assert rep["summary"]["total_files"] == 0
    assert rep["summary"]["duplicate_groups"] == 0


@pytest.mark.skipif(IS_ROOT, reason="root bypasses file permissions")
def test_inaccessible_file_does_not_stop_scan(sample_tree, cfg_file):
    locked = sample_tree / "locked.bin"
    locked.write_bytes(b"secret")
    locked.chmod(0)
    try:
        assert run_scan(sample_tree, cfg_file) == 0
    finally:
        locked.chmod(0o644)
    rows = {r["rel_path"]: r for r in db(cfg_file).execute("SELECT * FROM files")}
    assert rows["locked.bin"]["status"] == "error"
    assert rows["a.txt"]["status"] == "ok"
    rep = build_report(db(cfg_file))
    assert rep["summary"]["files_with_errors"] == 1


@pytest.mark.skipif(IS_ROOT, reason="root bypasses directory permissions")
def test_inaccessible_directory_does_not_stop_scan(sample_tree, cfg_file):
    locked_dir = sample_tree / "private"
    locked_dir.mkdir()
    (locked_dir / "x.txt").write_text("x")
    locked_dir.chmod(0)
    try:
        assert run_scan(sample_tree, cfg_file) == 0
    finally:
        locked_dir.chmod(0o755)
    scan_row = db(cfg_file).execute("SELECT errors FROM scans ORDER BY id DESC LIMIT 1").fetchone()
    assert scan_row["errors"] >= 1
    assert db(cfg_file).execute("SELECT COUNT(*) FROM files WHERE status = 'ok'").fetchone()[0] == 6


def test_large_file_chunked_hash(tmp_path, cfg_file):
    root = tmp_path / "big"
    root.mkdir()
    data = os.urandom(20 * 1024 * 1024)
    (root / "big1.bin").write_bytes(data)
    (root / "big2.bin").write_bytes(data)
    assert sha256_file(root / "big1.bin", 4096) == hashlib.sha256(data).hexdigest()
    run_scan(root, cfg_file)
    rep = build_report(db(cfg_file))
    assert rep["summary"]["duplicate_groups"] == 1
    assert rep["summary"]["wasted_bytes"] == len(data)


def test_incremental_rescan_reuses_hashes_and_detects_changes(sample_tree, cfg_file):
    cfg = load_config(cfg_file)
    conn = db(cfg_file)
    first = scan(conn, sample_tree, cfg)
    assert first.hashed == 6 and first.reused == 0
    second = scan(conn, sample_tree, cfg)
    assert second.hashed == 0 and second.reused == 6

    target = sample_tree / "unique.bin"
    target.write_bytes(b"changed content")
    os.utime(target, (target.stat().st_atime, target.stat().st_mtime + 5))
    third = scan(conn, sample_tree, cfg)
    assert third.changed == 1 and third.hashed == 1 and third.reused == 5
    row = conn.execute("SELECT sha256 FROM files WHERE rel_path = 'unique.bin'").fetchone()
    assert row["sha256"] == hashlib.sha256(b"changed content").hexdigest()


def test_missing_file_is_marked_not_removed(sample_tree, cfg_file):
    cfg = load_config(cfg_file)
    conn = db(cfg_file)
    scan(conn, sample_tree, cfg)
    (sample_tree / "unique.bin").unlink()  # test setup only: the scanner itself never deletes
    st = scan(conn, sample_tree, cfg)
    assert st.missing == 1
    row = conn.execute("SELECT status FROM files WHERE rel_path = 'unique.bin'").fetchone()
    assert row["status"] == "missing"


def test_database_consistency_no_duplicate_records(sample_tree, cfg_file):
    cfg = load_config(cfg_file)
    conn = db(cfg_file)
    for _ in range(3):
        scan(conn, sample_tree, cfg)
    total = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    distinct = conn.execute("SELECT COUNT(DISTINCT root || '/' || rel_path) FROM files").fetchone()[0]
    assert total == distinct == 6
    assert conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 3


def test_reports_in_all_formats(sample_tree, cfg_file, tmp_path, capsys):
    run_scan(sample_tree, cfg_file)
    capsys.readouterr()
    assert main(["--config", str(cfg_file), "report", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(["total_files", "total_size_bytes", "duplicate_groups", "wasted_bytes"]) <= set(data["summary"])
    assert main(["--config", str(cfg_file), "report", "--format", "csv"]) == 0
    csv_out = capsys.readouterr().out
    assert csv_out.splitlines()[0].startswith("group,sha256,copies")
    assert len(csv_out.splitlines()) == 1 + 5
    out = tmp_path / "report.txt"
    assert main(["--config", str(cfg_file), "report", "--format", "txt", "--output", str(out)]) == 0
    txt = out.read_text()
    assert "Total files scanned" in txt and "Wasted storage" in txt
    assert main(["--config", str(cfg_file), "duplicates"]) == 0
    assert "duplicate group(s)" in capsys.readouterr().out


def test_scanner_never_modifies_or_deletes_files(sample_tree, cfg_file):
    before = {p: (p.read_bytes(), p.stat().st_mtime) for p in sample_tree.rglob("*") if p.is_file()}
    run_scan(sample_tree, cfg_file)
    run_scan(sample_tree, cfg_file)
    after = {p: (p.read_bytes(), p.stat().st_mtime) for p in sample_tree.rglob("*") if p.is_file()}
    assert before == after


def test_invalid_directory_returns_error(tmp_path, cfg_file):
    assert main(["--config", str(cfg_file), "scan", str(tmp_path / "nope")]) == 2
