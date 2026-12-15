#!/usr/bin/env python3
"""
Schema Markup Validator — Validates JSON-LD structured data.
Checks for common errors, missing required fields, and best practices.

Usage:
    python schema_validator.py <url>
    python schema_validator.py <schema.json>
    cat schema.json | python schema_validator.py --stdin
"""

import sys
import json
import re

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: E402,F401  python -I leaves out user site-packages (RSO-012)

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("ERROR: Required packages not installed. Run: pip install -r requirements.txt")
    sys.exit(1)


# Required fields per schema type
REQUIRED_FIELDS = {
    "Organization": ["name", "url"],
    "LocalBusiness": ["name", "address", "telephone"],
    "Article": ["headline", "author", "datePublished"],
    "Product": ["name", "description"],
    "WebSite": ["name", "url"],
    "BreadcrumbList": ["itemListElement"],
    "FAQPage": ["mainEntity"],
    "HowTo": ["name", "step"],
    "Person": ["name"],
    "WebPage": ["name"],
}

# Recommended fields per schema type
RECOMMENDED_FIELDS = {
    "Organization": ["logo", "sameAs", "description", "contactPoint"],
    "LocalBusiness": ["openingHoursSpecification", "geo", "priceRange", "image"],
    "Article": ["image", "publisher", "dateModified", "description"],
    "Product": ["offers", "image", "brand", "review", "aggregateRating"],
    "WebSite": ["potentialAction"],
}


