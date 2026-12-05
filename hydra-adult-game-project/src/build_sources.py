#!/usr/bin/env python3
"""Build an adult-game discovery catalogue and a Hydra download source.

itch.io is ingested from public adult-tag RSS feeds. F95zone and Nutaku
listings are added through the auditable CSV import. Hydra download links
are an explicit allow-list in data/approved-downloads.csv.
"""
from __future__ import annotations

import csv
import html
from urllib.parse import urlsplit
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import feedparser

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.json"
COMMUNITY_CSV = ROOT / "data" / "community-listings.csv"
DOWNLOADS_CSV = ROOT / "data" / "approved-downloads.csv"
CATALOGUE_OUT = ROOT / "catalogue.json"
HYDRA_OUT = ROOT / "hydra-source.json"

ALLOWED_PLATFORMS = {"itch.io", "F95zone", "Nutaku"}
SUPPORTED_PREFIXES = (
    "magnet:",
    "https://gofile.io",
    "https://pixeldrain.com/",
    "https://www.mediafire.com",
    "https://fuckingfast.co/",
    "https://www.rootz.so/",
    "https://archive.org/download/",
    "https://datanodes.to",
    "https://vikingfile.com/",
    "https://1fichier.com/",
)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return value[:10]


def hydra_datetime(value: str) -> str:
    """Hydra expects an ISO-8601 uploadDate; normalise date-only CSV values."""
    parsed = parse_date(value) or datetime.now(timezone.utc).date().isoformat()
    return f"{parsed}T00:00:00.000Z"


def load_itch(config: dict) -> list[dict]:
    items: list[dict] = []
    for feed_url in config.get("itch_rss_feeds", []):
        parsed = feedparser.parse(feed_url)
        if parsed.bozo and not parsed.entries:
            print(f"WARNING: could not read RSS feed: {feed_url}", file=sys.stderr)
            continue
        for entry in parsed.entries[: int(config.get("max_items_per_feed", 250))]:
            link = (entry.get("link") or "").strip()
            title = re.sub(r"\s+", " ", (entry.get("title") or "").strip())
            if not title or not link.startswith("https://"):
                continue
            published = entry.get("published_parsed") or entry.get("updated_parsed")
            date = ""
            if published:
                date = datetime(*published[:6], tzinfo=timezone.utc).date().isoformat()
            summary = re.sub(r"<[^>]+>", " ", entry.get("summary", ""))
            summary = re.sub(r"\s+", " ", html.unescape(summary)).strip()[:500]
            items.append({
                "platform": "itch.io",
                "title": title,
                "url": link,
                "release_date": date,
                "description": summary,
                "adult": True,
                "game_type": "Unknown",
            })
    return items


def load_community() -> list[dict]:
    result = []
    for row in read_csv(COMMUNITY_CSV):
        platform = row.get("platform", "")
        title = row.get("title", "")
        url = row.get("url", "")
        adult = row.get("adult", "").lower() == "true"
        # This project is specifically an adult catalogue: require an explicit
        # adult=true declaration rather than guessing from a game's name.
        if platform not in ALLOWED_PLATFORMS or not title or not url.startswith("https://") or not adult:
            continue
        result.append({
            "platform": platform,
            "title": title,
            "url": url,
            "release_date": parse_date(row.get("release_date", "")),
            "description": row.get("description", "")[:500],
            "adult": True,
            "game_type": row.get("game_type", "Unknown") or "Unknown",
        })
    return result


def valid_hydra_uri(uri: str) -> bool:
    uri = uri.strip()
    if uri.startswith("magnet:"):
        return True
    try:
        parsed = urlsplit(uri)
        if parsed.scheme != "https" or parsed.username or parsed.password:
            return False
        return any(parsed.hostname == urlsplit(prefix).hostname and parsed.path.startswith(urlsplit(prefix).path) for prefix in SUPPORTED_PREFIXES if prefix.startswith("https://"))
    except ValueError:
        return False


def load_approved_downloads() -> list[dict]:
    grouped: dict[tuple[str, str, str], dict] = {}
    for row in read_csv(DOWNLOADS_CSV):
        title = row.get("title", "")
        size = row.get("file_size", "")
        uri = row.get("uri", "")
        date = hydra_datetime(row.get("upload_date", ""))
        if not title or not valid_hydra_uri(uri):
            if uri:
                print(f"Skipping unsupported Hydra URI for: {title}", file=sys.stderr)
            continue
        key = (title, size, date)
        grouped.setdefault(key, {
            "title": title,
            "fileSize": size or "Unknown",
            "uris": [],
            "uploadDate": date,
        })
        if uri not in grouped[key]["uris"]:
            grouped[key]["uris"].append(uri)
    return list(grouped.values())


def apply_approved_artwork(items: list[dict]) -> None:
    """Import manually reviewed, authorised, non-explicit artwork metadata."""
    approved = {}
    for row in read_csv(ROOT / "data" / "approved-artwork.csv"):
        if row.get("approved", "").lower() != "true":
            continue
        def valid_image(value: str) -> bool:
            try:
                url = urlsplit(value)
                return url.scheme == "https" and url.hostname == "img.itch.zone" and not url.username and not url.password
            except ValueError:
                return False
        cover = row.get("cover_url", "")
        screenshots = list(dict.fromkeys(u.strip() for u in row.get("screenshot_urls", "").split("|") if valid_image(u.strip())))[:12]
        approved[row.get("game_url", "").rstrip("/")] = {
            **({"cover_url": cover} if valid_image(cover) else {}),
            **({"screenshot_urls": screenshots} if screenshots else {}),
        }
    for item in items:
        item.pop("cover_url", None)
        item.pop("screenshot_urls", None)
        item.update(approved.get(item["url"].rstrip("/"), {}))


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    fresh = load_itch(config)
    if not fresh:
        raise RuntimeError("No feed entries received; preserving published catalogue")
    catalogue = fresh + load_community()

    unique = {}
    previous = json.loads(CATALOGUE_OUT.read_text(encoding="utf-8")) if CATALOGUE_OUT.exists() else {"items": []}
    today = datetime.now(timezone.utc).date().isoformat()
    for item in previous.get("items", []):
        if item.get("platform") == "itch.io" and item.get("adult") is True:
            item.setdefault("first_seen", today)
            unique[(item["platform"], item["url"].rstrip("/"))] = item
    for item in catalogue:
        key = (item["platform"], item["url"].rstrip("/"))
        item["first_seen"] = unique.get(key, {}).get("first_seen", today)
        item["last_seen"] = today
        unique[key] = item
    catalogue = sorted(unique.values(), key=lambda x: (x["platform"].lower(), x["title"].lower()))

    apply_approved_artwork(catalogue)

    catalogue_payload = {
        "name": config.get("catalogue_title", "Adult Games Catalogue"),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "count": len(catalogue),
        "items": catalogue,
    }
    CATALOGUE_OUT.write_text(
        json.dumps(catalogue_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    hydra_payload = {
        "name": config.get("source_name", "Curated downloads"),
        "downloads": load_approved_downloads(),
    }
    HYDRA_OUT.write_text(
        json.dumps(hydra_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Catalogue: {len(catalogue)} adult listings")
    print(f"Hydra source: {len(hydra_payload['downloads'])} approved downloads")
    print(f"Wrote {CATALOGUE_OUT.name} and {HYDRA_OUT.name}")


if __name__ == "__main__":
    main()
