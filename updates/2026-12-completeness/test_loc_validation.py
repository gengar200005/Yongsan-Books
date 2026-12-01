import copy
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET
import reconcile_incremental as rules
rules.install()
sys.path.insert(0,str(rules.REPO/'updates/2026-12/marc'))
import extract_marc as marc

class MarcEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.record=ET.parse(Path(__file__).parent/'cache/loc/2002019062.xml').getroot()
        self.targets={'9780060001209':[{'title':'3 Little Firefighters','author':'Stuart J. Murphy','publisher':'HarperCollins','volume':''}]}
    def rows(self,record):
        return list(marc.edition_rows(record,*marc.COLLECTIONS['loc'],'fixture.xml',self.targets))
    def test_real_exact_print_english_record(self):
        rows=self.rows(self.record)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['status'],'verified')
        self.assertEqual(rows[0]['language'],'eng')
    def test_other_language_is_not_accepted(self):
        record=copy.deepcopy(self.record)
        fixed=marc.fields(record,'008')[0];fixed.text=fixed.text[:35]+'fre'+fixed.text[38:]
        self.assertEqual(self.rows(record)[0]['status'],'review')
    def test_cancelled_isbn_is_not_evidence(self):
        record=copy.deepcopy(self.record)
        for field in marc.fields(record,'020'):
            for sf in field:
                if sf.get('code')=='a':sf.set('code','z')
        self.assertEqual(self.rows(record),[])
    def test_different_carrier_is_not_accepted(self):
        record=copy.deepcopy(self.record)
        for field in marc.fields(record,'338'):
            for sf in field:
                if sf.get('code')=='b':sf.text='cr'
        self.assertEqual(self.rows(record)[0]['status'],'review')

if __name__=='__main__':unittest.main()