def _scripts(url):
    resp = requests.get(url, headers={
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
    }, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    return soup.find_all("script", type="application/ld+json")


def extract_schemas_from_url(url: str) -> list:
    """Compatibility API for callers that need just the decoded objects."""
    try:
        scripts = _scripts(url)
    except requests.RequestException as exc:
        print(f"Error fetching {url}: {exc}", file=sys.stderr)
        return []
    schemas = []
    for script in scripts:
        try:
            data = json.loads(script.string or "")
        except json.JSONDecodeError as exc:
            print(f"Invalid JSON-LD: {exc}", file=sys.stderr)
            continue
        schemas.extend(data if isinstance(data, list) else [data])
    return schemas


def validate_json(text, path="$"):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        error = validate_schema(None, path)
        error["errors"] = [f"Invalid JSON-LD: {exc}"]
        return [error]
    return validate_document(data, path)


def validate_url(url):
    """Keep script indexes in paths, including malformed JSON-LD blocks."""
    results = []
    for i, script in enumerate(_scripts(url)):
        results.extend(validate_json(script.string or "", f"$[{i}]"))
    return results


def validate_document(data, path="$", context=None, graph=None) -> list[dict]:
    """Read top-level arrays and graph containers, with one local ID index per graph.

    Inherit schema.org context values only. No remote context loading, JSON-LD
    expansion, or recursive reference substitution.
    """
    # Index fragments before validating, including forward references across
    # sibling containers of the same named graph. Only field presence matters.
    indexes = {}
    rows = []

    def collect(value, path, inherited, name, scope):
        items = value if isinstance(value, list) else [value]
        index = indexes.setdefault(scope, {})
        for i, node in enumerate(items):
            location = f"{path}[{i}]" if isinstance(value, list) else path
            if isinstance(node, dict):
                if "@context" not in node and inherited is not None:
                    node = {"@context": inherited, **node}
                if "@graph" in node:
                    key = node.get("@id", name)
                    invalid = "@id" in node and not isinstance(key, str)
                    if invalid and "@type" not in node:
                        issue = validate_schema(node, location, name, index)
                        issue["errors"] = ["Expected a string @id"]
                        rows.append((None, issue, None, None))
                    elif "@type" in node:
                        rows.append((location, node, name, index))
                    child_scope = object() if invalid else (key if "@id" in node else scope)
                    collect(node["@graph"], location + '["@graph"]', node.get("@context"),
                            None if invalid else key, child_scope)
                    continue
                ref = node.get("@id")
                if isinstance(ref, str) and any(k not in ("@context", "@id") for k in node):
                    index.setdefault(ref, {}).update(node)
            rows.append((location, node, name, index))

    collect(data, path, context, graph, graph)
    results = []
    for location, node, name, index in rows:
        if location is None:
            results.append(node)
            continue
        if isinstance(node, dict) and "@graph" not in node and isinstance(node.get("@id"), str):
            # Validate each fragment against its own graph's fields. Explicit
            # values (including invalid ones) on this row take precedence.
            merged = index.get(node["@id"], {})
            node = {**{k: v for k, v in merged.items() if k != "@context"}, **node}
        results.append(validate_schema(node, location, name, index))
    return results


def validate_schema(schema, path="$", graph=None, by_id=None) -> dict:
    """Check one node against local field rules, independent of rich results."""
    result = {
        "path": path,
        "graph": graph,
        "type": "Unknown",
        "rule_status": "invalid_node",
        "rich_result_eligible": None,
        "valid": True,
        "errors": [],
        "warnings": [],
        "info": [],
    }

    if not isinstance(schema, dict):
        result["errors"].append("Expected a JSON-LD object")
        result["valid"] = False
        return result
    if "@id" in schema:
        result["@id"] = schema["@id"]
        if not isinstance(schema["@id"], str):
            result["errors"].append("Expected a string @id")
            result["valid"] = False
    result["type"] = schema.get("@type", "Unknown")
    types = schema.get("@type", [])
    if not isinstance(types, list):
        types = [types]

    # Check @context
    if not schema.get("@context"):
        result["errors"].append("Missing @context (should be 'https://schema.org')")
        result["valid"] = False
    elif "schema.org" not in str(schema.get("@context", "")):
        result["warnings"].append(f"Unexpected @context: {schema['@context']}")

    # Check @type
    if not types or not all(isinstance(t, str) and t.strip() for t in types):
        result["errors"].append("Missing @type" if not types else "Invalid @type")
        result["valid"] = False
        return result

    supported = set(REQUIRED_FIELDS) | set(RECOMMENDED_FIELDS)
    result["rule_status"] = "checked" if supported.intersection(types) else "unsupported"
    for t in dict.fromkeys(types):
        if t not in supported:
            result["info"].append(f"No local field rules for {t}")
        else:
            _check_fields(schema, t, result, by_id or {})
    for key in ("warnings", "errors", "info"):
        result[key] = list(dict.fromkeys(result[key]))
    return result


def _check_fields(schema, schema_type, result, by_id):

    # Check required fields
    required = REQUIRED_FIELDS.get(schema_type, [])
    for field in required:
        if field not in schema or not schema[field]:
            result["errors"].append(f"Missing required field: {field}")
            result["valid"] = False

    # Check recommended fields
    recommended = RECOMMENDED_FIELDS.get(schema_type, [])
    for field in recommended:
        if field not in schema:
            result["warnings"].append(f"Missing recommended field: {field}")

    # Type-specific checks
    if schema_type == "Article":
        if "datePublished" in schema:
            date = schema["datePublished"]
            if not re.match(r'\d{4}-\d{2}-\d{2}', str(date)):
                result["warnings"].append(f"datePublished format should be YYYY-MM-DD, got: {date}")

    if schema_type in ("Organization", "LocalBusiness"):
        if "sameAs" in schema:
            same_as = schema["sameAs"]
            if isinstance(same_as, list) and len(same_as) > 0:
                result["info"].append(f"sameAs has {len(same_as)} social profiles")
            elif isinstance(same_as, str):
                result["warnings"].append("sameAs should be an array of URLs")

    if schema_type == "Product":
        if "offers" in schema:
            offers = schema["offers"]
            if isinstance(offers, dict):
                if set(offers) == {"@id"}:
                    ref = offers["@id"]
                    if not isinstance(ref, str) or ref not in by_id:
                        result["warnings"].append(f"Unresolved offers @id: {ref}")
                        return
                    offers = by_id[ref]
                if "price" not in offers and "lowPrice" not in offers:
                    result["warnings"].append("Product offers missing price/lowPrice")
                if "priceCurrency" not in offers:
                    result["warnings"].append("Product offers missing priceCurrency")


def format_report(results: list, source: str = "") -> str:
    """Format validation results as markdown."""
    lines = [
        f"# Schema Markup Validation Report",
        f"" if not source else f"**Source**: {source}",
        f"**Schemas found**: {len(results)}",
        "Local field checks only. Rich result eligibility is not assessed.",
        f"",
    ]

    for i, result in enumerate(results, 1):
        status = "[PASS] Field checks" if result["valid"] else "[CRIT] Invalid"
        if result["valid"] and result.get("rule_status") == "unsupported":
            status = "[INFO] No local rules"
        lines.extend([
            f"## {i}. {result['type']} - {status}",
            f"Location: {result.get('path', '$')}",
            f"",
        ])
        if result["errors"]:
            lines.append("### Errors")
            for err in result["errors"]:
                lines.append(f"- [CRIT] {err}")
            lines.append("")
        if result["warnings"]:
            lines.append("### Warnings")
            for warn in result["warnings"]:
                lines.append(f"- [WARN] {warn}")
            lines.append("")
        if result["info"]:
            for info in result["info"]:
                lines.append(f"- [INFO] {info}")
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2 and "--stdin" not in sys.argv:
        print("Usage: python schema_validator.py <url|file.json|--stdin>")
        sys.exit(1)

    if "--stdin" in sys.argv:
        source = "stdin"
        results = validate_json(sys.stdin.read())
    elif sys.argv[1].startswith("http"):
        source = sys.argv[1]
        try:
            results = validate_url(source)
        except requests.RequestException as exc:
            print(f"Error fetching {source}: {exc}", file=sys.stderr)
            sys.exit(1)
    else:
        source = sys.argv[1]
        with open(source, "r", encoding="utf-8-sig") as f:
            results = validate_json(f.read())

    if not results:
        print(f"No schema markup found in {source}")
        sys.exit(0)

    output_format = "markdown"
    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        if idx + 1 < len(sys.argv):
            output_format = sys.argv[idx + 1]

    if output_format == "json":
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print(format_report(results, source))
