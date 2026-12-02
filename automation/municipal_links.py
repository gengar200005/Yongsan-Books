"""Keep direct official detail links for corroborated Dongbingo editions."""

import json
from pathlib import Path
import re
import sys

from catalog_guard import canonical

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'updates/2026-12-completeness'))
import reconcile_incremental as rules

DONG = '동빙고 어린이 영어도서관'


def update(output, books, holdings, evidence):
    catalog = {canonical(book['isbn']): book for book in books if DONG in book['lb']}
    previous = json.loads(output.read_bytes()) if output.exists() else {}
    links = {isbn: keys for isbn, keys in previous.items() if isbn in catalog}
    verified = {(canonical(entry['isbn']), entry['registration_number']) for entry in evidence
                if entry['institution'] == DONG and entry.get('registration_number')}
    for row in holdings:
        isbn = canonical(row['isbn_raw'])
        if isbn not in catalog or isbn in links or row.get('publishFormCode') != 'BO':
            continue
        if row.get('library_code') != 'YT' or row.get('library', '').replace(' ', '') != DONG.replace(' ', ''):
            continue
        keys = [row.get('recKey', ''), row.get('bookKey', '')]
        if not all(re.fullmatch(r'[0-9]{1,16}', key) for key in keys):
            continue
        book = catalog[isbn]
        if (isbn, row['registration_number']) in verified or (
            rules.title_matches(book['t'], row['title'])
            and not rules.legacy.author_conflicts(book['a'], row['author'])
        ):
            links[isbn] = keys
    output.write_text(json.dumps(links, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')
    return len(links)


if __name__ == '__main__':
    output, books, holdings, *reports = map(Path, sys.argv[1:])
    evidence = [entry for report in reports for entry in json.loads(report.read_bytes())]
    print(update(output, json.loads(books.read_bytes()), json.loads(holdings.read_bytes()), evidence))
