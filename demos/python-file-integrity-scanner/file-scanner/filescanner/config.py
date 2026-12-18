"""Configuration loading (INI file, no hardcoded absolute paths)."""
from __future__ import annotations

import configparser
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_NAME = "filescanner.ini"


@dataclass
class Config:
    db_path: Path = Path("filescanner.db")
    report_dir: Path = Path("reports")
    exclude_dirs: list[str] = field(default_factory=list)
    exclude_extensions: list[str] = field(default_factory=list)
    follow_symlinks: bool = False
    hash_chunk_bytes: int = 1024 * 1024
    log_level: str = "INFO"
    log_file: str = ""
    base_dir: Path = Path(".")


def _split(value: str) -> list[str]:
    return [v.strip() for v in value.replace("\n", ",").split(",") if v.strip()]


def normalise_ext(ext: str) -> str:
    ext = ext.strip().lower()
    return ext if ext.startswith(".") else "." + ext


def load_config(path: str | Path | None = None) -> Config:
    """Load configuration. Relative paths are resolved against the config file's folder."""
    cfg = Config()
    cfg_path: Path | None
    if path:
        cfg_path = Path(path)
        if not cfg_path.is_file():
            raise FileNotFoundError(f"Config file not found: {cfg_path}")
    else:
        candidate = Path.cwd() / DEFAULT_CONFIG_NAME
        cfg_path = candidate if candidate.is_file() else None

    if cfg_path is None:
        return cfg

    parser = configparser.ConfigParser()
    parser.read(cfg_path, encoding="utf-8")
    base = cfg_path.resolve().parent
    cfg.base_dir = base
    sec = parser["scanner"] if parser.has_section("scanner") else {}
    cfg.db_path = base / sec.get("db_path", "filescanner.db")
    cfg.report_dir = base / sec.get("report_dir", "reports")
    cfg.exclude_dirs = _split(sec.get("exclude_dirs", ""))
    cfg.exclude_extensions = [normalise_ext(e) for e in _split(sec.get("exclude_extensions", ""))]
    cfg.follow_symlinks = str(sec.get("follow_symlinks", "false")).strip().lower() in {"1", "true", "yes", "on"}
    cfg.hash_chunk_bytes = max(4096, int(sec.get("hash_chunk_bytes", str(1024 * 1024))))
    log = parser["logging"] if parser.has_section("logging") else {}
    cfg.log_level = log.get("level", "INFO").upper()
    cfg.log_file = log.get("file", "")
    return cfg
