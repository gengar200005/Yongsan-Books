"""Validate cached official LOC MARCXML without trusting discovery metadata as evidence."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys
import reconcile_incremental as rules

rules.install()
sys.path.insert(0,str(rules.REPO/'updates/2026-12/marc'))
import extract_marc
extract_marc.COLLECTIONS['loc']=(
    'Library of Congress','https://lccn.loc.gov/',
    'https://lccn.loc.gov/',
    'Official LCCN MARCXML; retrieval URL and SHA-256 recorded in cache/manifest.json',
)

def extract(cache,targets_path,output):
    targets=extract_marc.targets_from(None,None,targets_path)
    manifest=json.loads((cache/'manifest.json').read_text())
    rows=[];sources=[]
    for item in manifest['files']:
        if item['role']!='primary_edition_evidence':continue
        path=cache/item['path']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
            raise ValueError('Source cache hash mismatch: '+item['path'])
        data=extract_marc.extract(path,'loc',targets)
        for row in data['rows']:
            row['source_detail']+='; primary_source='+item['url']+'; sha256='+item['sha256']
            if not row['language']:
                # Preserve rejected/ambiguous evidence as a blocking review, never an English claim.
                row['language']='unverified'
        rows.extend(data['rows']);sources.append({'path':item['path'],'sha256':item['sha256'],'records':data['records']})
    by_isbn=defaultdict(list)
    for row in rows:
        if row['status']=='verified':by_isbn[row['isbn']].append(row)
    for group in by_isbn.values():
        if any(rules.legacy.editions_conflict(a,b) for i,a in enumerate(group) for b in group[i+1:]):
            for row in group:
                row['status']='review';row['source_detail']+='; hold: conflicting primary MARC records'
    rows=sorted({tuple(row[k] for k in rules.legacy.EVIDENCE_FIELDS):row for row in rows}.values(),key=lambda x:(x['isbn'],x['source_url']))
    output.mkdir(parents=True,exist_ok=True)
    extract_marc.write_csv(output/'loc-evidence.csv',rows)
    (output/'loc-summary.json').write_text(json.dumps({'candidate_isbns':len(targets),'sources':sources,'matched_isbns':len({r['isbn'] for r in rows}),'statuses':dict(Counter(r['status'] for r in rows))},ensure_ascii=False,indent=2)+'\n')
    print('LOC evidence:',len(rows),'rows;',dict(Counter(r['status'] for r in rows)))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--targets',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();extract(args.cache,args.targets,args.output)
