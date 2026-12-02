#!/usr/bin/env python3
"""Sequential public catalog reader; mirrors observed GET paging, never bypasses denial."""
import argparse,gzip,hashlib,json,re,time,urllib.request,urllib.parse
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime,timezone,timedelta
try:
 import httpx
except ImportError:
 httpx=None
BASE='https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNewResultList.do'
class Parser(HTMLParser):
 def __init__(self): super().__init__(); self.rows=[];self.row=None;self.depth=0;self.parts=[];self.anchor=None;self.title=[];self.in_title=False
 def handle_starttag(self,t,a):
  a=dict(a)
  if t=='dl' and 'bookDataWrap' in a.get('class',''): self.row={};self.parts=[]
  if self.row is not None:
   if t=='a' and 'fnSearchDetailView' in a.get('onclick',''):self.anchor=a['onclick'];self.in_title=True
 def handle_data(self,d):
  if self.row is not None:
   self.parts.append(d)
   if self.in_title:self.title.append(d)
 def handle_endtag(self,t):
  if t=='a':self.in_title=False
  if t=='dl' and self.row is not None:
   raw=' '.join(' '.join(self.parts).split());row={'title':' '.join(' '.join(self.title).split()),'raw_text':raw}
   for k,pat in {'author':r'저자\s*:\s*(.*?)\s*발행처:', 'publisher':r'발행처:\s*(.*?)(?=\s*(?:발행연도|도서관):)', 'publication_year':r'발행연도:\s*(.*?)\s*도서관:', 'library':r'도서관:\s*(.*?)\s*자료실:', 'room':r'자료실:\s*(.*?)\s*청구기호:', 'call_number':r'청구기호:\s*(.*?)\s*등록번호:', 'registration_number':r'등록번호:\s*(\S+)', 'isbn_raw':r'ISBN:\s*([0-9][0-9Xx-]*)'}.items():
    m=re.search(pat,raw);row[k]=m.group(1).strip() if m else ''
   m=re.search(r'fnSearchDetailView\((\d+),(\d+),\s*[\'"](\w+)',self.anchor or '')
   if m:row.update(dict(zip(['recKey','bookKey','publishFormCode'],m.groups())))
   self.rows.append(row);self.row=None;self.title=[];self.anchor=None

def parse(data,page):
 s=data.decode('utf-8');p=Parser();p.feed(s)
 if not re.search(r'name="searchLibrary"\s+value="YT"',s):raise ValueError('wrong institution')
 total=re.search(r'총\s*<[^>]+>\s*([\d,]+)',s)
 if not total:
  clean=re.sub('<[^>]+>',' ',s); total=re.search(r'총\s*([\d,]+)\s*건',clean)
 if not total:raise ValueError('missing total')
 n=int(total.group(1).replace(',',''))
 active=re.search(r'<span class="tp">(\d+)</span>',s)
 if n>0 and (not active or int(active.group(1))!=page):raise ValueError('wrong page')
 for i,row in enumerate(p.rows,1):
  if row['library']!='동빙고어린이영어도서관':raise ValueError('wrong row institution')
  if not row['registration_number']:raise ValueError('missing registration number')
  row.update(result_page=page,result_row=i,page=page,row=i,library_code='YT',isbn=row['isbn_raw'])
 return n,p.rows

def write_json(path, value):
 tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2));tmp.replace(path)

