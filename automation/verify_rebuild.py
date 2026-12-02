"""Reproduce the reviewed release from pinned Naru and Dongbingo source archives."""

import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
import argparse

from collect_dongbingo import main as collect_holdings
from collect_municipal_marc import collect as collect_marc
from run_incremental import ROOT, build

sys.path.insert(0, str(ROOT / "updates/2026-12"))
from rebuild import MANIFEST, prepare_sources, verify_manifest, same_catalog
from inventory import build_inventory

RELEASE = ROOT / "updates/2026-12-completeness"
BASELINE = "50d8c95941a3dcb10e5669e5ebbe40eac5b4ce12"


def extract_municipal(archive, work, receipt):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != receipt["sha256"]:
            raise ValueError("Municipal archive hash differs from the release")
    with zipfile.ZipFile(archive) as source:
        entries = set()
        for item in source.infolist():
            path = item.filename
            if not re.fullmatch(r"(?:(?:dongbingo|marc)/[^/]+|dongbingo/raw/\d{4}\.html\.gz|marc/raw/\d+\.xml\.gz)", path):
                raise ValueError("Unexpected archive member path")
            if path in entries or item.file_size > 32_000_000:
                raise ValueError("Repeated or oversized archive member")
            entries.add(path)
            destination = work / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read(item))


def verify(work, source_zip, municipal_zip, release):
    receipt = json.loads((release / "source-archive.json").read_bytes())
    baseline = work / "baseline.json"
    commit = receipt.get("baseline_commit", BASELINE)
    marc_commit = receipt.get("marc_baseline_commit", commit)
    for value in (commit, marc_commit):
        if not re.fullmatch(r"[a-f0-9]{40}", value):
            raise ValueError("Expected a full baseline commit SHA")
    baseline.write_bytes(subprocess.check_output(["git", "show", f"{commit}:books.json"], cwd=ROOT))
    marc_baseline = work / "marc-baseline.json"
    marc_baseline.write_bytes(subprocess.check_output(["git", "show", f"{marc_commit}:books.json"], cwd=ROOT))
    extract_municipal(municipal_zip, work, receipt)
    municipal = work / "dongbingo"
    marc = work / "marc"
    checkpoint = json.loads((municipal / "checkpoint.json").read_bytes())
    proof_snapshot = release / "municipal-marc-evidence.csv"
    if not proof_snapshot.exists():
        proof_snapshot = marc / "edition-evidence.csv"
    with proof_snapshot.open(encoding="utf-8") as stream:
        evidence = list(csv.DictReader(stream))
    collect_holdings([
        "--output", str(municipal), "--offline", "--expected-total",
        str(checkpoint["expected_total"]), "--max-pages", str(checkpoint["last_completed_page"]),
    ])
    collect_marc(municipal / "holdings.json", marc_baseline, marc, offline=True)
    with (marc / "edition-evidence.csv").open(encoding="utf-8") as stream:
        if list(csv.DictReader(stream)) != evidence:
            raise ValueError("Cached primary MARC does not reproduce the edition evidence")
    source_root = prepare_sources(work, verify_manifest(MANIFEST), source_zip, None)
    database = work / "source-inventory.sqlite"
    build_inventory(source_root, MANIFEST, database)
    proposal = work / "proposal"
    result = build(
        database, MANIFEST, baseline, proposal, municipal, marc / "edition-evidence.csv",
        allow_partial=not checkpoint["complete_window"],
    )
    for name in ("holdings-patch.json", "integrity-report.json", "addition-evidence.json"):
        if json.loads((proposal / name).read_bytes()) != json.loads((release / name).read_bytes()):
            raise ValueError("Rebuilt proposal differs from " + name)
    print("Rebuilt release matches reviewed patch and all addition proofs:", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-zip", type=Path)
    parser.add_argument("--municipal-zip", type=Path, required=True)
    parser.add_argument("--release-dir", type=Path, default=RELEASE)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="yongsan-completeness-") as temp:
        verify(Path(temp), args.source_zip, args.municipal_zip, args.release_dir)
