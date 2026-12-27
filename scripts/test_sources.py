import unittest
from check_sources import datetime, measure


class FeedTest(unittest.TestCase):
    def parse(self, date):
        item = f'<item><link>one</link><title>बातमी</title><pubDate>{date}</pubDate></item>'
        raw = ('<rss><channel>'+item*2+'</channel></rss>').encode()
        return measure('test', raw, datetime.fromisoformat('2026-12-27T13:15:00+05:30'))

    def test_duplicate(self):
        self.assertEqual(self.parse('Sun, 27 Dec 2026 09:00:00 +0530'), [1,'RSS',0,0,1])

    def test_bad_date(self):
        self.assertEqual(self.parse('bad')[-1], '')

    def test_doctype(self):
        with self.assertRaises(ValueError):
            measure('test', b'<!DOCTYPE rss><rss/>', None)
