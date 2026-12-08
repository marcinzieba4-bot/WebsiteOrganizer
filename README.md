# WebsiteOrganizer — zembihf.xyz

## Where the newest site code is

zembihf.xyz is a static Next.js export in S3, `s3bucketmz/veerock-site/static/`, served by
CloudFront distribution `E15IJW4438D21G`. Since Sept 2026 no repository holds a full build. Each
strategy repo patches the live files in place with its own `deploy_site.py` (for example
HyperliquidFunding_Levg, NQPyramidingUP, DailyETHStrangle, DispersionForRetail). So **the live
S3 files are the newest code**. Always fetch them right before patching. The last Next.js source
is `WebSite_Adv_1` (Sept 1 2026), and it is out of date.

The header is drawn in three places:
1. `_next/static/chunks/app/layout-<hash>.js`, the client component with the nav list. It is
   cached for a year as "immutable", so a changed copy needs a new file name. Every `.html` and RSC
   `.txt` that loads it must point at the new name.
2. The server-rendered `<nav class="hidden md:flex items-center gap-2">` in about 240 pages: the
   Next pages, `strategies/` and `strategies/insidespx-momentum/`.
3. The inline mobile-menu script (`menu.innerHTML='...'`) of the hand-built pages `strategies/`
   and `strategies/insidespx-momentum/`.

The site stylesheet `_next/static/css/<hash>.css` is also "immutable", and the same pages load it.

## deploy_nav_tabs.py: header tabs

The header tabs are **Systematic Strategies**, **Discretionary AI Strategies** and **Research**.
On desktop the first two labels wrap onto two lines.
- **Systematic Strategies** links to `/strategies/`. Everything from the old single "Strategies" tab is there.
- **Discretionary AI Strategies** links to `/discretionary-ai/`, which shows "Coming soon" for now.
  It is drawn as a fancy button: an animated gold gradient border, a twinkling sparkle and a gold
  gradient label, with a glow and a shine sweep on hover. On its own page it is solid gold.
  Its CSS classes are `zhf-ai-*`, kept in a renamed copy of the stylesheet. `/fundamentals/` (its
  first name) redirects there.

The script always rebuilds the header chunk and the stylesheet from the original build files
(`layout-50a1d556c40c8dc0.js`, `81d3adbfa2fb6f6d.css`, never deleted). It then points every page
that loads them at the new names, so it is safe to run again.

```bash
python3 deploy_nav_tabs.py --dry-run
```

```bash
python3 deploy_nav_tabs.py
```

The first command writes the patched files to `out/` and uploads nothing. The second backs each
file up to `veerock-site/backups/<UTC>-…`, uploads, and invalidates `/*`. Credentials are read from
`AWS_Key` / `AWS_Pass`.

### Publish log
- 2026-12-08 21:50 UTC: first version, with tabs "Systematic Strategies" and "Fundamentals by AI
  Strategies" (`/fundamentals/`). 476 pages, chunk `layout-d52fff8b2e149a42.js`. Backups are under
  `veerock-site/backups/20261208T215024Z-`. To undo, copy those backups back and invalidate `/*`.
- 2026-12-08 21:59 UTC: "Discretionary AI Strategies" with the fancy button (`/discretionary-ai/`;
  `/fundamentals/` now redirects there). 476 pages, chunk `layout-3a31b93190b72b59.js`, stylesheet
  `9581c49e3fda8401.css`. Backups are under `veerock-site/backups/20261208T215903Z-`.

Not changed: the "Strategies" breadcrumbs on the strategy report pages, which still link to
`/strategies/`, and the footer "Our Offer → Strategies" link (`href="#"`).
