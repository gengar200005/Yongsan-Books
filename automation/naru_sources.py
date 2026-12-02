"""Discover official public CSVs via the site's observed POST forms.
No API key, sign-in, access-control bypass, or secret logging is used.
"""
import argparse,csv,gzip,hashlib,http.cookiejar,json,re,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urljoin
from urllib.request import Request,build_opener,HTTPCookieProcessor
from bs4 import BeautifulSoup
BASE='https://www.data4library.kr'

def soup(raw):return BeautifulSoup(raw,'html.parser')
def name_key(s):return re.sub(r'\s+','',s)
def parse_listing(raw):
 s=soup(raw);count=s.select_one('.page_num_t strong')
 if not count:raise ValueError('Official result count missing')
 entries=[]
 for box in s.select('.list_col'):
  a=box.select_one('a.l_c_tit[onclick]')
  if not a:continue
  m=re.fullmatch(r"detailView\('(\d+)'\);?",a.get('onclick',''))
  if not m:raise ValueError('Unknown official detail link')
  name=re.sub(r'\s*장서/대출\s*데이터\s*$','',a.get_text(' ',strip=True))
  name=re.sub(r'\s*데이터\s*$','',name)
  entries.append({'name':name,'web_detail_id':m.group(1),'public':not bool(box.select_one('.l_c_h_t'))})
 pages=[int(a['data-page']) for a in s.select('.paginate_complex [data-page]')]
 return int(count.get_text().replace(',','')),max(pages or [1]),entries

def parse_downloads(raw,expected_name):
 result=[]
 for box in soup(raw).select('.list_col'):
  title=box.select_one('a.l_c_tit');link=box.select_one('a.download_link.text_type')
  if not title or not link:continue
  title=title.get_text(' ',strip=True)
  m=re.fullmatch(r'(.+?)\s+장서 대출목록\s+\((\d{4})년\s+(\d{1,2})월\)',title)
  if not m or name_key(m.group(1))!=name_key(expected_name):continue
  if link.get('data-addauthyn')!='N':continue
  url=link.get('data-url','')
  if not re.fullmatch(r'/comn/fileDownload\?cn=\d+',url):raise ValueError('Unknown download URL')
  dates=re.findall(r'\d{4}-\d{2}-\d{2}',box.get_text(' ',strip=True))
  if len(dates)!=1:raise ValueError('Ambiguous publication date')
  result.append({'data_month':f'{m[2]}-{int(m[3]):02d}','published_date':dates[0],'source_url':BASE+url,'source_original_filename':title+'.csv'})
 if not result:raise ValueError('No public monthly CSV in official listing')
 return sorted(result,key=lambda x:(x['data_month'],x['published_date']),reverse=True)

class OfficialClient:
 def __init__(self):self.client=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()));self.tokens={}
 def get(self,path,data=None):
  time.sleep(0.7)
  req=Request(BASE+path,data=urlencode(data).encode() if data is not None else None,headers={'User-Agent':'Yongsan-Books monthly public catalog verification','Referer':BASE+'/openDataL'})
  with self.client.open(req,timeout=45) as r:
   if not r.geturl().startswith(BASE+'/'):raise ValueError('Unexpected redirect')
   return r.read(3_000_000)
 def form(self,path):
  doc=soup(self.get(path));t=doc.select_one('input[name=_csrf]');self.tokens[path]=t.get('value') if t else None
 def post(self,path,form,**values):
  if form not in self.tokens:self.form(form)
  if self.tokens[form]:values['_csrf']=self.tokens[form]
  return self.get(path,values)
 def listing(self,path):
  results=[];seen=set();expected=None;page=1
  while True:
   raw=self.post(path+'/search',path,region='11',dtl_region='11030',libType='',srchLib='',srchText='',pageNo=page,pageSize=20)
   total,last,entries=parse_listing(raw)
   if expected is not None and total!=expected:raise ValueError('Official listing changed while paging')
   expected=total
   for e in entries:
    if e['web_detail_id'] in seen:raise ValueError('Repeated institution page')
    seen.add(e['web_detail_id']);results.append(e)
   if len(results)==total:break
   if page>=last or page>=100:raise ValueError('Incomplete institution pagination')
   page+=1
  return results

 def download(self,url,path):
  if not re.fullmatch(re.escape(BASE)+r'/comn/fileDownload\?cn=\d+',url):raise ValueError('Unapproved source host')
  tmp=path.with_suffix('.part');digest=hashlib.sha256();size=0
  try:
   with self.client.open(url,timeout=90) as r,tmp.open('wb') as f:
    if not r.geturl().startswith(BASE+'/'):raise ValueError('Unexpected download redirect')
    while chunk:=r.read(1024*1024):
     size+=len(chunk)
     if size>250_000_000:raise ValueError('CSV exceeded size limit')
     digest.update(chunk);f.write(chunk)
   with tmp.open(encoding='utf-8-sig',newline='') as f:
    reader=csv.reader(f,strict=True);header=next(reader);count=0
    required={'번호','도서명','저자','출판사','발행년도','ISBN','세트 ISBN','권','도서권수','주제분류번호'}
    if not required.issubset(header):raise ValueError('Official CSV schema changed')
    for count,row in enumerate(reader,1):
     if len(row)!=len(header) or row[0]!=str(count):raise ValueError('Incomplete or malformed source sequence')
   if not count:raise ValueError('Empty source')
   tmp.replace(path)
   return {'bytes':size,'sha256':digest.hexdigest(),'header':header,'row_count_excluding_header':count,'encoding':'UTF-8 with BOM','language_field_present':False,'marc_field_present':False,'sequential_row_numbers_verified':True}
  finally:tmp.unlink(missing_ok=True)

