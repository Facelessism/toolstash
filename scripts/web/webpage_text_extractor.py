"""Print the readable text of a webpage."""

import gzip
import http.client
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

USAGE = """Usage: python webpage_text.py <url>

Print the readable text of an http(s) page. JavaScript is not executed."""

MAX_BYTES = 5 * 1024 * 1024
SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "title"}
BLOCK = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header",
    "hr", "li", "main", "nav", "ol", "p", "pre", "section", "table", "tr", "ul",
}


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skipping = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skipping += 1
        elif tag in BLOCK:
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        # A self-closed tag has no content, so it must not start a skipped block.
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skipping = max(0, self.skipping - 1)
        elif tag in BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skipping:
            # Source line breaks are only whitespace in HTML.
            self.parts.append(data.replace("\n", " "))


def extract_text(html):
    parser = TextExtractor()
    parser.feed(html)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).split("\n"))
    return "\n".join("".join(c for c in line if c.isprintable()) for line in lines if line)


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (webpage-text)"})
    with urllib.request.urlopen(request, timeout=20) as response:
        kind = response.headers.get_content_type()
        if not (kind.startswith("text/") or kind == "application/xhtml+xml"):
            raise ValueError(f"not a text page (content type {kind})")
        body = response.read(MAX_BYTES + 1)
        if response.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        if len(body) > MAX_BYTES:
            raise ValueError("page is larger than 5 MB")
        charset = response.headers.get_content_charset() or "utf-8"
    try:
        text = body.decode(charset, errors="replace")
    except LookupError:
        text = body.decode("utf-8", errors="replace")
    return kind, text


def run(argv):
    if argv in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(argv) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        parsed = urllib.parse.urlsplit(argv[0])
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            print("Error: URL must start with http:// or https://", file=sys.stderr)
            return 2
        kind, body = fetch(argv[0])
        text = body if kind == "text/plain" else extract_text(body)
    except urllib.error.HTTPError as error:
        print(f"Error: server returned HTTP {error.code} {error.reason}", file=sys.stderr)
        return 1
    except (OSError, ValueError, EOFError, http.client.HTTPException) as error:
        print(f"Error: could not read page: {error}", file=sys.stderr)
        return 1
    if not text.strip():
        print("Error: no readable text found (the page may require JavaScript).", file=sys.stderr)
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
