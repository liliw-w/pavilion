import unittest
from archive_fetch import jobs
from journal_filter import journal_version
import update
from journal_policy import policy


class PastYearsTest(unittest.TestCase):
    years = range(2020, 2026)

    def test_journal_rules(self):
        p = dict(id='MED:1',published='2024-02-29',journal='Nature',types=['Journal Article'])
        self.assertTrue(journal_version(p,2024))
        self.assertFalse(journal_version(p,2025))
        for change in (dict(id='PPR:1'),dict(types=['journal article','Preprint']),
                       dict(doi='10.1101/123456'),dict(types=['editorial'])):
            self.assertFalse(journal_version(dict(p,**change),2024))

    def test_queries(self):
        for year in self.years:
            queries = jobs(year)
            self.assertEqual(len(set(queries)),24)
            self.assertEqual(len({q[0] for q in queries}),6)
            self.assertEqual(min(q[1] for q in queries),f'{year}-01-01')
            self.assertEqual(max(q[2] for q in queries),f'{year}-12-31')

    def test_public_archive(self):
        doc=update.PAGE.read_text()
        papers=update.read(doc,'pastPapers')
        months = {p['date'][:7] for p in papers}
        for year in self.years:
            for month in range(1, 13):
                self.assertIn(f'{year}-{month:02d}', months)
        self.assertEqual(len({p['url'].lower() for p in papers}),len(papers))
        for p in papers:
            self.assertTrue(p['eligible'] and not p['preprint'])
            _, minimum, _ = policy(p['venue'],False,p['dir'])
            self.assertIsNotNone(minimum)
            self.assertGreater(p['priority'],minimum)
        report=update.journal_page(doc)
        for year in self.years:
            self.assertIn(f'<option>{year}</option>', report)

    def test_incomplete_cursor(self):
        import json
        from io import BytesIO
        from unittest.mock import patch
        from urllib.parse import unquote_plus
        from archive_fetch import search_interval

        def response(hits, ids):
            rows = [dict(source='MED', id=i) for i in ids]
            return BytesIO(json.dumps(dict(hitCount=hits, resultList=dict(result=rows))).encode())

        with patch('archive_fetch.urllib.request.urlopen', side_effect=[
                response(2, ['1', '1']), response(1, ['1']), response(1, ['2'])]) as request:
            batch = search_interval('cell', '2020-02-28', '2020-03-01')
        self.assertEqual([p['id'] for p in batch['articles']], ['MED:1', 'MED:2'])
        urls = [unquote_plus(call.args[0].full_url) for call in request.call_args_list]
        self.assertIn('[2020-02-28 TO 2020-02-29]', urls[1])
        self.assertIn('[2020-03-01 TO 2020-03-01]', urls[2])

    def test_journal_filter_names(self):
        from journal_policy import CORE, key
        doc = update.PAGE.read_text()
        self.assertEqual(update.set_core_ids(doc), doc)
        names = update.read(doc, 'journalNames')
        for paper in update.read(doc, 'pastPapers'):
            venue = paper['venue']
            self.assertEqual(names[venue], CORE[key(venue)]['Journal'])
