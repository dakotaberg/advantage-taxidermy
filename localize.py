#!/usr/bin/env python3
"""Localize the wget-mirrored Webflow site: download CDN assets, rewrite URLs."""
import os, re, sys, pathlib, urllib.parse, urllib.request, concurrent.futures

ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "site-raw"
DOMAIN = "https://www.advantagetaxidermywa.com"

PAGES = {
    "index.html": "index.html",
    "about": "about/index.html",
    "gallery": "gallery/index.html",
    "learn": "learn/index.html",
    "contact": "contact/index.html",
    "404.html": "404.html",
}

CDN_RE = re.compile(
    r'https://(?:cdn\.prod\.website-files\.com|d3e54v103j8qbb\.cloudfront\.net)/[^\s"\'(),]+'
)

IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".ico"}
FONT_EXT = {".woff", ".woff2", ".ttf", ".otf", ".eot"}

url_map = {}  # remote url -> local path relative to ROOT (e.g. assets/images/foo.png)

def classify(url):
    parsed = urllib.parse.urlparse(url)
    name = urllib.parse.unquote(os.path.basename(parsed.path))
    ext = os.path.splitext(name)[1].lower()
    if ext == ".css":
        sub = "assets/css"
    elif ext == ".js":
        sub = "assets/js"
    elif ext in IMG_EXT:
        sub = "assets/images"
    elif ext in FONT_EXT:
        sub = "assets/fonts"
    else:
        sub = "assets/files"
    local = f"{sub}/{name}"
    # collision check: same name, different url
    existing = [u for u, l in url_map.items() if l == local and u != url]
    if existing:
        h = urllib.parse.urlparse(url).path.split("/")[-2][:8]
        local = f"{sub}/{h}_{name}"
    return local

def add_url(url):
    if url not in url_map:
        url_map[url] = classify(url)

# 1. collect URLs from HTML
html = {}
for src in PAGES:
    text = (RAW / src).read_text(encoding="utf-8")
    html[src] = text
    for m in CDN_RE.finditer(text):
        add_url(m.group(0))

def fetch(url, dest):
    dest = ROOT / dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        f.write(r.read())
    return None

def download_all(items):
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch, u, l): u for u, l in items}
        for fut in concurrent.futures.as_completed(futs):
            try:
                fut.result()
            except Exception as e:
                errors.append((futs[fut], str(e)))
    return errors

errs = download_all(list(url_map.items()))

# 2. parse CSS files for url(...) refs, download those, rewrite CSS
css_files = [l for l in url_map.values() if l.startswith("assets/css/")]
CSS_URL_RE = re.compile(r'url\((["\']?)([^)"\']+)\1\)')
for css_local in css_files:
    p = ROOT / css_local
    css = p.read_text(encoding="utf-8")
    new_urls = {}
    for m in CSS_URL_RE.finditer(css):
        ref = m.group(2).strip()
        if ref.startswith("data:") or ref.startswith("#"):
            continue
        if ref.startswith("//"):
            full = "https:" + ref
        elif ref.startswith("http"):
            full = ref
        else:
            continue  # relative refs unexpected in webflow css
        if "website-files.com" in full or "cloudfront.net" in full:
            base = full.split("#")[0].split("?")[0]
            add_url(base)
            new_urls[ref] = url_map[base]
    if new_urls:
        errs += download_all([(u if u.startswith("http") else "https:" + u, l)
                              for u, l in [(k if k.startswith("http") else "https:" + k, v) for k, v in new_urls.items()]])
        for ref, local in new_urls.items():
            css = css.replace(ref, "/" + local)
        p.write_text(css, encoding="utf-8")

# ensure any css-added urls are downloaded
errs += download_all(list(url_map.items()))

# 3. rewrite HTML
TAG_ATTRS_RE = re.compile(r'<(?:script|link|img)\b[^>]*>')
def strip_sri(tag):
    if "/assets/" in tag:
        tag = re.sub(r'\s+integrity="[^"]*"', "", tag)
        tag = re.sub(r'\s+crossorigin(="[^"]*")?', "", tag)
    return tag

for src, out_rel in PAGES.items():
    text = html[src]
    # longest urls first so variants (-p-500 etc.) don't clobber
    for url in sorted(url_map, key=len, reverse=True):
        text = text.replace(url, "/" + url_map[url])
    # remove now-useless preconnect to webflow cdn
    text = re.sub(r'<link href="https://cdn\.prod\.website-files\.com" rel="preconnect"[^>]*/?>', "", text)
    # strip SRI/crossorigin on localized tags
    text = TAG_ATTRS_RE.sub(lambda m: strip_sri(m.group(0)), text)
    # og/twitter images need absolute urls
    text = re.sub(r'(property="og:image"[^>]*content="|content=")(/assets/images/)',
                  lambda m: m.group(1) + DOMAIN + m.group(2), text)
    text = text.replace('content="/assets/images/', f'content="{DOMAIN}/assets/images/')
    out = ROOT / out_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

# report
n_assets = len(url_map)
sizes = sum((ROOT / l).stat().st_size for l in url_map.values() if (ROOT / l).exists())
print(f"pages written: {len(PAGES)}")
print(f"assets downloaded: {n_assets} ({sizes/1e6:.1f} MB)")
if errs:
    print("ERRORS:")
    for u, e in errs:
        print(f"  {u}: {e}")
missing = [l for l in url_map.values() if not (ROOT / l).exists()]
if missing:
    print("MISSING:", *missing, sep="\n  ")
