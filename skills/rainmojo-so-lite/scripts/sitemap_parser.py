#!/usr/bin/env python3
"""
Sitemap Parser — Fetch and parse XML sitemaps, extract URLs with metadata.
Handles sitemap index files (nested sitemaps) and filters by path pattern.

Usage:
    python sitemap_parser.py https://example.com/sitemap.xml
    python sitemap_parser.py https://example.com/sitemap.xml --filter "/blog/"
    python sitemap_parser.py https://example.com/sitemap.xml --output json
    python sitemap_parser.py https://example.com/sitemap.xml --filter "/product/" --output urls
"""

import sys
import json
import argparse
import gzip
import io
import zlib
from collections import deque
from urllib.parse import urlparse
from typing import Optional

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: E402,F401  python -I leaves out user site-packages (RSO-012)

try:
    import requests
    from lxml import etree
except ImportError:
    print(
        "ERROR: Required packages not installed. Run: pip install -r requirements.txt",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# XML Namespace handling
# ---------------------------------------------------------------------------
SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
    "video": "http://www.google.com/schemas/sitemap-video/1.1",
    "news": "http://www.google.com/schemas/sitemap-news/0.9",
}


def _fetch(url, session, timeout):
    response = session.get(url, timeout=timeout)
    if response.status_code != 200:
        raise ValueError(f"HTTP {response.status_code}")
    return getattr(response, "url", None) or url, response.content


def fetch_sitemap(url: str, session: requests.Session, timeout: int = 15) -> Optional[bytes]:
    """Compatibility API for callers that only need the response body."""
    try:
        return _fetch(url, session, timeout)[1]
    except (requests.RequestException, ValueError) as exc:
        print(f"ERROR: Failed to fetch {url}: {exc}", file=sys.stderr)
        return None


def parse_sitemap_xml(content: bytes) -> Optional[etree._Element]:
    """Parse XML content into an lxml element tree."""
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        root = etree.fromstring(content, parser=parser)
        return root
    except etree.XMLSyntaxError as e:
        print(f"ERROR: XML parse error: {e}", file=sys.stderr)
        return None


def is_sitemap_index(root: etree._Element) -> bool:
    """Check if the root element is a sitemap index."""
    tag = etree.QName(root.tag).localname if root.tag else ""
    return tag == "sitemapindex"


def _elements(parent, name):
    """Allow bare and sitemap namespace tags together, ignoring extensions."""
    ns = SITEMAP_NS["sm"]
    return parent.iterchildren(name, f"{{{ns}}}{name}", f"{{{ns.replace('http:', 'https:')}}}{name}")


def _field(parent, name):
    elem = next(_elements(parent, name), None)
    return (elem.text or "").strip() if elem is not None else ""


def extract_child_sitemaps(root: etree._Element) -> list[str]:
    return [loc for child in _elements(root, "sitemap") if (loc := _field(child, "loc"))]


def extract_urls(root: etree._Element) -> list[dict]:
    """Read direct content links from a URL set, RSS channel or Atom feed."""
    tag = etree.QName(root).localname
    if tag == "rss":
        return [{"url": link.text.strip()} for link in root.findall("channel/item/link")
                if link.text and link.text.strip()]
    if tag == "feed":
        ns = etree.QName(root).namespace
        prefix = f"{{{ns}}}" if ns else ""
        return [{"url": link.get("href").strip()}
                for link in root.findall(f"{prefix}entry/{prefix}link")
                if link.get("rel", "alternate") == "alternate" and link.get("href", "").strip()]

    entries = []
    for node in _elements(root, "url"):
        loc = _field(node, "loc")
        if not loc:
            continue
        entry = {"url": loc}
        for key in ("lastmod", "changefreq"):
            value = _field(node, key)
            if value:
                entry[key] = value
        priority = _field(node, "priority")
        if priority:
            try:
                entry["priority"] = float(priority)
            except ValueError:
                pass
        entries.append(entry)
    return entries


