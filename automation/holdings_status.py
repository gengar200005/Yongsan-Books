"""Produce auditable holding states without modifying the production catalog.

confirmed means confirmed IN THE CITED SNAPSHOT, never a current loan promise.
A missing snapshot record is recheck; ended requires explicit reviewed evidence.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

STATES = {'confirmed', 'recheck', 'ended'}
AR_FIELDS = ('ar', 'arE', 'arPts', 'il', 'wc', 'qn', 'lx')


def isbn13(value):
    s = re.sub(r'[-\s]', '', str(value)).upper()
    if len(s) == 10 and s[:9].isdigit() and (s[-1].isdigit() or s[-1] == 'X'):
        if sum((10-i)*(10 if c == 'X' else int(c)) for i,c in enumerate(s)) % 11:
            return None
        s = '978' + s[:9]
        s += str((-sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(s))) % 10)
    if len(s) != 13 or not s.isdigit() or not s.startswith(('978','979')):
        return None
    return s if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(s)) % 10 == 0 else None


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def stable_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def generate(books, previous, manifest, decisions, output, ended_evidence=None):
    output.mkdir(parents=True, exist_ok=True)
    catalog, before, sources = read_json(books), read_json(previous), read_json(manifest)
    source_by_name = {s['library_name']: s for s in sources['files']}
    relevant = {(lib,isbn13(b['isbn'])) for b in catalog for lib in set(b['lb'])}
    indexed = {}
    with decisions.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            key = (row['institution'], row['isbn'])
            if key in relevant:
                if key in indexed:
                    raise ValueError('Duplicate institution/ISBN in decision ledger')
                indexed[key] = row
    ended = {}
    if ended_evidence:
        with ended_evidence.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                key=(row['institution'],isbn13(row['isbn']))
                url=urlsplit(row['source_url'])
                if key not in relevant or not key[1] or row.get('reviewed') != 'true' or not row.get('observed_on') or not row.get('detail') or url.scheme != 'https' or not url.hostname:
                    raise ValueError('Ended evidence must be reviewed, dated, sourced, and match a catalog holding')
                observed = date.fromisoformat(row['observed_on'])
                snapshot_date = source_by_name.get(key[0], {}).get('published_date')
                if snapshot_date and observed < date.fromisoformat(snapshot_date):
                    raise ValueError('Ended evidence predates the source snapshot')
                if key in ended:
                    raise ValueError('Duplicate ended evidence')
                ended[key]=row
    counts=defaultdict(Counter); reasons=defaultdict(Counter); rows=[]
    for index,book in enumerate(catalog):
        norm=isbn13(book['isbn'])
        for lib in sorted(set(book['lb'])):
            spec=source_by_name.get(lib); decision=indexed.get((lib,norm)); proof=ended.get((lib,norm))
            if proof:
                state,reason='ended','explicit_reviewed_end_evidence'
            elif not norm:
                state,reason='recheck','invalid_legacy_isbn'
            elif not spec:
                state,reason='recheck','institution_outside_snapshot'
            elif not decision:
                state,reason='recheck','isbn_absent_from_snapshot'
            elif decision['status'] in {'maintained','added_existing','added_new'}:
                state,reason='confirmed',decision['reason']
            else:
                state,reason='recheck',decision['reason']
            item={'catalog_index':index,'isbn':book['isbn'],'canonical_isbn':norm or '', 'institution':lib,'status':state,'reason':reason,
                  'source_month':spec.get('data_month','') if spec else '',
                  'source_sha256':spec.get('sha256','') if spec else '',
                  'source_file':decision['source_file'] if decision else '',
                  'source_line':decision['source_line'] if decision else '',
                  'source_url':proof['source_url'] if proof else spec.get('source_url','') if spec else '',
                  'observed_on':proof['observed_on'] if proof else spec.get('published_date','') if spec else '',
                  'source_status':decision['status'] if decision else ''}
            rows.append(item);counts[lib][state]+=1;reasons[lib][reason]+=1
    fields=list(rows[0]) if rows else ['catalog_index','isbn','institution','status','reason']
    with (output/'holdings-status.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    # Catalog order may contain duplicate/invalid legacy ISBNs. Compare full immutable
    # records as multisets rather than silently overwriting those entries in a dict.
    protected=lambda b: {k:v for k,v in b.items() if k!='lb'}
    current=Counter(stable_hash(protected(b)) for b in catalog)
    old=Counter(stable_hash(protected(b)) for b in before)
    missing=list((old-current).elements())
    old_holdings=Counter((stable_hash(protected(b)),lib) for b in before for lib in set(b['lb']))
    new_holdings=Counter((stable_hash(protected(b)),lib) for b in catalog for lib in set(b['lb']))
    deleted=sum((old_holdings-new_holdings).values())
    actual_before=[protected(b) for b in before if b.get('arE') is True]
    actual_current=Counter(stable_hash(protected(b)) for b in catalog if b.get('arE') is True)
    actual_missing=sum((Counter(stable_hash(b) for b in actual_before)-actual_current).values())
    total=Counter(row['status'] for row in rows)
    summary={'schema_version':1,'confirmed_scope':'source_snapshot_only','catalog_sha256':hashlib.sha256(books.read_bytes()).hexdigest(),
             'previous_sha256':hashlib.sha256(previous.read_bytes()).hexdigest(), 'snapshot_manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest(), 'decisions_sha256':hashlib.sha256(decisions.read_bytes()).hexdigest(),
             'catalog_records':len(catalog),'holding_links':len(rows),'totals':dict(total),'institutions':{lib:{'counts':dict(counts[lib]),'reasons':dict(reasons[lib])} for lib in sorted(counts)},
             'preservation':{'previous_records':len(before),'changed_or_removed_previous_records':len(missing),'removed_previous_holdings':deleted,'previous_actual_ar_records':len(actual_before),'changed_or_removed_actual_ar_records':actual_missing,'all_previous_nonholding_values_preserved':not missing},
             'automatic_deletions':0}
    (output/'holdings-status-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if missing or deleted or actual_missing:
        raise ValueError('Previous catalog values or holdings changed: inspect summary before publishing')
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('books','previous','manifest','decisions','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--ended-evidence',type=Path)
    a=p.parse_args();s=generate(a.books,a.previous,a.manifest,a.decisions,a.output,a.ended_evidence)
    print(json.dumps({'totals':s['totals'],'preservation':s['preservation']},ensure_ascii=False))
