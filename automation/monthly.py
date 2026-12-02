"""Prepare monthly review files from official sources without merging or deploying."""
import argparse,gzip,json,shutil,sqlite3,subprocess,sys,zipfile
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from naru_sources import discover
from run_incremental import build
from collect_dongbingo import main as collect
from collect_municipal_marc import collect as collect_marc
ROOT=Path(__file__).resolve().parents[1]

def archive(work):
 path=work/'sources.zip'
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  for folder in ('naru','dongbingo','marc'):
   if (work/folder).exists():
    for file in sorted((work/folder).rglob('*')):
     if file.is_file():z.write(file,file.relative_to(work))
 return path

def run(work):
 now=datetime.now(ZoneInfo('Asia/Seoul'))
 day=now.strftime('%Y-%m-%d-%H%M%S')
 work.mkdir(parents=True,exist_ok=True)
 previous=ROOT/'automation/latest-source-manifest.json'
 if not previous.exists():previous=ROOT/'updates/2026-12/source-manifest.json'
 result=discover(json.loads((ROOT/'automation/institutions.json').read_bytes()),json.loads(previous.read_bytes()),work/'naru',True)
 if not result['complete']:raise ValueError('Source registry needs review; no catalog changes prepared')
 collect(['--output',str(work/'dongbingo')])
 marc=work/'marc'
 marc_summary=collect_marc(work/'dongbingo/holdings.json',ROOT/'books.json',marc,limit=250)
 if marc_summary['failures']:
  print('MARC availability or format changed. Keeping only explicitly verified evidence.')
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
 out=work/'proposal';summary=build(database,manifest,ROOT/'books.json',out,work/'dongbingo',marc/'edition-evidence.csv')
 dest=ROOT/'updates/runs'/day;dest.mkdir(parents=True,exist_ok=True)
 for name in ('addition-evidence.json','holdings-patch.json','validation-report.json','priority-decisions.csv','integrity-report.json','holdings-status-summary.json','ar-lexile-queue.json','ar-lexile-summary.json','source-manifest.json','holdings-status.csv.gz'):
  shutil.copyfile(out/name,dest/name)
 shutil.copyfile(work/'naru/discovery.json',dest/'discovery.json')
 shutil.copyfile(work/'dongbingo/checkpoint.json',dest/'dongbingo-checkpoint.json')
 shutil.copyfile(marc/'summary.json',dest/'municipal-marc-summary.json')
 shutil.copyfile(out/'books.json',ROOT/'books.json')
 if (work/'naru/manifest.json').exists():shutil.copyfile(work/'naru/manifest.json',ROOT/'automation/latest-source-manifest.json')
 (work/'SUMMARY.md').write_text('# 월간 공식 장서 검토\n\n'+json.dumps(summary,ensure_ascii=False,indent=2)+'\n\n기존 책·소장·AR 값 삭제/변경 없음. 신규 읽기 수준은 별도 확인 대기. 동빙고는 최근 3개월 검색 범위이며 전체 장서 완전성을 주장하지 않음.\n',encoding='utf-8')
 (work/'run.json').write_text(json.dumps({'day':day,'report_path':str(dest.relative_to(ROOT)),**summary},ensure_ascii=False,indent=2)+'\n')
 return summary
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--archive-only',action='store_true');a=p.parse_args()
 try:
  if not a.archive_only:print(json.dumps(run(a.work),ensure_ascii=False))
 finally:
  if a.work.exists():print('Saved source checkpoint:',archive(a.work))