def discover(registry,previous,output,download=False):
 output.mkdir(parents=True,exist_ok=True);c=OfficialClient();participants=c.listing('/libDataL');available=c.listing('/openDataL')
 known={name_key(x['name']):x for x in registry['institutions']}
 watched=name_key(registry.get('dongbingo',{}).get('name',''))
 old={x['library_code']:x for x in previous['files']}
 listings=[];unknown=[]
 for entry in available:
  if not entry['public']:continue
  inst=known.get(name_key(entry['name']))
  if not inst:unknown.append(entry);continue
  raw=c.post('/openDataV','/openDataL',libcode=entry['web_detail_id'],pageNo=1,region='11',dtl_region='11030')
  latest=parse_downloads(raw,entry['name'])[0]
  listings.append({**latest,'library_name':inst['name'],'library_code':inst['data4library_code'],'web_detail_id':entry['web_detail_id'],'source_page':BASE+'/openDataV?libcode='+entry['web_detail_id']})
 missing=sorted(set(old)-{x['library_code'] for x in listings})
 changed={x['library_code'] for x in listings if x['library_code'] not in old or x['source_url']!=old[x['library_code']]['source_url']}
 unexpected=[entry for entry in unknown if name_key(entry['name'])!=watched]
 report={'observed_at':datetime.now(timezone.utc).isoformat(),'participants':participants,'available':available,'latest':listings,'new_institutions_needing_code_review':unknown,'missing_known_institutions':missing,'changed_source_codes':sorted(changed),'dongbingo_in_participation_list':any(name_key(x['name'])==watched for x in participants),'downloaded_files':0,'complete':not missing and not unexpected}
 (output/'discovery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 if download and changed and report['complete']:
  source=output/'sources';source.mkdir(exist_ok=True)
  files=[]
  for spec in listings:
   if spec['library_code'] not in changed:continue
   path=source/f"{spec['library_code']}_{spec['data_month']}.csv"
   facts=c.download(spec['source_url'],path)
   # Large source shrinkage is a review gate, never an instruction to delete books.
   prior=old.get(spec['library_code'])
   if prior and facts['row_count_excluding_header']<prior['row_count_excluding_header']*.8:
    raise ValueError('Source shrank by more than 20%; review scope before reconciliation')
   files.append({**spec,**facts,'archive_path':'sources/'+path.name})
  manifest={'source':'도서관 정보나루 공개 장서 대출목록','file_count':len(files),'total_rows_excluding_headers':sum(x['row_count_excluding_header'] for x in files),'files':files}
  (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
  current={**old,**{item['library_code']:item for item in files}}
  manifest['files']=[current[code] for code in sorted(current)]
  manifest['file_count']=len(current)
  manifest['total_rows_excluding_headers']=sum(item['row_count_excluding_header'] for item in current.values())
  (output/'latest-source-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
  report['downloaded_files']=len(files);(output/'discovery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--registry',type=Path,default=Path('automation/institutions.json'));p.add_argument('--previous',type=Path,default=Path('updates/2026-12/source-manifest.json'));p.add_argument('--output',type=Path,required=True);p.add_argument('--download',action='store_true');a=p.parse_args()
 r=discover(json.loads(a.registry.read_bytes()),json.loads(a.previous.read_bytes()),a.output,a.download)
 print(json.dumps({k:v for k,v in r.items() if k not in ('participants','available','latest')},ensure_ascii=False))
