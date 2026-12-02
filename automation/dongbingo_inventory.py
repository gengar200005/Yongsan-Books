"""Add a complete observed municipal search window to the reusable ISBN inventory.
Complete search-window capture does not imply complete library collection coverage.
"""
import hashlib,json,sqlite3,sys
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'updates/2026-12'))
from inventory import canonical_isbn,isbn_components,SET_WORD,NONBOOK_WORD
CODE='municipal:YT'
NAME='동빙고 어린이 영어도서관'

def augment(database,holdings,checkpoint,manifest,allow_partial=False):
 records=json.loads(holdings.read_bytes());state=json.loads(checkpoint.read_bytes())
 if state.get('institution')!='YT' or not (allow_partial or state.get('complete_window')):
  raise ValueError('Incomplete or wrong municipal search window')
 total=state['expected_total']
 captured_pages=state['last_completed_page']
 captured_rows=min(total,captured_pages*10)
 if len(records)!=captured_rows or len(records)!=len({r['registration_number'] for r in records}):
  raise ValueError('Missing or duplicate municipal records')
 pages=Counter(r['result_page'] for r in records)
 expected={p:min(10,total-(p-1)*10) for p in range(1,captured_pages+1) if total}
 if pages!=expected:raise ValueError('Missing municipal pages')
 stats=Counter();rows=[]
 for index,r in enumerate(records,1):
  if r['library']!='동빙고어린이영어도서관' or r['library_code']!='YT' or not r['source_url'].startswith('https://www.yslibrary.or.kr/'):
   raise ValueError('Unexpected municipal record identity')
  isbns,bad=isbn_components(r['isbn_raw'])
  if not isbns:stats['rows_without_valid_isbn']+=1;continue
  flag='ambiguous_isbn' if len(isbns)!=1 or bad else 'missing_title' if not r['title'].strip() else 'set_edition' if SET_WORD.search(r['title']) else 'nonbook' if NONBOOK_WORD.search(r['title']) else ''
  stats['valid_isbn_rows']+=1;stats['valid_isbn_mentions']+=len(isbns)
  rows.extend((isbn,CODE,index,r['title'],r['author'],r['publisher'],r['publication_year'],'',r['call_number'],flag) for isbn in isbns)
 observed=records[0]['observed_on'] if records else datetime.fromisoformat(state['started_at']).astimezone(ZoneInfo('Asia/Seoul')).date().isoformat()
 source_url=records[0]['source_url'] if records else state['pages']['1']['url']
 spec={'library_code':CODE,'library_name':NAME,'data_month':observed[:7],'published_date':observed,'source_url':source_url,'source_page':'https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNew.do','archive_path':'dongbingo/holdings.json','source_rows':len(records),'row_count_excluding_header':len(records),'bytes':holdings.stat().st_size,'sha256':hashlib.sha256(holdings.read_bytes()).hexdigest(),**stats,'scope':'recent_three_months','complete_window':bool(state['complete_window']),'expected_window_records':total,'captured_pages':captured_pages,'complete_collection':False,'window_start':state['window_start']}
 with sqlite3.connect(database) as db:
  if db.execute('SELECT 1 FROM sources WHERE code=?',(CODE,)).fetchone():raise ValueError('Municipal source already included; use a fresh inventory copy')
  db.executemany('INSERT INTO holdings VALUES (?,?,?,?,?,?,?,?,?,?)',rows)
  db.execute('INSERT INTO sources VALUES (?,?)',(CODE,json.dumps(spec,ensure_ascii=False)))
  db.execute("UPDATE configuration SET value=CAST(value AS INTEGER)+1 WHERE key='expected_sources'")
  db.execute("UPDATE configuration SET value=CAST(value AS INTEGER)+? WHERE key='expected_rows'",(len(records),))
 m=json.loads(manifest.read_bytes());m['files'].append(spec);m['file_count']+=1;m['total_rows_excluding_headers']+=len(records)
 return m
