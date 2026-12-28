"""Clean publisher HTML for source passages."""
import html
import re


def clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]+>', '', s)).split())
