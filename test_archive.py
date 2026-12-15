import unittest
from archive_fetch import jobs
from journal_filter import journal_version
import update
from journal_policy import policy


class PastYearsTest(unittest.TestCase):
    def test_journal_rules(self):
        p = dict(id='MED:1',published='2024-02-29',journal='Nature',types=['Journal Article'])
        self.assertTrue(journal_version(p,2024))
        self.assertFalse(journal_version(p,2025))
        for change in (dict(id='PPR:1'),dict(types=['journal article','Preprint']),
                       dict(doi='10.1101/123456'),dict(types=['editorial'])):
            self.assertFalse(journal_version(dict(p,**change),2024))

    def test_queries(self):
        for year in [2024,2025]:
            queries = jobs(year)
            self.assertEqual(len(set(queries)),24)
            self.assertEqual(len({q[0] for q in queries}),6)
            self.assertEqual(min(q[1] for q in queries),f'{year}-01-01')
            self.assertEqual(max(q[2] for q in queries),f'{year}-12-31')

    def test_public_archive(self):
        doc=update.PAGE.read_text()
        papers=update.read(doc,'pastPapers')
        self.assertTrue({'2024','2025'} <= {p['date'][:4] for p in papers})
        self.assertEqual(len({p['url'].lower() for p in papers}),len(papers))
        for p in papers:
            self.assertTrue(p['eligible'] and not p['preprint'])
            _, minimum, _ = policy(p['venue'],False,p['dir'])
            self.assertIsNotNone(minimum)
            self.assertGreater(p['priority'],minimum)
        report=update.journal_page(doc)
        self.assertIn('<option>2024</option>',report)
        self.assertIn('<option>2025</option>',report)
