"""Rebuild the frozen December release and this additive release using one source cache."""
import argparse,csv,gzip,hashlib,json,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'updates/2026-12'))
import rebuild as frozen
from run_incremental import build
from collect_dongbingo import main as collect
RELEASE=ROOT/'updates/2026-12-completeness'
BASE='50d8c95941a3dcb10e5669e5ebbe40eac5b4ce12'

def verify(work,source_zip=None):
 baseline=work/'baseline.json';baseline.write_bytes(subprocess.check_output(['git','show',BASE+':books.json'],cwd=ROOT))
 old=work/'frozen';old.mkdir()
 args=argparse.Namespace(manifest=ROOT/'updates/2026-12/source-manifest.json',source_zip=source_zip,source_dir=None,baseline=None,catalog=baseline,output=None)
 frozen.rebuild(args,old)
 capture=work/'dongbingo';capture.mkdir()
 archive=RELEASE/'dongbingo-source.zip'
 expected=json.loads((RELEASE/'source-archive.json').read_bytes())
 if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected['dongbingo_archive_sha256']:raise ValueError('Municipal archive hash mismatch')
 with zipfile.ZipFile(archive) as z:
  if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('Duplicate archive entries')
  for member in z.infolist():
   if not re.fullmatch(r'(?:raw/\d{4}\.html\.gz|checkpoint\.json)',member.filename) or member.file_size>1_000_000:raise ValueError('Unexpected archive member')
   dest=capture/member.filename;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(member))
 collect(['--output',str(capture),'--offline','--expected-total','6493'])
 if hashlib.sha256((capture/'holdings.json').read_bytes()).hexdigest()!=expected['municipal_holdings_sha256']:raise ValueError('Municipal extraction differs')
 sys.path.insert(0,str(RELEASE))
 from extract_loc_evidence import extract
 loc=work/'loc';extract(RELEASE/'cache',RELEASE/'edition-targets.json',loc)
 with (loc/'loc-evidence.csv').open(encoding='utf-8-sig',newline='') as a,(RELEASE/'loc-evidence.csv').open(encoding='utf-8-sig',newline='') as b:
  if list(csv.DictReader(a))!=list(csv.DictReader(b)):raise ValueError('LOC evidence differs from hashed primary MARC')
 result=build(old/'inventory.sqlite',ROOT/'updates/2026-12/source-manifest.json',baseline,work/'proposal',capture)
 for filename in ('holdings-patch.json','integrity-report.json','addition-evidence.json'):
  if json.loads((work/'proposal'/filename).read_bytes())!=json.loads((RELEASE/filename).read_bytes()):raise ValueError('Rebuilt proposal differs: '+filename)
 # This release is pinned. Later monthly proposals can add on top without altering it.
 expected_books=frozen.merge(baseline.read_bytes(),json.loads((RELEASE/'holdings-patch.json').read_bytes()))
 if json.loads(expected_books)!=json.loads((work/'proposal/books.json').read_bytes()):raise ValueError('Rebuilt release catalog differs')
 print('Frozen and incremental release rebuilt from hashed inputs:',json.dumps(result,ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source-zip',type=Path);a=p.parse_args()
 with tempfile.TemporaryDirectory(prefix='yongsan-completeness-') as d:verify(Path(d),a.source_zip)
