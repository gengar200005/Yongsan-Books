"""Catalog regression at desktop and mobile widths, with isolated loan transport tests."""
import argparse,json,os,re
from reading_levels import state
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from playwright.sync_api import sync_playwright,expect

def check(browser,url,width,books,levels):
 page=browser.new_page(viewport={'width':width,'height':850},locale='ko-KR')
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 mode={'loan':'success'}
 def route(r):
  if 'yongsan-books-api.' in r.request.url:
   if mode['loan']=='failure':r.fulfill(status=503,body='unavailable')
   else:r.fulfill(json={'results':[{'name':'테스트도서관','loanAvailable':True}],'failedCount':0,'coverageComplete':True})
  elif urlsplit(r.request.url).netloc==urlsplit(url).netloc:r.continue_()
  else:r.abort()
 page.route('**/*',route)
 page.goto(url,wait_until='domcontentloaded')
 expect(page.locator('#totalCount')).to_have_text(f'{len(books):,}',timeout=45000)
 expect(page.locator('#arConfirmedCount')).to_have_text(f"{sum(state(b,levels,'ar')=='official' for b in books):,}")
 expect(page.locator('#libCount')).to_have_text(str(len({x for b in books for x in b['lb']})))
 assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
 search=page.locator('#searchInput');cards=page.locator('.book-card')
 search.fill('9780736430531')
 page.get_by_role('button',name='AR·흥미 수준 조건을 풀고 미확인 책까지 검색').click()
 expect(cards).to_have_count(1);expect(cards).to_contain_text('Mulan')
 cards.locator('.fav-btn').click();page.reload(wait_until='domcontentloaded')
 expect(page.locator('#totalCount')).to_have_text(f'{len(books):,}',timeout=45000)
 page.locator('#favHeaderBtn').click();expect(cards).to_have_count(1)
 expect(page.locator('#favBadge')).to_have_text('1');cards.click()
 expect(page.locator('#bookModal')).to_contain_text('청파어린이영어도서관')
 page.locator('#loanArea .modal-loan-btn').click();expect(page.locator('#loanArea')).to_contain_text('대출 가능')
 page.locator('.modal-close-btn').first.click();cards.click();mode['loan']='failure'
 page.locator('#loanArea .modal-loan-btn').click();expect(page.locator('#loanArea')).to_contain_text('실패')
 page.locator('#loanArea').get_by_role('button',name='다시 조회').click();expect(page.locator('#loanArea')).to_contain_text('실패')
 page.locator('.modal-close-btn').first.click();page.locator('.brand').click()
 search.fill('Fly Guy');expect(cards.first).to_be_visible()
 old=page.locator('#sortBtn').inner_text();page.locator('#sortBtn').click();expect(page.locator('#sortBtn')).not_to_have_text(old)
 page.locator('.brand').click()
 dong=[b for b in books if '동빙고 어린이 영어도서관' in b['lb']]
 sample=next((b for b in dong if b.get('arE') is False and not b.get('ar')),dong[0])
 search.fill(sample['isbn'])
 # Use the same exposed reset control when the default AR filter hides this edition.
 page.locator('#arStatusBar button').filter(has_text='전체').click()
 page.locator('#libBar button').filter(has_text='동빙고 어린이 영어도서관').click()
 expect(cards).to_have_count(1);cards.click()
 expect(page.locator('#bookModal')).to_contain_text('구립 자료검색')
 if any(b['isbn']=='9780007161942' for b in dong):
  page.locator('.modal-close-btn').first.click()
  search.fill('9780007161942')
  expect(cards).to_have_count(1);expect(cards.first).to_contain_text('What shall we do, blue kangaroo?');cards.click()
  expect(page.locator('#municipalBookLink')).to_have_attribute('href',re.compile(r'searchDetailView\.do\?.*recKey=114529425.*bookKey=114529427'))
 if not sample.get('ar'):expect(page.locator('#bookModal')).to_contain_text('AR 자료 없음')
 if any(b['isbn']=='9781442467385' for b in books):
  page.locator('.modal-close-btn').first.click()
  page.locator('.brand').click()
  search.fill('9781442467385')
  page.locator('#arStatusBar button').filter(has_text='전체').click()
  expect(cards).to_have_count(1)
  expect(cards.first).to_contain_text('AD330L')
  cards.first.click()
  expect(page.locator('#bookModal')).to_contain_text('Lexile 출판사 출처')
  expect(page.locator('#bookModal')).to_contain_text('Lexile · 공식 확인')
  page.locator('.modal-close-btn').first.click()
  page.locator('#lexileStatus').select_option('official')
  page.locator('#lexileRange').check()
  expect(cards).to_have_count(1)
  search.fill('9781398516434')
  expect(cards).to_have_count(0)
  page.locator('#lexileStatus').select_option('available')
  page.locator('#lexileRange').uncheck()
  expect(cards).to_have_count(1)
  expect(cards.first).to_contain_text('환산 538L')
  cards.first.click()
  expect(page.locator('#bookModal')).to_contain_text('Lexile · 기존 환산값')
  expect(page.locator('#bookModal')).to_contain_text('AR 기존 AI 추정')
 assert page.locator('link[rel=manifest]').get_attribute('href')=='./manifest.json'
 response=page.request.get(urljoin(url,'manifest.json'));assert response.ok
 manifest=response.json();assert manifest['display']=='standalone'
 for icon in manifest['icons']:assert page.request.get(urljoin(url,icon['src'])).ok
 assert not errors,errors
 page.close();print(f'Catalog, favorites persistence, Dongbingo, mock loan states and PWA metadata passed at {width}px',flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('--books',type=Path,required=True);a=p.parse_args();books=json.loads(a.books.read_bytes());levels=json.loads(a.books.with_name('reading-levels.json').read_bytes())
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CATALOG_CHROMIUM')) if os.environ.get('CATALOG_CHROMIUM') else pw.chromium.launch(channel='chrome')
  for width in (1280,360):check(browser,a.url,width,books,levels)
  browser.close()
