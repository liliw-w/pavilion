import unittest
from datetime import date
from unittest.mock import patch
import citations
import integrity
import classics
import update

class MaintenanceTests(unittest.TestCase):
    def test_windows(self):
        end=date(2027,1,3)
        self.assertEqual(update.backfill_window(date(2027,1,8),end),(date(2026,1,1),end))
        start,end=update.backfill_window(date(2027,3,1),date(2027,2,28))
        self.assertEqual((end-start).days,89)

    def test_backfill_does_not_move_issue(self):
        doc=update.PAGE.read_text()
        def feed(start,end):
            return [dict(title='A test',date=start)]
        with patch.object(update,'europe',side_effect=feed), patch.object(update,'arxiv',return_value=[]), \
             patch.object(update,'refresh',side_effect=lambda doc,*args:doc) as refresh, \
             patch.object(update,'update_citations',side_effect=lambda doc,*args:doc):
            result=update.backfill(doc,date(2026,12,15))
        self.assertEqual(doc,result)
        self.assertEqual(refresh.call_count,1)
        self.assertEqual(len(refresh.call_args.args[1]),3)
        for call in refresh.call_args_list:
            self.assertEqual(str(call.args[2]),update.read(doc,'issueStart'))
            self.assertEqual(str(call.args[3]),update.read(doc,'issueEnd'))

    def test_notices(self):
        rows=[dict(url='https://doi.org/10.1000/test',t='Withdrawn: a study',i=4),
              dict(url='https://doi.org/10.1000/ok',t='Study',i=5)]
        integrity.apply(rows,{'10.1000/ok':'Correction'})
        self.assertTrue(rows[0]['blocked'])
        self.assertFalse(rows[1].get('blocked'))
        self.assertEqual(rows[1]['alert'],'Correction')
        for term,expected in [('Retraction in','Retracted'),('Erratum in','Correction'),
                              ('Expression of concern in','Expression of concern')]:
            self.assertEqual(integrity.status(dict(commentCorrectionList=dict(commentCorrection=[dict(type=term)]))),expected)

    def test_no_cross_version_counts(self):
        old=dict(url='https://doi.org/10.1000/draft',citations=5,citedOn='2026-12-01')
        newer=dict(url='https://doi.org/10.1000/pub',citations=2,citedOn='2026-12-15')
        citations.snapshots([newer],[old])
        self.assertEqual(len(newer['history']),1)
        later=dict(newer,citations=3,citedOn='2026-12-22')
        citations.snapshots([later],[newer])
        citations.snapshots([later],[later])
        self.assertEqual([n for _,n in later['history']],[2,3])

    def test_foundation_selection(self):
        p=dict(url='https://doi.org/10.1000/founder',eligible=True,titleOnly=False,
               t='Methods',summary='Study',preprint=False,priority=99,dir=1,date='2020-01-01',
               venue='Nature',subtopic='Genetic Effects',citations=4000,citedOn='2026-12-15')
        metadata=dict(doi='10.1000/founder',pmid='1234',authorString='Scientist A, Scientist B')
        today=date(2026,12,15)
        new=classics.discover([p],[],today,lambda *args:[metadata])
        self.assertEqual(len(new),1)
        self.assertFalse(classics.candidates([p],new,today))
        self.assertFalse(classics.candidates([dict(p,preprint=True)],[],today))
        self.assertFalse(classics.candidates([dict(p,date='2026-01-01')],[],today))
        ranked=classics.rank([dict(new[0],doi=str(i)) for i in range(55)])
        self.assertEqual(sum(not p.get('retired') for p in ranked),50)
        self.assertEqual(len(ranked),55)

    def test_interval_retry(self):
        import sources
        with patch('sources.epmc',side_effect=[OSError(),[1],[2]]) as feed:
            self.assertEqual(sources.search_window('cell','2026-10-16','2026-11-15'),[1,2])
            self.assertIn('[2026-10-16 TO 2026-10-31]',feed.call_args_list[1].args[0])
            self.assertIn('[2026-11-01 TO 2026-11-15]',feed.call_args_list[2].args[0])
