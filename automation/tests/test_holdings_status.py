import csv
import json
from pathlib import Path
import tempfile
import unittest
from holdings_status import generate,isbn13

class StatusTests(unittest.TestCase):
    def fixture(self, root):
        books=[{'isbn':'9780316058438','t':'Example','a':'Author','lb':['A'],'arE':True,'ar':5.6,'lx':900}, {'isbn':'9000000126902','t':'Legacy','a':'Author','lb':['A'],'arE':False,'ar':0}]
        for name,obj in [('books.json',books),('previous.json',books),('manifest.json',{'files':[{'library_name':'A','data_month':'2026-11','published_date':'2026-12-01','sha256':'snapshot','source_url':'https://example.org/catalog'}]})]:
            (root/name).write_text(json.dumps(obj))
        (root/'decisions.csv').write_text('institution,isbn,status,reason,source_file,source_line\n')
        return [root/x for x in ['books.json','previous.json','manifest.json','decisions.csv','output']]
    def test_missing_and_invalid_are_not_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            paths=self.fixture(Path(d)); result=generate(*paths)
            self.assertEqual(result['totals'],{'recheck':2})
            self.assertEqual(result['institutions']['A']['reasons'],{'isbn_absent_from_snapshot':1,'invalid_legacy_isbn':1})
            self.assertEqual(result['preservation']['removed_previous_holdings'],0)
    def test_only_accepted_decision_confirms(self):
        with tempfile.TemporaryDirectory() as d:
            paths=self.fixture(Path(d));paths[3].write_text('institution,isbn,status,reason,source_file,source_line\nA,9780316058438,maintained,existing_english_edition_identity,sources/a.csv,2\n')
            self.assertEqual(generate(*paths)['totals'],{'confirmed':1,'recheck':1})
    def test_protected_ar_change_fails(self):
        with tempfile.TemporaryDirectory() as d:
            paths=self.fixture(Path(d)); books=json.loads(paths[0].read_text());books[0]['ar']=9;paths[0].write_text(json.dumps(books))
            with self.assertRaisesRegex(ValueError,'Previous catalog'):generate(*paths)
    def test_ended_requires_review_and_fresh_dated_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);paths=self.fixture(root);end=root/'ended.csv'
            header='institution,isbn,reviewed,observed_on,detail,source_url\n'
            end.write_text(header+'A,9780316058438,false,2026-12-02,withdrawn,https://example.org/notice\n')
            with self.assertRaises(ValueError):generate(*paths,ended_evidence=end)
            end.write_text(header+'A,9780316058438,true,2026-11-01,withdrawn,https://example.org/notice\n')
            with self.assertRaises(ValueError):generate(*paths,ended_evidence=end)
            end.write_text(header+'A,9780316058438,true,2026-12-02,withdrawn,https://example.org/notice\n')
            self.assertEqual(generate(*paths,ended_evidence=end)['totals'],{'ended':1,'recheck':1})
    def test_isbn10_normalization_and_invalid(self):
        self.assertEqual(isbn13('0316058432'),'9780316058438')
        self.assertEqual(isbn13('0-06-050918-X'),'9780060509187')
        self.assertIsNone(isbn13('9000000126902'))

if __name__=='__main__':unittest.main()
