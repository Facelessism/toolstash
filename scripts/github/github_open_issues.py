"""List the open issues of a public GitHub repository."""

import json
import re
import sys
import urllib.error
import urllib.request

USAGE = """Usage: python issues.py <owner/repository>

List all open issues (pull requests excluded). No authentication needed."""


def clean(text):
    """Strip control characters so remote text cannot affect the terminal."""
    return "".join(ch for ch in str(text) if ch.isprintable())


def fetch_issues(repo):
    url = f"https://api.github.com/repos/{repo}/issues?state=open&per_page=100"
    while url:
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "issues-script"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            items = json.load(response)
            link = response.headers.get("Link", "")
        for item in items:
            if "pull_request" not in item:
                yield item
        match = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = match.group(1) if match else None


def describe_http_error(error):
    if error.code == 404:
        return "repository not found (or it is private)."
    if error.code == 410:
        return "issues are disabled for this repository."
    if error.code in (403, 429) and error.headers.get("X-RateLimit-Remaining") == "0":
        return "GitHub rate limit reached (60 requests/hour). Try again later."
    return f"GitHub returned HTTP {error.code} {error.reason}."


def run(argv):
    if argv in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(argv) != 1 or not re.fullmatch(r"[A-Za-z0-9-]+/(?!\.\.?$)[A-Za-z0-9._-]+", argv[0]):
        print(USAGE, file=sys.stderr)
        return 2

    count = 0
    try:
        for issue in fetch_issues(argv[0]):
            count += 1
            author = (issue.get("user") or {}).get("login", "unknown")
            print(f"#{issue['number']}  {clean(issue['title'])}")
            print(f"    {issue['html_url']}")
            print(f"    by {author}, opened {issue['created_at'][:10]}, {issue['comments']} comment(s)")
    except urllib.error.HTTPError as error:
        print(f"Error: {describe_http_error(error)}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"Error: request failed: {error}", file=sys.stderr)
        return 1

    print(f"\n{count} open issue(s)." if count else "No open issues.")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
