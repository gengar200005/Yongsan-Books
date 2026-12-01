import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from catalog_guard import validate

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.old=[{'isbn':'9780736430531','t':'Mulan','a':'author','lb':['A'],'ar':2.3,'arE':True,'lx':'450L'}]
    def test_removal_and_ar_mutation_rejected(self):
        for key,value in [('ar',3.1),('lx','500L'),('lb',[])]:
            new=copy.deepcopy(self.old);new[0][key]=value
            with self.assertRaises(ValueError):validate(self.old,new,[])
    def test_new_holding_requires_evidence(self):
        new=copy.deepcopy(self.old);new[0]['lb'].append('B')
        with self.assertRaises(ValueError):validate(self.old,new,[])
        proof={'isbn':'9780736430531','institution':'B','status':'verified','source_url':'https://example.org/catalog','source_detail':'official record'}
        self.assertEqual(validate(self.old,new,[proof])['existing_isbn_added_links'],1)
    def test_legacy_duplicates_are_preserved(self):
        old=self.old*2
        self.assertEqual(validate(old,old,[])['books'],2)
        with self.assertRaises(ValueError):validate(old,self.old,[])
    def test_new_invalid_or_unverified_english_rejected(self):
        new=copy.deepcopy(self.old)+[{'isbn':'9780060001209','t':'3 Little Firefighters','lb':['A'],'ar':None,'arE':False,'lx':None}]
        proof={'isbn':'9780060001209','institution':'A','status':'verified','source_url':'https://example.org/marc','source_detail':'MARC'}
        with self.assertRaises(ValueError):validate(self.old,new,[proof])
        proof['language']='eng'
        self.assertEqual(validate(self.old,new,[proof])['new_isbns'],1)

if __name__=='__main__':unittest.main()
