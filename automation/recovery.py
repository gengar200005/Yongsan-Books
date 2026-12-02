"""Produce a catalog proposal from a pinned, reproducible municipal source snapshot."""

import argparse
import base64
import io
import re
import json
from pathlib import Path
import sys
import zipfile

from collect_dongbingo import main as capture
from collect_municipal_marc import collect
from run_incremental import build, ROOT

sys.path.insert(0, str(ROOT / "updates/2026-12"))
from rebuild import MANIFEST, prepare_sources, verify_manifest
from inventory import build_inventory


def run(work, seed=None, source_zip=None, holdings_only=False):
    work.mkdir(parents=True, exist_ok=True)
    municipal = work / "dongbingo"
    municipal.mkdir(exist_ok=True)
    if seed is not None and not (municipal / "checkpoint.json").exists():
        # The seed was captured earlier during the same calendar day.
        encoded = "".join(path.read_text().strip() for path in sorted(seed.glob("part-*.b64")))
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(encoded, validate=True))) as package:
            for member in package.infolist():
                if not re.fullmatch(r"(?:dongbingo/(?:checkpoint.json|raw/\d{4}\.html\.gz)|marc/raw/\d+\.xml\.gz)", member.filename):
                    raise ValueError("Unexpected checkpoint member")
                if member.file_size > 2_000_000:
                    raise ValueError("Checkpoint member is too large")
                destination = work / member.filename
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(package.read(member))
    capture(["--output", str(municipal)])
    if holdings_only:
        return
    marc = work / "marc"
    summary = collect(municipal / "holdings.json", ROOT / "books.json", marc)
    if summary["failures"]:
        print("MARC collection stopped. Only verified records will enter the proposal.", flush=True)
    source_root = prepare_sources(work, verify_manifest(MANIFEST), source_zip, None)
    database = work / "inventory.sqlite"
    build_inventory(source_root, MANIFEST, database)
    proposal = work / "proposal"
    result = build(
        database, MANIFEST, ROOT / "books.json", proposal, municipal,
        marc / "edition-evidence.csv",
    )
    print(json.dumps(result, ensure_ascii=False), flush=True)


def archive(work):
    path = work / "municipal-source.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        for folder in ("dongbingo", "marc"):
            for file in sorted((work / folder).rglob("*")):
                if file.is_file() and file.suffix != ".tmp":
                    package.write(file, file.relative_to(work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seed", type=Path)
    parser.add_argument("--source-zip", type=Path)
    parser.add_argument("--archive-only", action="store_true")
    parser.add_argument("--holdings-only", action="store_true")
    args = parser.parse_args()
    if args.archive_only:
        archive(args.work)
    else:
        run(args.work, args.seed, args.source_zip, args.holdings_only)
