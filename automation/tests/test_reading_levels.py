import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ar_incremental import edition_candidates, monthly_review
from reading_levels import lexile_value, state, validate_overlay

FIRST = '9781442467385'
SECOND = '9781481446020'


def proof(isbn, kind='official', value='AD330L', **extra):
    return {
        'isbn': isbn, 'kind': kind, 'value': value, 'checked': '2026-12-02',
        'source': 'https://example.org/edition', 'permission': 'https://example.org/permission',
        'detail': 'Reviewed exact edition', **extra,
    }


def book(isbn, ar=0, arE=False, lx=0):
    return {'isbn': isbn, 't': 'Same title', 'a': 'Same author', 'lb': ['Library'], 'ar': ar, 'arE': arE, 'lx': lx}


class ReadingLevelTest(unittest.TestCase):
    def test_exact_confirmation_precedes_conversion_and_model_keeps_estimate(self):
        target = book(FIRST, ar=2.3, lx=390)
        model = proof(FIRST, 'model', 2.4, range=[1.5, 3.4], modelVersion='example', confidence=.9)
        levels = {FIRST: {'arEvidence': model, 'lexileEvidence': proof(FIRST)}}
        validate_overlay(levels, {})
        self.assertEqual(state(target, levels, 'ar'), 'legacy_estimate')
        self.assertEqual(state(target, levels, 'lexile'), 'official')
        self.assertEqual(state(book(FIRST), levels, 'ar'), 'model')
        self.assertEqual(state(book(FIRST, ar=3.2, arE=True), levels, 'ar'), 'official')

    def test_reference_requires_distinct_exact_official_source_and_matching_score(self):
        origin = {'lexileEvidence': proof(FIRST, value='BR50L')}
        reference = proof(SECOND, 'reference', 'BR50L', referenceIsbn=FIRST)
        levels = {FIRST: origin, SECOND: {'lexileEvidence': reference}}
        validate_overlay(levels, {})
        self.assertEqual(lexile_value('BR50L'), -50)
        self.assertEqual(lexile_value('0L'), 0)
        self.assertEqual(state(book(SECOND), levels, 'lexile'), 'reference')
        for overrides in ({'referenceIsbn': SECOND}, {'value': 'BR60L'}, {'isbn': FIRST},
                          {'permission': 'https://test@example.org'}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                validate_overlay({FIRST: origin, SECOND: {'lexileEvidence': reference | overrides}}, {})

    def test_overlay_cannot_mutate_prior_source_or_claim_grade_as_lexile(self):
        original = {FIRST: {'lexileEvidence': proof(FIRST)}}
        with self.assertRaises(ValueError):
            validate_overlay({}, original)
        with self.assertRaises(ValueError):
            validate_overlay({FIRST: {'lexileEvidence': proof(FIRST, value='Grade 3')}}, {})

    def test_monthly_cache_exact_and_other_edition_candidate_does_not_copy_ar(self):
        source = book(FIRST, ar=2.4, arE=True)
        added = book(SECOND)
        levels = {SECOND: {'lexileEvidence': proof(SECOND)}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {'books': [source, added], 'levels': levels, 'patch': {'new_books': [added]}}
            for key, value in values.items():
                (root / key).write_text(json.dumps(value), encoding='utf-8')
            summary = monthly_review(root / 'books', root / 'patch', root / 'levels', root)
            row = json.loads((root / 'reading-level-review.json').read_bytes())['entries'][0]
        self.assertEqual(summary['official_lexile_available'], 1)
        self.assertEqual(summary['live_lookup_requests'], 0)
        self.assertEqual(row['ar'], 'missing')
        self.assertEqual(row['edition_check_only'], [{'isbn': FIRST, 'quiz': None}])
        self.assertEqual(edition_candidates([source, added | {'a': 'Another author'}]), {})


if __name__ == '__main__':
    unittest.main()
