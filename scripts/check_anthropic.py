"""Check Anthropic model-list access without generating text."""
import json
import os
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def main():
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY missing. No request sent.")
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/models?limit=1",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
    )
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as reply:
            models = json.load(reply).get("data")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Anthropic model list returned HTTP {error.code}.") from None
    except (OSError, ValueError, AttributeError):
        raise SystemExit("Check network, secret setup and response format.") from None
    if not isinstance(models, list) or not models:
        raise SystemExit("No models returned.")
    print("Anthropic model list accessible. No text generated.")


if __name__ == "__main__":
    main()
