"""Apply the reviewed December patch to the pinned November catalog."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "2026-11" / "collections"))
from catalog_validation import canonical_isbn


def merge(source, patch):
    if hashlib.sha256(source).hexdigest() != patch["baseline_sha256"]:
        raise ValueError("Catalog does not match the patch baseline")
    books = json.loads(source)
    by_id = {book["isbn"]: book for book in books}
    normalized = {canonical_isbn(key) for key in by_id}
    if len(books) != patch["baseline_records"] or len(by_id) != len(books):
        raise ValueError("Baseline count or identifier mismatch")

    for isbn, libraries in patch["existing_holdings_additions"].items():
        current = by_id[isbn]["lb"]
        if not libraries or len(set(current + libraries)) != len(current) + len(libraries):
            raise ValueError(f"Repeated holding: {isbn}")
        current.extend(libraries)

    for book in patch["new_books"]:
        isbn = book["isbn"]
        if not isbn or canonical_isbn(isbn) != isbn or isbn in normalized:
            raise ValueError(f"Invalid or duplicate new ISBN: {isbn}")
        if not book["t"].strip() or not book["lb"] or len(set(book["lb"])) != len(book["lb"]):
            raise ValueError(f"Missing title or invalid holdings: {isbn}")
        if book["arE"] is not False or book["ar"] != 0 or book["lx"] != 0:
            raise ValueError(f"Unexpected reading-level data for new edition: {isbn}")
        normalized.add(isbn)
        books.append(book)
    return json.dumps(books, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--patch", type=Path, default=ROOT / "holdings-patch.json")
    args = parser.parse_args()
    source = args.baseline.read_bytes()
    patch = json.loads(args.patch.read_text(encoding="utf-8-sig"))
    result = merge(source, patch)
    if args.output.exists():
        current = args.output.read_bytes()
        if current == result:
            return
        if current != source:
            raise ValueError("Output already contains a different catalog")
    temporary = None
    try:
        with NamedTemporaryFile(dir=args.output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(result)
        os.replace(temporary, args.output)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
