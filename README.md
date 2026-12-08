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

## deploy_nav_tabs.py: Systematic Strategies + Fundamentals by AI Strategies

This script replaces the header tab "Strategies" with two tabs. Each label wraps onto two lines
on desktop:
- **Systematic Strategies** links to `/strategies/`. Everything that was under Strategies stays there.
- **Fundamentals by AI Strategies** links to the new page `/fundamentals/`, which shows "Coming soon" for now.
- **Research** stays as it was.

```bash
python3 deploy_nav_tabs.py --dry-run
```

```bash
python3 deploy_nav_tabs.py
```

The first command writes the patched files to `out/` and uploads nothing. The second backs each
file up to `veerock-site/backups/<UTC>-…`, uploads, and invalidates `/*`. The script can be run
again safely: a page that another deploy reverted is patched again. The old layout chunk stays in
S3. Credentials are read from `AWS_Key` / `AWS_Pass`.

**Published 2026-12-08 21:50 UTC.** 476 pages were patched and `fundamentals/index.html` was
created. The new chunk is `layout-d52fff8b2e149a42.js`, replacing `layout-50a1d556c40c8dc0.js`.
Backups are under `veerock-site/backups/20261208T215024Z-`. To undo, copy those backups back and
invalidate `/*`.

Not changed: the "Strategies" breadcrumbs on the strategy report pages, which still link to
`/strategies/`, and the footer "Our Offer → Strategies" link (`href="#"`).
