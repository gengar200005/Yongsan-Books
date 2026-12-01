import argparse
import collections
import csv
import hashlib
import io
import json
import pathlib
import re

from catalog_validation import (
    NONBOOK_WORD,
    SET_WORD,
    VOLUME_WORD,
    canonical_isbn,
    clean,
    compatible_authors,
    compatible_titles,
    isbn_components,
    parse_editions,
)

HEADER_ALIASES = {
    "isbn": ("ISBN", "ISBN13", "ISBN번호", "표준번호", "국제표준도서번호", "도서ISBN", "ISBN정보"),
    "title": ("도서명", "서명", "자료명", "표제", "제목", "title", "도서제목"),
    "author": ("저자", "저자명", "작성자", "지은이", "저작자", "author", "저자사항"),
    "publisher": ("출판사", "발행처", "발행자", "발행자명", "publisher", "출판사명", "출판자"),
    "language": ("언어", "언어코드", "언어명", "본문언어", "자료언어", "language", "lang"),
    "volume": ("권차", "권차기호", "권차번호", "권", "volume"),
    "set_isbn": ("세트ISBN", "세트ISBN13", "전집ISBN", "세트표준번호", "setisbn"),
    "copies": ("도서권수", "권수", "소장권수", "소장도서수", "보유권수", "보유도서수", "copycount"),
    "format": ("자료유형", "자료구분", "매체구분", "매체유형", "materialtype"),
    "sequence": ("번호",),
}

ASIAN_SCRIPT = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ一-鿿ぁ-ヿ]")
LATIN_LETTERS = re.compile(r"[A-Za-z]{2}")
ENGLISH = {"eng", "en", "english", "영어", "영문"}
OTHER_LANGUAGE = {
    "kor", "ko", "korean", "한국어", "한글", "jpn", "ja", "japanese", "일본어",
    "chi", "zho", "zh", "chinese", "중국어", "fre", "fra", "fr", "french",
    "프랑스어", "ger", "deu", "de", "german", "독일어", "spa", "es",
    "spanish", "스페인어", "rus", "ru", "russian", "러시아어", "vie", "vi",
    "vietnamese", "베트남어",
}


def header_key(value):
    return re.sub(r"[\s_()\-]+", "", clean(value)).casefold()


def parse_csv(path):
    original = path.read_bytes()
    for encoding in ("utf-8-sig", "cp949", "utf-16"):
        try:
            decoded = original.decode(encoding)
            break
        except UnicodeError:
            continue
    else:
        raise ValueError(f"Unknown encoding: {path.name}")
    stream = io.StringIO(decoded, newline="")
    reader = csv.DictReader(stream, strict=True)
    headers = reader.fieldnames
    if not headers or len(headers) != len(set(headers)):
        raise ValueError(f"Missing or duplicate CSV header: {path.name}")
    fields = {header_key(value): value for value in headers}
    selected = {
        purpose: next((fields[header_key(alias)] for alias in aliases if header_key(alias) in fields), "")
        for purpose, aliases in HEADER_ALIASES.items()
    }
    if not selected["title"] or not selected["isbn"]:
        raise ValueError(f"Missing ISBN/title column in {path.name}: {headers}")
    return original, encoding, reader, selected


def clean_csv_row(row, columns):
    if None in row or any(val is None for val in row.values()):
        return None
    return {name: clean(row.get(column)) for name, column in columns.items()}


def language_status(value):
    language = clean(value).casefold()
    if language in ENGLISH:
        return "english"
    if language in OTHER_LANGUAGE:
        return "other_language"
    return "unknown"


