# AI Radar by TechniHub

A public daily view of artificial intelligence worldwide: reported harms and breakthroughs side by side, whether major AI services are responding, top models, AI agents on the web, data-centre build-out, risk signals and AI rules around the world. Every item links to its source.

Live page: https://radar.technihub.net · Published by [TechniHub](https://technihub.net), which designs control rooms for mission-critical operations and for the AI they depend on.

## How it works

- A static site (HTML and JSON files), no server, no database, no accounts, no cookies.
- A GitHub Actions workflow runs every 15 minutes: small Python scripts (standard library only) check AI services and public feeds and write JSON to `site/data/`, then the site is published with GitHub Pages.
- Hand-curated items (breakthroughs, trending topics, rules, forecasts) are researched by an AI editor (Claude, made by Anthropic) and approved by TechniHub before publishing.

| Folder | What it holds |
|---|---|
| `probe/` | Data collectors: service checks, AI Incident Database feed, data centres, agents, trends, exports |
| `site/` | The page (`index.html`), `about.html`, `embed.html` and `site/data/` JSON |
| `tests/` | Unit tests: `python3 -m unittest discover -s tests` |
| `.github/workflows/` | The 15-minute run and the Pages deploy |

## Data sources

AI Incident Database, Epoch AI, Artificial Analysis, Cloudflare Radar, DB-IP, the official MCP registry, Hugging Face, news outlets' RSS headline feeds, Hacker News (Algolia API), Bluesky (Jetstream), GitHub, arXiv, IEA, METR, Metaculus, providers' status and deprecation pages, and the sources linked on each item. Third-party data keeps its own licence.

## Corrections

Use the contact form at https://technihub.net/contact and include a link to the item. Corrections are logged with their date on the page.

## Running it

Scheduled runs are on when the repository variable `RADAR_LIVE` is `true`. Optional secrets: provider API keys (for response-time checks), `CLOUDFLARE_RADAR_TOKEN` (agent traffic layers), `CF_WEB_ANALYTICS_TOKEN` (cookie-free visitor counts). Without them the page still works with the public sources.


## Licence

Our own compilations and page text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "AI Radar by TechniHub" with a link to radar.technihub.net. Third-party data keeps its own licence, named in each download.
