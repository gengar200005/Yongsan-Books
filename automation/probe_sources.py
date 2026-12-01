"""Inspect public official result markup from the cloud runner; no credentials logged."""
import http.cookiejar
import re
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPCookieProcessor
from html.parser import HTMLParser
class Inputs(HTMLParser):
 def __init__(self):super().__init__();self.inputs={}
 def handle_starttag(self,t,a):
  a=dict(a)
  if t=='input' and a.get('name'):self.inputs[a['name']]=a.get('value','')
client=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
for path in ('libDataL','openDataL'):
 try:
  base='https://www.data4library.kr/'+path
  html=client.open(base,timeout=30).read().decode('utf-8')
  p=Inputs();p.feed(html)
  m=re.search(r'function detailView[\s\S]{0,600}',html)
  if m: print('DETAIL_FUNCTION',path,m.group(0))
  params={'region':'11','dtl_region':'11030','libType':'','srchLib':'','srchText':'','pageNo':'1','pageSize':'20'}
  if '_csrf' in p.inputs:params['_csrf']=p.inputs['_csrf']
  r=client.open(Request(base+'/search',data=urlencode(params).encode(),headers={'Referer':base}),timeout=30)
  body=r.read().decode('utf-8')
  body=re.sub(r'<input[^>]*>', '',body,flags=re.I)
  print('RESULT',path,'bytes',len(body))
 except Exception as e:print('BLOCKED',path,type(e).__name__)

try:
 params['libcode']='26302'
 r=client.open(Request('https://www.data4library.kr/openDataV',data=urlencode(params).encode(),headers={'Referer':'https://www.data4library.kr/openDataL'}),timeout=30)
 body=re.sub(r'<input[^>]*>', '',r.read().decode('utf-8'),flags=re.I)
 print('DETAIL_SAMPLE',body[:50000])
except Exception as e:print('DETAIL_BLOCKED',type(e).__name__)