def add_evidence(path):
    evidence = {}
    if not path:
        return evidence
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            isbn = canonical_isbn(row["isbn"])
            if (not isbn or isbn in evidence or language_status(row["language"]) != "english"
                    or not row["source_url"].startswith("https://") or not row["source_detail"]):
                raise ValueError(f"Invalid English-language evidence: {row}")
            evidence[isbn] = row
    return evidence


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
def inventory(source_dir, specs, existing, evidence):
    candidates = collections.defaultdict(lambda: collections.defaultdict(list))
    files = []
    for spec in specs:
        path = source_dir / spec["file"]
        raw, encoding, reader, columns = parse_csv(path)
        digest = hashlib.sha256(raw).hexdigest()
        counts = collections.Counter()
        duplicate = set()
        isbn_seen = set()
        unprioritized = set()
        if spec.get("bytes") is not None and len(raw) != spec["bytes"]:
            raise ValueError(f"Byte size mismatch: {path.name}")
        if spec.get("header") is not None and reader.fieldnames != spec["header"]:
            raise ValueError(f"CSV header mismatch: {path.name}")
        if not raw.endswith((b"\n", b"\r")):
            raise ValueError(f"Missing CSV end-of-file newline: {path.name}")
        for raw_row in reader:
            counts["rows"] += 1
            row = clean_csv_row(raw_row, columns)
            if row is None:
                counts["malformed_rows"] += 1
                continue
            if columns["sequence"] and row["sequence"] != str(counts["rows"]):
                raise ValueError(f"CSV record number mismatch: {path.name}:{reader.line_num}")
            isbn_values, bad = isbn_components(row["isbn"])
            set_values, set_bad = isbn_components(row["set_isbn"])
            status = language_status(row["language"])
            counts["missing_title"] += not row["title"]
            counts["missing_author"] += not row["author"]
            counts["missing_publisher"] += not row["publisher"]
            counts["missing_isbn"] += not row["isbn"]
            counts["missing_copies"] += bool(columns["copies"] and not row["copies"])
            counts["nonstandard_or_invalid_isbn"] += bool(bad)
            counts["nonstandard_or_invalid_set_isbn"] += bool(set_bad)
            counts["rows_with_valid_isbn"] += bool(isbn_values)
            counts["rows_with_several_distinct_valid_isbns"] += len(isbn_values) > 1
            counts["valid_isbn_mentions"] += len(isbn_values)
            counts["explicit_english_rows"] += status == "english"
            counts["explicit_other_language_rows"] += status == "other_language"
            fingerprint = hash(tuple(clean(value) for key, value in raw_row.items() if key != columns["sequence"]))
            counts["duplicate_exact_rows"] += fingerprint in duplicate
            duplicate.add(fingerprint)
            is_set = bool(SET_WORD.search(row["title"]) or SET_WORD.search(row["format"]))
            counts["set_rows"] += bool(is_set or set_values)
            counts["volume_rows"] += bool(row["volume"] or VOLUME_WORD.search(row["title"]))
            copies = row["copies"].replace(",", "")
            bad_copies = bool(copies and (not copies.isdecimal() or int(copies) < 1))
            counts["invalid_or_zero_copies"] += bad_copies
            if copies and not bad_copies:
                counts["copy_count_sum_raw_rows"] += int(copies)
            if not isbn_values:
                continue
            flags = []
            if len(isbn_values) != 1:
                flags.append("multiple_isbns")
            if bad:
                flags.append("mixed_valid_and_invalid_isbn")
            if bad_copies or (columns["copies"] and not copies):
                flags.append("bad_copies")
            if is_set or any(isbn in set_values for isbn in isbn_values):
                flags.append("set")
            if NONBOOK_WORD.search(row["format"]):
                flags.append("nonbook")
            if not row["title"]:
                flags.append("missing_title")
            row.update(line=reader.line_num, file=spec["file"], flags=flags, language_status=status)
            title_start = row["title"].split("=")[0]
            prioritized = not ASIAN_SCRIPT.search(title_start) and LATIN_LETTERS.search(title_start)
            for isbn in isbn_values:
                isbn_seen.add(isbn)
                if isbn in existing or isbn in evidence or prioritized or status != "unknown":
                    candidates[spec["institution"]][isbn].append(row)
                else:
                    unprioritized.add(isbn)
        counts["unique_valid_isbns"] = len(isbn_seen)
        counts["repeat_valid_isbn_mentions"] = counts["valid_isbn_mentions"] - len(isbn_seen)
        counts["known_valid_isbns"] = len(isbn_seen & existing.keys())
        counts["new_valid_isbns"] = len(isbn_seen - existing.keys())
        expected_digest = spec.get("sha256")
        expected_rows = spec.get("rows")
        if expected_digest and digest != expected_digest:
            raise ValueError(f"SHA256 mismatch: {path.name}")
        if expected_rows is not None and counts["rows"] != expected_rows:
            raise ValueError(f"CSV row count mismatch (excluding header): {path.name}")
        files.append({
            "filename": path.name, "institution": spec["institution"],
            "sha256": digest, "bytes": len(raw), "encoding": encoding,
            "header": reader.fieldnames, "selected_columns": columns,
            "expected_sha256": expected_digest, "expected_rows": expected_rows,
            "archive_source_url": spec.get("source_url"),
            "unknown_language_without_prioritized_title": len(unprioritized - candidates[spec["institution"]].keys()),
            **counts,
        })
    return candidates, files


