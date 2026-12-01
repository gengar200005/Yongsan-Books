"""Reconcile ISBNs in verified holdings files with the English catalog and edition evidence."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from itertools import groupby
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit

from inventory import canonical_isbn, clean
from catalog_validation import compatible_authors


PRIORITY = {"711396": 0, "711397": 1}
EVIDENCE_FIELDS = (
    "isbn", "title", "author", "publisher", "language", "source_url", "source_detail",
    "catalog_title", "institution", "status",
)
DECISION_FIELDS = (
    "institution", "isbn", "status", "reason", "title", "author", "publisher",
    "year", "volume", "subject", "source_file", "source_line", "source_rows",
    "source_url", "source_detail",
)
TITLE_BRACKETS = re.compile(r"\((A|An|The)\)\s*", re.IGNORECASE)
TITLE_SPLIT = re.compile(r"\s*=\s*|\s*:\s+(?=\D)|\s+[/／]\s*")
FORMAT = re.compile(r"\[(?:electronic resource|juvenile literature|sound recording|board book|hardcover|paperback)\]", re.I)
ROMAN_SCRIPT = re.compile(r"[a-z]{2}", re.I)
EAST_ASIAN = re.compile(r"[가-힣\u3040-\u30ff\u3400-\u9fff]")
EDITION_MARKER = re.compile(r"\b(?:vol(?:ume)?\.?|book|part|level|grade|no\.?|edition)\s*(\d+[a-z]?)\b", re.I)
PUBLISHER_GROUPS = (
    "candlewick,candlewickpress,candlewickpr,candlewickpressma",
    "panmacmillan,panmacmillanchildrens,macmillanchildrensbooks,campbellbooks,macmillan",
    "randomhousechildrensbooks,randomhousechildrens,randomhouse,goldendisney,goldenbooks",
    "dkpublishingdorlingkindersley,dkchildren,dkpublishing,dkflip,dorlingkindersley,dk",
    "walkerltd,walker,walkerbooks,walkerbooksltd,walkerstudio",
    "harpercollins,harpercollinspublishers,harpercollinspublishersinc,harpercollinschildrensbooks,harper,harperfestival,harperteen,balzerandbrayharperteen,balzerandbray,clarionbooks",
    "penguinbooksltd,penguinbooks,penguinrandomhousechildrensuk,penguinrandomhouseuk,puffin,ladybirdbooks,ladybird",
    "scholastic,scholasticinc,scholasticpaperbacks,theblueskypress,blueskypressaz",
    "다산북스,다산어린이,다산키드",
    "chronicle,chroniclebooks,chroniclebooksllc",
    "simonandschuster,simonschuster,simonandschusterchildrensbooks,simonandschusterbooksforyoungreaders",
    "lernerpublishinggroup,lernerpubgroup,carolrhodabooks",
    "sterlingpubcoinc,unionsquarekids",
    "atheneum,atheneumbooksforyoungreaders",
    "bloomsbury,bloomsburypublishingplc",
    "skypony,skyponypress",
    "phaidonpress,phaidonpressltd",
    "clavis,clavispublishing",
    "albert,albertwhitmanandcompany,albertwhitmanandco,albertwhitmanco",
    "usborne,usbornepublishingltd",
    "알에이치코리아,주니어rhk,주니어rhk주니어랜덤",
    "보림,보림출판사",
    "grossetdunlap,grossetanddunlap,penguinworkshop,penguinyoungreaders,worldofericcarle",
)


def normalized(value):
    folded = unicodedata.normalize("NFKD", clean(value)).casefold()
    return "".join(char for char in folded if char.isalnum())


PUBLISHER_ALIASES = {
    normalized(name): group.split(",")[0] for group in PUBLISHER_GROUPS for name in group.split(",")
}


def title_keys(title):
    exact_alias = clean(title).rstrip("= /.")
    no_format = FORMAT.sub("", exact_alias)
    without_article = re.sub(r"^(A |An |The )", "", TITLE_BRACKETS.sub("", no_format), flags=re.I)
    return {normalized(part) for part in (exact_alias, without_article, *without_article.split("=")) if part.strip()}


def title_matches(first, second):
    first_markers = set(EDITION_MARKER.findall(first))
    second_markers = set(EDITION_MARKER.findall(second))
    if first_markers and second_markers and first_markers != second_markers:
        return False
    first_keys = title_keys(first)
    second_keys = title_keys(second)
    if first_keys & second_keys:
        return True
    for full, short in ((first, second_keys), (second, first_keys)):
        parts = TITLE_SPLIT.split(full, maxsplit=1)
        if len(parts) > 1 and any(len(key) >= 6 for key in title_keys(parts[0]) & short):
            return True
    return False


def author_matches(first, second):
    if normalized(first) == normalized(second):
        return True
    role_pattern = r"^(?:written by|illustrated by|text by|words by|by)\s+"
    contributors = r"(?:\s+(?:글[·ㆍ,.]?(?:그림)?|지음|저)(?=\s|$|[·ㆍ;,.])|\s*\(지은이\)|\b(?:illustrated by|pictures by|translated by)\b)"
    first_name = normalized(re.split(contributors, re.sub(role_pattern, "", first, flags=re.I), maxsplit=1)[0])
    second_name = normalized(re.split(contributors, re.sub(role_pattern, "", second, flags=re.I), maxsplit=1)[0])
    if not first_name or not second_name:
        return False
    return first_name == second_name or compatible_authors(first, second)


def author_conflicts(first, second):
    if not first or not second:
        return False
    ascii_overlap = ROMAN_SCRIPT.search(first) and ROMAN_SCRIPT.search(second)
    asian_overlap = EAST_ASIAN.search(first) and EAST_ASIAN.search(second)
    return bool((ascii_overlap or asian_overlap) and not author_matches(first, second))


def publisher_matches(first, second):
    first_key, second_key = (normalized(re.sub(r"[&+]", " and ", value)) for value in (first, second))
    return PUBLISHER_ALIASES.get(first_key, first_key) == PUBLISHER_ALIASES.get(second_key, second_key)


def publisher_conflicts(first, second):
    return bool(first and second and not publisher_matches(first, second))


def volume_conflicts(first, second):
    return bool(first and second and normalized(first) != normalized(second))


def editions_conflict(first, second):
    return (
        not title_matches(first["title"], second["title"])
        or author_conflicts(first["author"], second["author"])
        or publisher_conflicts(first["publisher"], second["publisher"])
        or volume_conflicts(first.get("volume"), second.get("volume"))
    )


def read_evidence(paths):
    evidence = defaultdict(list)
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as source:
            for raw in csv.DictReader(source):
                item = {field: clean(raw.get(field)) for field in EVIDENCE_FIELDS}
                item["status"] = item["status"].casefold() or "verified"
                if item["status"] not in {"verified", "review"}:
                    continue
                isbn = canonical_isbn(item["isbn"])
                parsed_url = urlsplit(item["source_url"])
                if not isbn or not item["title"] or not item["language"] or not item["source_detail"] or (
                    parsed_url.scheme != "https" or not parsed_url.hostname
                ):
                    raise ValueError(f"{path}: invalid edition evidence {item}")
                item["isbn"] = isbn
                if item not in evidence[isbn]:
                    evidence[isbn].append(item)
    return evidence


def books_by_isbn(books):
    existing = defaultdict(list)
    for book in books:
        isbn = canonical_isbn(book["isbn"])
        if isbn:
            existing[isbn].append(book)
    return existing


def select_row(rows):
    return max(rows, key=lambda row: (bool(row["author"]), bool(row["publisher"]), len(row["title"])))


def evidence_match(row, proof, institution):
    if proof["institution"] not in ("", institution, row["code"]):
        return False
    alias = proof["catalog_title"]
    verified_alias = bool(alias and normalized(row["title"]) == normalized(alias))
    direct = title_matches(row["title"], proof["title"])
    if verified_alias:
        return not publisher_conflicts(row["publisher"], proof["publisher"])
    if not direct or author_conflicts(row["author"], proof["author"]):
        return False
    if proof["publisher"] and publisher_conflicts(row["publisher"], proof["publisher"]):
        return False
    if row["author"] and proof["author"] and author_matches(row["author"], proof["author"]):
        return True
    return bool(row["publisher"] and proof["publisher"] and publisher_matches(row["publisher"], proof["publisher"]))


def classify(rows, existing, proof_list, known_rows, institution):
    usable = [row for row in rows if not row["flag"]]
    if not usable:
        return "excluded", "+".join(sorted({row["flag"] for row in rows})), select_row(rows), None
    local_rows = list({
        tuple(row[key] for key in ("title", "author", "publisher", "volume")): row for row in usable
    }.values())
    first = select_row(local_rows)
    applicable = [proof for proof in proof_list if proof["institution"] in ("", institution, first["code"])]
    if any(editions_conflict(first, row) for row in local_rows if row is not first):
        return "held", "source_edition_conflict", first, next(iter(applicable), None)
    if not existing and not proof_list:
        return "held", "edition_language_unverified", first, None
    review = next((proof for proof in applicable if proof["status"] == "review"), None)
    if review:
        conflict = any(editions_conflict(row, review) for row in local_rows) or any(
            other["status"] == "verified" and editions_conflict(other, review) for other in applicable
        )
        reason = "edition_review_conflict" if conflict else "edition_review_pending"
        return "held", reason, first, review
    matches = [proof for proof in applicable if all(evidence_match(row, proof, institution) for row in local_rows)]
    languages = {proof["language"].casefold() for proof in matches}
    english = {"english", "eng", "en", "영어"}
    if languages & english and languages - english:
        return "held", "external_language_conflict", first, None
    if matches and not languages & english:
        reason = "verified_wordless_edition" if languages == {"wordless"} else "verified_other_language_or_bilingual"
        return "excluded", reason, first, matches[0]
    if applicable and not matches:
        return "held", "external_title_author_or_publisher_conflict", first, applicable[0]
    if len(existing) > 1:
        return "held", "baseline_isbn_collision", first, None
    if existing:
        book = existing[0]
        title_ok = all(title_matches(row["title"], book["t"]) for row in local_rows)
        author_ok = any(row["author"] and book["a"] and author_matches(row["author"], book["a"]) for row in local_rows)
        author_bad = any(author_conflicts(row["author"], book["a"]) for row in local_rows)
        comparisons = [
            publisher_matches(row["publisher"], known["publisher"])
            for row in local_rows for known in known_rows
            if known["code"] != row["code"]
            and row["publisher"] and known["publisher"]
            and title_matches(row["title"], known["title"])
            and not author_conflicts(row["author"], known["author"])
            and not volume_conflicts(row["volume"], known["volume"])
        ]
        publisher_ok = any(comparisons)
        publisher_bad = bool(comparisons and not publisher_ok and not matches)
        if not author_bad and not publisher_bad and title_ok and (author_ok or publisher_ok or matches):
            status = "maintained" if institution in book["lb"] else "added_existing"
            reason = "verified_edition_matches_existing_catalog" if matches else "existing_english_edition_identity"
            return status, reason, first, next(iter(matches), None)
        return "held", "baseline_title_author_or_publisher_conflict", first, None
    if matches:
        proof = matches[0]
        if any(editions_conflict(proof, other) for other in matches[1:]):
            return "held", "conflicting_external_edition_metadata", first, None
        return "added_new", "verified_english_edition", first, proof
    return "held", "edition_language_unverified", first, None


def decision(institution, status, reason, row, rows, spec, proof):
    fields = ("isbn", "title", "author", "publisher", "year", "volume", "subject")
    return {
        **{name: row[name] for name in fields},
        "institution": institution, "status": status, "reason": reason,
        "source_file": spec["archive_path"], "source_rows": len(rows), "source_line": row["line"],
        "source_url": proof["source_url"] if proof else "",
        "source_detail": proof["source_detail"] if proof else "",
    }


def count_file(path, rows):
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def reconcile(database, books_path, evidence_paths, prior_path, output, review):
    books_bytes = books_path.read_bytes()
    books = json.loads(books_bytes.decode("utf-8-sig"))
    digest = hashlib.sha256(books_bytes).hexdigest()
    existing = books_by_isbn(books)
    evidence = read_evidence(evidence_paths)
    prior = set()
    if prior_path:
        with prior_path.open(encoding="utf-8-sig", newline="") as source:
            prior = {(row["institution"], row["isbn"]) for row in csv.DictReader(source)}
    counts, reasons, previous, priority_counts = (defaultdict(Counter) for _ in range(4))
    baseline_count = Counter(lib for book in books for lib in set(book["lb"]))
    additions = defaultdict(list)
    new_books = []
    edition_reviews = []
    review.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    ledger = review / "institution-decisions.csv"
    temporary_ledger = ledger.with_suffix(".csv.part")
    with sqlite3.connect(database) as db, (
        temporary_ledger
    ).open("w", encoding="utf-8-sig", newline="") as all_file:
        db.row_factory = sqlite3.Row
        specs = {row["code"]: json.loads(row["metadata"]) for row in db.execute("SELECT * FROM sources")}
        settings = dict(db.execute("SELECT * FROM configuration"))
        if len(specs) != int(settings["expected_sources"]) or (
            sum(spec["source_rows"] for spec in specs.values()) != int(settings["expected_rows"])
        ):
            raise ValueError("Complete the verified source inventory before reconciling it.")
        writer = csv.DictWriter(all_file, fieldnames=DECISION_FIELDS)
        writer.writeheader()
        priority_rows = []
        raw_rows = db.execute("SELECT * FROM holdings ORDER BY isbn, code, line")
        for isbn, batch in groupby(raw_rows, key=lambda row: row["isbn"]):
            editions = existing.get(isbn, [])
            names = set(editions[0]["lb"]) if len(editions) == 1 else set()
            by_code = {code: list(map(dict, rows)) for code, rows in groupby(batch, key=lambda row: row["code"])}
            known = [
                row for code, rows in by_code.items() for row in rows
                if not row["flag"] and specs[code]["library_name"] in names
                and title_matches(row["title"], editions[0]["t"])
                and not author_conflicts(row["author"], editions[0]["a"])
            ]
            results = []
            for code, rows in by_code.items():
                inst = specs[code]["library_name"]
                result = classify(rows, editions, evidence.get(isbn, []), known, inst)
                results.append((code, inst, rows, result))
            proposed = [result[3] for _, _, _, result in results if result[0] == "added_new"]
            conflict = bool(proposed and any(editions_conflict(proposed[0], other) for other in proposed[1:]))
            new_institutions = []
            for code, inst, rows, (status, reason, row, proof) in results:
                if status == "added_new" and conflict:
                    status, reason = "held", "cross_institution_edition_conflict"
                if status == "added_new":
                    new_institutions.append(inst)
                if status == "added_existing":
                    additions[editions[0]["isbn"]].append(inst)
                counts[code][status] += 1
                reasons[code][reason] += 1
                item = decision(inst, status, reason, row, rows, specs[code], proof)
                writer.writerow(item)
                sources = [entry for entry in evidence.get(isbn, []) if entry["institution"] in ("", inst, code)]
                if any(entry["status"] == "review" for entry in sources):
                    edition_reviews.append({
                        "library_code": code, **item, "evidence": sources,
                    })
                priority = code in PRIORITY
                was_candidate = (inst, isbn) in prior
                if was_candidate:
                    previous[code][status] += 1
                korean_title = priority and bool(EAST_ASIAN.search(row["title"]))
                priority_candidate = priority and (
                    was_candidate or korean_title or status in ("added_new", "added_existing")
                )
                if priority_candidate:
                    priority_rows.append({
                        **item, "library_code": code, "prior_candidate": int(was_candidate),
                        "han_or_hangul_title": int(korean_title),
                    })
                if priority and korean_title:
                    priority_counts[code][status] += 1
            if new_institutions:
                proof = proposed[0]
                new_books.append({
                    "t": proof["title"], "a": proof["author"], "isbn": isbn, "lb": sorted(new_institutions),
                    "ar": 0, "arE": False, "tp": "Other", "lx": 0,
                })
    temporary_ledger.replace(ledger)
    priority_path = output / "priority-decisions.csv"
    temporary_priority = priority_path.with_suffix(".csv.part")
    with temporary_priority.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=(*DECISION_FIELDS, "library_code", "prior_candidate", "han_or_hangul_title"))
        writer.writeheader()
        writer.writerows(sorted(priority_rows, key=lambda row: (
            PRIORITY[row["library_code"]], -row["prior_candidate"], row["isbn"],
        )))
    temporary_priority.replace(priority_path)
    count_file(output / "holdings-patch.json", {
        "baseline_sha256": digest, "baseline_records": len(books),
        "existing_holdings_additions": {isbn: sorted(names) for isbn, names in additions.items()},
        "new_books": new_books,
    })
    count_file(output / "validation-report.json", {
        "baseline_sha256": digest, "baseline_records": len(books),
        "files": len(specs), "source_rows": sum(spec["source_rows"] for spec in specs.values()),
        "source_rows_without_valid_isbn": sum(spec.get("rows_without_valid_isbn", 0) for spec in specs.values()),
        "existing_holdings_added": sum(map(len, additions.values())),
        "new_books": len(new_books), "new_holdings": sum(len(book["lb"]) for book in new_books),
        "edition_reviews": edition_reviews,
        "institutions": {
            code: {
                **spec, "valid_isbns_distinct": counts[code].total(),
                "duplicate_valid_isbn_mentions": spec["valid_isbn_mentions"] - counts[code].total(),
                "baseline_holdings": baseline_count[spec["library_name"]],
                "retained_without_new_confirmation": baseline_count[spec["library_name"]] - counts[code]["maintained"],
                "after_holdings": baseline_count[spec["library_name"]] + counts[code]["added_new"] + counts[code]["added_existing"],
                "counts": dict(counts[code]), "reasons": dict(reasons[code]),
                "prior_language_candidates": dict(previous[code]),
                "priority_korean_or_han_title_coverage": dict(priority_counts[code]),
            } for code, spec in specs.items()
        },
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--books", type=Path, required=True, help="Current catalog before this update")
    parser.add_argument("--evidence", type=Path, action="append", default=[])
    parser.add_argument("--prior", type=Path, help="Previous language-candidates.csv for queue continuity")
    parser.add_argument("--output", type=Path, required=True, help="Folder for report, priority ledger and merge patch")
    parser.add_argument("--review", type=Path, required=True, help="Folder for the full 18-institution decision ledger")
    args = parser.parse_args()
    reconcile(args.database, args.books, args.evidence, args.prior, args.output, args.review)
