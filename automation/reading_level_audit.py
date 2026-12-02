"""Measure coverage, reconstruct legacy AR errors, and replay a 500-book pilot offline."""

import argparse
from collections import Counter, defaultdict, deque
import gzip
import hashlib
import json
from pathlib import Path
import random
import re
from statistics import mean, median
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from ar_incremental import edition_candidates
from holdings_status import isbn13, read_json
from reading_levels import coverage, state

ROOT = Path(__file__).resolve().parents[1]
MARC = "{http://www.loc.gov/MARC21/slim}"
DONG = "동빙고 어린이 영어도서관"
CHEONGPA = "청파어린이영어도서관"
YONGAM = "용암어린이영어도서관"


def historical_accuracy(books, historical):
    prior = {isbn13(book["isbn"]): book for book in historical if isbn13(book["isbn"])}
    differences = defaultdict(list)
    excluded = Counter()
    for current in books:
        if current.get("arE") is not True:
            continue
        old = prior.get(isbn13(current["isbn"]))
        if not old or current["t"] != old["t"] or current["a"] != old["a"] or not old["ar"] or old["arE"]:
            excluded["no_valid_exact_isbn_title_author_estimate"] += 1
            continue
        official = current["ar"]
        delta = round(old["ar"] * 10) - round(official * 10)
        band = "below_1" if official < 1 else "1_to_3.5" if official <= 3.5 else "above_3.5_to_6" if official <= 6 else "above_6"
        groups = ["all", band]
        if current.get("il") == "LG":
            groups.append("interest_level_LG")
        for library in current["lb"]:
            if library in {DONG, CHEONGPA, YONGAM}:
                groups.append(library)
        for group in groups:
            differences[group].append(delta)
    return {
        "excluded": dict(excluded),
        "groups": {
            group: {
                "n": len(errors),
                "mae": round(mean(map(abs, errors)) / 10, 3),
                "median_ae": median(list(map(abs, errors))) / 10,
                "hit_rate_pct": {
                    threshold / 10: round(sum(abs(e) <= threshold for e in errors) / len(errors) * 100, 2)
                    for threshold in (3, 5, 10)
                },
                "signed_bias": round(mean(errors) / 10, 3),
                "overestimated": sum(e > 0 for e in errors),
                "underestimated": sum(e < 0 for e in errors),
                "exact": sum(e == 0 for e in errors),
            }
            for group, errors in sorted(differences.items())
        },
    }


def tags(book):
    title = book["t"].casefold()
    labels = []
    for library in (DONG, CHEONGPA, YONGAM):
        if library in book["lb"]:
            labels.append(library)
    if DONG in book["lb"] and not book["ar"] and not book["lx"]:
        labels.append("dongbingo_missing_both")
    if re.search(r"\bfly guy\b|\bbluey\b|national geographic kids", title):
        labels.append("preferred_series")
    if re.search(r"reader|step into reading|i can read|reading level|ready.to.read|read with", title):
        labels.append("reader_title")
    if re.search(r"chapter|magic tree house|junie b\.|mercy watson|dragon masters", title):
        labels.append("chapter_title")
    if re.search(r"picture book|storybook|story book", title):
        labels.append("picture_book_title")
    if book["tp"] in {"Nonfiction", "Science", "History", "Animals"}:
        labels.append("nonfiction_or_subject")
    if 0 < book["ar"] <= 3.5 or 200 <= book["lx"] <= 500 or book.get("il") == "LG":
        labels.append("early_reading_proxy")
    labels.append("estimated" if book["ar"] or book["lx"] else "without_raw_levels")
    if "preferred_series" not in labels:
        labels.append("other_series_or_unclassified")
    return labels


def sample(books, overlay, size=500):
    groups = defaultdict(list)
    for book in books:
        isbn = isbn13(book["isbn"])
        if not isbn or all(state(book, overlay, metric) == "official" for metric in ("ar", "lexile")):
            continue
        labels = tags(book)
        row = dict(isbn=isbn, title=book["t"], tags=labels,
                   ar=state(book, overlay, "ar"), lexile=state(book, overlay, "lexile"))
        for label in labels:
            groups[label].append(row)
    rng = random.Random(20261202)
    queues = []
    for _, rows in sorted(groups.items()):
        rows.sort(key=lambda row: row["isbn"])
        rng.shuffle(rows)
        queues.append(deque(rows))
    seen = {}
    while len(seen) < size:
        for queue in queues:
            while queue and queue[0]["isbn"] in seen:
                queue.popleft()
            if queue:
                row = queue.popleft()
                seen[row["isbn"]] = row
            if len(seen) == size:
                break
        else:
            if not any(queues):
                break
    return list(seen.values())