def best_row(rows):
    return max(rows, key=lambda row: (bool(row["author"]), bool(row["publisher"]), len(row["title"])))


def identify(institution, isbn, rows, existing, evidence):
    usable = [row for row in rows if not row["flags"]]
    if not usable:
        reasons = sorted(set(flag for row in rows for flag in row["flags"]))
        return "excluded", ";".join(reasons), best_row(rows), None
    english = [row for row in usable if row["language_status"] == "english"]
    other = [row for row in usable if row["language_status"] == "other_language"]
    if other and not english and len(other) == len(usable):
        return "excluded", "catalog_non_english", best_row(other), None
    if other:
        return "held", "conflicting_or_partial_source_language", best_row(usable), None
    if isbn in existing:
        if len(existing[isbn]) != 1:
            return "held", "canonical_isbn_collision_in_baseline", best_row(usable), None
        catalog = existing[isbn][0]
        title_matches = [row for row in usable if compatible_titles(row["title"], catalog["t"])]
        author_matches = [
            row for row in usable
            if not ASIAN_SCRIPT.search(row["title"].split("=")[0])
            and compatible_authors(row["author"], catalog["a"])
        ]
        matches = title_matches or author_matches
        if not matches:
            return "held", "baseline_title_conflict", best_row(usable), None
        action = "maintained" if institution in catalog["lb"] else "added_existing"
        reason = "exact_valid_isbn_and_compatible_title" if title_matches else "exact_valid_isbn_and_compatible_author"
        return action, reason, best_row(matches), None
    if english:
        picked = best_row(english)
        if not all(compatible_titles(picked["title"], row["title"]) for row in usable):
            return "held", "conflicting_catalog_titles_for_isbn", picked, None
        proof = {"source_url": picked["file"], "source_detail": f"source catalog language={picked['language']} at line {picked['line']}"}
        return "added_new", "explicit_catalog_language", picked, proof
    proof = evidence.get(isbn)
    if not proof:
        return "held", "english_evidence_pending", best_row(usable), None
    matches = [
        row for row in usable
        if compatible_titles(row["title"], proof["title"])
        or compatible_authors(row["author"], proof.get("author"))
        or clean(row["title"]) == clean(proof.get("catalog_title"))
    ]
    if not matches:
        return "held", "external_edition_title_conflict", best_row(usable), None
    return "added_new", "verified_edition_english", best_row(matches), proof
