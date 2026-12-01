"""Stream public MARCXML partitions and extract exact edition evidence."""

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import quote
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reconcile import (
    EVIDENCE_FIELDS, author_conflicts, canonical_isbn, clean, editions_conflict,
    publisher_conflicts, title_matches,
)


COLLECTIONS = {
    "columbia": (
        "Columbia University Libraries", "https://clio.columbia.edu/catalog/",
        "https://lito.cul.columbia.edu/extracts/ColumbiaLibraryCatalog/full/",
        "CC0 1.0 with attribution requested",
    ),
    "loc": (
        "Library of Congress", "https://lccn.loc.gov/",
        "https://www.loc.gov/cds/products/MDSConnect-books_all.html",
        "MDSConnect open access",
    ),
}
MARC = "{http://www.loc.gov/MARC21/slim}"
ISBN_PREFIX = re.compile(r"^(97[89](?:[ -]*\d){10}|(?:\d[ -]*){9}[\dXx])(?=$|[\s(])")
OTHER_FORMAT = re.compile(
    r"\b(?:e[- ]?book|electronic|digital|online|audiobook|audio book|cd[- ]?rom|"
    r"sound recording|audio disc|microform|microfilm|microfiche|dvd|braille|"
    r"boxed set|box set|set|kit|loose[- ]leaf)\b", re.I,
)
QUALIFIER_CONFLICT = re.compile(r"\b(?:hardback|hardcover|hardbound|hbk|cloth|paperback|paperbound|pbk|softcover|board book|large print)\b", re.I)
PART_MARKER = re.compile(r"\b(?:vol(?:ume)?\.?|part|book)\s+\d+\b", re.I)
MULTIVOLUME = re.compile(r"\b(?:[2-9]|[1-9]\d+)\s+(?:v\.|volumes?\b)", re.I)
ENGLISH_CODES = {"eng", "en"}


def fields(record, tag):
    return [field for field in record if field.get("tag") == tag]


def subfields(field, codes):
    return [clean(node.text) for node in field if node.get("code") in codes and clean(node.text)]


def values(record, tag, codes):
    return [value for field in fields(record, tag) for value in subfields(field, codes)]


def first_control(record, tag):
    return next((field.text or "" for field in fields(record, tag)), "")


def trimmed(parts):
    return " ".join(parts).rstrip(" ./;,:")


def eligible(record):
    leader = record.findtext(f"{MARC}leader") or record.findtext("leader", "")
    fixed = first_control(record, "008")
    language = fixed[35:38].lower()
    language_041 = {value.lower() for value in values(record, "041", "a")}
    valid_041 = all(field.get("ind2", " ") in {" ", "0"} for field in fields(record, "041"))
    if valid_041 and not language_041 <= ENGLISH_CODES:
        return False, "041a additional or non-English language"
    if language != "eng" and not (
        language in {"", "   ", "|||", "und"} and valid_041 and language_041 & ENGLISH_CODES
    ):
        return False, "008 or 041a lacks English evidence"
    if len(leader) < 8 or leader[6:8] != "am":
        return False, "leader is not a language-material monograph"
    if len(fixed) < 24:
        return False, "008 missing the form-of-item code"
    if fixed[23] not in {" ", "d", "r", "|"}:
        return False, f"other 008/23 form {fixed[23]}"
    media = values(record, "337", "b")
    carriers = values(record, "338", "b")
    if set(media) - {"n"} or set(carriers) - {"nc", "nn", "no"}:
        return False, "337 or 338 specifies a different carrier"
    if any((field.text or "")[:1] in "chsv" for field in fields(record, "007") if field.text):
        return False, "007 identifies electronic, microform, audio or video"
    extent = " ".join(values(record, "300", "ae"))
    if MULTIVOLUME.search(extent) or OTHER_FORMAT.search(extent) or OTHER_FORMAT.search(" ".join(values(record, "245", "h"))):
        return False, "300 or 245h specifies a different material"
    if fixed[23] == "|" and "nc" not in carriers and not re.search(r"\b(?:pages?\b|p\.|volumes?\b)", extent, re.I):
        return False, "carrier does not establish print"
    return True, f"leader am; 008/23={fixed[23]!r}; 008/35-37={language!r}; 041a={','.join(sorted(language_041)) or '-'}"