def marc_scan(records, selected):
    counts = Counter()
    matches = set()
    fields_in_sample = Counter()
    missing = {
        metric: {row["isbn"] for row in selected if row[metric] != "official"}
        for metric in ("ar", "lexile")
    }
    candidates = {metric: set() for metric in missing}
    selected_isbns = {row["isbn"] for row in selected}
    for data in records:
        for record in ET.fromstring(data).iter(MARC + "record"):
            counts["records"] += 1
            fields = list(record.findall(MARC + "datafield"))
            edition_isbns = {
                isbn13(re.split(r"\s|\(", sub.text.strip(), maxsplit=1)[0])
                for field in fields if field.get("tag") == "020"
                for sub in field if sub.get("code") == "a" and sub.text
            } - {None}
            exact = edition_isbns & selected_isbns
            matches.update(exact)
            for field in fields:
                tag = field.get("tag")
                if tag not in {"521", "526"}:
                    continue
                counts["field_" + tag] += 1
                if exact:
                    fields_in_sample[tag] += 1
                values = defaultdict(list)
                for sub in field:
                    if sub.text:
                        values[sub.get("code")].append(sub.text.strip())
                # Structured exact-ISBN candidates only. Human edition and rights review is still required.
                if len(edition_isbns) != 1:
                    continue
                if tag == "526" and any("accelerated reader" in name.casefold() for name in values["a"]):
                    if any(re.fullmatch(r"[0-9]{1,2}(?:\.[0-9])?", n) for n in values["c"]):
                        candidates["ar"].update(exact & missing["ar"])
                if tag == "521" and any("lexile" in name.casefold() for name in values["b"]):
                    if any(re.fullmatch(r"(?:AD|BR|HL|IG|NC|GN)?[0-9]{1,4}L\.?", n) for n in values["a"]):
                        candidates["lexile"].update(exact & missing["lexile"])
    return {
        "cached_records": counts["records"],
        "cached_521_fields": counts["field_521"],
        "cached_526_fields": counts["field_526"],
        "exact_isbn_sample_matches": len(matches),
        "matched_521_fields": fields_in_sample["521"],
        "matched_526_fields": fields_in_sample["526"],
        "ar_candidates": sorted(candidates["ar"]),
        "lexile_candidates": sorted(candidates["lexile"]),
        "live_requests": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", required=True, type=Path)
    parser.add_argument("--municipal-zip", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    books = read_json(ROOT / "books.json")
    overlay = read_json(ROOT / "reading-levels.json")
    selected = sample(books, overlay)
    source = read_json(ROOT / "updates/runs/2026-12-02-dongbingo-recovery/source-archive.json")
    if hashlib.sha256(args.municipal_zip.read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("Municipal archive differs from the published source hash")
    with ZipFile(args.municipal_zip) as archive:
        municipal = marc_scan(
            (gzip.decompress(archive.read(name)) for name in archive.namelist()
             if name.startswith("marc/raw/") and name.endswith(".xml.gz")), selected,
        )
    loc = marc_scan((path.read_bytes() for path in sorted((ROOT / "updates/2026-12-completeness/cache/loc").glob("*.xml"))), selected)
    matches = edition_candidates(books)
    report = {
        "legacy_ar_rematching": {
            "exact_isbn_collisions": sum(bool(isbn13(b["isbn"])) for b in books) - len({isbn13(b["isbn"]) for b in books if isbn13(b["isbn"])}),
            "title_author_candidates_total": len(matches),
            "title_author_candidates_in_pilot": sum(row["isbn"] in matches for row in selected),
            "verified_same_text_promotions": 0,
        },
        "catalog_coverage": coverage(books, overlay),
        "historical_sha256": hashlib.sha256(args.historical.read_bytes()).hexdigest(),
        "historical_ar_accuracy": historical_accuracy(books, read_json(args.historical)),
        "pilot": {
            "n": len(selected),
            "ar_official_missing": sum(r["ar"] != "official" for r in selected),
            "lexile_official_missing": sum(r["lexile"] != "official" for r in selected),
            "strata_overlap": dict(Counter(label for row in selected for label in row["tags"])),
            "sources": {"cached_loc": loc, "cached_municipal": municipal},
            "published_ar_added": 0,
            "published_lexile_added": 0,
            "sample": selected,
        },
    }
    report["early_reading"] = {
        "official_ar_1_to_3_5": sum(book["arE"] and 1 <= book["ar"] <= 3.5 for book in books),
        "legacy_ar_estimate_1_to_3_5": sum(not book["arE"] and 1 <= book["ar"] <= 3.5 for book in books),
        "official_lexile_200_to_500": sum(
            200 <= int(re.search(r"[0-9]+", entry["lexile"]).group()) <= 500
            for entry in overlay.values() if "lexile" in entry
        ),
        "legacy_lexile_conversion_200_to_500": sum(200 <= book["lx"] <= 500 for book in books),
        "pilot_early_proxy": sum("early_reading_proxy" in row["tags"] for row in selected),
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
