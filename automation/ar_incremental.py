"""Build a bounded AR/Lexile queue from new ISBNs; never infer official levels."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata
from holdings_status import isbn13


def key(value):
    value=re.sub(r'^\s*(?:\(the\)|\(a\)|\(an\)|the |a |an )','',value,flags=re.I)
    return ''.join(c for c in unicodedata.normalize('NFKD',value).casefold() if c.isalnum())


def build(books_path, patch_path, output):
    books=json.loads(books_path.read_text(encoding='utf-8-sig'));patch=json.loads(patch_path.read_text(encoding='utf-8-sig'))
    title_index=defaultdict(list); cache=defaultdict(list)
    for b in books:
        if b.get('arE') is True:
            isbn=isbn13(b['isbn'])
            if isbn:cache[isbn].append(b)
            if b.get('qn'):title_index[key(b['t'])].append(b)
    evidence=Path(__file__).resolve().parents[1]/'reading-levels.json'
    verified_lexile=json.loads(evidence.read_bytes()) if evidence.exists() else {}
    queued=[]
    for b in patch['new_books']:
        isbn=isbn13(b['isbn'])
        if not isbn:raise ValueError('Invalid new ISBN')
        exact=cache.get(isbn,[])
        # A title candidate is a lookup shortcut only. It never copies ratings:
        # abridgements, translations and bindings can differ.
        candidates=title_index.get(key(b['t']),[])
        level=verified_lexile.get(isbn)
        queued.append({'isbn':isbn,'title':b['t'],'author':b['a'],
          'ar_status':'existing_exact_isbn_cache' if exact else 'pending_official_edition_check',
          'lexile_status':'publisher_verified_exact_isbn' if level else 'pending_sourced_edition_check',
          'candidate_quizzes':sorted({str(x['qn']) for x in candidates}),
          'candidate_isbns':sorted({x['isbn'] for x in candidates}),
          'official_values':{'lexile':level['lexile'],'lexile_source':level['source']} if level else None})
    if len({x['isbn'] for x in queued})!=len(queued):raise ValueError('Duplicate new ISBN')
    output.mkdir(parents=True,exist_ok=True)
    (output/'ar-lexile-queue.json').write_text(json.dumps({'schema_version':1,'scope':'new_isbns_only','entries':queued},ensure_ascii=False,indent=2)+'\n')
    summary={'new_isbns':len(queued),'exact_ar_cache_matches':sum(x['ar_status']=='existing_exact_isbn_cache' for x in queued),'title_only_lookup_candidates':sum(bool(x['candidate_quizzes']) for x in queued),'official_ar_added':0,'sourced_lexile_added':sum(x['lexile_status']=='publisher_verified_exact_isbn' for x in queued),'catalog_modified':False}
    (output/'ar-lexile-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n');return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('books','patch','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(build(a.books,a.patch,a.output)))