def _read_file(content):
    """Return child files, content entries and a count of missing locations."""
    if content.startswith(b"\x1f\x8b"):
        limit = 50 * 1024 * 1024
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as stream:
            content = stream.read(limit + 1)
        if len(content) > limit:
            raise ValueError("Sitemap exceeds decompression limit")
    content = content.removeprefix(b"\xef\xbb\xbf").strip()
    if not content:
        raise ValueError("Empty sitemap")
    if not content.startswith(b"<"):
        return [], [{"url": line.strip()} for line in content.decode("utf-8").splitlines()
                    if line.strip()], 0
    root = parse_sitemap_xml(content)
    if root is None:
        raise ValueError("Malformed XML")
    tag = etree.QName(root).localname
    if tag in ("urlset", "sitemapindex"):
        ns = SITEMAP_NS["sm"]
        if etree.QName(root).namespace not in (None, ns, ns.replace("http:", "https:")):
            raise ValueError("Unsupported sitemap namespace")
    if is_sitemap_index(root):
        children = extract_child_sitemaps(root)
        return children, [], sum(1 for _ in _elements(root, "sitemap")) - len(children)
    if tag not in ("urlset", "rss", "feed"):
        raise ValueError(f"Unsupported XML root: {tag}")
    entries = extract_urls(root)
    if tag == "rss":
        missing = sum(not any((link.text or "").strip() for link in item.findall("link"))
                      for item in root.findall("channel/item"))
    elif tag == "feed":
        ns = etree.QName(root).namespace
        prefix = f"{{{ns}}}" if ns else ""
        missing = sum(not any(link.get("href", "").strip() and link.get("rel", "alternate") == "alternate"
                              for link in item.findall(f"{prefix}link"))
                      for item in root.findall(f"{prefix}entry"))
    else:
        missing = sum(1 for _ in _elements(root, "url")) - len(entries)
    return [], entries, missing


def _absolute_url(value):
    if any(c.isspace() or ord(c) < 32 for c in value):
        return False
    try:
        parsed = urlparse(value)
        return parsed.scheme in ("https", "http") and bool(parsed.hostname)
    except ValueError:
        return False


def scan_sitemap(url: str, session: requests.Session, timeout: int = 15,
                 max_sitemaps: int = 50) -> dict:
    """Breadth-first scan. Counts describe the full crawl before path filtering."""
    queue = deque([url])
    queued = {url}
    destinations = set()
    unique = {}
    raw = within = across = fetched = 0
    errors = []
    while queue and fetched < max_sitemaps:
        current = queue.popleft()
        if current in destinations:
            continue
        fetched += 1
        print(f"  Fetching: {current}", file=sys.stderr)
        try:
            final, content = _fetch(current, session, timeout)
            if final in destinations:
                continue
            destinations.add(final)
            children, entries, missing = _read_file(content)
        except (requests.RequestException, ValueError, OSError, EOFError, zlib.error) as exc:
            errors.append({"url": current, "reason": str(exc) or type(exc).__name__})
            continue

        if missing:
            errors.append({"url": current, "reason": f"{missing} missing locations"})
        for child in children:
            if not _absolute_url(child):
                errors.append({"url": current, "reason": f"Invalid child URL: {child}"})
            elif child not in queued and child not in destinations:
                queue.append(child)
                queued.add(child)
        local = set()
        for entry in entries:
            loc = entry["url"]
            if not _absolute_url(loc):
                errors.append({"url": current, "reason": f"Invalid content URL: {loc}"})
                continue
            raw += 1
            if loc in local:
                within += 1
            elif loc in unique:
                across += 1
            else:
                unique[loc] = entry
            local.add(loc)
    pending = sum(child not in destinations for child in queue)
    return {
        "urls": list(unique.values()), "raw_urls": raw, "unique_urls": len(unique),
        "duplicates_within_file": within, "duplicates_across_files": across,
        "files_requested": fetched, "pending": pending,
        "incomplete": bool(errors or pending), "errors": errors,
    }


def process_sitemap(url: str, session: requests.Session, timeout: int = 15,
                    max_sitemaps: int = 50) -> list[dict]:
    """Keep the existing list API. Use scan_sitemap for traversal details."""
    report = scan_sitemap(url, session, timeout, max_sitemaps)
    if report["incomplete"]:
        print(f"WARNING: Incomplete sitemap scan, {report['pending']} pending, "
              f"{len(report['errors'])} errors", file=sys.stderr)
    return report["urls"]


def filter_entries(
    entries: list[dict],
    path_filter: Optional[str] = None,
) -> list[dict]:
    """Filter entries by path pattern."""
    if not path_filter:
        return entries

    filtered = []
    for entry in entries:
        parsed = urlparse(entry["url"])
        if path_filter in parsed.path:
            filtered.append(entry)

    return filtered


# ---------------------------------------------------------------------------
# Output Formatting
# ---------------------------------------------------------------------------
def format_urls(entries: list[dict]) -> str:
    """Output one URL per line."""
    return "\n".join(entry["url"] for entry in entries)


def format_json_output(entries: list[dict], source_url: str, scan=None) -> str:
    """Format entries as JSON."""
    output = {
        "source": source_url,
        "total_urls": len(entries),
        "urls": entries,
    }
    if scan is not None:
        output["scan"] = scan
    return json.dumps(output, ensure_ascii=False, indent=2)


