import unittest
from edition_plan import unique_reports, balanced_pages


class Planning(unittest.TestCase):
    def test_same_event_titles_preserve_updates(self):
        title="Serbia's student movement declares victory in presidential election"
        def story(i,text):
            return dict(id=i,title=text,event_id='e',date='2026-12-28')
        rows=[story(1,title),story(2,title.replace('student','student-led')),
              story(3,title+' with 52%'),story(4,title.replace('declares','denies'))]
        selected,skipped=unique_reports(rows)
        self.assertEqual([r['id'] for r in selected],[1,3,4])
        self.assertEqual(skipped,[dict(id=2,kept=1,reason='event_and_title')])

    def test_balanced_distribution(self):
        for n in (40,45,48,50):
            pages=balanced_pages([('Front',list(range(4))),('World',list(range(4,n-7))),
                                  ('Sports',list(range(n-7,n)))])
            self.assertTrue(8<=len(pages)<=10)
            self.assertEqual([i for _,ids in pages for i in ids],list(range(n)))
            self.assertTrue(all(len(ids)>=3 for _,ids in pages))
            self.assertEqual(pages[-1][0],'Sports')

    def test_short_issue_does_not_force_eight_pages(self):
        self.assertLess(len(balanced_pages([('News',list(range(18)))])),8)
