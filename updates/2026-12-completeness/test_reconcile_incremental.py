import unittest
import reconcile_incremental as mod

class IdentityTests(unittest.TestCase):
    def test_monthly_dongbingo_needs_verified_marc_for_new_holding(self):
        mod.install(monthly=True)
        institution = '동빙고 어린이 영어도서관'
        row = dict(title='Taking sides', author='Nancy Harris', publisher='Rourke', volume='', flag='', code='municipal:YT')
        book = dict(t='Taking sides', a='Nancy Harris', lb=['용암어린이영어도서관'])
        self.assertEqual(mod.legacy.classify([row], [book], [], [], institution)[:2],
                         ('held', 'municipal_marc_required_in_incremental_scope'))
        proof = dict(title=row['title'], author=row['author'], publisher=row['publisher'],
                     language='eng', catalog_title=row['title'], institution=institution,
                     status='verified', source_url='https://www.yslibrary.or.kr/small/search/marcViewPop.do?recKey=123')
        self.assertEqual(mod.legacy.classify([row], [book], [proof], [], institution)[0], 'added_existing')
        mod.install()

    def test_observed_series_annotation(self):
        for a,b in [('Biscuit Visits the Big City [I can read!]','Biscuit Visits the Big City =  '),('We Just Moved [Scholastic Reader Level 2]','We just moved!'),('Caterpillars and butterflies [Usborne Beginners]','Caterpillars and butterflies')]:
            self.assertTrue(mod.title_matches(a,b),(a,b))
    def test_other_book_and_material_do_not_collapse(self):
        for a,b in [('Biscuit Visits the Big City [I can read!]','Biscuit Visits the Farm'),('Animals [Book & CD]','Animals'),('Animals [HC]','Animals [BB]'),('Animals [Scholastic Reader Level 1]','Animals [Scholastic Reader Level 2]'),('Book 1 [Usborne Beginners]','Book 2'),('Cat [I can read!]','Cat')]:
            self.assertFalse(mod.title_matches(a,b),(a,b))
    def test_diacritics_and_legal_suffix_only(self):
        self.assertTrue(mod.author_matches('by Petr Horacek','Horáček, Petr'))
        self.assertFalse(mod.author_matches('Anna Walker','Anne Walker'))
        self.assertTrue(mod.publisher_matches('Little Bee Books Inc','little bee books'))
        self.assertFalse(mod.publisher_matches('Disney Pr','Disney-Hyperion'))
    def test_verified_alias_survives_next_update(self):
        mod.install()
        row=dict(code='711396',title='뮬란',author='한글저자',publisher='Golden Books',volume='',flag='')
        proof=dict(isbn='9780736430531',title='Mulan',author='Michael Teitelbaum',publisher='Golden Books',language='eng',catalog_title='뮬란',institution='',status='verified',source_url='https://example.org/edition',source_detail='fixture')
        book=dict(t='Mulan',a='Michael Teitelbaum',lb=['청파어린이영어도서관'])
        self.assertEqual(mod.classify([row],[book],[proof],[],'청파어린이영어도서관')[:2],('maintained','verified_evidence_links_catalog_alias'))
        book['t']='A different movie'
        self.assertEqual(mod.classify([row],[book],[proof],[],'청파어린이영어도서관')[0],'held')
        book['t']='Mulan';proof['status']='review'
        self.assertEqual(mod.classify([row],[book],[proof],[],'청파어린이영어도서관')[0],'held')
    def test_language_stays_required_and_conflicts_stay_held(self):
        mod.install()
        rows=[dict(title='Biscuit Visits the Big City [I can read!]',author='Alyssa Satin Capucilli',publisher='HarpercollinsChildrensBooks',volume='',flag='',code='711397'),dict(title='Biscuit Visits the Big City',author='Alyssa Satin Capucilli',publisher='HarpercollinsChildrensBooks',volume='',flag='',code='711397')]
        status,reason,*_=mod.legacy.classify(rows,[],[],[],'용암어린이영어도서관')
        self.assertEqual((status,reason),('held','edition_language_unverified'))
        rows[1]['author']='Dav Pilkey'
        status,reason,*_=mod.legacy.classify(rows,[],[],[],'용암어린이영어도서관')
        self.assertEqual((status,reason),('held','source_edition_conflict'))

if __name__=='__main__':unittest.main()
