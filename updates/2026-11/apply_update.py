"""Apply the reviewed additions to the pinned catalog. Python 3, standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
DONG = "동빙고 어린이 영어도서관"
BLUEY = {"9780241692295", "9780241692301"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def valid(isbn):
    return (len(isbn) == 13 and isbn.startswith(("978", "979")) and isbn.isascii()
            and isbn.isdigit() and sum(int(c) * (3 if i % 2 else 1)
                                      for i, c in enumerate(isbn)) % 10 == 0)


def build(baseline, patch_path, dong_path):
    patch = read(patch_path)
    source = baseline.read_bytes()
    if hashlib.sha256(source).hexdigest() != patch["baseline_sha256"]:
        raise ValueError("Use the exact books.json named in the collection patch.")
    books = json.loads(source)
    by_isbn = {book["isbn"]: book for book in books}
    if len(by_isbn) != len(books) or len(books) != patch["baseline_records"]:
        raise ValueError("Unexpected baseline IDs or record count")
    for isbn, libraries in patch["existing_holdings_additions"].items():
        book = by_isbn[isbn]
        if set(book["lb"]) & set(libraries):
            raise ValueError(f"Membership already present: {isbn}")
        book["lb"].extend(libraries)
    for book in patch["new_books"]:
        isbn = book["isbn"]
        if isbn in by_isbn or not valid(isbn):
            raise ValueError(f"Invalid or repeated new ISBN: {isbn}")
        books.append(book)
        by_isbn[isbn] = book
    for row in read(dong_path):
        isbn = row["isbn"]
        if not valid(isbn) or not row["title"].strip():
            raise ValueError(f"Invalid Dongbingo record: {isbn}")
        if isbn not in by_isbn:
            book = {"t": row["title"], "a": row.get("author") or "", "isbn": isbn,
                    "ar": 0, "arE": False, "lx": 0, "tp": "Other", "lb": []}
            books.append(book)
            by_isbn[isbn] = book
        book = by_isbn[isbn]
        if isbn in BLUEY and book["t"].strip() == "Bluey:":
            book["t"] = row["title"]
        if DONG in book["lb"]:
            raise ValueError(f"Duplicate Dongbingo ISBN: {isbn}")
        book["lb"].append(DONG)
    if any(not b["lb"] or len(b["lb"]) != len(set(b["lb"])) for b in books):
        raise ValueError("Empty or duplicate holdings")
    return books


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--patch", type=Path, default=ROOT / "collections/holdings-patch.json")
    parser.add_argument("--dongbingo", type=Path, default=ROOT / "dongbingo/holdings.json")
    args = parser.parse_args()
    books = build(args.baseline, args.patch, args.dongbingo)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as tmp:
        tmp.write(json.dumps(books, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    os.replace(tmp.name, args.output)
    print(f"{len(books):,} records.")
