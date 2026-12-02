"""Verify exact Dongbingo editions using the official OPAC's public MARC view."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import copy
import csv
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from threading import Event, Lock, local
import time
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "updates/2026-12-completeness"))
import reconcile_incremental as rules

rules.install()
sys.path.insert(0, str(ROOT / "updates/2026-12/marc"))
import extract_marc as marc
from collect_dongbingo import write_json

ENDPOINT = "https://www.yslibrary.or.kr/small/search/marcViewPop.do"
INSTITUTION = "동빙고 어린이 영어도서관"


class MarcTable(HTMLParser):
    """Read only the MARC table, preserving fixed-field spaces."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in {"td", "th"} and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self.cell is not None:
            self.row.append("".join(self.cell))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None


def parse_record(body):
    parser = MarcTable()
    parser.feed(body.decode("utf-8"))
    record = ET.Element(marc.MARC + "record")
    for row in parser.rows:
        if len(row) == 2 and row[0].strip() == "리더":
            ET.SubElement(record, marc.MARC + "leader").text = row[1]
        elif len(row) == 3 and re.fullmatch(r"\d{3}", row[0].strip()):
            tag, indicators, value = row[0].strip(), row[1], row[2]
            if int(tag) < 10:
                ET.SubElement(record, marc.MARC + "controlfield", tag=tag).text = value
                continue
            first, second = (indicators + "  ")[:2]
            field = ET.SubElement(record, marc.MARC + "datafield", tag=tag, ind1=first, ind2=second)
            for match in re.finditer(r"[▼‡]([a-zA-Z0-9])([^▼‡]*)", value):
                ET.SubElement(field, marc.MARC + "subfield", code=match[1]).text = match[2]
    if record.find(marc.MARC + "leader") is None:
        raise ValueError("The official response does not contain a MARC record")
    return record


def evaluate(record, target, source_url, digest):
    isbn = target["isbn"]
    fixed = marc.first_control(record, "008")
    language = fixed[35:38].lower()
    fields_041 = marc.fields(record, "041")
    codes = set()
    problems = []
    for field in fields_041:
        if field.get("ind2") not in {" ", "0"}:
            problems.append("unrecognized 041 coding system")
        for value in marc.subfields(field, "a"):
            if not re.fullmatch(r"(?:[a-z]{3})+", value.lower()):
                problems.append("invalid 041 code")
            else:
                codes.update(value[i:i+3].lower() for i in range(0, len(value), 3))
    if language in {"", "   ", "|||", "und"} and len(codes) == 1:
        language = next(iter(codes))
    if not re.fullmatch(r"[a-z]{3}", language) or language in {"mul", "und"}:
        problems.append("unresolved language")
    if codes and codes != {language}:
        problems.append("008/041 language mismatch or multilingual edition")

    exact_020 = []
    for field in marc.fields(record, "020"):
        for value in marc.subfields(field, "a"):
            match = marc.ISBN_PREFIX.match(value.replace(":", " ", 1))
            if match and marc.canonical_isbn(match[1]) == isbn:
                exact_020.extend([value[match.end():], *marc.subfields(field, "q")])
    if not exact_020:
        problems.append("020 ISBN absent or different")
    elif any(marc.OTHER_FORMAT.search(value) for value in exact_020):
        problems.append("020 alternate format or set")
    if target["registration_number"] not in marc.values(record, "049", "l"):
        problems.append("049 registration number differs")
    title = marc.trimmed(marc.values(record, "245", "abnp"))
    author = marc.trimmed(
        marc.values(record, "100", "aq") or marc.values(record, "110", "ab")
        or marc.values(record, "111", "an") or marc.values(record, "245", "d")
    )
    publisher = marc.trimmed(marc.values(record, "264", "b")[:1] or marc.values(record, "260", "b")[:1])
    if not title or not publisher or not rules.title_matches(target["title"], title):
        problems.append("title or publisher missing or differs")
    if rules.legacy.author_conflicts(target["author"], author):
        problems.append("author differs")
    if rules.legacy.publisher_conflicts(target["publisher"], publisher):
        problems.append("publisher differs")

    # Reuse the print policy independently of the language determination.
    printable = copy.deepcopy(record)
    for field in marc.fields(printable, "041"):
        printable.remove(field)
    for field in marc.fields(printable, "008"):
        value = field.text or ""
        if len(value) >= 38:
            field.text = value[:35] + "eng" + value[38:]
    eligible, reason = marc.eligible(printable)
    if not eligible:
        problems.append(reason)
    detail = f"용산구립 공식 MARC 020 ISBN {isbn}, 049 등록번호 {target['registration_number']}, 008 언어 {fixed[35:38]!r}, 041a {','.join(sorted(codes)) or '-'}, SHA256 {digest}"
    if problems:
        detail += " / " + "; ".join(problems)
    return {
        "isbn": isbn, "title": title or target["title"], "author": author,
        "publisher": publisher, "language": language.strip() or "und",
        "source_url": source_url, "source_detail": detail,
        "catalog_title": target["title"], "institution": INSTITUTION,
        "status": "review" if problems else "verified",
    }


