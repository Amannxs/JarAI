"""Validate article structure and evidence IDs before review."""


def validate(output, allowed):
    if not isinstance(output, dict) or set(output) != {"headline", "sentences"}:
        raise ValueError("Expected headline and sentences")
    if not isinstance(output["sentences"], list) or not 1 <= len(output["sentences"]) <= 10:
        raise ValueError("Invalid sentence count")
    for item in [output["headline"], *output["sentences"]]:
        if not isinstance(item, dict) or set(item) != {"text", "evidence"}:
            raise ValueError("Invalid claim structure")
        if not isinstance(item["text"], str) or not item["text"].strip() or len(item["text"]) > 600:
            raise ValueError("Invalid claim text")
        if not isinstance(item["evidence"], list) or not item["evidence"] or any(not isinstance(x, str) or x not in allowed for x in item["evidence"]):
            raise ValueError("Missing or unknown passage ID")
    return output
