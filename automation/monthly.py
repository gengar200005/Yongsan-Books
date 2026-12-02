"""Prepare monthly review files from official sources without merging or deploying."""
import argparse,json,re,shutil,sqlite3,subprocess,sys,zipfile
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path, PurePosixPath
from naru_sources import discover
from ar_incremental import monthly_review
from run_incremental import build
from collect_dongbingo import main as collect
from collect_municipal_marc import collect as collect_marc
from municipal_links import update as update_municipal_links
ROOT=Path(__file__).resolve().parents[1]

def archive(work):
 path=work/'sources.zip'
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  for folder in ('naru','dongbingo','marc'):
   if (work/folder).exists():
    for file in sorted((work/folder).rglob('*')):
     if file.is_file():z.write(file,file.relative_to(work))
 return path

def capture_metadata(checkpoint):
 with zipfile.ZipFile(checkpoint) as sources:
  try:return json.loads(sources.read('dongbingo/checkpoint.json'))
  except KeyError:return {}

def restore(work, checkpoint, now, restore_pages=True):
 with zipfile.ZipFile(checkpoint) as sources:
  saved=capture_metadata(checkpoint) if restore_pages else {}
  started=saved.get('started_at')
  same_day=restore_pages and started and datetime.fromisoformat(started).astimezone(now.tzinfo).date()==now.date()
  for member in sources.infolist():
   path=PurePosixPath(member.filename)
   if member.is_dir() or '..' in path.parts or member.file_size>20_000_000:
    continue
   if path.parts[:2]==('marc','raw') and len(path.parts)==3 and path.name.endswith('.xml.gz'):
    pass
   elif path.parts==('marc','manifest.json'):
    pass
   elif same_day and (path.parts==('dongbingo','checkpoint.json') or (path.parts[:2]==('dongbingo','raw') and len(path.parts)==3 and path.name.endswith('.html.gz'))):
    pass
   else:
    continue
   target=work.joinpath(*path.parts)
   target.parent.mkdir(parents=True,exist_ok=True)
   with sources.open(member) as source, target.open('wb') as output:
    shutil.copyfileobj(source,output)