def collect(holdings_path, books_path, output, limit=None, workers=2, offline=False, include_unlinked=False):
    books = json.loads(books_path.read_bytes())
    catalog = {marc.canonical_isbn(book["isbn"]) for book in books
               if not include_unlinked or INSTITUTION in book['lb']}
    targets = {}
    for row in json.loads(holdings_path.read_bytes()):
        isbn = marc.canonical_isbn(row["isbn_raw"])
        if not isbn or isbn in catalog or row.get("publishFormCode") != "BO":
            continue
        if re.fullmatch(r"\d+", row.get("recKey", "")):
            targets.setdefault(isbn, dict(row, isbn=isbn))
    queue = list(targets.values())
    raw = output / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    old_manifest = output / "manifest.json"
    old = {}
    if old_manifest.exists():
        old = {item["key"]: item["sha256"] for item in json.loads(old_manifest.read_bytes())}
    if limit is not None:
        cached = [target for target in queue if (raw / (target['recKey'] + '.xml.gz')).exists()]
        fresh = [target for target in queue if not (raw / (target['recKey'] + '.xml.gz')).exists()]
        queue = cached + fresh[:limit]
    stop = Event()
    worker = local()
    clients, results, failures = [], [], []
    lock = Lock()

    def fetch(target):
        if stop.is_set():
            return None
        key = target["recKey"]
        url = ENDPOINT + "?" + urlencode({"publishFormCode": "BO", "recKey": key})
        path = raw / (key + ".xml.gz")
        try:
            if path.exists():
                normalized = gzip.decompress(path.read_bytes())
            else:
                if offline:
                    return None
                if not hasattr(worker, "client"):
                    worker.client = httpx.Client(
                        timeout=35, headers={"User-Agent": "YongsanCatalogResearch/1.0"},
                    )
                    with lock:
                        clients.append(worker.client)
                time.sleep(1)
                if stop.is_set():
                    return None
                response = worker.client.get(url)
                response.raise_for_status()
                normalized = ET.tostring(parse_record(response.content), encoding="utf-8")
                temporary = path.with_suffix(".tmp")
                temporary.write_bytes(gzip.compress(normalized, mtime=0))
                temporary.replace(path)
            digest = hashlib.sha256(normalized).hexdigest()
            if key in old and old[key] != digest:
                raise ValueError("Cached MARC hash differs")
            proof = evaluate(ET.fromstring(normalized), target, url, digest)
            return {"key": key, "sha256": digest, "proof": proof}
        except (httpx.HTTPError, ValueError, OSError, ET.ParseError) as exc:
            stop.set()
            code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            return {"error": type(exc).__name__, "http_status": code, "isbn": target["isbn"]}

    def save():
        proofs = [item["proof"] for item in results]
        summary = {
            "candidates": len(targets), "requested": len(queue), "processed": len(results),
            "deferred_by_batch_limit": len(targets) - len(queue),
            "decision_counts": dict(Counter(f"{p['status']}:{p['language']}" for p in proofs)),
            "complete_requested_batch": len(results) == len(queue),
            "failures": failures,
        }
        write_json(output / "manifest.json", results)
        write_json(output / "summary.json", summary)
        temp = output / "edition-evidence.csv.tmp"
        with temp.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=marc.EVIDENCE_FIELDS)
            writer.writeheader()
            writer.writerows(proofs)
        temp.replace(output / "edition-evidence.csv")
        return summary

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for item in pool.map(fetch, queue):
                if item is None:
                    continue
                if "error" in item:
                    failures.append(item)
                    continue
                results.append(item)
                if len(results) % 100 == 0:
                    print(json.dumps(save(), ensure_ascii=False), flush=True)
    finally:
        for client in clients:
            client.close()
    return save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--holdings", type=Path, required=True)
    parser.add_argument("--books", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(collect(args.holdings, args.books, args.output, args.limit, args.workers, args.offline), ensure_ascii=False))
