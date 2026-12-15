import unittest
from datetime import date
from unittest.mock import patch
import update as app


class LibraryTest(unittest.TestCase):
    def test_issue(self):
        expected = date(2026, 12, 26), date(2027, 1, 1)
        self.assertEqual(app.issue(date(2027, 1, 2)), expected)
        self.assertEqual(app.issue(date(2027, 1, 8)), expected)
        self.assertEqual(app.issue(date(2027, 1, 9))[0], date(2027, 1, 2))

    def test_annual(self):
        doc = app.PAGE.read_text()
        records = app.read(doc, 'foundations')
        for p in records:
            p['citedByCount'] = p['cites'] + 1
        with patch.object(app, 'epmc', return_value=records), patch('time.sleep'):
            annual = app.annual(doc, date(2027, 12, 14))
            self.assertEqual(app.read(annual, 'edition'), 2027)
            self.assertEqual(app.read(annual, 'papers'), app.read(doc, 'papers'))
            ranks = app.read(annual, 'foundations')
            self.assertEqual([p['global'] for p in ranks], list(range(1, len(records)+1)))
            records[0]['isRetracted'] = 'Y'
            with self.assertRaises(ValueError):
                app.annual(doc, date(2027, 12, 14))

    def test_duplicate(self):
        shared = dict(title='Mapping gene expression across different cell types', summary='')
        draft = dict(**shared, source='bioRxiv', url='https://doi.org/10.1101/example')
        paper = dict(**shared, source='Nature', url='https://doi.org/10.1038/example')
        groups = list(app.group_versions([], [draft, paper]))
        self.assertEqual(len(groups), 1)
        self.assertEqual([p for p in groups[0] if not app.is_preprint(p)], [paper])

    def test_safe_render(self):
        sample = '</script><script>alert(1)</script>'
        doc = app.put('const papers=[];', 'papers', [sample])
        self.assertNotIn('<', doc)
        self.assertEqual(app.read(doc, 'papers'), [sample])


if __name__ == '__main__':
    unittest.main()
