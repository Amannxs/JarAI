"""Local passage retrieval for editorial exploration."""
import hashlib
import re
import unicodedata
from collections import Counter
from math import sqrt



def features(text):
    text = unicodedata.normalize("NFC", text).casefold()
    text = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in text)
    text = " ".join(text.split())
    return Counter(text[i:i+3] for i in range(max(0, len(text)-2)) if " " not in text[i:i+3])


def retrieve(stories, query, source_id=None, limit=3):
    if not isinstance(query, str) or len(query) > 300:
        raise ValueError("Query must be text up to 300 characters")
    if limit < 1 or limit > 20:
        raise ValueError("Limit must be 1 to 20")
    q = features(query)
    if not q:
        return []
    found = []
    for identifier, story in stories.items():
        if source_id and identifier != source_id:
            continue
        seen = set()
        for passage in story.get("fragments", []):
            if not isinstance(passage, str) or not passage.strip():
                continue
            stable_id = hashlib.sha256((identifier + "\0" + passage).encode()).hexdigest()[:16]
            if stable_id in seen:
                continue
            seen.add(stable_id)
            vec = features(passage)
            numerator = sum(count * vec.get(term, 0) for term, count in q.items())
            if not numerator:
                continue
            score = numerator / sqrt(sum(c*c for c in q.values()) * sum(c*c for c in vec.values()))
            found.append({"id": stable_id, "source_id": identifier, "passage": passage,
                          "url": story.get("source", ""), "date": story.get("date", ""),
                          "publisher": story.get("publisher", "PIB Mumbai"), "score": round(score, 6)})
    return sorted(found, key=lambda x: (-x["score"], x["source_id"], x["id"]))[:limit]
