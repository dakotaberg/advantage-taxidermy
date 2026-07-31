# Advantage Taxidermy

Static website for [Advantage Taxidermy](https://www.advantagetaxidermywa.com) in Davenport, WA.

Migrated off Webflow on 2026-07-31 by crawling the published site and localizing all
Webflow CDN assets. Hosted on GitHub Pages.

## Structure

- `index.html`, `about/`, `gallery/`, `learn/`, `contact/` — the pages (former Webflow CMS
  content, e.g. the gallery and pricing table, is baked into the HTML — edit it there)
- `404.html` — custom not-found page (GitHub Pages serves this automatically)
- `assets/` — all images, CSS, JS, and fonts (formerly on `cdn.prod.website-files.com`)
- `CNAME` — custom domain for GitHub Pages
- `localize.py` + `site-raw/` (untracked) — the one-shot migration script, kept for reference

## Local development

```sh
python3 -m http.server 8743
# open http://127.0.0.1:8743/
```

## Editing content

There is no CMS anymore. To change the pricing table, edit `index.html`; to add gallery
images, drop the image in `assets/images/` and copy an existing item block in
`gallery/index.html` (each item is a `w-dyn-item` div).

## Known caveat: contact form

The contact form still posts through Webflow's form handler and will stop working when
the Webflow site/plan is cancelled. Replace it with a service like Formspree,
FormSubmit, or Netlify-style forms before cancelling Webflow.

## Removed: hidden Google Maps widget

The Webflow contact page contained a map widget that was permanently hidden by CSS
(`.map { display: none }`) yet still loaded the Google Maps API with an API key.
The widget and key were removed during migration. If a visible map is ever wanted,
use a keyless iframe embed:

```html
<iframe src="https://maps.google.com/maps?q=36144+Hawk+Creek+Rd+N,+Davenport,+WA&t=h&z=12&output=embed"
        style="width:100%;height:460px;border:0" loading="lazy"></iframe>
```
