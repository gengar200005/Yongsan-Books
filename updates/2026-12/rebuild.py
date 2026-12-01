"""Rebuild and verify the December catalog from the pinned November source files."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zipfile

from apply_update import merge
from inventory import build_inventory
from reconcile import reconcile
from verify_holdings import validate


UPDATE = Path(__file__).resolve().parent
REPO = UPDATE.parents[1]
BASELINE_COMMIT = "fbe980be1bb944035839749c82dcc1a6b661a713"
MANIFEST = UPDATE / "source-manifest.json"
EVIDENCE = [
    UPDATE.parent / "2026-11/collections/edition-evidence.csv",
    UPDATE / "edition-evidence.csv",
    UPDATE / "priority-edition-evidence.csv",
    UPDATE / "other-edition-evidence.csv",
    UPDATE / "lookup-edition-evidence.csv",
    UPDATE / "marc/public-catalog-supplement-evidence.csv",
]
# The reviewed report tracks the original Cheongpa and Yongam queues (535 entries).
PRIOR_CANDIDATES = UPDATE / "prior-priority-candidates.csv"
OUTPUT_FILES = (
    "books.json", "holdings-patch.json", "validation-report.json", "priority-decisions.csv",
)
BUFFER_SIZE = 1024 * 1024


def read_json(path):
    return json.loads(path.read_bytes())


def verify_manifest(path):
    manifest = read_json(path)
    files = manifest["files"]
    if len(files) != manifest["file_count"] or len(files) != 18:
        raise ValueError("Expected the 18 November library snapshots")
    for spec in files:
        code = spec["library_code"]
        if not re.fullmatch(r"\d{6}", code) or spec["archive_path"] != f"sources/{code}_2026-11.csv":
            raise ValueError("Unexpected source filename in the November manifest")
        if spec["data_month"] != "2026-11" or not re.fullmatch(r"[0-9a-f]{64}", spec["sha256"]):
            raise ValueError(f"Invalid source month or checksum: {code}")
        if not re.fullmatch(r"https://www\.data4library\.kr/comn/fileDownload\?cn=\d+", spec["source_url"]):
            raise ValueError(f"Unexpected official source URL: {code}")
        if not isinstance(spec["bytes"], int) or spec["bytes"] < 1:
            raise ValueError(f"Invalid declared source size: {code}")
    if len({spec["library_code"] for spec in files}) != len(files):
        raise ValueError("Duplicate library records in the November manifest")
    return files


def save_stream(source, destination, byte_limit):
    size = 0
    digest = hashlib.sha256()
    with destination.open("wb") as target:
        while chunk := source.read(BUFFER_SIZE):
            size += len(chunk)
            if size > byte_limit:
                raise ValueError("Download or ZIP member exceeds its permitted size")
            digest.update(chunk)
            target.write(chunk)
    return size, digest.hexdigest()


def save_snapshot(source, destination, spec):
    actual = save_stream(source, destination, spec["bytes"])
    if actual != (spec["bytes"], spec["sha256"]):
        raise ValueError("Snapshot does not match the pinned size and SHA-256")


def fetch(url, destination, writer, label):
    if not url.startswith("https://"):
        raise ValueError(f"{label} URL must use HTTPS")
    request = Request(url, headers={"User-Agent": "Yongsan-Books catalog verification"})
    for delay in (0, 2, 5):
        time.sleep(delay)
        try:
            with urlopen(request, timeout=45) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("HTTPS download redirected to an unencrypted URL")
                writer(response, destination)
            return
        except (URLError, OSError, ValueError) as error:
            destination.unlink(missing_ok=True)
            problem = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
    raise ValueError(f"{label} unavailable or does not match the pinned snapshot ({problem})")


def unpack_source_zip(archive, destination, specs):
    (destination / "sources").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        for spec in specs:
            path = spec["archive_path"]
            if names.count(path) != 1 or package.getinfo(path).file_size != spec["bytes"]:
                raise ValueError(f"ZIP member is missing, repeated, or the wrong size: {spec['library_code']}")
            with package.open(path) as source:
                save_snapshot(source, destination / path, spec)


def prepare_sources(work, specs, source_zip, source_dir):
    if source_dir:
        return source_dir.parent if source_dir.name == "sources" else source_dir
    destination = work / "input"
    (destination / "sources").mkdir(parents=True, exist_ok=True)
    if source_zip:
        unpack_source_zip(source_zip, destination, specs)
        return destination
    try:
        for spec in specs:
            fetch(
                spec["source_url"], destination / spec["archive_path"],
                lambda source, path: save_snapshot(source, path, spec),
                f"Official snapshot {spec['library_code']}",
            )
    except ValueError:
        backup_url = os.environ.get("CATALOG_SOURCE_ZIP_URL")
        if not backup_url:
            raise
        print("An official snapshot is unavailable or changed. Verifying the backup ZIP instead.")
        archive = work / "source.zip"
        limit = sum(spec["bytes"] for spec in specs) + 16 * BUFFER_SIZE
        fetch(backup_url, archive, lambda source, path: save_stream(source, path, limit), "Backup ZIP")
        unpack_source_zip(archive, destination, specs)
    return destination


def baseline_bytes(path):
    if path:
        return path.read_bytes()
    result = subprocess.run(
        ["git", "show", f"{BASELINE_COMMIT}:books.json"],
        cwd=REPO, capture_output=True, check=False,
    )
    if result.returncode:
        raise ValueError("The pinned baseline is missing from this checkout. Fetch its Git history.")
    return result.stdout


def same_catalog(left, right):
    def keyed(books):
        return {book["isbn"]: {**book, "lb": sorted(book["lb"])} for book in books}

    return len(left) == len(right) and keyed(left) == keyed(right)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def rebuild(args, work):
    specs = verify_manifest(args.manifest)
    source_root = prepare_sources(work, specs, args.source_zip, args.source_dir)
    baseline = work / "baseline.json"
    baseline.write_bytes(baseline_bytes(args.baseline))
    result = work / "result"
    review = work / "review"
    database = work / "inventory.sqlite"
    build_inventory(source_root, args.manifest, database)
    reconcile(database, baseline, EVIDENCE, PRIOR_CANDIDATES, result, review)
    validate(baseline, result, review / "institution-decisions.csv")

    patch = read_json(result / "holdings-patch.json")
    catalog = merge(baseline.read_bytes(), patch)
    if not same_catalog(json.loads(catalog), read_json(args.catalog)):
        raise ValueError("Rebuilt books.json differs from the reviewed catalog")
    if patch != read_json(UPDATE / "holdings-patch.json"):
        raise ValueError("Rebuilt holdings patch differs from the reviewed patch")
    if read_json(result / "validation-report.json") != read_json(UPDATE / "validation-report.json"):
        raise ValueError("Rebuilt validation report differs from the reviewed report")
    if csv_rows(result / "priority-decisions.csv") != csv_rows(UPDATE / "priority-decisions.csv"):
        raise ValueError("Rebuilt priority decisions differ from the reviewed decisions")
    (result / "books.json").write_bytes(catalog)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        for name in OUTPUT_FILES:
            with (args.output / name).open("xb") as target, (result / name).open("rb") as original:
                shutil.copyfileobj(original, target)
    print(f"Rebuilt catalog, patch, and reports match. Books: {len(json.loads(catalog)):,}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--source-zip", type=Path, help="Original November ZIP")
    sources.add_argument("--source-dir", type=Path, help="Extracted November ZIP directory")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="Pinned source manifest")
    parser.add_argument("--baseline", type=Path, help="Baseline file instead of retrieving it with Git")
    parser.add_argument("--catalog", type=Path, default=REPO / "books.json", help="Catalog to compare")
    parser.add_argument("--output", type=Path, help="Keep verified output in a new or empty directory")
    args = parser.parse_args()
    if args.output and args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error("--output must be a new or empty directory")
    try:
        with tempfile.TemporaryDirectory(prefix="yongsan-catalog-") as work:
            rebuild(args, Path(work))
    except AssertionError:
        print("Catalog rebuild failed: a holdings, source total, or edition regression check failed.", file=sys.stderr)
        return 1
    except (OSError, KeyError, zipfile.BadZipFile):
        print("Catalog rebuild failed: a required input is missing, unreadable, or invalid.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"Catalog rebuild failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
