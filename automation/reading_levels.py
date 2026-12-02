"""Validate the edition-level overlay and count effective reading levels."""

from collections import Counter, defaultdict
from datetime import date
import math
import re
from urllib.parse import urlsplit

from holdings_status import isbn13, read_json


LEVEL_KINDS = ("official", "reference", "model", "legacy_estimate", "missing")
LEXILE = re.compile(r"(?:BR[0-9]{1,4}L|(?:AD|HL|IG|NC|GN)?(?:0|[1-9][0-9]{0,3})L)")


def https(value):
    if not isinstance(value, str):
        return False
    url = urlsplit(value)
    return url.scheme == "https" and bool(url.hostname) and not (url.username or url.password)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def lexile_value(label):
    if not isinstance(label, str) or not LEXILE.fullmatch(label):
        raise ValueError(f"Invalid Lexile measure: {label!r}")
    value = int(re.search(r"[0-9]+", label).group())
    return -value if label.startswith("BR") else value


def measure(metric, value):
    if metric == "lexile":
        return lexile_value(value)
    if not number(value) or not 0 < value <= 20 or round(value, 1) != value:
        raise ValueError(f"Invalid AR measure: {value!r}")
    return value


def evidence(entry, metric):
    if metric == "lexile" and "lexile" in entry and "lexileEvidence" not in entry:
        return {"kind": "official", "value": entry["lexile"]}
    return entry.get(metric + "Evidence", {})


def legacy_lexile(book):
    return "legacy_estimate" if book.get("lx", 0) > 0 else "missing"


def documented_ar_model(proof):
    """Require a validation report and the inputs actually used for this prediction."""
    inputs = proof.get("inputs")
    method = proof.get("method")
    return (https(proof.get("validation")) and isinstance(method, str) and bool(method.strip())
            and isinstance(inputs, list) and bool(inputs)
            and all(isinstance(value, str) and value.strip() for value in inputs))


def state(book, overlay, metric):
    if metric == "ar" and book.get("arE") is True:
        return "official"
    entry = overlay.get(isbn13(book["isbn"]), {})
    proof = evidence(entry, metric)
    legacy = legacy_lexile(book) if metric == "lexile" else (
        "legacy_estimate" if book.get("ar", 0) > 0 else "missing"
    )
    if proof and (proof["kind"] != "model"
                  or (documented_ar_model(proof) if metric == "ar" else legacy == "missing")):
        return proof["kind"]
    return legacy


def validate_overlay(overlay, previous):
    """Require explicit evidence for new values, and retain existing source records."""
    if not isinstance(overlay, dict):
        raise ValueError("Reading-level cache must be an ISBN map")
    for isbn, old in previous.items():
        if any(overlay.get(isbn, {}).get(field) != value for field, value in old.items()):
            raise ValueError(f"Existing reading-level evidence changed: {isbn}")
    for isbn, entry in overlay.items():
        if isbn13(isbn) != isbn or not isinstance(entry, dict) or not entry:
            raise ValueError(f"Invalid reading-level cache key or entry: {isbn}")
        if set(entry) - {"lexile", "source", "title", "checked", "arEvidence", "lexileEvidence"}:
            raise ValueError(f"Unknown reading-level cache fields: {isbn}")
        if "lexile" in entry:
            original = previous.get(isbn, {})
            if any(entry.get(field) != original.get(field) for field in ("lexile", "source", "title", "checked")) or not original:
                raise ValueError(f"New values need structured reading-level evidence: {isbn}")
            if ("lexileEvidence" in entry or not https(entry["source"])
                    or not entry["title"] or not date.fromisoformat(entry["checked"])):
                raise ValueError(f"Invalid legacy Lexile evidence: {isbn}")
            lexile_value(entry["lexile"])
        elif set(entry) - {"arEvidence", "lexileEvidence"}:
            raise ValueError(f"Orphaned reading-level cache fields: {isbn}")
        for metric in ("ar", "lexile"):
            proof = entry.get(metric + "Evidence")
            if proof is None and metric + "Evidence" not in entry:
                continue
            if not isinstance(proof, dict) or proof.get("kind") not in {"official", "reference", "model"}:
                raise ValueError(f"Invalid {metric} evidence kind: {isbn}")
            value = measure(metric, proof.get("value"))
            if (proof.get("isbn") != isbn or not https(proof.get("source"))
                    or not https(proof.get("permission"))
                    or not isinstance(proof.get("detail"), str) or not proof["detail"].strip()
                    or not isinstance(proof.get("checked"), str)):
                raise ValueError(f"Missing exact-ISBN, source, permission or detail: {isbn}")
            date.fromisoformat(proof["checked"])
            if proof["kind"] == "reference":
                other = proof.get("referenceIsbn")
                origin = evidence(overlay.get(other, {}), metric)
                if (other == isbn or not isbn13(other) or origin.get("kind") != "official"
                        or origin.get("value") != proof["value"]):
                    raise ValueError(f"Edition reference needs matching official source evidence: {isbn}")
            if proof["kind"] == "model":
                bounds = proof.get("range")
                if (not isinstance(bounds, list) or len(bounds) != 2
                        or not measure(metric, bounds[0]) <= value <= measure(metric, bounds[1])
                        or not proof.get("modelVersion") or not number(proof.get("confidence"))
                        or not 0 < proof["confidence"] <= 1):
                    raise ValueError(f"Invalid model interval, version or confidence: {isbn}")
                if metric == "ar" and not documented_ar_model(proof):
                    raise ValueError(f"AR model needs a validation report, method and inputs: {isbn}")


def coverage(books, overlay):
    """Count each title once globally and once per holding library."""
    counts = defaultdict(Counter)
    for book in books:
        ar = state(book, overlay, "ar")
        lx = state(book, overlay, "lexile")
        for name in ("all", *set(book["lb"])):
            counts[name].update(("total", "ar_" + ar, "lexile_" + lx))
            if ar == "official" and book.get("arE") is True:
                counts[name]["ar_legacy_official_without_row_source"] += 1
            if lx == "legacy_estimate":
                counts[name]["lexile_without_row_source"] += 1
    fields = ["total", *(f"{metric}_{kind}" for metric in ("ar", "lexile") for kind in LEVEL_KINDS),
              "ar_legacy_official_without_row_source", "lexile_without_row_source"]
    return {name: {field: counts[name][field] for field in fields} for name in sorted(counts)}


def count_file(books_path, levels_path):
    return coverage(read_json(books_path), read_json(levels_path))
