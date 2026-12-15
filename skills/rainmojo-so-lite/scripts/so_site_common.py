"""Stateless utilities shared by local readers."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "timestamp requires UTC offset")
    return int(parsed.timestamp())


def utc():
    return datetime.now(timezone.utc).isoformat()


def table(rows):
    if isinstance(rows, str):
        stream = csv.DictReader(
            io.StringIO(rows.lstrip("\ufeff"), newline=""), strict=True
        )
        fields = stream.fieldnames
        require(
            fields and all(fields) and len(set(fields)) == len(fields),
            "invalid CSV header",
        )
        rows = list(stream)
        require(
            all(None not in row and None not in row.values() for row in rows),
            "ragged CSV",
        )
    require(
        isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
        "expected rows or CSV text",
    )
    return rows


def urlkey(url, base=""):
    require(
        isinstance(url, str) and "\\" not in url and not any(ord(c) < 32 for c in url),
        "unsafe URL",
    )
    u = urlsplit(urljoin(base, url.strip()))
    require(
        u.scheme in ("http", "https")
        and u.hostname
        and u.username is None
        and not any(c.isspace() for c in u.netloc),
        "expected public URL",
    )
    host = u.hostname.encode("idna").decode().lower()
    if ":" in host:
        host = "[" + host + "]"
    if u.port is not None and u.port != {"https": 443, "http": 80}[u.scheme]:
        host += ":" + str(u.port)
    return u._replace(fragment="", netloc=host, path=u.path or "/").geturl()


def root(site):
    u = urlsplit(urlkey(site))
    return u._replace(path="/", query="").geturl()
