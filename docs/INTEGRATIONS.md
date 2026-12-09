# Super Pack Center: integrations and settings

This folder is not published (`.htaccess` returns 404 for `/docs/`).

## How the site is built

- Static HTML, no build step. Pushing to `main` deploys to Hostinger automatically.
- After adding or editing a coloring page, run `python3 tools/build_catalog.py` from the repo root. It refreshes:
  - `data/catalog.json` (library, favorites, coloring tool);
  - thumbnails in `previews/thumbs/` (JPG + WebP);
  - A4 PDFs in `packs/singles-a4/` and `packs/a4/`;
  - `/coloring-pages/`, `/color-online/` and `/favorites/`;
  - the menu, action bars and badges on every page;
  - the sitemap entries for the new pages.
- Shared front-end files: `assets/platform.css`, `assets/platform.js`, `assets/color.js`, `assets/ads-config.js`.

## Google Analytics 4 (already active)

- Measurement ID: `G-QSXKHYDLJT`, loaded with Consent Mode v2 (the cookie banner sets `spc_consent`).
- Events sent by the site:

| Event | When |
|---|---|
| `pdf_download` | Any PDF link is clicked |
| `pdf_format` | A PDF link is clicked; parameter `format` = `letter` or `a4` |
| `print_click` | The Print button on a coloring page |
| `color_online_start` | A picture opens in the coloring tool |
| `color_save_png` | Save PNG in the coloring tool |
| `color_print` | Print in the coloring tool |
| `color_clear` | Clear in the coloring tool |
| `search` | Library search (`search_term`) |
| `library_filter` | Topic, age, difficulty or sort changed |
| `favorite_add` / `favorite_remove` | Heart button |
| `share` | Share buttons (`method`) |
| `affiliate_click` | Amazon / Etsy links |
| `pinterest_save` | Pinterest buttons |

- Suggested key events in GA4 (Admin > Events): `pdf_download`, `color_save_png`, `affiliate_click`.

## Google AdSense (prepared, OFF)

1. Apply at adsense.google.com with superpackcenter.com and wait for approval.
2. In AdSense, create display ad units for these positions: `home`, `library`, `category`, `single`.
3. Edit `assets/ads-config.js`:
   - set `client` to your publisher ID (`ca-pub-` followed by 16 digits);
   - add each slot ID;
   - set `enabled: true`.
4. Ads load only for visitors who clicked "Accept", and they are requested as non-personalized ads.
5. Child-directed content. The site is written for parents and teachers, but kids may use the coloring tool:
   - in AdSense, review **Blocking controls** and **Tag for child-directed treatment** if Google asks;
   - keep sensitive ad categories blocked;
   - never place ads inside the coloring tool or next to download buttons.
6. Add `ads.txt` at the site root with the line AdSense shows you after approval.

## Google Search Console

- Property: superpackcenter.com.
- Sitemap: `https://superpackcenter.com/sitemap.xml`.
- After big changes, request indexing for `/coloring-pages/` and `/color-online/`.

## Affiliates

- Amazon tag: `superpackcent-20` (disclosure at `/affiliate-disclosure/`).
- Etsy links go through Rakuten deeplinks (`id=X2ogelLAtjk`, `mid=54061`).

## Premium collections (structure only)

There are no payments on the site. A future premium pack would be:

- a page under `/printables/<pack>/`;
- a PDF in `packs/`;
- a checkout link from a store (Etsy, Gumroad or similar) that you set up yourself.

## Not configured (needs your accounts)

- AdSense publisher ID and slot IDs.
- `ads.txt`.
- Any payment or store checkout.
