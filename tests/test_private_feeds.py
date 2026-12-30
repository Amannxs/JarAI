import unittest
from unittest.mock import patch
from private_feeds import parse, image_from, collect
from pipeline import normalize
from xml.etree import ElementTree

RSS=b'''<rss xmlns:media="http://search.yahoo.com/mrss/"><channel>
<item><title>\xe0\xa4\x96\xe0\xa4\xac\xe0\xa4\xb0</title><link>https://example.org/a</link><pubDate>Sun, 27 Dec 2026 12:00:00 GMT</pubDate>
<description>Source summary here.</description><media:thumbnail url="https://ichef.bbci.co.uk/a.jpg" /></item>
<item><title>Heading</title><link>https://example.org/b</link><pubDate>Sun, 27 Dec 2026 12:00:00 GMT</pubDate><description></description></item>
<item><title>Missing date</title><link>https://example.org/c</link></item></channel></rss>'''

class FeedTests(unittest.TestCase):
    def test_feed_fields_and_headline_fallback(self):
        rows=parse(RSS,'BBC','International','world','https://example.org/feed',normalize)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['photo'],'https://ichef.bbci.co.uk/a.jpg')
        self.assertEqual(rows[0]['date'],'2026-12-27')
        self.assertEqual(rows[1]['content_scope'],'headline_only')
        self.assertEqual(rows[0]['reuse_status'],'private_demo_user_requested_rights_unverified')
    def test_full_feed_body_and_short_summary(self):
        body = b'<content:encoded xmlns:content="http://purl.org/rss/1.0/modules/content/"><![CDATA[<p>School starts Monday.</p><p>Registration closes on Friday.</p>]]></content:encoded>'
        for raw, expected in [(RSS, 'Source summary here.'),
                              (RSS.replace(b'<media:thumbnail',body+b'<media:thumbnail'), 'School starts Monday. Registration closes on Friday.')]:
            row=parse(raw,'BBC','International','world','https://example.org/feed',normalize)[0]
            self.assertEqual(row['fragments'][1],expected)

    def test_image_rejects_untrusted_host(self):
        item=ElementTree.fromstring('<item><enclosure type="image/jpeg" url="https://example.org/a.jpg" /></item>')
        self.assertEqual(image_from(item),'')
    def test_doctype_and_robots_failure(self):
        with self.assertRaises(ValueError): parse(b'<!DOCTYPE x><rss/>','x','National','top','https://a',normalize)
        with patch('private_feeds.FEEDS',[('Test','National','top','https://example.org/feed')]), patch('private_feeds.allowed',return_value=False), patch('private_feeds.get') as get:
            rows,stats,errors=collect(normalize)
        self.assertEqual(rows,[])
        self.assertEqual(len(errors),1)
        get.assert_not_called()
