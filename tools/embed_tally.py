#!/usr/bin/env python3
"""Embed the owner's existing Tally quote form on the get-a-quote page.

Doug already built the forms in Tally; they were just never linked from the
sites. This drops the Tally embed into the quote page and wires a GA4
generate_lead event to Tally's own FormSubmitted postMessage, so every
submission is recorded three ways: Tally dashboard, Tally email, and GA4.

    python3 tools/embed_tally.py <TALLY_FORM_ID> [--es ES_FORM_ID]
    python3 tools/embed_tally.py --remove

Idempotent: re-running replaces the embed (e.g. to swap the form id).
"""
import os
import re
import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
REMOVE = "--remove" in sys.argv
FORM_EN = args[0] if args else ""
ES_IDX = sys.argv.index("--es") if "--es" in sys.argv else -1
FORM_ES = sys.argv[ES_IDX + 1] if ES_IDX != -1 and ES_IDX + 1 < len(sys.argv) else ""

if not REMOVE and not re.fullmatch(r"[A-Za-z0-9]{6,12}", FORM_EN or ""):
    sys.exit("usage: embed_tally.py <TALLY_FORM_ID> [--es ES_FORM_ID]")

OPEN, CLOSE = "<!-- Quote form (Tally) -->", "<!-- End quote form (Tally) -->"
BLOCK = re.compile(re.escape(OPEN) + r".*?" + re.escape(CLOSE), re.S)
# Legacy hand-added embed: a formbox div holding a Tally iframe, plus the loader
# script that may follow it. Remove it so a page keeps exactly one form.
LEGACY = re.compile(
    r'\s*<div class="formbox">\s*<iframe[^>]*tally\.so/embed[^>]*>.*?</iframe>\s*</div>'
    r'(?:\s*<script[^>]*tally\.so/widgets/embed\.js[^>]*>\s*</script>)?',
    re.S)


def strip_all(h):
    return LEGACY.sub("", BLOCK.sub("", h))


def embed(form_id, title):
    src = ("https://tally.so/embed/%s"
           "?alignLeft=1&hideTitle=1&dynamicHeight=1&transparentBackground=1" % form_id)
    return (
        '%s\n'
        '<iframe data-tally-src="%s" loading="lazy" width="100%%" height="520" '
        'frameborder="0" marginheight="0" marginwidth="0" title="%s"></iframe>\n'
        '<script>(function(){var d=document,id="tally-embed-js";'
        'if(d.getElementById(id))return;var s=d.createElement("script");'
        's.id=id;s.src="https://tally.so/widgets/embed.js";'
        'd.body.appendChild(s);})();</script>\n'
        '<script>window.addEventListener("message",function(e){try{'
        'if(typeof e.data==="string"&&e.data.indexOf("Tally.FormSubmitted")>-1'
        '&&typeof gtag==="function"){'
        'gtag("event","generate_lead",{form_id:"tally",page_path:location.pathname});}'
        '}catch(_){}} );</script>\n'
        '%s' % (OPEN, src, title, CLOSE))


TARGETS = [
    ("get-a-quote/index.html", FORM_EN, "Request a crane quote"),
    ("es/cotizacion/index.html", FORM_ES, "Pida una cotizaci\u00f3n de gr\u00faa"),
]
touched, skipped = [], []
for path, fid, title in TARGETS:
    if not os.path.exists(path):
        continue
    if not REMOVE and not fid:
        skipped.append(path)          # no form id supplied for this language
        continue
    h = open(path, encoding="utf-8").read()
    h = strip_all(h)
    if not REMOVE:
        m = re.search(r'(</p>)', h[h.index("<main>"):])
        idx = h.index("<main>") + m.end()
        h = h[:idx] + "\n" + embed(fid, title) + h[idx:]
    open(path, "w", encoding="utf-8").write(h)
    touched.append(path)

print(("removed from" if REMOVE else "embedded on") + " %d page(s)" % len(touched))
for p in touched:
    print("   " + p)
if skipped:
    print("skipped (no form id for that language): %s" % ", ".join(skipped))
