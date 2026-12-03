import unittest
from backend.platform.map_summary import classification


class MapSummaryTests(unittest.TestCase):
    def test_absence_and_staleness_never_look_normal(self):
        self.assertEqual('missing', classification('water', None))
        self.assertEqual('stale', classification('water', {'status':'stale','condition':'normal'}))

    def test_official_air_categories_have_opposite_meaning_to_low_water(self):
        self.assertEqual('good', classification('air', {'status':'current','value':0}))
        self.assertEqual('poor', classification('air', {'status':'current','value':4}))
        self.assertEqual('low', classification('water', {'status':'current','condition':'low'}))

    def test_insufficient_history_stays_unclassified(self):
        self.assertEqual('unknown', classification('temperature', {'status':'current'}, {'availability':'current','seasonal':None}))
        self.assertEqual('low', classification('temperature', {'status':'current'}, {'availability':'current','seasonal':{'classification':'below'}}))
