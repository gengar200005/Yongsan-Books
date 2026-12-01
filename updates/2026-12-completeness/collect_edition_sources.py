"""Resolve only a bounded ISBN candidate queue; OL is discovery, LOC MARC is evidence."""
import argparse,csv,hashlib,json,time,urllib.request,urllib.error
from pathlib import Path
from datetime import datetime,timezone

def retrieve(url,path,delay=1.1):
    if path.exists():return path.read_bytes()
    request=urllib.request.Request(url,headers={'User-Agent':'Yongsan-Books-catalog-research/1.0 (https://github.com/gengar200005/Yongsan-Books)'})
    try:
        with urllib.request.urlopen(request,timeout=30) as response:data=response.read()
    except urllib.error.HTTPError as exc:
        # Do not retry a service's denial/rate limit.
        if exc.code in (401,403,429): raise RuntimeError(f'STOP HTTP {exc.code}: {urllib.parse.urlsplit(url).hostname}') from exc
        raise
    finally:time.sleep(delay)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.part');temp.write_bytes(data);temp.replace(path)
    return data

def collect(candidates,cache):
    isbns=sorted({row['isbn'] for row in candidates})
    records={}; manifest=[]
    for start in range(0,len(isbns),20):
        batch=isbns[start:start+20]
        key=hashlib.sha256(','.join(batch).encode()).hexdigest()[:16]
        url='https://openlibrary.org/api/books?bibkeys='+','.join('ISBN:'+x for x in batch)+'&jscmd=details&format=json'
        path=cache/'discovery'/f'{key}.json'
        data=retrieve(url,path); records.update(json.loads(data)); manifest.append({'url':url,'path':str(path.relative_to(cache)),'sha256':hashlib.sha256(data).hexdigest(),'role':'discovery_only'})
        print('discovery',start+len(batch),'/',len(isbns),flush=True)
    lccns=sorted({v for rec in records.values() for v in rec.get('details',{}).get('lccn',[]) if str(v).isdigit()})
    errors=[]
    for i,lccn in enumerate(lccns):
        url=f'https://lccn.loc.gov/{lccn}/marcxml';path=cache/'loc'/f'{lccn}.xml'
        try:
            data=retrieve(url,path)
            if b'<record' not in data or b'MARC21/slim' not in data:raise ValueError('not MARCXML')
            manifest.append({'url':url,'path':str(path.relative_to(cache)),'sha256':hashlib.sha256(data).hexdigest(),'role':'primary_edition_evidence'})
        except RuntimeError:raise
        except Exception as exc:errors.append({'lccn':lccn,'error':type(exc).__name__+': '+str(exc)})
        (cache/'manifest.json').write_text(json.dumps({'candidate_isbns':len(isbns),'lccns':len(lccns),'files':manifest,'errors':errors},ensure_ascii=False,indent=2)+'\n')
        print('LOC',i+1,'/',len(lccns),flush=True)
    (cache/'discovered-editions.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    (cache/'manifest.json').write_text(json.dumps({'candidate_isbns':len(isbns),'lccns':len(lccns),'files':manifest,'errors':errors},ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--candidates',type=Path,required=True);parser.add_argument('--cache',type=Path,required=True);args=parser.parse_args()
    collect(json.loads(args.candidates.read_text()),args.cache)