def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--output',type=Path,required=True)
 ap.add_argument('--expected-total',type=int,help='Optional externally checked count; otherwise freeze first-page total')
 ap.add_argument('--max-pages',type=int,help='Optional capture cap; default all pages in this 3-month window')
 ap.add_argument('--delay',type=float,default=1.0)
 ap.add_argument('--offline',action='store_true',help='Validate already cached pages without making requests')
 a=ap.parse_args(argv)
 if a.max_pages is not None and a.max_pages<1:ap.error('--max-pages must be positive')
 a.output.mkdir(exist_ok=True,parents=True);rawdir=a.output/'raw';rawdir.mkdir(exist_ok=True);cp=a.output/'checkpoint.json'
 state=json.loads(cp.read_text()) if cp.exists() else {'institution':'YT','pages':{},'started_at':datetime.now(timezone.utc).isoformat()}
 started=datetime.fromisoformat(state['started_at']).astimezone(timezone(timedelta(hours=9))).date().isoformat()
 today=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
 if not a.offline and started!=today:raise ValueError('capture date changed; keep this snapshot and use a new output directory')
 if a.expected_total is not None and state.get('expected_total',a.expected_total)!=a.expected_total:raise ValueError('expected total differs from checkpoint')
 state['complete_window']=False;state['complete_collection']=False;state['scope']='new_arrivals_3M';allrows=[]
 client=httpx.Client(timeout=45,follow_redirects=True,headers={'User-Agent':'YongsanCatalogResearch/1.0 (public bibliographic catalog verification)'}) if httpx and not a.offline else None
 page=1;limit=a.max_pages
 try:
  while limit is None or page<=limit:
   fp=rawdir/f'{page:04}.html.gz'
   params=dict(searchType='NEW',searchCategory='ALL',searchLibrary='YT',searchKdc='ALL',searchRoom='',searchPeriod='3M',searchSort='SHELF_DATE',searchOrder='DESC',currentPageNo=page,viewStatus='IMAGE',recKey='',bookKey='',publishFormCode='')
   url=BASE+'?'+urllib.parse.urlencode(params)
   if fp.exists():data=gzip.decompress(fp.read_bytes())
   else:
    if a.offline:raise ValueError(f'offline cache is missing page {page}')
    time.sleep(max(1,a.delay))
    if client:
     response=client.get(url);response.raise_for_status();data=response.content
    else:
     req=urllib.request.Request(url,headers={'User-Agent':'YongsanCatalogResearch/1.0 (public bibliographic catalog verification)'})
     with urllib.request.urlopen(req,timeout=45) as response:data=response.read()
   total,rows=parse(data,page)
   digest=hashlib.sha256(data).hexdigest()
   previous=state['pages'].get(str(page))
   if previous and previous['sha256']!=digest:raise ValueError(f'cached page {page} hash changed')
   window=re.search(r'(\d{4}\.\d{2}\.\d{2})\s*~\s*현재',re.sub('<[^>]+>',' ',data.decode('utf-8')))
   if not window:raise ValueError('missing search window')
   if state.setdefault('window_start',window.group(1))!=window.group(1):raise ValueError('search window changed; use a new capture directory')
   if a.expected_total is not None and total!=a.expected_total:raise ValueError('count differs from externally checked total')
   if state.setdefault('expected_total',total)!=total:raise ValueError(f'total changed: {total}')
   total_pages=max(1,(total+9)//10);limit=min(a.max_pages,total_pages) if a.max_pages else total_pages
   expected=min(10,max(0,total-(page-1)*10))
   if len(rows)!=expected:raise ValueError(f'page {page} row mismatch {len(rows)}/{expected}')
   if not fp.exists():fp.write_bytes(gzip.compress(data,mtime=0))
   for row in rows:row.update(source_url=url,observed_on=started)
   allrows+=rows;state['pages'][str(page)]={'url':url,'rows':len(rows),'sha256':digest};state['last_completed_page']=page;state.pop('stop',None)
   if page%10==0 or page==1:
    write_json(cp,state)
    print(json.dumps({'page':page,'rows':len(allrows)},ensure_ascii=False),flush=True)
   page+=1
  regs=[x['registration_number'] for x in allrows]
  state.update(observed_rows=len(allrows),unique_registration_numbers=len(set(regs)),duplicate_registration_numbers=len(regs)-len(set(regs)))
  state['complete_window']=len(allrows)==state['expected_total'] and len(set(regs))==len(regs)
  write_json(a.output/'holdings.json',allrows)
  write_json(cp,state);print(json.dumps({k:v for k,v in state.items() if k!='pages'}),flush=True)
 except Exception as e:
  state['stop']={'page':page,'error':type(e).__name__,'message':str(e)[:150] if isinstance(e,ValueError) else 'network/request failure (URLs omitted)','time':datetime.now(timezone.utc).isoformat()}
  write_json(a.output/'holdings.json',allrows)
  write_json(cp,state)
  raise
 finally:
  if client:client.close()
if __name__=='__main__':main()
