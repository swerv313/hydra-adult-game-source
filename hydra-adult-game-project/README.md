# Hydra Adult Game Companion Source

A small, GitHub-hosted project that builds:

- `catalogue.json`: a discovery catalogue for listings from itch.io, F95zone and Nutaku.
- `hydra-source.json`: a **separate Hydra download-source file** containing only download links you explicitly approve and are authorised to distribute/access.

## Important Hydra limitation

Hydra's official Download Sources feature reads a JSON file containing `name` and `downloads`. Each download needs a title, file size, one or more supported `uris`, and an upload date. Hydra matches the title against its own game catalogue; this source **does not add new games to Hydra's catalogue**. Unsupported hosts are ignored.

This project therefore keeps the wider discovery catalogue separate from Hydra's download-source format. Browser games and games Hydra does not recognise remain discoverable in `catalogue.json`, but will not magically become downloadable entries in Hydra.

Official format: https://hydralauncher.gg/docs/download-sources

## Sources and collection approach

- **itch.io:** reads RSS feeds. itch.io documents RSS feeds for browse pages by appending `.xml`, plus its new-games feed. Set the feed URLs you want in `config.json`. Use an adult-filtered browse page's `.xml` URL if itch.io exposes that page to your account/browser.
- **F95zone:** import listings you are permitted to use via `data/community-listings.csv`. This starter does not sign in, scrape member-only pages, bypass access controls, or download forum attachments.
- **Nutaku:** import public game-page listings you are permitted to use via `data/community-listings.csv`. This starter does not automate account access or attempt to turn browser games into PC installers.

The CSV import is deliberately straightforward and auditable. You can add entries manually as you discover them. Do not add pirated, leaked, paywall-bypassed, or unauthorised downloads.

## Setup on GitHub

1. Create a **public** GitHub repository, e.g. `hydra-adult-game-source`.
2. Upload all files from this project, preserving folder structure.
3. Open **Settings → Pages**.
4. Under **Build and deployment**, choose **Deploy from a branch**; select `main` and `/ (root)`, then Save.
5. Open **Actions** and enable workflows if GitHub prompts you.
6. Run **Build adult-game catalogues** once using **Run workflow**.
7. After it finishes, the files will be available at:
   - `https://YOUR-USERNAME.github.io/YOUR-REPO/catalogue.json`
   - `https://YOUR-USERNAME.github.io/YOUR-REPO/hydra-source.json`

GitHub Pages can take a few minutes to publish the first time.

## Add the source to Hydra

1. Open Hydra → **Settings → Download sources**.
2. Choose **Add source**.
3. Paste the direct URL to `hydra-source.json`.
4. Add it, then use **Sync sources**.

Only entries in `data/approved-downloads.csv` are written to the Hydra file. Initially it is empty, so the first generated Hydra source is safe and valid but contains no download entries.

## Add catalogue listings

Edit `data/community-listings.csv` and add one row per listing:

```csv
platform,title,url,release_date,description,adult,game_type
F95zone,Example title,https://example.com/game-page,2026-01-01,Short description,true,PC
Nutaku,Example browser title,https://www.nutaku.net/games/example/,2026-01-01,Short description,true,Browser
```

`adult` should be `true` only for content you have confirmed is intended for adults. The project does not infer age classification from names or images. Only include lawful adult content involving adults.

## Approve a Hydra-compatible download

Edit `data/approved-downloads.csv`:

```csv
title,file_size,uri,upload_date,notes
Example title,1.2 GB,https://gofile.io/d/REPLACE_WITH_AUTHORISED_LINK,2026-01-01,Official creator download
```

The URI must be a supported Hydra hoster or magnet link, and the link must be one you are legally entitled to use. Hydra currently documents supported hosters at its download-source documentation. Do not put ordinary game-page URLs in this file.

For multipart releases, use one row per part with the same title; Hydra supports multiple URIs for a single download entry.

## Daily updates

The GitHub Actions workflow runs daily at 02:15 UTC and can also be run manually. It refreshes configured itch.io RSS feeds and rebuilds both JSON files.

## Local test

Python 3.11+:

```bash
python -m pip install -r requirements.txt
python src/build_sources.py
```

Generated files are written to the repository root.

## Privacy and safety

- Never add passwords, cookies, API keys or session tokens to this repository.
- Do not automate access to private/member-only pages.
- Treat third-party download links as untrusted. Verify the uploader and scan files with your security software.
- Keep the repository private if you do not want your adult-game catalogue publicly visible. Note that GitHub Pages availability and visibility depend on your GitHub plan and repository settings.
