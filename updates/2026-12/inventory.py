"""Verify the informationNaru snapshots and cache their usable ISBN rows."""

import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-11" / "collections"))
from catalog_validation import NONBOOK_WORD, SET_WORD, canonical_isbn, clean, isbn_components


SCHEMA_VERSION = 1


def ingest(db, path, spec):
    with path.open("rb") as raw:
        digest = hashlib.file_digest(raw, "sha256").hexdigest()
    if path.stat().st_size != spec["bytes"] or digest != spec["sha256"]:
        raise ValueError(f"{path}: source does not match the manifest")
    code = spec["library_code"]
    stats = collections.Counter()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader)
        if header != spec["header"]:
            raise ValueError(f"{path}: header does not match the manifest")
        positions = [header.index(key) for key in (
            "번호", "도서명", "저자", "출판사", "발행년도", "ISBN", "세트 ISBN",
            "권", "도서권수", "주제분류번호",
        )]

        def records():
            for count, row in enumerate(reader, 1):
                stats["source_rows"] += 1
                if len(row) != len(header):
                    raise ValueError(f"{path}: invalid field count at line {reader.line_num}")
                number, title, author, publisher, year, raw, raw_set, volume, copies, subject = (
                    row[index] for index in positions
                )
                if number != str(count):
                    raise ValueError(f"{path}: invalid record sequence at line {reader.line_num}")
                isbns, bad = isbn_components(raw)
                if not isbns:
                    stats["rows_without_valid_isbn"] += 1
                    continue
                if len(isbns) != 1 or bad:
                    flag = "ambiguous_isbn"
                elif not copies.isdecimal() or int(copies) < 1:
                    flag = "invalid_or_zero_copies"
                elif not clean(title):
                    flag = "missing_title"
                elif SET_WORD.search(title) or (raw_set and isbns[0] in isbn_components(raw_set)[0]):
                    flag = "set_edition"
                elif NONBOOK_WORD.search(title):
                    flag = "nonbook"
                else:
                    flag = ""
                stats["valid_isbn_rows"] += 1
                stats["valid_isbn_mentions"] += len(isbns)
                for isbn in isbns:
                    yield isbn, code, reader.line_num, title, author, publisher, year, volume, subject, flag

        db.executemany("INSERT INTO holdings VALUES (?,?,?,?,?,?,?,?,?,?)", records())
    if stats["source_rows"] != spec["row_count_excluding_header"]:
        raise ValueError(f"{path}: source row count does not match the manifest")
    return {**spec, **stats}


def build_inventory(root, manifest_path, database):
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    specs = {spec["library_code"]: spec for spec in manifest["files"]}
    if len(specs) != manifest["file_count"]:
        raise ValueError("The manifest contains duplicate institutions or a file count mismatch")
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE IF NOT EXISTS configuration (key TEXT PRIMARY KEY, value TEXT)")
        expected = f"{SCHEMA_VERSION}:{manifest_sha}"
        cached = db.execute("SELECT value FROM configuration WHERE key='manifest'").fetchone()
        if cached and cached[0] != expected:
            raise ValueError("This inventory was built from a different manifest or schema. Use a new database path.")
        db.execute("INSERT OR IGNORE INTO configuration VALUES ('manifest', ?)", (expected,))
        db.execute("INSERT OR IGNORE INTO configuration VALUES ('expected_sources', ?)", (str(len(specs)),))
        db.execute("INSERT OR IGNORE INTO configuration VALUES ('expected_rows', ?)", (
            str(manifest["total_rows_excluding_headers"]),
        ))
        db.execute("CREATE TABLE IF NOT EXISTS sources (code TEXT PRIMARY KEY, metadata TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS holdings (
            isbn TEXT, code TEXT, line INTEGER, title TEXT, author TEXT, publisher TEXT,
            year TEXT, volume TEXT, subject TEXT, flag TEXT
        )""")
        done = {row[0] for row in db.execute("SELECT code FROM sources")}
        priority = {"711396": 0, "711397": 1}
        for code, spec in sorted(specs.items(), key=lambda item: (priority.get(item[0], 2), item[0])):
            if code in done:
                continue
            with db:
                stats = ingest(db, root / spec["archive_path"], spec)
                db.execute("INSERT INTO sources VALUES (?, ?)", (code, json.dumps(stats, ensure_ascii=False)))
            print(f"{code}: {stats['source_rows']} rows verified", flush=True)
        db.execute("CREATE INDEX IF NOT EXISTS holdings_isbn ON holdings (isbn, code, line)")
        count, = db.execute("SELECT SUM(json_extract(metadata, '$.source_rows')) FROM sources").fetchone()
        if count != manifest["total_rows_excluding_headers"]:
            raise ValueError("The inventory total does not match the manifest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Extracted ZIP directory")
    parser.add_argument("--manifest", type=Path, help="Defaults to manifest.json in the source directory")
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    build_inventory(args.source, args.manifest or args.source / "manifest.json", args.database)
