import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from naru_sources import parse_listing,parse_downloads
class PublicSourceTests(unittest.TestCase):
 def test_complete_listing_preserves_detail_namespace(self):
  raw='''<p class="page_num_t"><strong>1</strong></p><div class="list_col"><a class="l_c_tit" onclick="detailView('26302');">청파어린이영어도서관</a></div><div class="paginate_complex"><a data-page="1"></a></div>'''
  total,last,rows=parse_listing(raw);self.assertEqual((total,last),(1,1));self.assertEqual(rows[0]['web_detail_id'],'26302');self.assertNotIn('library_code',rows[0])
 def test_only_public_exact_institution_downloads(self):
  raw='''<div class="list_col"><a class="l_c_tit">청파어린이영어도서관 장서 대출목록 (2026년 11월)</a><li>데이터 제공일 2026-12-01</li><a class="download_link text_type" data-addAuthYn="N" data-url="/comn/fileDownload?cn=395835"></a></div>'''
  self.assertEqual(parse_downloads(raw,'청파어린이영어도서관')[0]['data_month'],'2026-11')
  for changed in (raw.replace('data-addAuthYn="N"','data-addAuthYn="Y"'),raw.replace('청파어린이영어도서관','다른도서관')):
   with self.assertRaises(ValueError):parse_downloads(changed,'청파어린이영어도서관')
if __name__=='__main__':unittest.main()
