"""Command-line interface: scan, report, duplicates."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .config import load_config
from .db import connect
from .report import build_report, human_size, render
from .scanner import scan

log = logging.getLogger("filescanner")


def setup_logging(level: str, log_file: str, base: Path) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if log_file:
        p = Path(log_file)
        handlers.append(logging.FileHandler(p if p.is_absolute() else base / p, encoding="utf-8"))
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filescanner",
        description="Read-only file integrity scanner: SHA-256 hashes, duplicate groups and reports (SQLite).",
    )
    parser.add_argument("--config", help="Path to config file (default: ./filescanner.ini if present)")
    parser.add_argument("--db", help="SQLite database path (overrides config)")
    parser.add_argument("--log-level", help="DEBUG, INFO, WARNING or ERROR (overrides config)")
    parser.add_argument("--version", action="version", version=f"filescanner {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Scan a directory recursively (read-only)")
    p_scan.add_argument("directory")
    p_scan.add_argument("--exclude", default="", help="Comma-separated folder names to exclude, e.g. cache,tmp")
    p_scan.add_argument("--exclude-ext", default="", help="Comma-separated file extensions to exclude, e.g. .log,.tmp")

    p_rep = sub.add_parser("report", help="Generate a report of the latest scanned root")
    p_rep.add_argument("--format", choices=["json", "csv", "txt"], default="txt")
    p_rep.add_argument("--root", help="Scan root to report on (default: latest scan)")
    p_rep.add_argument("--output", help="Write report to this file instead of stdout")

    p_dup = sub.add_parser("duplicates", help="List duplicate groups")
    p_dup.add_argument("--root", help="Scan root (default: latest scan)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    if args.db:
        cfg.db_path = Path(args.db)
    setup_logging(args.log_level or cfg.log_level, cfg.log_file, cfg.base_dir)
    conn = connect(cfg.db_path)
    try:
        if args.command == "scan":
            extra = [e.strip() for e in args.exclude.split(",") if e.strip()]
            if args.exclude_ext:
                cfg.exclude_extensions += [e.strip() for e in args.exclude_ext.split(",") if e.strip()]
            try:
                st = scan(conn, args.directory, cfg, extra)
            except NotADirectoryError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            print(f"Scan #{st.scan_id} of {st.root}")
            print(f"  files seen: {st.files_seen} | hashed: {st.hashed} | unchanged (hash reused): {st.reused}")
            print(f"  new: {st.new} | changed: {st.changed} | missing since last scan: {st.missing}")
            print(f"  excluded entries: {st.excluded} | errors (skipped, scan continued): {st.errors}")
            for p in st.error_paths[:20]:
                print(f"    ! {p}")
            print("  No files were modified or deleted.")
            return 0

        try:
            report = build_report(conn, args.root)
        except LookupError as exc:
            print(str(exc), file=sys.stderr)
            return 1

        if args.command == "report":
            text = render(report, args.format)
            if args.output:
                Path(args.output).write_text(text, encoding="utf-8")
                print(f"Report written to {args.output}")
            else:
                sys.stdout.write(text)
            return 0

        if args.command == "duplicates":
            groups = report["duplicate_groups"]
            s = report["summary"]
            print(f"{len(groups)} duplicate group(s) in {report['root']}, wasted {human_size(s['wasted_bytes'])}")
            for i, g in enumerate(groups, 1):
                print(f"\nGroup {i}: {g['copies']} copies, {human_size(g['size_bytes'])} each, SHA-256 {g['sha256']}")
                for f in g["files"]:
                    print(f"  - {f['path']}")
            return 0
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
