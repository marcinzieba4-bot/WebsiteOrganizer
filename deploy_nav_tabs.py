"""zembihf.xyz header: the single "Strategies" tab becomes two wrapped tabs,
"Systematic Strategies" (everything that was under Strategies, same URL /strategies/)
and "Fundamentals by AI Strategies" (new page /fundamentals/). "Research" stays.

The live site is a static Next.js export in S3 (s3bucketmz/veerock-site/static) behind
CloudFront; strategy repos patch it in place, so the live files are the newest code.
The header is drawn in three places, all patched here:
  1. the Next.js client chunk _next/static/chunks/app/layout-<hash>.js (nav item list).
     It is served "immutable", so the patched copy gets a new file name and every page
     (.html and RSC .txt) that loads it is pointed at the new name. The old chunk stays.
  2. the server-rendered <nav> in every page with the header (Next pages and the two
     hand-built pages strategies/ and strategies/insidespx-momentum/), matching what the
     new chunk renders, so hydration sees the same markup. The active tab is kept.
  3. the inline mobile-menu script of the hand-built pages.
Plus the new page fundamentals/index.html, built from the strategies/insidespx-momentum template.

  python3 deploy_nav_tabs.py --dry-run   # fetch live files, write patched copies to ./out/, upload nothing
  python3 deploy_nav_tabs.py             # back up, upload, invalidate CloudFront

Idempotent: a second run changes nothing; a page reverted by another deploy is patched again.
Every overwritten file is first copied to veerock-site/backups/<UTC>-veerock-site-static-<path>.
Credentials: AWS_Key / AWS_Pass.
"""
import concurrent.futures as cf
import hashlib
import os
import re
import sys
import time
from datetime import datetime, timezone

import boto3

BUCKET, ROOT, DIST = "s3bucketmz", "veerock-site/static/", "E15IJW4438D21G"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# (label in the mobile menu, lines on the desktop tab, href)
TABS = [
    ("Systematic Strategies", ("Systematic", "Strategies"), "/strategies"),
    ("Fundamentals by AI Strategies", ("Fundamentals by AI", "Strategies"), "/fundamentals"),
    ("Research", None, "/research"),
]
MARK = "Fundamentals by AI"

# ---------------------------------------------------------------- 1. client chunk
OLD_ITEMS = 'let i=[{label:"Strategies",href:"/strategies"},{label:"Research",href:"/research"}];'
OLD_DESK = ('children:i.map(r=>{let{label:t,href:o}=r,a=e===o||e.startsWith(o+"/");'
            'return(0,s.jsx)(n.default,{href:o,className:"px-4 py-2 rounded-full text-sm font-medium border transition-colors ".concat('
            'a?"bg-vr-gold text-vr-bg border-vr-gold":"border-vr-border text-vr-muted hover:border-vr-gold hover:text-vr-gold"),children:t},o)})')
NEW_DESK = ('children:i.map(r=>{let{label:t,href:o,lines:L}=r,a=e===o||e.startsWith(o+"/"),'
            'c=(L?"px-4 py-1 leading-tight text-center":"px-4 py-2")+" rounded-full text-sm font-medium border transition-colors ".concat('
            'a?"bg-vr-gold text-vr-bg border-vr-gold":"border-vr-border text-vr-muted hover:border-vr-gold hover:text-vr-gold");'
            'return L?(0,s.jsxs)(n.default,{href:o,className:c,children:[L[0],(0,s.jsx)("br",{}),L[1]]},o)'
            ':(0,s.jsx)(n.default,{href:o,className:c,children:t},o)})')


def new_items():
    parts = []
    for label, lines, href in TABS:
        ln = f',lines:["{lines[0]}","{lines[1]}"]' if lines else ""
        parts.append(f'{{label:"{label}"{ln},href:"{href}"}}')
    return "let i=[" + ",".join(parts) + "];"


def patch_chunk(js):
    if MARK in js:
        return js
    assert js.count(OLD_ITEMS) == 1, "nav item list not found in the layout chunk"
    assert js.count(OLD_DESK) == 1, "desktop nav render not found in the layout chunk"
    return js.replace(OLD_ITEMS, new_items()).replace(OLD_DESK, NEW_DESK)


