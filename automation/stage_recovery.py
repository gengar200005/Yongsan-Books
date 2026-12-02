"""Compare the full-window candidate with the currently published catalog."""

import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil

from catalog_guard import canonical, identity, validate


def load(path):
    return json.loads(path.read_bytes())


def stage(current_path, candidate_path, source_report, output):
    current = load(current_path)
    proposed = load(candidate_path)
    additions = load(source_report / "addition-evidence.json")
    by_pair = {
        (canonical(proof["isbn"]), proof["institution"]): proof
        for proof in additions
    }
    after = deepcopy(current)
    by_isbn = defaultdict(list)
    for book in after:
        by_isbn[canonical(book["isbn"])].append(book)

    new_proofs = []
    conflicts = []
    for book in proposed:
        isbn = canonical(book["isbn"])
        if isbn is None:
            continue
        existing = by_isbn[isbn]
        if not existing:
            if not all((isbn, institution) in by_pair for institution in book["lb"]):
                raise ValueError(f"Missing source evidence for {isbn}")
            after.append(book)
            by_isbn[isbn].append(book)
            new_proofs.extend(by_pair[(isbn, library)] for library in book["lb"])
            continue
        if len(existing) != 1:
            continue
        prior = existing[0]
        extra = [library for library in book["lb"] if library not in prior["lb"]]
        if not extra:
            continue
        if identity(prior) != identity(book):
            conflicts.append({"isbn": isbn, "institutions": extra, "reason": "Different edition metadata"})
            continue
        for library in extra:
            proof = by_pair.get((isbn, library))
            if proof is None:
                raise ValueError(f"Missing source evidence for {isbn} / {library}")
            prior["lb"].append(library)
            new_proofs.append(proof)

    result = validate(current, after, new_proofs)
    result["dongbingo_editions"] = sum("동빙고 어린이 영어도서관" in book["lb"] for book in after)
    result["held_new_conflicts"] = len(conflicts)
    output.mkdir(parents=True, exist_ok=False)
    result["source_reports_are_candidate_scope"] = True
    result["main_catalog_sha256"] = hashlib.sha256(current_path.read_bytes()).hexdigest()
    for name in ("municipal-marc-summary.json", "municipal-checkpoint.json", "source-archive.json"):
        shutil.copyfile(source_report / name, output / name)
    shutil.copyfile(source_report / "validation-report.json", output / "source-candidate-validation-report.json")
    for name, data in (
        ("addition-evidence.json", new_proofs),
        ("integration-report.json", result),
        ("edition-conflicts.json", conflicts),
    ):
        (output / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    encoded = json.dumps(after, ensure_ascii=False, separators=(",", ":")).encode()
    current_path.write_bytes(encoded)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--current", type=Path, required=True)
    cli.add_argument("--candidate", type=Path, required=True)
    cli.add_argument("--source-report", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    stage(args.current, args.candidate, args.source_report, args.output)
