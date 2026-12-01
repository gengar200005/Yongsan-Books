"""Check the holdings patch, source totals, and the three requested edition regressions."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from inventory import canonical_isbn


def validate(books_path, output, decisions_path):
    source = books_path.read_bytes()
    books = json.loads(source)
    patch = json.loads((output / "holdings-patch.json").read_text(encoding="utf-8"))
    report = json.loads((output / "validation-report.json").read_text(encoding="utf-8"))
    assert patch["baseline_sha256"] == report["baseline_sha256"] == hashlib.sha256(source).hexdigest()
    assert patch["baseline_records"] == report["baseline_records"] == len(books)
    baseline = {book["isbn"]: book for book in books}
    baseline_canonical = {canonical_isbn(isbn) for isbn in baseline}
    assert len(baseline) == len(books)
    new = {book["isbn"]: book for book in patch["new_books"]}
    assert len(new) == len(patch["new_books"]) == report["new_books"]
    assert sum(len(book["lb"]) for book in new.values()) == report["new_holdings"]
    assert not new.keys() & baseline_canonical
    confirmed = set()
    for isbn, names in patch["existing_holdings_additions"].items():
        assert isbn in baseline and set(names).isdisjoint(baseline[isbn]["lb"])
        assert len(names) == len(set(names))
        confirmed.update((canonical_isbn(isbn), name, "added_existing") for name in names)
    for isbn, book in new.items():
        assert canonical_isbn(isbn) == isbn and book["t"].strip()
        assert book["arE"] is False and book["ar"] == book["lx"] == 0
        assert book["lb"] and len(book["lb"]) == len(set(book["lb"]))
        confirmed.update((isbn, name, "added_new") for name in book["lb"])
    observed = Counter()
    traced = {}
    with decisions_path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            institution, isbn, status = (row[key] for key in ("institution", "isbn", "status"))
            observed[institution, status] += 1
            if status.startswith("added_"):
                key = (isbn, institution, status)
                assert key not in traced
                traced[key] = row
    assert traced.keys() == confirmed
    assert report["files"] == len(report["institutions"]) == 18
    assert report["source_rows"] == sum(spec["source_rows"] for spec in report["institutions"].values()) == 1_163_012
    assert observed == Counter({
        (spec["library_name"], status): count
        for spec in report["institutions"].values()
        for status, count in spec["counts"].items()
    })
    assert Counter({
        code: sum(report["institutions"][code]["prior_language_candidates"].values())
        for code in ("711396", "711397")
    }) == {"711396": 276, "711397": 259}
    regressions = (
        ("9780736430531", "청파어린이영어도서관", "Mulan (Disney Princess)", "Gina Ingoglia"),
        ("9780593972014", "청파어린이영어도서관", "Max and Chaffy: Search for the Ice Chaffy", "Jamie Smart"),
        ("9780763670504", "용암어린이영어도서관", "In the Sea", "David Elliott"),
    )
    for isbn, institution, title, author in regressions:
        record = new[isbn]
        assert record["t"] == title and record["a"] == author and institution in record["lb"]
        evidence = traced[(isbn, institution, "added_new")]
        assert evidence["source_url"].startswith("https://") and evidence["source_detail"]
    for isbn, institution in (
        ("9780060541422", "용산꿈나무도서관"),
        ("9780062133151", "회나무 작은도서관"),
        ("9780062246370", "회나무 작은도서관"),
        ("9780060778910", "별밭 작은도서관"),
        ("9780061964282", "별밭 작은도서관"),
    ):
        assert (isbn, institution, "added_new") in traced
    reviews = {(row["isbn"], row["library_code"]): row for row in report["edition_reviews"]}
    for key, expected_statuses in (
        (("9780060289317", "711466"), {"verified", "review"}),
        (("9780062287380", "711497"), {"review"}),
    ):
        entry = reviews[key]
        assert entry["status"] == "held" and entry["reason"] == "edition_review_conflict"
        assert {source["status"] for source in entry["evidence"]} == expected_statuses
        assert all(source["source_url"] and source["source_detail"] for source in entry["evidence"])
        assert all(isbn != key[0] or name != entry["institution"] for isbn, name, _ in traced)
    print(f"18 sources, {report['source_rows']:,} source records and all three edition regressions verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--books", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    args = parser.parse_args()
    validate(args.books, args.output, args.decisions)