# ---------------------------------------------------------------- 2. server-rendered nav
A_BASE = "rounded-full text-sm font-medium border transition-colors "
ON, OFF = "bg-vr-gold text-vr-bg border-vr-gold", "border-vr-border text-vr-muted hover:border-vr-gold hover:text-vr-gold"
NAV_RE = re.compile(r'<nav class="hidden md:flex items-center gap-2">(.*?)</nav>', re.S)


def nav_html(active):
    out = []
    for label, lines, href in TABS:
        pad = "px-4 py-1 leading-tight text-center " if lines else "px-4 py-2 "
        cls = pad + A_BASE + (ON if href == active else OFF)
        text = f"{lines[0]}<br/>{lines[1]}" if lines else label
        out.append(f'<a class="{cls}" href="{href}/">{text}</a>')
    return '<nav class="hidden md:flex items-center gap-2">' + "".join(out) + "</nav>"


def patch_nav(html, force_active=None):
    navs = NAV_RE.findall(html)
    if not navs:
        return html
    assert len(navs) == 1, "more than one header nav"
    links = re.findall(r'<a class="([^"]*)" href="(/[a-z]+)/">', navs[0])
    assert links and {h for _, h in links} <= {h for _, _, h in TABS}, f"unexpected nav links {links}"
    active = force_active or next((h for c, h in links if "bg-vr-gold" in c.split()), None)
    return NAV_RE.sub(lambda m: nav_html(active), html, count=1)


# ---------------------------------------------------------------- 3. hand-built mobile menu
MENU_A = '<a href="{h}/" style="display:block;padding:13px 6px;font-weight:600;font-size:15px;color:#12122a;text-decoration:none{b}">{t}</a>'
MENU_RE = re.compile(r"menu\.innerHTML='(<a href=\"/(?:strategies|fundamentals|research)/\".*?)';")


def patch_menu(html):
    def rep(m):
        last = len(TABS) - 1
        links = "".join(MENU_A.format(h=h, t=t, b="" if k == last else ";border-bottom:1px solid #efefe9") for k, (t, _, h) in enumerate(TABS))
        return f"menu.innerHTML='{links}';"
    return MENU_RE.sub(rep, html)


# ---------------------------------------------------------------- 4. new page /fundamentals/
FUND_MAIN = """<main class="relative z-10 min-h-screen">
<div class="pt-28 pb-24 max-w-7xl mx-auto px-6">
  <div class="mb-14">
    <div class="flex items-center gap-2 mb-4">
      <span class="w-6 h-px bg-vr-gold"></span>
      <span class="text-vr-gold text-xs font-semibold tracking-widest uppercase">Fundamentals by AI</span>
    </div>
    <h1 class="font-serif text-4xl md:text-5xl font-bold text-vr-text mb-4">Fundamentals by AI Strategies</h1>
    <p class="text-vr-muted text-lg leading-relaxed max-w-3xl">Strategies built on company fundamentals read by AI: earnings, balance sheets and filings turned into positions. Rule-based systematic strategies stay under <a href="/strategies/" class="text-vr-gold">Systematic Strategies</a>.</p>
  </div>
  <div class="rounded-2xl border border-vr-border bg-vr-card p-7 max-w-3xl">
    <div class="font-serif text-2xl font-bold text-vr-text mb-2">Coming soon</div>
    <p class="text-vr-muted leading-relaxed">The first strategies of this book are being prepared and will be published here.</p>
  </div>
</div>
</main>
"""


def build_fundamentals(template):
    """template: strategies/insidespx-momentum/index.html (static page: header, main, footer, menu script)."""
    h = re.sub(r'<link rel="preload" as="image"[^>]*/>', "", template)
    h = re.sub(r"<title>.*?</title>", "<title>Fundamentals by AI Strategies — ZembiHF</title>", h, count=1)
    a, b = h.find('<main class="relative z-10 min-h-screen">'), h.find("</main>")
    assert a > 0 and b > a, "main block not found in the template"
    h = h[:a] + FUND_MAIN.rstrip("\n") + h[b + len("</main>"):]
    h = patch_menu(patch_nav(h, force_active="/fundamentals"))
    assert MARK in h and "Coming soon" in h
    return h


