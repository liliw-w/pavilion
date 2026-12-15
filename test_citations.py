import unittest
from datetime import date
from unittest.mock import patch
import citations
import update


class CitationTests(unittest.TestCase):
    def test_identifiers(self):
        for url, expected in (
            ('https://www.nature.com/articles/s41586-025-10014-0', '10.1038/s41586-025-10014-0'),
            ('https://arxiv.org/abs/2606.12345v2', '10.48550/arxiv.2606.12345'),
            ('https://www.biorxiv.org/content/10.1101/2025.01.02.123456v1', '10.1101/2025.01.02.123456'),
            ('https://doi.org/10.21203/rs.3.rs-123/v1', '10.21203/rs.3.rs-123/v1'),
            ('https://journals.plos.org/article?id=10.1371/Journal.123', '10.1371/journal.123'),
        ):
            self.assertEqual(citations.doi(url), expected)

    def test_missing_zero_and_new_version(self):
        rows=[dict(url='https://doi.org/10.1000/'+suffix) for suffix in ['a','b','published']]
        previous={'10.1000/'+s:dict(citations=9,citedOn='2026-12-01') for s in ['a','b','draft']}
        citations.apply(rows,{'10.1000/a':0},date(2026,12,15),previous)
        self.assertEqual(rows[0]['citations'],0)
        self.assertEqual(rows[1]['citations'],9)
        self.assertEqual(rows[1]['citedOn'],'2026-12-01')
        self.assertNotIn('citations',rows[2])

    @patch('citations.collect',return_value={})
    def test_outage_keeps_counts(self, collect):
        doc=update.PAGE.read_text()
        result=update.update_citations(doc,date(2026,12,19),doc,foundation_records={})
        update.validate(result)
        for k in ['papers','journals2025','foundations']:
            self.assertEqual(update.read(doc,k),update.read(result,k))

    def test_classic_metrics_preserve_rank(self):
        rows = [dict(doi="10.1000/demo", global_rank=7, cites=18, year=2024)]
        citations.refresh_foundations(rows, date(2026,12,15), {"10.1000/demo":(28, "2023-08-17")})
        self.assertEqual(rows[0], dict(doi="10.1000/demo", global_rank=7, cites=18, year=2024,
                                      citations=28, date="2023-08-17", citedOn="2026-12-15"))