def edition_rows(record, institution, catalog, dataset_link, usage, part, targets):
    hits = defaultdict(list)
    for field in fields(record, "020"):
        qualifiers = subfields(field, "q")
        for value in subfields(field, "a"):
            match = ISBN_PREFIX.match(value)
            if match:
                isbn = canonical_isbn(match[0])
                if isbn in targets:
                    qualifier = " ".join([value[match.end():], *qualifiers]).strip(" ()")
                    hits[isbn].append(qualifier)
    if not hits:
        return
    title = trimmed(values(record, "245", "abnp"))
    author = trimmed(values(record, "100", "aq") or values(record, "110", "ab") or values(record, "111", "an"))
    publication = [field for field in fields(record, "264") if field.get("ind2") == "1"]
    publisher = trimmed(next((subfields(field, "b") for field in publication if subfields(field, "b")), []) or values(record, "260", "b")[:1])
    edition = trimmed(values(record, "250", "ab"))
    part_title = trimmed(values(record, "245", "np"))
    main_title = trimmed(values(record, "245", "anp"))
    lccn = re.sub(r"\s+", "", next(iter(values(record, "010", "a")), ""))
    local_id = first_control(record, "001").strip()
    record_id = lccn if institution == "Library of Congress" else local_id
    eligible_print, detail = eligible(record)
    for isbn, qualifiers in hits.items():
        reason = ""
        if not eligible_print:
            reason = detail
        elif any(OTHER_FORMAT.search(qualifier) for qualifier in qualifiers) or OTHER_FORMAT.search(edition):
            reason = "020a/q or 250 expresses an alternate format, set, or supplement"
        elif len({QUALIFIER_CONFLICT.findall(qualifier.casefold())[0] for qualifier in qualifiers if QUALIFIER_CONFLICT.search(qualifier)}) > 1:
            reason = "conflicting 020 qualifiers for the same ISBN"
        elif not title or not publisher or not record_id:
            reason = "missing 245 title, publisher, or stable record identifier"
        elif not any(
            (title_matches(item["title"], title) or title_matches(item["title"], main_title))
            and not author_conflicts(item["author"], author)
            and not publisher_conflicts(item["publisher"], publisher)
            and not (item.get("volume") and (part_title or PART_MARKER.search(edition))
                     and not title_matches(item["volume"], part_title or edition))
            for item in targets[isbn]
        ):
            reason = "none of the ISBN holdings rows corroborates the MARC edition"
        yield {
            "isbn": isbn, "title": title, "author": author, "publisher": publisher,
            "language": "eng" if eligible_print else "", "source_url": catalog + quote(record_id, safe="") if record_id else dataset_link,
            "source_detail": f"{institution} | {dataset_link} | {part} | 020a={isbn}; 020q={', '.join(filter(None, qualifiers)) or '-'}; {detail}; 250={edition or '-'}; {usage}" + (f"; hold: {reason}" if reason else ""),
            "catalog_title": "", "institution": "",
            "status": "review" if reason else "verified",
        }


def targets_from(database, books, candidates):
    targets = defaultdict(list)
    if candidates:
        for item in json.loads(candidates.read_text(encoding="utf-8-sig")):
            isbn = canonical_isbn(item["isbn"])
            if isbn:
                targets[isbn].append(item)
        return targets
    existing = {
        canonical_isbn(book.get("isbn"))
        for book in json.loads(books.read_text(encoding="utf-8-sig"))
    }
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        for item in db.execute("SELECT DISTINCT isbn, title, author, publisher, volume FROM holdings WHERE flag = ''"):
            if item["isbn"] not in existing:
                targets[item["isbn"]].append(dict(item))
    return targets


@contextmanager
def read_partition(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        yield stream


def extract(path, institution, targets):
    collection = COLLECTIONS[institution]
    with read_partition(path) as document:
        stack = []
        matched = []
        scanned = 0
        for event, node in ET.iterparse(document, events=("start", "end")):
            if event == "start":
                stack.append(node)
                continue
            if node.tag in {f"{MARC}record", "record"}:
                scanned += 1
                matched.extend(edition_rows(node, *collection, path.name, targets))
                if len(stack) > 1:
                    stack[-2].remove(node)
            stack.pop()
    if not scanned:
        raise ValueError(f"{path} has no MARCXML records")
    return {"records": scanned, "rows": matched}


def write_csv(path, rows):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=EVIDENCE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--institution", choices=COLLECTIONS, required=True)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--candidates", type=Path, help="Candidate JSON array")
    target.add_argument("--inventory", type=Path, help="SQLite output from inventory.py")
    parser.add_argument("--books", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("partitions", type=Path, nargs="+")
    args = parser.parse_args()
    if args.inventory and not args.books:
        parser.error("--inventory requires --books")
    args.output.mkdir(parents=True, exist_ok=True)
    targets = targets_from(args.inventory, args.books, args.candidates)
    target_hash = hashlib.sha256(json.dumps(targets, sort_keys=True).encode()).hexdigest()
    parser_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    checkpoints = args.output / f"{args.institution}-partitions"
    checkpoints.mkdir(exist_ok=True)
    all_rows = []
    record_counts = {}
    for part in args.partitions:
        with part.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        key = f"{part.name}-{checksum}-{target_hash}-{parser_hash}"
        checkpoint = checkpoints / f"{hashlib.sha256(key.encode()).hexdigest()}.json"
        if checkpoint.exists():
            data = json.loads(checkpoint.read_text(encoding="utf-8"))
        else:
            data = extract(part, args.institution, targets)
            temporary = checkpoint.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            temporary.replace(checkpoint)
        record_counts[part.name] = {"records": data["records"], "sha256": checksum}
        all_rows.extend(data["rows"])
        print(f"{part.name}: {data['records']:,} records, {len(data['rows']):,} ISBN hits", flush=True)
    by_isbn = defaultdict(list)
    for row in all_rows:
        if row["status"] == "verified":
            by_isbn[row["isbn"]].append(row)
    for records in by_isbn.values():
        if any(editions_conflict(first, second) for index, first in enumerate(records) for second in records[index + 1:]):
            for row in records:
                row["status"] = "review"
                row["source_detail"] += "; hold: conflicting MARC records for the same ISBN"
    rows = sorted(
        {tuple(row[field] for field in EVIDENCE_FIELDS): row for row in all_rows}.values(),
        key=lambda row: (row["isbn"], row["status"], row["source_url"], row["source_detail"]),
    )
    write_csv(args.output / f"{args.institution}-evidence.csv", rows)
    summary = {"target_isbns": len(targets), "partitions": record_counts, "matched_isbns": len({row["isbn"] for row in rows}),
               "statuses": dict(Counter(row["status"] for row in rows))}
    (args.output / f"{args.institution}-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
