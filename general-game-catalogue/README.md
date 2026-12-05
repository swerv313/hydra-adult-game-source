# General game metadata catalogue

This standalone pipeline is for authorised, general-audience game metadata only. It does not change the existing catalogue, download source or launcher. Output uses the same top-level name/generatedAt/count/items format and familiar listing fields, with tags added. The existing launcher still has its own platform and URL filters and does not read this separate output automatically.

## Configure

Edit config.json. Local CSV and JSON imports are enabled and initially empty. Each row must have title, platform, HTTPS url and an explicit general-audience classification (audience: general, everyone, E, E10+, PEGI 3 or PEGI 7). Only use metadata you have permission to republish. Optional fields: description, release_date, tags (pipe-separated in CSV or array in JSON), game_type. Artwork requires approval both on the source and the row (artwork_approved: true), and HTTPS cover_url or screenshot_urls. No image files are downloaded.

Remote source configuration:
- RSS or Atom: type rss, id, enabled, authorized, url, platform, audience. Set authorized to true only after verifying the feed terms permit republication; set audience only for a verified general-audience feed.
- JSON API: type api, same settings, optional items_path (dot-separated object path to array), optional fields (maps output names to dot-separated input paths). Optional bearer_token_env names a runtime environment variable, never a token. GitHub Actions secrets need explicit environment wiring before use.
- Local JSON supports the same items_path and fields mapping. Local imports must reside within this directory.

Remote imports are single-response, not paginated. Source-level general-audience declarations are manual attestations, not automatic content classification. Do not import unreviewed mixed-age feeds. The importer rejects explicit adult flags, unsupported audience ratings and restricted tags, but is not a content classifier.

Deduplication uses case-insensitive platform and normalized HTTPS URL (fragment and trailing slash removed, query preserved). First source wins nonempty fields; missing values and tags are merged. The first-seen date survives repeat imports. Entries absent on successful refresh are removed; if any source fails, the prior catalogue is preserved. Statistics include per-source read, accepted, rejected, duplicates and error type. Limits: 5 MiB and 10,000 rows per source, 20-second network timeout, same-origin redirects only.

## Run locally

```sh
cd general-game-catalogue
python -m unittest -v
python build_catalogue.py
```

The independent daily workflow runs tests, builds the catalogue and uploads the output/report as an Actions artifact. Successful runs also commit generated JSON files. It does not trigger a Hydra Windows build. No new remote sources are enabled by default.
