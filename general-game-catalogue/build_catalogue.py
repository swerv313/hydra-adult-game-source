#!/usr/bin/env python3
"""Independent, general-audience game metadata catalogue builder."""
from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10000
GENERAL = {"general", "everyone", "e", "e10+", "pegi 3", "pegi 7"}
BLOCKED = {"adult", "erotic", "nsfw", "porn", "pornographic", "sexual content", "explicit", "18+"}


def clean(value, limit=4000):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value))).strip()[:limit]


def https_url(value):
    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError("invalid HTTPS URL")
    p = urlsplit(value.strip())
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("invalid HTTPS URL")
    if p.port not in (None, 443) or any(c.isspace() for c in value):
        raise ValueError("invalid HTTPS URL")
    return urlunsplit(("https", p.hostname.lower(), p.path.rstrip("/") or "/", p.query, ""))


def date_only(value):
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        try:
            return parsedate_to_datetime(value).date().isoformat()
        except (ValueError, TypeError, OverflowError):
            return ""


def strings(value):
    if isinstance(value, str):
        value = value.split("|")
    return [v.strip() for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def normalize(row, source, today):
    if not isinstance(row, dict):
        raise ValueError("row must be an object")
    audience = clean(row.get("audience") or source.get("audience"), 50).casefold()
    adult = row.get("adult")
    if audience not in GENERAL or (adult is not None and str(adult).lower() not in {"false", "0", ""}):
        raise ValueError("general-audience classification required")
    tags = list(dict.fromkeys(clean(t, 100) for t in strings(row.get("tags")) if clean(t, 100)))[:50]
    if any(t.casefold() in BLOCKED for t in tags):
        raise ValueError("restricted tag")
    title = clean(row.get("title"), 300)
    platform = clean(row.get("platform") or source.get("platform"), 100)
    if not title or not platform:
        raise ValueError("missing title or platform")
    item = {
        "platform": platform, "title": title, "url": https_url(row.get("url")),
        "description": clean(row.get("description")), "release_date": date_only(row.get("release_date")),
        "tags": tags, "adult": False, "game_type": clean(row.get("game_type"), 50) or "Unknown",
        "first_seen": today, "last_seen": today,
    }
    # Only metadata explicitly approved for reuse; do not retrieve the artwork itself.
    if source.get("artwork_approved") is True and str(row.get("artwork_approved", "false")).lower() == "true":
        if row.get("cover_url"):
            item["cover_url"] = https_url(row["cover_url"])
        images = strings(row.get("screenshot_urls"))
        if images:
            item["screenshot_urls"] = list(dict.fromkeys(https_url(u) for u in images))[:12]
    return item


class NoCrossOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a, b = urlsplit(req.full_url), urlsplit(newurl)
        if (a.scheme, a.hostname, a.port or 443) != (b.scheme, b.hostname, b.port or 443):
            raise ValueError("cross-origin redirect denied")
        https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(source):
    url = source["url"]
    https_url(url)
    headers = {"User-Agent": "GeneralGameMetadataCatalogue/1.0", "Accept": "application/json, application/rss+xml, application/atom+xml, text/xml"}
    env = source.get("bearer_token_env")
    if env:
        token = os.environ.get(env)
        if not token:
            raise ValueError("configured API token missing")
        headers["Authorization"] = "Bearer " + token
    with build_opener(NoCrossOriginRedirect()).open(Request(url, headers=headers), timeout=20) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("response exceeds size limit")
    return raw


def lookup(value, path):
    for part in path.split(".") if path else []:
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def rss_rows(raw):
    if re.search(br"<!\s*(DOCTYPE|ENTITY)", raw, re.I):
        raise ValueError("XML declarations not supported")
    root = ET.fromstring(raw)
    def name(node):
        return node.tag.rsplit("}", 1)[-1]
    for entry in root.iter():
        if name(entry) not in {"item", "entry"}:
            continue
        values = {}
        tags = []
        for child in entry:
            key = name(child)
            value = "".join(child.itertext())
            if key == "link":
                if child.get("rel", "alternate") == "alternate":
                    values["url"] = child.get("href") or value
            elif key == "category":
                tags.append(child.get("term") or value)
            elif key in {"title", "description", "summary", "published", "updated", "pubDate"}:
                values[key] = value
        yield {
            "title": values.get("title"), "url": values.get("url"),
            "description": values.get("description") or values.get("summary"),
            "release_date": values.get("published") or values.get("pubDate") or values.get("updated"),
            "tags": tags,
        }


def read_rows(source, root):
    kind = source["type"]
    if kind in {"csv", "json"}:
        path = (root / source["path"]).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("import path outside project")
        with path.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("file exceeds size limit")
    elif kind in {"rss", "api"}:
        if source.get("authorized") is not True:
            raise ValueError("remote source requires authorization declaration")
        raw = fetch(source)
    else:
        raise ValueError("unknown source type")
    if kind == "csv":
        yield from csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    elif kind == "rss":
        yield from rss_rows(raw)
    else:
        rows = lookup(json.loads(raw), source.get("items_path", ""))
        if not isinstance(rows, list):
            raise ValueError("JSON items path must resolve to an array")
        fields = source.get("fields")
        for row in rows:
            if fields and isinstance(row, dict):
                yield {target: lookup(row, path) for target, path in fields.items()}
            else:
                yield row


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    temp.replace(path)


def build(config, root=ROOT):
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    output = root / "catalogue.json"
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"items": []}
    old = {(i["platform"].casefold(), https_url(i["url"])): i for i in previous["items"]}
    unique = {}
    reports = []
    failed = False
    ids = set()
    for source in config["sources"]:
        if source.get("enabled") is not True:
            continue
        source_id = source["id"]
        if source_id in ids:
            raise ValueError("duplicate source id")
        ids.add(source_id)
        report = {"id": source_id, "read": 0, "accepted": 0, "rejected": 0, "duplicates": 0, "status": "ok"}
        try:
            for row in read_rows(source, root):
                if report["read"] >= MAX_ROWS:
                    raise ValueError("source exceeds row limit")
                report["read"] += 1
                try:
                    item = normalize(row, source, today)
                except (ValueError, TypeError, AttributeError):
                    report["rejected"] += 1
                    continue
                report["accepted"] += 1
                key = (item["platform"].casefold(), item["url"])
                if key in unique:
                    report["duplicates"] += 1
                    existing = unique[key]
                    existing["tags"] = list(dict.fromkeys(existing["tags"] + item["tags"]))[:50]
                    for k, v in item.items():
                        if not existing.get(k) and v:
                            existing[k] = v
                else:
                    item["first_seen"] = old.get(key, {}).get("first_seen", today)
                    unique[key] = item
            if source["type"] in {"rss", "api"} and not report["accepted"]:
                raise ValueError("remote source returned no accepted rows")
        except Exception as exc:
            # No raw exception messages: URLs or API credentials could be included.
            report.update(status="error", error=type(exc).__name__)
            failed = True
        reports.append(report)
    items = sorted(unique.values(), key=lambda i: (i["platform"].casefold(), i["title"].casefold(), i["url"]))
    report = {"generatedAt": now.isoformat(), "status": "error" if failed else "ok", "count": len(items), "sources": reports}
    write_json(root / "import-report.json", report)
    if failed:
        raise RuntimeError("One or more sources failed; previous catalogue preserved")
    payload = {"name": config.get("name", "General Games Catalogue"), "generatedAt": now.isoformat(), "count": len(items), "items": items}
    write_json(output, payload)
    return payload


if __name__ == "__main__":
    try:
        result = build(json.loads((ROOT / "config.json").read_text(encoding="utf-8")))
        print("Catalogue entries:", result["count"])
    except Exception as exc:
        print("Import failed:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
