"""Local evidence tools. One bounded UTF-8 JSON request on stdin. No path expansion."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import json

from so_site_crawl import compare, crawl, monitor
from so_site_market import (
    catalog,
    competitor,
    reconcile,
    rollback_plan,
    simulate,
    sync_plan,
)
from so_site_search import overlap, page_plan


def run(payload: dict) -> dict:
    op = payload["op"]
    if op in ("catalog_live", "crawl_live"):
        from so_site_online import catalog_live, crawl_live

        return {"catalog_live": catalog_live, "crawl_live": crawl_live}[op](payload)
    handlers = (
        crawl,
        compare,
        monitor,
        overlap,
        page_plan,
        catalog,
        reconcile,
        competitor,
        sync_plan,
        simulate,
        rollback_plan,
    )
    for fn in handlers:
        if op == fn.__name__:
            return fn(payload)
    raise ValueError("unsupported operation")


def main():
    try:
        raw = sys.stdin.buffer.read(64 * 1024**2 + 1)
        if len(raw) > 64 * 1024**2:
            raise ValueError("request too large")
        print(json.dumps(run(json.loads(raw.decode("utf-8-sig"))), allow_nan=False))
    except Exception as e:  # noqa: BLE001 - redact context at CLI boundary
        print(json.dumps({"status": "failed", "reason": type(e).__name__}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
