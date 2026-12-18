# File Integrity Scanner (Python 3.11+, Linux)

A read-only command-line utility that scans folders recursively, records file metadata and SHA-256 hashes in SQLite,
groups duplicate files by SHA-256 and writes JSON, CSV and TXT reports.

**The scanner never deletes, moves or modifies scanned files.** It opens files for reading only.

## Installation

```bash
# Python 3.11 or newer, standard library only
unzip file-scanner.zip && cd file-scanner
python3 --version                          # must be >= 3.11
```

No third-party packages are needed to run the scanner. Tests need pytest:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install pytest
```

## Configuration

Adjust `filescanner.ini` (example included). If `./filescanner.ini` exists it is loaded automatically;
otherwise pass `--config path/to/file.ini`. Relative paths in the config are resolved against the config file's folder,
so there are no hardcoded absolute paths.

| Key | Section | Meaning |
| --- | --- | --- |
| `db_path` | scanner | SQLite database file |
| `exclude_dirs` | scanner | comma-separated folder names or glob patterns to skip |
| `exclude_extensions` | scanner | comma-separated extensions to skip |
| `follow_symlinks` | scanner | `false` by default (symlinks are skipped, no loops) |
| `hash_chunk_bytes` | scanner | chunk size for hashing large files |
| `level` | logging | DEBUG, INFO, WARNING, ERROR |
| `file` | logging | optional log file (empty = console only) |

## Usage

```bash
python3 -m filescanner scan /home/user/data
python3 -m filescanner scan /home/user/data --exclude cache,tmp
python3 -m filescanner scan /home/user/data --exclude-ext .bak,.iso
python3 -m filescanner report --format json
python3 -m filescanner report --format csv --output reports/duplicates.csv
python3 -m filescanner report --format txt
python3 -m filescanner duplicates
python3 -m filescanner --log-level DEBUG scan /home/user/data
```

Global options: `--config`, `--db`, `--log-level`, `--version`.

## How it works

- **Scanning**: iterative walk with `os.scandir`; excluded folders are pruned, excluded extensions skipped.
- **Metadata**: path, name, size, modification time and SHA-256 (streamed in chunks, so large files use little memory).
- **Errors**: unreadable files or folders are logged and stored with `status = error`; the scan continues.
- **Incremental rescans**: if size and mtime are unchanged, the stored SHA-256 is reused instead of hashing again.
  Rows are keyed by `UNIQUE(root, rel_path)` and updated in place, so rescans never create duplicate records.
  `first_seen_at` and `last_scanned_at` track when each file was first and last scanned.
- **Missing files**: a previously recorded file that is no longer on disk is marked `missing`; its database row is kept.
- **Duplicates**: files with the same SHA-256 form a group. Wasted space = `(copies - 1) * size`.
- **Reports**: totals (files, storage size, duplicate groups, wasted space), duplicate groups with file lists, and errors.

## Tests

```bash
python3 -m pytest -v
```

Covers normal scanning, exclusions, duplicate detection, empty directories, inaccessible files and folders,
large files, incremental scanning, missing files, database consistency, all report formats and the
"never modifies or deletes files" guarantee.

## Sample output

See `samples/`: sample data, `sample_report.json`, `sample_report.csv`, `sample_report.txt` and `sample_duplicates.txt`.
