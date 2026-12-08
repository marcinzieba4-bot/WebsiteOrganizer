"""zembihf.xyz header tabs: "Systematic Strategies", "Discretionary AI Strategies", "Research".

- Systematic Strategies -> /strategies/ (everything that was under the old single "Strategies" tab)
- Discretionary AI Strategies -> /discretionary-ai/ (new page), drawn as a fancy button: animated gold
  gradient border, twinkling sparkle, gold gradient label, glow and a shine sweep on hover.
  /fundamentals/ (its first name, 2026-12-08) now redirects there.
- Labels wrap onto two lines on desktop, one line in the mobile menu.

The live site is a static Next.js export in S3 (s3bucketmz/veerock-site/static) behind CloudFront.
Strategy repos patch it in place, so the live files are the newest code. The header is drawn in:
  1. the client chunk _next/static/chunks/app/layout-<hash>.js (nav list and render code);
  2. the server-rendered <nav> of every page with the header (Next pages, strategies/,
     strategies/insidespx-momentum/), kept identical to what the chunk renders so hydration matches;
  3. the inline mobile-menu script of the hand-built pages.
The button style lives in a copy of the site stylesheet _next/static/css/<hash>.css.
Chunk and stylesheet are served "immutable", so the patched copies get new file names. Both are always
rebuilt from the ORIGINAL files (BASE_CHUNK, BASE_CSS, never deleted), and every page that loads a
layout chunk or the stylesheet is pointed at the new names. That makes runs repeatable.

  python3 deploy_nav_tabs.py --dry-run   # fetch live files, write patched copies to ./out/, upload nothing
  python3 deploy_nav_tabs.py             # back up, upload, invalidate CloudFront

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
BASE_CHUNK = "static/chunks/app/layout-50a1d556c40c8dc0.js"   # original Next build, untouched in S3
BASE_CSS = "static/css/81d3adbfa2fb6f6d.css"                  # original Next build, untouched in S3
CHUNK_RE = re.compile(r"static/chunks/app/layout-[0-9a-f]{16}\.js")
CSS_RE = re.compile(r"static/css/[0-9a-f]{16}\.css")           # the build has a single stylesheet

AI_HREF, AI_PAGE, OLD_AI_PAGE = "/discretionary-ai", "discretionary-ai/index.html", "fundamentals/index.html"
# (label in the mobile menu, lines on the desktop tab, href, fancy)
TABS = [
    ("Systematic Strategies", ("Systematic", "Strategies"), "/strategies", False),
    ("Discretionary AI Strategies", ("Discretionary AI", "Strategies"), AI_HREF, True),
    ("Research", None, "/research", False),
]
LEGACY = {"/fundamentals": AI_HREF}      # earlier hrefs of a tab -> current href (keeps the active tab)

SPARK_D = "M12 0C12.7 6.4 17.6 11.3 24 12 17.6 12.7 12.7 17.6 12 24 11.3 17.6 6.4 12.7 0 12 6.4 11.3 11.3 6.4 12 0Z"
FANCY_DESK = "zhf-ai-tab px-4 py-1 leading-tight rounded-full text-sm font-semibold border"
FANCY_MOB = "zhf-ai-tab justify-center px-4 py-2.5 rounded-full text-sm font-semibold border"

FANCY_CSS = """
/* zembihf nav: Discretionary AI Strategies button (WebsiteOrganizer/deploy_nav_tabs.py) */
.zhf-ai-tab{position:relative;isolation:isolate;display:inline-flex;align-items:center;gap:.5rem;overflow:hidden;color:#12122a;border-color:transparent;background:linear-gradient(#fffdf6,#fffdf6) padding-box,linear-gradient(115deg,#f3e2b0,#c9a961 22%,#9a6f12 50%,#c9a961 78%,#f3e2b0) border-box;background-size:100% 100%,250% 100%;box-shadow:inset 0 1px 0 rgba(255,255,255,.9),0 6px 18px -8px rgba(154,111,18,.55);animation:zhf-ai-border 3.2s ease-in-out infinite alternate;transition:transform .25s ease,box-shadow .25s ease}
.zhf-ai-tab:hover{transform:translateY(-1px);box-shadow:0 0 0 4px rgba(201,169,97,.16),0 10px 24px -10px rgba(154,111,18,.75)}
.zhf-ai-tab:after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.8) 50%,transparent 70%);transform:translateX(-130%)}
.zhf-ai-tab:hover:after{transform:translateX(130%);transition:transform .9s ease}
.zhf-ai-label{text-align:left;background:linear-gradient(90deg,#12122a 0%,#5a400b 65%,#9a6f12 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.zhf-ai-spark{flex:none;color:#b8862a;filter:drop-shadow(0 0 3px rgba(201,169,97,.8));animation:zhf-ai-twinkle 2.4s ease-in-out infinite}
.zhf-ai-tab.is-active{background:linear-gradient(115deg,#c9a961,#9a6f12 55%,#6f4f0c) padding-box,linear-gradient(115deg,#f3e2b0,#c9a961 22%,#9a6f12 50%,#c9a961 78%,#f3e2b0) border-box;background-size:100% 100%,250% 100%}
.zhf-ai-tab.is-active .zhf-ai-label{background:none;color:#fff}
.zhf-ai-tab.is-active .zhf-ai-spark{color:#fff3cf}
.zhf-ai-menu .zhf-ai-spark{margin-right:2px}
@keyframes zhf-ai-border{from{background-position:0 0,0% 0}to{background-position:0 0,100% 0}}
@keyframes zhf-ai-twinkle{0%,100%{transform:scale(.82) rotate(0deg);opacity:.75}50%{transform:scale(1.08) rotate(45deg);opacity:1}}
@media (prefers-reduced-motion:reduce){.zhf-ai-tab,.zhf-ai-spark{animation:none}.zhf-ai-tab:hover{transform:none}.zhf-ai-tab:hover:after{transition:none}}
"""

# ---------------------------------------------------------------- 1. client chunk (from BASE_CHUNK)
OLD_ITEMS = 'let i=[{label:"Strategies",href:"/strategies"},{label:"Research",href:"/research"}];'
ON, OFF = "bg-vr-gold text-vr-bg border-vr-gold", "border-vr-border text-vr-muted hover:border-vr-gold hover:text-vr-gold"
OLD_DESK = ('children:i.map(r=>{let{label:t,href:o}=r,a=e===o||e.startsWith(o+"/");'
            'return(0,s.jsx)(n.default,{href:o,className:"px-4 py-2 rounded-full text-sm font-medium border transition-colors ".concat('
            f'a?"{ON}":"{OFF}"),children:t}},o)}})')
NEW_DESK = ('children:i.map(r=>{let{label:t,href:o,lines:L,fancy:F}=r,a=e===o||e.startsWith(o+"/"),'
            f'c=F?"{FANCY_DESK}"+(a?" is-active":""):(L?"px-4 py-1 leading-tight text-center":"px-4 py-2")'
            f'+" rounded-full text-sm font-medium border transition-colors ".concat(a?"{ON}":"{OFF}");'
            'return F?(0,s.jsxs)(n.default,{href:o,className:c,children:[zS(),(0,s.jsxs)("span",{className:"zhf-ai-label",children:[L[0],(0,s.jsx)("br",{}),L[1]]})]},o)'
            ':L?(0,s.jsxs)(n.default,{href:o,className:c,children:[L[0],(0,s.jsx)("br",{}),L[1]]},o)'
            ':(0,s.jsx)(n.default,{href:o,className:c,children:t},o)})')
OLD_MOB = ('children:i.map(r=>{let{label:o,href:a}=r,l=e===a||e.startsWith(a+"/");'
           'return(0,s.jsx)(n.default,{href:a,onClick:()=>t(!1),className:"px-4 py-2.5 rounded-full text-sm font-medium border text-center transition-colors ".concat('
           f'l?"{ON}":"{OFF}"),children:o}},a)}})')
NEW_MOB = ('children:i.map(r=>{let{label:o,href:a,fancy:F}=r,l=e===a||e.startsWith(a+"/");'
           f'return F?(0,s.jsxs)(n.default,{{href:a,onClick:()=>t(!1),className:"{FANCY_MOB}"+(l?" is-active":""),'
           'children:[zS(),(0,s.jsx)("span",{className:"zhf-ai-label",children:o})]},a)'
           ':(0,s.jsx)(n.default,{href:a,onClick:()=>t(!1),className:"px-4 py-2.5 rounded-full text-sm font-medium border text-center transition-colors ".concat('
           f'l?"{ON}":"{OFF}"),children:o}},a)}})')
SPARK_JS = ('function zS(){return(0,s.jsx)("svg",{className:"zhf-ai-spark",width:"14",height:"14",viewBox:"0 0 24 24","aria-hidden":"true",'
            f'children:(0,s.jsx)("path",{{d:"{SPARK_D}",fill:"currentColor"}})}})}}')
SPARK_HTML = (f'<svg class="zhf-ai-spark" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">'
              f'<path d="{SPARK_D}" fill="currentColor"></path></svg>')


def new_items():
    parts = []
    for label, lines, href, fancy in TABS:
        ln = f',lines:["{lines[0]}","{lines[1]}"]' if lines else ""
        parts.append(f'{{label:"{label}"{ln},href:"{href}"{",fancy:!0" if fancy else ""}}}')
    return SPARK_JS + "let i=[" + ",".join(parts) + "];"


def patch_chunk(js):
    for old in (OLD_ITEMS, OLD_DESK, OLD_MOB):
        assert js.count(old) == 1, f"not found once in the base layout chunk: {old[:60]}"
    return js.replace(OLD_ITEMS, new_items()).replace(OLD_DESK, NEW_DESK).replace(OLD_MOB, NEW_MOB)


# ---------------------------------------------------------------- 2. server-rendered nav
NAV_RE = re.compile(r'<nav class="hidden md:flex items-center gap-2">(.*?)</nav>', re.S)


def nav_html(active):
    out = []
    for label, lines, href, fancy in TABS:
        on = href == active
        if fancy:
            out.append(f'<a class="{FANCY_DESK}{" is-active" if on else ""}" href="{href}/">{SPARK_HTML}'
                       f'<span class="zhf-ai-label">{lines[0]}<br/>{lines[1]}</span></a>')
            continue
        pad = "px-4 py-1 leading-tight text-center " if lines else "px-4 py-2 "
        text = f"{lines[0]}<br/>{lines[1]}" if lines else label
        out.append(f'<a class="{pad}rounded-full text-sm font-medium border transition-colors {ON if on else OFF}" href="{href}/">{text}</a>')
    return '<nav class="hidden md:flex items-center gap-2">' + "".join(out) + "</nav>"


def patch_nav(html, force_active=None):
    navs = NAV_RE.findall(html)
    if not navs:
        return html
    assert len(navs) == 1, "more than one header nav"
    links = re.findall(r'<a class="([^"]*)" href="(/[a-z-]+)/">', navs[0])
    known = {h for _, _, h, _ in TABS} | set(LEGACY)
    assert links and {h for _, h in links} <= known, f"unexpected nav links {links}"
    active = force_active or next((h for c, h in links if {"bg-vr-gold", "is-active"} & set(c.split())), None)
    active = LEGACY.get(active, active)
    return NAV_RE.sub(lambda m: nav_html(active), html, count=1)


# ---------------------------------------------------------------- 3. hand-built mobile menu
MENU_STYLE = "padding:13px 6px;font-weight:600;font-size:15px;text-decoration:none"
MENU_RE = re.compile(r"menu\.innerHTML='(<a href=\"/(?:strategies|fundamentals|discretionary-ai|research)/\".*?)';")


def patch_menu(html):
    def rep(_):
        links = []
        for k, (label, _, href, fancy) in enumerate(TABS):
            line = "" if k == len(TABS) - 1 else ";border-bottom:1px solid #efefe9"
            if fancy:
                links.append(f'<a href="{href}/" class="zhf-ai-menu" style="display:flex;align-items:center;gap:8px;{MENU_STYLE}{line}">'
                             f'{SPARK_HTML}<span class="zhf-ai-label">{label}</span></a>')
            else:
                links.append(f'<a href="{href}/" style="display:block;{MENU_STYLE};color:#12122a{line}">{label}</a>')
        return "menu.innerHTML='" + "".join(links) + "';"
    return MENU_RE.sub(rep, html)


# ---------------------------------------------------------------- 4. pages /discretionary-ai/ and /fundamentals/
AI_MAIN = """<main class="relative z-10 min-h-screen">
<div class="pt-28 pb-24 max-w-7xl mx-auto px-6">
  <div class="mb-14">
    <div class="flex items-center gap-2 mb-4">
      <span class="w-6 h-px bg-vr-gold"></span>
      <span class="text-vr-gold text-xs font-semibold tracking-widest uppercase">Discretionary AI</span>
    </div>
    <h1 class="font-serif text-4xl md:text-5xl font-bold text-vr-text mb-4">Discretionary AI Strategies</h1>
    <p class="text-vr-muted text-lg leading-relaxed max-w-3xl">Discretionary strategies run with AI: each position is a judgment call built on AI research into company fundamentals, filings and news, not a fixed rule. Rule-based strategies stay under <a href="/strategies/" class="text-vr-gold">Systematic Strategies</a>.</p>
  </div>
  <div class="rounded-2xl border border-vr-border bg-vr-card p-7 max-w-3xl">
    <div class="font-serif text-2xl font-bold text-vr-text mb-2">Coming soon</div>
    <p class="text-vr-muted leading-relaxed">The first strategies of this book are being prepared and will be published here.</p>
  </div>
</div>
</main>
"""
REDIRECT = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"/><meta http-equiv="refresh" content="0;url=/discretionary-ai/"/>'
            '<link rel="canonical" href="/discretionary-ai/"/><title>Discretionary AI Strategies — ZembiHF</title></head>'
            '<body><a href="/discretionary-ai/">Discretionary AI Strategies</a></body></html>')


def build_ai_page(template, refs):
    """template: strategies/insidespx-momentum/index.html (static page: header, main, footer, menu script)."""
    h = refs(re.sub(r'<link rel="preload" as="image"[^>]*/>', "", template))
    h = re.sub(r"<title>.*?</title>", "<title>Discretionary AI Strategies — ZembiHF</title>", h, count=1)
    a, b = h.find('<main class="relative z-10 min-h-screen">'), h.find("</main>")
    assert a > 0 and b > a, "main block not found in the template"
    h = h[:a] + AI_MAIN.rstrip("\n") + h[b + len("</main>"):]
    h = patch_menu(patch_nav(h, force_active=AI_HREF))
    assert "zhf-ai-tab" in h and "Coming soon" in h
    return h


# ---------------------------------------------------------------- run
def session():
    return boto3.session.Session(aws_access_key_id=os.environ["AWS_Key"], aws_secret_access_key=os.environ["AWS_Pass"])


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
    s3 = session().client("s3")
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

    keys = set(list_keys(s3))
    built = {}
    for base, ext, patch in ((BASE_CHUNK, "js", patch_chunk), (BASE_CSS, "css", lambda c: c.rstrip("\n") + "\n" + FANCY_CSS.lstrip("\n"))):
        src, ctype, cache = get("_next/" + base)
        body = patch(src)
        name = re.sub(r"[0-9a-f]{16}\." + ext + "$", hashlib.sha256(body.encode()).hexdigest()[:16] + "." + ext, base)
        if "_next/" + name not in keys:
            put("_next/" + name, body, ctype, cache or "public, max-age=31536000, immutable", backup=False)
            print("new", name)
        built[ext] = name

    def refs(s):
        return CSS_RE.sub(built["css"], CHUNK_RE.sub(built["js"], s))

    pages = [k for k in keys if k.endswith((".html", ".txt")) and not k.startswith(("polishfi/", "_next/"))
             and k not in (AI_PAGE, OLD_AI_PAGE)]

    def work(k):
        body, ctype, cache = get(k)
        if not (CHUNK_RE.search(body) or CSS_RE.search(body) or NAV_RE.search(body) or "menu.innerHTML='" in body):
            return None
        out = refs(body)
        if k.endswith(".html"):
            out = patch_menu(patch_nav(out))
        if out == body:
            return None
        put(k, out, ctype or "text/html", cache)
        return k

    with cf.ThreadPoolExecutor(16) as ex:
        changed = [k for k in ex.map(work, sorted(pages)) if k]
    print("pages patched:", len(changed))

    for k, body in ((AI_PAGE, build_ai_page(get("strategies/insidespx-momentum/index.html")[0], refs)), (OLD_AI_PAGE, REDIRECT)):
        exists = k in keys
        if not exists or get(k)[0] != body:
            put(k, body, "text/html; charset=utf-8", "public, max-age=60, must-revalidate", backup=exists)
            print(k, "updated" if exists else "created")

    if dry:
        print("dry run: wrote patched files to", OUT)
        return
    inv = session().client("cloudfront").create_invalidation(DistributionId=DIST, InvalidationBatch={
        "Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": f"navtabs-{ts}-{time.time()}"})
    print("invalidation", inv["Invalidation"]["Id"], "| backups prefix", f"veerock-site/backups/{ts}-")


if __name__ == "__main__":
    main()
