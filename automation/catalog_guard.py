"""Fail closed on catalog deletion, metadata loss, and unproved additions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


def canonical(value):
    s = re.sub(r"[-\s]", "", str(value)).upper()
    if len(s) == 10 and s[:9].isdigit() and (s[-1].isdigit() or s[-1] == 'X'):
        if sum((10-i)*(10 if c == 'X' else int(c)) for i,c in enumerate(s)) % 11:
            return None
        s = '978' + s[:9]
        s += str(-sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(s)) % 10)
    if len(s) != 13 or not s.isdigit() or not s.startswith(('978','979')):
        return None
    return s if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(s)) % 10 == 0 else None


def identity(book):
    return json.dumps({k:v for k,v in book.items() if k != 'lb'}, ensure_ascii=False, sort_keys=True)


def validate(before, after, evidence):
    old = Counter(identity(b) for b in before)
    new = Counter(identity(b) for b in after)
    if old - new:
        raise ValueError('Existing book or AR/Lexile metadata changed or disappeared')
    holdings = lambda books: Counter((identity(b),lib) for b in books for lib in b['lb'])
    if holdings(before) - holdings(after):
        raise ValueError('Existing holding disappeared')
    proofs = {(canonical(p['isbn']),p['institution']):p for p in evidence}
    old_keys = {canonical(b['isbn']) for b in before}
    added = new - old
    new_isbns = set()
    for record, count in added.items():
        book = json.loads(record)
        isbn = canonical(book['isbn'])
        if not isbn or isbn != book['isbn'] or isbn in old_keys or isbn in new_isbns or count != 1:
            raise ValueError('New ISBN is invalid or duplicated')
        if book.get('arE') is True or book.get('ar') not in (0, None) or book.get('lx') not in (0, None):
            raise ValueError('New reading levels require the separate verified enrichment process')
        new_isbns.add(isbn)
    added_links = holdings(after) - holdings(before)
    for (record, lib), count in added_links.items():
        isbn = json.loads(record)['isbn']
        proof = proofs.get((canonical(isbn),lib), {})
        if count != 1 or proof.get('status') != 'verified' or not proof.get('source_url','').startswith('https://') or not proof.get('source_detail'):
            raise ValueError(f'Unproved new holding: {isbn} / {lib}')
        if isbn in new_isbns and proof.get('language') not in ('eng','en','English','english','영어'):
            raise ValueError('New edition needs explicit English evidence')
    for b in after:
        if len(b['lb']) != len(set(b['lb'])):
            raise ValueError('Duplicate holding within a book')
    return {'books':len(after),'holding_links':sum(len(b['lb']) for b in after),
            'new_isbns':len(new_isbns),'added_holding_links':sum(added_links.values()),
            'existing_isbn_added_links':sum(count for (record,lib),count in added_links.items() if json.loads(record)['isbn'] not in new_isbns),
            'actual_ar':sum(b.get('arE') is True for b in after),
            'removed_books':0,'removed_holdings':0,'changed_existing_metadata':0}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('before','after','evidence','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args()
    result=validate(*[json.loads(x.read_bytes()) for x in (a.before,a.after,a.evidence)])
    result['catalog_sha256']=hashlib.sha256(a.after.read_bytes()).hexdigest()
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False))