def format_markdown(entries: list[dict], source_url: str) -> str:
    """Format entries as a markdown table."""
    lines = []
    lines.append(f"# Sitemap: {source_url}")
    lines.append(f"")
    lines.append(f"**Total URLs:** {len(entries)}")
    lines.append("")

    # Stats
    with_lastmod = sum(1 for e in entries if "lastmod" in e)
    with_priority = sum(1 for e in entries if "priority" in e)
    with_changefreq = sum(1 for e in entries if "changefreq" in e)

    lines.append("## Metadata Coverage")
    lines.append("")
    lines.append(f"- lastmod: {with_lastmod}/{len(entries)} ({_pct(with_lastmod, len(entries))})")
    lines.append(f"- priority: {with_priority}/{len(entries)} ({_pct(with_priority, len(entries))})")
    lines.append(f"- changefreq: {with_changefreq}/{len(entries)} ({_pct(with_changefreq, len(entries))})")
    lines.append("")

    # Changefreq distribution
    if with_changefreq:
        freq_dist: dict[str, int] = {}
        for e in entries:
            freq = e.get("changefreq", "none")
            freq_dist[freq] = freq_dist.get(freq, 0) + 1
        lines.append("## Change Frequency Distribution")
        lines.append("")
        for freq, count in sorted(freq_dist.items(), key=lambda x: -x[1]):
            lines.append(f"- {freq}: {count}")
        lines.append("")

    # Path structure
    path_groups: dict[str, int] = {}
    for e in entries:
        parsed = urlparse(e["url"])
        parts = parsed.path.strip("/").split("/")
        prefix = f"/{parts[0]}/" if parts and parts[0] else "/"
        path_groups[prefix] = path_groups.get(prefix, 0) + 1

    if path_groups:
        lines.append("## URL Path Structure")
        lines.append("")
        lines.append("| Path Prefix | Count |")
        lines.append("|-------------|------:|")
        for prefix, count in sorted(path_groups.items(), key=lambda x: -x[1]):
            lines.append(f"| {prefix} | {count} |")
        lines.append("")

    # URL list (truncated for readability)
    max_display = 100
    lines.append("## URLs")
    lines.append("")
    lines.append("| # | URL | Last Modified | Priority |")
    lines.append("|---|-----|---------------|----------|")
    for i, entry in enumerate(entries[:max_display], 1):
        lastmod = entry.get("lastmod", "-")
        priority = entry.get("priority", "-")
        lines.append(f"| {i} | {entry['url']} | {lastmod} | {priority} |")

    if len(entries) > max_display:
        lines.append(f"| ... | *{len(entries) - max_display} more URLs* | | |")
    lines.append("")

    return "\n".join(lines)


def _pct(num: int, total: int) -> str:
    """Calculate percentage string."""
    if total == 0:
        return "0%"
    return f"{num / total * 100:.0f}%"


def main():
    parser = argparse.ArgumentParser(
        description="Parse XML sitemaps and extract URLs with metadata.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python sitemap_parser.py https://example.com/sitemap.xml
  python sitemap_parser.py https://example.com/sitemap.xml --filter "/blog/"
  python sitemap_parser.py https://example.com/sitemap.xml --output json
  python sitemap_parser.py https://example.com/sitemap.xml --output urls
        """,
    )
    parser.add_argument("url", help="Sitemap URL to parse")
    parser.add_argument(
        "--filter", dest="path_filter",
        help="Filter URLs containing this path substring (e.g. '/blog/')",
    )
    parser.add_argument(
        "--output", choices=["json", "markdown", "urls"], default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument(
        "--timeout", type=int, default=15,
        help="Request timeout in seconds (default: 15)",
    )
    parser.add_argument(
        "--max-sitemaps", type=int, default=50,
        help="Maximum number of sitemap files to process (default: 50)",
    )

    args = parser.parse_args()

    # Validate URL
    if not _absolute_url(args.url):
        print(f"ERROR: Invalid URL: {args.url}", file=sys.stderr)
        sys.exit(1)

    session = requests.Session()
    session.headers.update({
        "User-Agent": "RainmojoSEOBot/1.0 (+https://rainmojo.com)",
        "Accept": "application/xml,text/xml,application/rss+xml,application/atom+xml,text/plain",
    })

    print(f"Processing sitemap: {args.url}", file=sys.stderr)

    with session:
        scan = scan_sitemap(args.url, session, args.timeout, args.max_sitemaps)
    entries = filter_entries(scan.pop("urls"), args.path_filter)
    summary = (f"Raw URLs: {scan['raw_urls']}, unique: {scan['unique_urls']}, "
               f"duplicates within files: {scan['duplicates_within_file']}, "
               f"across files: {scan['duplicates_across_files']}, "
               f"incomplete: {scan['incomplete']}, pending: {scan['pending']}")
    print(summary, file=sys.stderr)
    for error in scan["errors"]:
        print(f"WARNING: {error['url']}: {error['reason']}", file=sys.stderr)
    if args.output == "json":
        print(format_json_output(entries, args.url, scan))
    elif args.output == "urls":
        print(format_urls(entries))
    else:
        print(format_markdown(entries, args.url))
        print(summary)
    if not entries:
        print("No matching URLs found in sitemap.", file=sys.stderr)
        sys.exit(1)
    if scan["incomplete"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
