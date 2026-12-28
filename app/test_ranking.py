import unittest
from datetime import date
from ranking import rank, score


def story(id,title,region='Maharashtra',category='General',day='2026-12-27',photo=''):
    return dict(id=id,title=title,region=region,category=category,date=day,fragments=[title,'context '*50],photo=photo)


class RankingTests(unittest.TestCase):
    def test_important_and_recent_ranks_first(self):
        rows=[story('a','Local cultural gathering'),story('b','Flood emergency in district'),
              story('c','Flood emergency yesterday',day='2026-12-25')]
        ordered=rank(rows,date(2026,12,27))
        self.assertEqual(ordered[0]['id'],'b')
        self.assertGreater(score(rows[1],date(2026,12,27))['score'],score(rows[2],date(2026,12,27))['score'])
        self.assertIn('public_safety',[x['name'] for x in ordered[0]['ranking']['signals']])

    def test_balance_without_discarding_other_regions(self):
        rows=[story('a','Flood emergency'),story('b','Flood warning'),
              story('c','News abroad','International'),story('d','City news','National')]
        result=rank(rows,date(2026,12,27))
        self.assertEqual({r['id'] for r in result},{'a','b','c','d'})
        self.assertIn('International',{r['region'] for r in result[:3]})
        self.assertIn('National',{r['region'] for r in result})
        self.assertEqual([r['ranking']['rank'] for r in result],[1,2,3,4])

    def test_no_image_bonus_and_no_substring_law(self):
        a=story('a','flaw in plan',photo=''); b=story('b','flaw in plan',photo='image')
        self.assertEqual(score(a,date(2026,12,27)),score(b,date(2026,12,27)))
        self.assertNotIn('policy',[x['name'] for x in score(a,date(2026,12,27))['signals']])

    def test_marathi_word_boundaries(self):
        row=story('m','नागपूरमध्ये योजना पूर्ण करण्याची घोषणा')
        names=[x['name'] for x in score(row,date(2026,12,27))['signals']]
        self.assertNotIn('public_safety',names)

    def test_no_mutation_and_stable_order(self):
        data=[story('b','Water supply plan'),story('a','Water supply plan')]
        self.assertEqual([r['id'] for r in rank(data)],[r['id'] for r in rank(list(reversed(data)))])
        self.assertNotIn('ranking',data[0])

    def test_category_reserves_and_short_supply(self):
        from ranking import balance_selection
        rows=[story(str(i),'News',category='General') for i in range(40)]
        rows += [story('sports','Match',category='Sports'),story('tech','AI',category='Technology'),
                 story('world','News abroad',region='International')]
        result,audit=balance_selection(rows,12)
        self.assertTrue({'sports','tech','world'} <= {r['id'] for r in result[:12]})
        self.assertEqual(audit['selected_categories']['Sports'],1)
        self.assertEqual(len({r['id'] for r in result}),len(rows))
