"""Build a reviewable additive proposal; never write the production catalog."""
import argparse,csv,gzip,json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'updates/2026-12-completeness'))
import reconcile_incremental as rules
from catalog_guard import validate
from holdings_status import generate
from ar_incremental import build as ar_queue
from dongbingo_inventory import augment
sys.path.insert(0,str(ROOT/'updates/2026-12'))
from apply_update import merge
from rebuild import EVIDENCE

def build(database,manifest,books,output,dongbingo=None):
 output.mkdir(parents=True,exist_ok=True)
 db=output/'inventory.sqlite'
 if db.exists():raise ValueError('Use a fresh proposal directory')
 with sqlite3.connect(database) as src,sqlite3.connect(db) as dst:src.backup(dst)
 m=json.loads(manifest.read_bytes())
 if dongbingo:m=augment(db,dongbingo/'holdings.json',dongbingo/'checkpoint.json',manifest)
 manifest_out=output/'source-manifest.json';manifest_out.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
 specs={s['library_name']:s for s in m['files']}
 rules.install()
 rules.legacy.reconcile(db,books,[*EVIDENCE,ROOT/'updates/2026-12-completeness/loc-evidence.csv'],ROOT/'updates/2026-12/prior-priority-candidates.csv',output,output/'review')
 patch=json.loads((output/'holdings-patch.json').read_bytes());after=merge(books.read_bytes(),patch)
 (output/'books.json').write_bytes(after)
 proofs=[]
 with (output/'review/institution-decisions.csv').open(encoding='utf-8-sig',newline='') as f:
  for row in csv.DictReader(f):
   if row['status'] not in ('added_new','added_existing'):continue
   spec=specs[row['institution']]
   proofs.append({'isbn':row['isbn'],'institution':row['institution'],'status':'verified','language':'eng','reason':row['reason'],
      'source_url':row['source_url'] or spec['source_url'],'source_detail':row['source_detail'] or 'Exact existing English edition matched official holding; '+row['reason'],
      'holding_source_url':spec['source_url'],'holding_source_sha256':spec['sha256'],'source_file':row['source_file'],'source_line':row['source_line']})
 (output/'addition-evidence.json').write_text(json.dumps(proofs,ensure_ascii=False,indent=2)+'\n')
 result=validate(json.loads(books.read_bytes()),json.loads(after),proofs)
 (output/'integrity-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 generate(output/'books.json',books,manifest_out,output/'review/institution-decisions.csv',output)
 ar_queue(books,output/'holdings-patch.json',output)
 for filename in ('holdings-status.csv','review/institution-decisions.csv'):
  p=output/filename
  with p.open('rb') as src,gzip.GzipFile(filename='',mode='wb',fileobj=(output/(p.name+'.gz')).open('wb'),mtime=0) as dst:
   while chunk:=src.read(1024*1024):dst.write(chunk)
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('database','manifest','books','output'):p.add_argument('--'+key,type=Path,required=True)
 p.add_argument('--dongbingo',type=Path);a=p.parse_args();print(json.dumps(build(a.database,a.manifest,a.books,a.output,a.dongbingo),ensure_ascii=False))
