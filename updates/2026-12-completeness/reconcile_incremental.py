"""Incremental reconciliation using the frozen December engine and narrow catalog aliases.

An annotation match establishes edition identity only. It never establishes English
language or overrides author, publisher, volume, ISBN, or evidence-review conflicts.
"""
import argparse
import os
from pathlib import Path
import re
import sys
import unicodedata

REPO = Path(os.environ.get('YONGSAN_REPO', Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(REPO / 'updates/2026-12'))
import reconcile as legacy

# Exact series labels observed in the source CSV; no generic bracket stripping.
SERIES_ANNOTATION = re.compile(
    r'\s*\[(?:I can read!|Usborne Beginners|Scholastic Reader Level [1-3]|'
    r'Developiong Reader Level [1-3]|First Readers Level [1-3]|Step into Reading)\]\s*(?:=\s*)?$',
    re.IGNORECASE,
)
_original_title_matches = legacy.title_matches
_original_author_matches = legacy.author_matches
_original_publisher_matches = legacy.publisher_matches
_original_classify = legacy.classify

def title_matches(first, second):
    if _original_title_matches(first, second):
        return True
    # Explicit competing level/volume information must continue to conflict.
    markers_a=set(legacy.EDITION_MARKER.findall(first))
    markers_b=set(legacy.EDITION_MARKER.findall(second))
    if markers_a and markers_b and markers_a != markers_b:
        return False
    a,b=SERIES_ANNOTATION.sub('',first),SERIES_ANNOTATION.sub('',second)
    if (a,b)==(first,second):
        return False
    if min(len(legacy.normalized(a)),len(legacy.normalized(b)))<6:
        return False
    return _original_title_matches(a,b)

def author_matches(first, second):
    def unaccent(value):
        return unicodedata.normalize('NFC', re.sub(r'(?<=[A-Za-z])[\u0300-\u036f]+', '', unicodedata.normalize('NFD', value)))
    return _original_author_matches(first,second) or _original_author_matches(unaccent(first),unaccent(second))

def publisher_matches(first, second):
    if _original_publisher_matches(first,second):
        return True
    legal = re.compile(r'(?:,?\s+(?:Inc\.?|Incorporated|Ltd\.?|Limited))\s*$',re.I)
    a,b=legal.sub('',first.strip()),legal.sub('',second.strip())
    return min(len(legacy.normalized(a)),len(legacy.normalized(b)))>=6 and _original_publisher_matches(a,b)

def classify(rows, existing, proof_list, known_rows, institution):
    result = _original_classify(rows,existing,proof_list,known_rows,institution)
    if result[:2] != ('held','baseline_title_author_or_publisher_conflict') or len(existing)!=1:
        return result
    # Exact-ISBN evidence can explicitly bridge a Korean/local title alias to the
    # canonical title that the previous update itself inserted into the catalog.
    # All earlier conflict/review/material gates have already passed.
    book=existing[0]
    usable=[row for row in rows if not row['flag']]
    for proof in proof_list:
        if proof['status']!='verified' or proof['language'].casefold() not in {'eng','en','english','영어'}:
            continue
        if not all(legacy.evidence_match(row,proof,institution) for row in usable):
            continue
        if not title_matches(book['t'],proof['title']):
            continue
        if not (book['a'] and proof['author'] and author_matches(book['a'],proof['author'])):
            continue
        status='maintained' if institution in book['lb'] else 'added_existing'
        return status,'verified_evidence_links_catalog_alias',result[2],proof
    return result

def classify_monthly(rows, existing, proof_list, known_rows, institution):
    result = classify(rows, existing, proof_list, known_rows, institution)
    if institution != '동빙고 어린이 영어도서관' or result[0] not in {'added_new', 'added_existing'}:
        return result
    proof = result[3] or {}
    if (proof.get('institution') == institution and proof.get('status') == 'verified'
        and proof.get('language') == 'eng'
        and proof.get('source_url', '').startswith('https://www.yslibrary.or.kr/small/search/marcViewPop.do?')):
        return result
    # An incremental run may omit unchanged Naru sources, which means it may
    # have less cross-library edition evidence than the original review.
    return 'held', 'municipal_marc_required_in_incremental_scope', result[2], None


def install(*, monthly=False):
    legacy.title_matches = title_matches
    legacy.author_matches = author_matches
    legacy.publisher_matches = publisher_matches
    legacy.classify = classify_monthly if monthly else classify

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--books',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,action='append',default=[])
    parser.add_argument('--prior',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--review',type=Path,required=True)
    args=parser.parse_args();install()
    legacy.reconcile(args.database,args.books,args.evidence,args.prior,args.output,args.review)