def write_results(output, books, specs, candidates, file_stats, evidence, baseline_sha256):
    existing = parse_editions(books)
    institutions = list(dict.fromkeys(spec["institution"] for spec in specs))
    old_institutions = collections.Counter(lib for book in books for lib in set(book["lb"]))
    previous_by_institution = collections.defaultdict(set)
    for book in books:
        for institution in set(book["lb"]):
            previous_by_institution[institution].add(book["isbn"])
    decisions = []
    search_candidates = []
    additions = collections.defaultdict(list)
    new_books = {}
    stats = {}
    for institution in institutions:
        institution_stats = collections.Counter()
        institution_stats["baseline_holdings"] = old_institutions[institution]
        kept = set()
        all_confirmed = set()
        hold_reasons = collections.Counter()
        unprioritized = sum(row["unknown_language_without_prioritized_title"] for row in file_stats if row["institution"] == institution)
        institution_stats["held"] = unprioritized
        hold_reasons["unprioritized_unknown_language"] = unprioritized
        for isbn, rows in sorted(candidates[institution].items()):
            action, reason, row, proof = identify(institution, isbn, rows, existing, evidence)
            institution_stats[action] += 1
            if action == "held" or action == "excluded":
                hold_reasons[reason] += 1
            baseline = existing.get(isbn, [])
            if action in {"maintained", "added_existing"}:
                exact = baseline[0]["isbn"]
                all_confirmed.add(isbn)
                if action == "maintained":
                    kept.add(exact)
                else:
                    additions[exact].append(institution)
            if action == "added_new":
                all_confirmed.add(isbn)
                record = new_books.setdefault(isbn, {
                    "t": proof.get("title") or row["title"], "a": proof.get("author") or row["author"], "isbn": isbn, "lb": [],
                    "ar": 0, "arE": False, "tp": "Other", "lx": 0,
                })
                record["lb"].append(institution)
            if action == "held" and reason == "english_evidence_pending":
                search_candidates.append({
                    "isbn": isbn, "institution": institution, "title": row["title"], "author": row["author"],
                    "publisher": row["publisher"], "source_file": row["file"], "source_line": row["line"],
                })
            decisions.append({
                "institution": institution, "isbn": isbn, "status": action, "reason": reason,
                "title": row["title"], "author": row["author"], "publisher": row["publisher"],
                "source_file": row["file"], "source_line": row["line"], "source_rows": len(rows),
                "source_url": proof.get("source_url", "") if proof else "",
                "source_detail": proof.get("source_detail", "") if proof else "",
            })
        institution_stats["confirmed_source_isbns"] = len(all_confirmed)
        institution_stats["baseline_holdings_retained_without_confirmation"] = len(previous_by_institution[institution] - kept)
        institution_stats["after_holdings"] = old_institutions[institution] + institution_stats["added_existing"] + institution_stats["added_new"]
        stats[institution] = {
            **{key: institution_stats[key] for key in (
                "baseline_holdings", "maintained", "added_existing", "added_new", "excluded", "held",
                "confirmed_source_isbns", "baseline_holdings_retained_without_confirmation", "after_holdings",
            )},
            "removed": 0, "hold_and_exclusion_reasons": dict(hold_reasons),
        }

    output.mkdir(parents=True, exist_ok=True)
    patch = {
        "baseline_sha256": baseline_sha256, "baseline_records": len(books),
        "existing_holdings_additions": additions,
        "new_books": list(new_books.values()),
    }
    (output / "holdings-patch.json").write_text(json.dumps(patch, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    report = {
        "baseline_sha256": baseline_sha256, "baseline_records": len(books),
        "baseline_canonical_isbn_collisions": sum(len(rows) > 1 for rows in existing.values()),
        "baseline_nonstandard_or_invalid_isbn": len(books) - sum(map(len, existing.values())),
        "files": file_stats, "institutions": stats,
        "baseline_other_institutions_unchanged": {lib: count for lib, count in old_institutions.items() if lib not in institutions},
        "total": {
            "files": len(file_stats), "source_rows": sum(row["rows"] for row in file_stats),
            "institutions": len(stats), "books_with_added_holdings": len(additions),
            "existing_holdings_added": sum(map(len, additions.values())),
            "confirmed_new_books": len(new_books), "new_holdings_added": sum(len(row["lb"]) for row in new_books.values()),
            "books_after": len(books) + len(new_books),
        },
    }
    (output / "validation-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if search_candidates:
        write_csv(output / "language-candidates.csv", list(search_candidates[0]), search_candidates)
    if decisions:
        write_csv(output / "institution-decisions.csv", list(decisions[0]), decisions)
    return report


def main():
    parser = argparse.ArgumentParser(description="Audit supplied collection CSV files and generate a non-destructive ISBN holdings patch.")
    parser.add_argument("--books", type=pathlib.Path, required=True)
    parser.add_argument("--sources", type=pathlib.Path, required=True)
    parser.add_argument("--manifest", type=pathlib.Path, required=True)
    parser.add_argument("--evidence", type=pathlib.Path)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    specs = [
        dict(row, file=pathlib.Path(row["archive_path"]).name, institution=row["library_name"], rows=row["row_count_excluding_header"])
        for row in manifest["files"]
    ]
    expected = {spec["file"] for spec in specs}
    observed = {path.name for path in args.sources.glob("*.csv")}
    if expected != observed or len(specs) != len(expected):
        raise ValueError(f"CSV file manifest mismatch. Missing: {expected - observed}; extra: {observed - expected}")
    raw = args.books.read_bytes()
    books = json.loads(raw.decode("utf-8-sig"))
    if len({book["isbn"] for book in books}) != len(books):
        raise ValueError("Duplicate ISBNs in the baseline")
    evidence = add_evidence(args.evidence)
    candidates, stats = inventory(args.sources, specs, parse_editions(books), evidence)
    if sum(row["rows"] for row in stats) != manifest["total_rows_excluding_headers"]:
        raise ValueError("Aggregate CSV row count mismatch")
    report = write_results(args.output, books, specs, candidates, stats, evidence, hashlib.sha256(raw).hexdigest())
    print(json.dumps(report["total"], ensure_ascii=False))


if __name__ == "__main__":
    main()
