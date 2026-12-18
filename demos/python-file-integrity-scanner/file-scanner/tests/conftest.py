from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def sample_tree(tmp_path: Path) -> Path:
    root = tmp_path / "data"
    (root / "docs").mkdir(parents=True)
    (root / "backup" / "old").mkdir(parents=True)
    (root / "cache").mkdir()
    (root / "a.txt").write_bytes(b"hello world")
    (root / "docs" / "a_copy.txt").write_bytes(b"hello world")
    (root / "backup" / "a_copy2.txt").write_bytes(b"hello world")
    (root / "docs" / "report.pdf").write_bytes(b"%PDF-1.4 sample content")
    (root / "backup" / "old" / "report.pdf").write_bytes(b"%PDF-1.4 sample content")
    (root / "unique.bin").write_bytes(os.urandom(2048))
    (root / "cache" / "cached.txt").write_bytes(b"hello world")
    (root / "debug.log").write_bytes(b"log line")
    (root / "empty_dir").mkdir()
    return root


@pytest.fixture
def cfg_file(tmp_path: Path) -> Path:
    p = tmp_path / "filescanner.ini"
    p.write_text(
        "[scanner]\n"
        f"db_path = {tmp_path / 'test.db'}\n"
        f"report_dir = {tmp_path / 'reports'}\n"
        "exclude_dirs = cache\n"
        "exclude_extensions = .log\n\n"
        "[logging]\nlevel = WARNING\n",
        encoding="utf-8",
    )
    return p