# ---------------------------------------------------------------- run
def s3client():
    return boto3.session.Session(aws_access_key_id=os.environ["AWS_Key"], aws_secret_access_key=os.environ["AWS_Pass"]).client("s3")


def list_keys(s3):
    keys, tok = [], None
    while True:
        kw = dict(Bucket=BUCKET, Prefix=ROOT)
        if tok:
            kw["ContinuationToken"] = tok
        r = s3.list_objects_v2(**kw)
        keys += [o["Key"][len(ROOT):] for o in r.get("Contents", [])]
        if not r.get("IsTruncated"):
            return keys
        tok = r["NextContinuationToken"]


def main():
    dry = "--dry-run" in sys.argv
    s3 = s3client()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def get(k):
        o = s3.get_object(Bucket=BUCKET, Key=ROOT + k)
        return o["Body"].read().decode("utf-8"), o.get("ContentType"), o.get("CacheControl")

    def put(k, body, ctype, cache, backup=True):
        if dry:
            p = os.path.join(OUT, k)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(body)
            return
        if backup:
            s3.copy_object(Bucket=BUCKET, CopySource={"Bucket": BUCKET, "Key": ROOT + k},
                           Key=f"veerock-site/backups/{ts}-veerock-site-static-{k.replace('/', '-')}")
        kw = dict(ContentType=ctype)
        if cache:
            kw["CacheControl"] = cache
        s3.put_object(Bucket=BUCKET, Key=ROOT + k, Body=body.encode("utf-8"), **kw)

    keys = list_keys(s3)
    home = get("index.html")[0]
    cur = re.search(r"static/chunks/app/layout-[0-9a-f]+\.js", home).group(0)
    js, jtype, jcache = get("_next/" + cur)
    new_js = patch_chunk(js)
    if new_js == js:
        new = cur
    else:
        new = f"static/chunks/app/layout-{hashlib.sha256(new_js.encode()).hexdigest()[:16]}.js"
        put("_next/" + new, new_js, jtype or "text/javascript", jcache or "public, max-age=31536000, immutable", backup=False)
        print("chunk", cur, "->", new)
    olds = {cur} - {new}

    pages = [k for k in keys if k.endswith((".html", ".txt")) and not k.startswith(("polishfi/", "_next/"))]

    def work(k):
        body, ctype, cache = get(k)
        if not any(o in body for o in olds) and '<nav class="hidden md:flex items-center gap-2">' not in body and "menu.innerHTML='" not in body:
            return None
        out = body
        for o in olds:
            out = out.replace(o, new)
        if k.endswith(".html"):
            out = patch_menu(patch_nav(out))
        if out == body:
            return None
        put(k, out, ctype or "text/html", cache)
        return k

    with cf.ThreadPoolExecutor(16) as ex:
        changed = [k for k in ex.map(work, pages) if k]
    print("pages patched:", len(changed))

    fund = build_fundamentals(get("strategies/insidespx-momentum/index.html")[0])
    exists = "fundamentals/index.html" in keys
    if not exists or get("fundamentals/index.html")[0] != fund:
        put("fundamentals/index.html", fund, "text/html; charset=utf-8", "public, max-age=60, must-revalidate", backup=exists)
        print("fundamentals/index.html", "updated" if exists else "created")

    if dry:
        print("dry run: wrote patched files to", OUT)
        return
    inv = boto3.session.Session(aws_access_key_id=os.environ["AWS_Key"], aws_secret_access_key=os.environ["AWS_Pass"]).client(
        "cloudfront").create_invalidation(DistributionId=DIST, InvalidationBatch={
            "Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": f"navtabs-{ts}-{time.time()}"})
    print("invalidation", inv["Invalidation"]["Id"], "| backups prefix", f"veerock-site/backups/{ts}-")


if __name__ == "__main__":
    main()