def run(work,checkpoints=(),marc_limit=250):
 now=datetime.now(ZoneInfo('Asia/Seoul'))
 day=now.strftime('%Y-%m-%d-%H%M%S')
 work.mkdir(parents=True,exist_ok=True)
 # Prefer the most complete capture when today's retry has the same search scope.
 page_checkpoint=checkpoints[-1] if checkpoints else None
 if len(checkpoints)>1:
  previous_capture,latest_capture=(capture_metadata(path) for path in checkpoints[-2:])
  scope=('institution','scope','window_start','expected_total')
  if (latest_capture.get('started_at','')[:10]==previous_capture.get('started_at','')[:10]
      and previous_capture.get('complete_window') and not latest_capture.get('complete_window')
      and all(previous_capture.get(field)==latest_capture.get(field) for field in scope)):
   page_checkpoint=checkpoints[-2]
 for checkpoint in checkpoints:
  restore(work,checkpoint,now,restore_pages=checkpoint==page_checkpoint)
 previous=ROOT/'automation/latest-source-manifest.json'
 if not previous.exists():previous=ROOT/'updates/2026-12/source-manifest.json'
 result=discover(json.loads((ROOT/'automation/institutions.json').read_bytes()),json.loads(previous.read_bytes()),work/'naru',True)
 if not result['complete']:raise ValueError('Source registry needs review; no catalog changes prepared')
 collect(['--output',str(work/'dongbingo')])
 marc=work/'marc'
 marc_summary=collect_marc(work/'dongbingo/holdings.json',ROOT/'books.json',marc,limit=marc_limit,include_unlinked=True)
 if marc_summary['failures']:
  raise ValueError('MARC collection stopped; the saved checkpoint can be resumed')
 manifest=work/'naru/manifest.json';database=work/'source-inventory.sqlite'
 if manifest.exists():
  subprocess.run([sys.executable,str(ROOT/'updates/2026-12/inventory.py'),'--source',str(work/'naru'),'--manifest',str(manifest),'--database',str(database)],check=True)
 else:
  # No repeated CSV downloads. Reconcile only the newly observed municipal window.
  manifest=work/'unchanged-naru-scope.json';manifest.write_text(json.dumps({'source':'No new Naru monthly snapshots','files':[],'file_count':0,'total_rows_excluding_headers':0}))
  with sqlite3.connect(database) as db:
   db.execute('CREATE TABLE configuration (key TEXT PRIMARY KEY,value TEXT)')
   db.executemany('INSERT INTO configuration VALUES (?,?)',[('expected_sources','0'),('expected_rows','0')])
   db.execute('CREATE TABLE sources (code TEXT PRIMARY KEY,metadata TEXT)')
   db.execute('CREATE TABLE holdings (isbn TEXT,code TEXT,line INTEGER,title TEXT,author TEXT,publisher TEXT,year TEXT,volume TEXT,subject TEXT,flag TEXT)')
 out=work/'proposal';summary=build(database,manifest,ROOT/'books.json',out,work/'dongbingo',marc/'edition-evidence.csv',monthly=True)
 dest=ROOT/'updates/runs'/day;dest.mkdir(parents=True,exist_ok=True)
 for name in ('addition-evidence.json','holdings-patch.json','validation-report.json','priority-decisions.csv','integrity-report.json','holdings-status-summary.json','ar-lexile-queue.json','ar-lexile-summary.json','source-manifest.json','holdings-status.csv.gz'):
  shutil.copyfile(out/name,dest/name)
 summary['reading_levels'] = monthly_review(
  out/'books.json', out/'holdings-patch.json', ROOT/'reading-levels.json', dest,
 )
 shutil.copyfile(work/'naru/discovery.json',dest/'discovery.json')
 shutil.copyfile(work/'dongbingo/checkpoint.json',dest/'dongbingo-checkpoint.json')
 shutil.copyfile(marc/'summary.json',dest/'municipal-marc-summary.json')
 update_municipal_links(ROOT/'municipal-links.json',json.loads((out/'books.json').read_bytes()),
   json.loads((work/'dongbingo/holdings.json').read_bytes()),json.loads((out/'addition-evidence.json').read_bytes()))
 if (out/'books.json').read_bytes()!=(ROOT/'books.json').read_bytes():
  shutil.copyfile(out/'books.json',ROOT/'books.json')
  script=ROOT/'catalog.js'
  script.write_text(re.sub(r"release: '[^']+'", f"release: '{day}'",script.read_text(encoding='utf-8'),count=1),encoding='utf-8')
  index=ROOT/'index.html'
  index.write_text(re.sub(r'catalog\.js\?v=[^"]+', f'catalog.js?v={day}',index.read_text(encoding='utf-8'),count=1),encoding='utf-8')
 latest=work/'naru/latest-source-manifest.json'
 if latest.exists():shutil.copyfile(latest,ROOT/'automation/latest-source-manifest.json')
 dong_notice=('동빙고가 정보나루 참여 목록에서 발견됐습니다. 공식 API 기관 코드와 소장 및 대출 응답을 검증한 뒤 Worker 연동을 검토합니다.\n\n'
  if result['dongbingo_in_participation_list'] else '')
 (work/'SUMMARY.md').write_text('# 월간 공식 장서 검토\n\n'+dong_notice+json.dumps(summary,ensure_ascii=False,indent=2)+'\n\n신규 ISBN은 읽기 수준 캐시와 대조했습니다. 미확인 값은 reading-level-review.json에 남겼습니다. 동빙고 소장 검토 범위는 최근 3개월 구립 검색입니다.\n',encoding='utf-8')
 (work/'run.json').write_text(json.dumps({'day':day,'report_path':str(dest.relative_to(ROOT)),**summary},ensure_ascii=False,indent=2)+'\n')
 return summary
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--resume-zip',type=Path,action='append',default=[]);p.add_argument('--marc-limit',type=int,default=250);p.add_argument('--archive-only',action='store_true');a=p.parse_args()
 if not 0<=a.marc_limit<=250:p.error('--marc-limit must be between 0 and 250')
 try:
  if not a.archive_only:print(json.dumps(run(a.work,a.resume_zip,a.marc_limit),ensure_ascii=False))
 finally:
  if a.work.exists():print('Saved source checkpoint:',archive(a.work))
