"""Inspect public official collection endpoints from the cloud runner."""
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

for path in ('libDataL','openDataL'):
    url='https://www.data4library.kr/'+path
    try:
        with urlopen(Request(url,headers={'User-Agent':'Yongsan-Books monthly source verification'}),timeout=30) as r:
            html=r.read(2_000_000).decode('utf-8')
        print('PAGE',url,'BYTES',len(html))
        # Print only public endpoint logic; no cookies or request headers.
        for script in re.findall(r'<script\b[^>]*>([\s\S]*?)</script>',html,re.I):
            if any(k in script for k in ('ajax','fetch(','fileDownload','axios')):
                print(script[:50000])
        for src in re.findall(r'<script\b[^>]*src=["\']([^"\']+)',html,re.I):
            u=urljoin(url,src)
            if urlsplit(u).hostname not in ('data4library.kr','www.data4library.kr'):
                continue
            print('SCRIPT_SRC',u)
            if any(k in src.lower() for k in ('libdata','opendata','common-data')):
                with urlopen(u,timeout=30) as r: print('SCRIPT',u,r.read(100000).decode('utf-8'))
    except Exception as e:
        print('BLOCKED',path,type(e).__name__)
