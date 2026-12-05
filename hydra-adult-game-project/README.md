# Hydra Adult Game Companion Source

This repository builds two separate JSON files:

- `hydra-adult-game-project/catalogue.json`: adult-game discovery listings from itch.io, plus manually curated F95zone and Nutaku listings.
- `hydra-adult-game-project/hydra-source.json`: a Hydra-compatible download source containing only links explicitly added to the approved-download CSV.

## Important Hydra limitation

Hydra's official Download Sources feature reads a JSON file with a top-level `name` and `downloads` array. Each download needs `title`, `fileSize`, `uris`, and an ISO-8601 `uploadDate`. Hydra matches each title to its own game catalogue. A source does **not** create new game entries, and browser-only titles will not become PC downloads.

Official format and supported hosts: https://hydralauncher.gg/docs/download-sources

## Collection approach

- **itch.io:** public RSS feeds for the Adult and Erotic tags are configured in `config.json`. itch.io documents that browse-page URLs can be converted to RSS by appending `.xml`.
- **F95zone:** add listings you are permitted to use to `data/community-listings.csv`. This starter does not log in, scrape member-only pages, bypass access controls, or fetch forum attachments.
- **Nutaku:** add public game-page listings you are permitted to use to the same CSV. Browser games are catalogue entries, not PC installers.

For F95zone and Nutaku, the CSV importer requires `adult=true`. This avoids guessing age classification from a title. Only include lawful adult content involving adults.

itch.io RSS reference: https://itch.io/updates/rss-feeds-for-browsing-games

## Repository layout

The project currently lives in `hydra-adult-game-project/`. The scheduled workflow is stored at the repository-root `.github/workflows/daily-update.yml`.

## Setup and publishing

The Hydra source URL must be publicly reachable without a login. A private GitHub repository's raw file URL will not work in Hydra because Hydra cannot authenticate to your GitHub account.

You have two choices:

1. Make the repository public (the repository contents, including the catalogue, will be visible to everyone); or
2. Keep the repository private and use GitHub Pages only if your GitHub plan and Pages visibility settings allow a publicly accessible site from a private repository.

If you enable GitHub Pages from `main` and `/(root)`, the URLs will be:

- `https://YOUR-USERNAME.github.io/YOUR-REPO/hydra-adult-game-project/catalogue.json`
- `https://YOUR-USERNAME.github.io/YOUR-REPO/hydra-adult-game-project/hydra-source.json`

For a public repository, the raw JSON URL is also available:

- `https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-REPO/main/hydra-adult-game-project/hydra-source.json`

## Add the source to Hydra

1. Open Hydra → **Settings → Download sources**.
2. Choose **Add source**.
3. Paste the public direct URL to `hydra-source.json`.
4. Add it, then choose **Sync sources**.

The download list starts empty. Only links in `data/approved-downloads.csv` are included. Add only links you are legally entitled to use. Ordinary store or forum pages are not supported download URIs.

## Add F95zone and Nutaku catalogue listings

Edit `data/community-listings.csv`, adding one row per listing:

```csv
platform,title,url,release_date,description,adult,game_type
F95zone,Example title,https://example.com/game-page,2026-01-01,Short description,true,PC
Nutaku,Example browser title,https://www.nutaku.net/games/example/,2026-01-01,Short description,true,Browser
```

Only rows with `adult=true` are included.

## Approve a Hydra-compatible download

Edit `data/approved-downloads.csv`:

```csv
title,file_size,uri,upload_date,notes
Example title,1.2 GB,https://gofile.io/d/REPLACE_WITH_AUTHORISED_LINK,2026-01-01,Official creator download
```

The URI must use one of Hydra's currently supported hosters or a magnet link. Check the official documentation before adding a host. Do not add pirated, leaked, paywall-bypassed, or unauthorised downloads.

For multipart releases, use one row per part with the same title, file size and date; the generator groups their URIs together.

## Daily updates

GitHub Actions runs daily at 02:15 UTC and can also be started manually from the repository's **Actions** tab. It refreshes the configured itch.io RSS feeds and rebuilds both JSON files. F95zone and Nutaku CSV entries are retained until you edit them.

## Local test

Python 3.11+:

```bash
python -m pip install -r hydra-adult-game-project/requirements.txt
python hydra-adult-game-project/src/build_sources.py
```

## Safety and privacy

- Never add passwords, cookies, API keys or session tokens to this repository.
- Do not automate access to private/member-only pages.
- Treat third-party download links as untrusted. Verify the uploader and scan files with security software.
- Consider repository visibility carefully: a public repository exposes the adult-game catalogue to everyone.
