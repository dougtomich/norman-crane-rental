#!/usr/bin/env python3
"""Install the GA4 gtag.js snippet on every page, and remove any GTM container.

Direct gtag.js instead of Tag Manager: one less moving part, no container to
publish, and no silent failure when a tag is saved but unpublished. Run from
repo root with the measurement ID:

    python3 tools/add_gtag.py G-XXXXXXXXXX

Re-running is safe: a page already carrying this ID is skipped, and a page
carrying a different ID or a GTM container is corrected. --remove strips it.

Note gtag('config', ...) is correct here. Google only calls it unsupported
when it is bolted onto a *GTM* container snippet; with the gtag/js endpoint
it is the documented install.
"""
import os
import re
import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
REMOVE = "--remove" in sys.argv
if not args and not REMOVE:
    sys.exit("usage: add_gtag.py G-XXXXXXXXXX [--remove]")
GA = args[0] if args else ""
if GA and not re.fullmatch(r"G-[A-Z0-9]{8,12}", GA):
    sys.exit("That does not look like a GA4 measurement ID: %r" % GA)

BLOCK = (
    '\n<!-- Google tag (gtag.js) -->\n'
    '<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n'
    '<script>\n'
    '  window.dataLayer = window.dataLayer || [];\n'
    '  function gtag(){dataLayer.push(arguments);}\n'
    "  gtag('js', new Date());\n"
    "  gtag('config', '%s');\n"
    '</script>\n'
    '<!-- End Google tag -->' % (GA, GA)
)
ANCHOR = re.compile(r'(<meta name="viewport" content="width=device-width,initial-scale=1">)')
OLD_GTAG = re.compile(r'\n?<!-- Google tag \(gtag\.js\) -->.*?<!-- End Google tag -->', re.S)
OLD_GTM = re.compile(r'\n?<!-- Google Tag Manager -->.*?<!-- End Google Tag Manager -->', re.S)

pages = []
for dp, _, fs in os.walk("."):
    if ".git" in dp.split(os.sep):
        continue
    for f in fs:
        if f.endswith(".html"):
            pages.append(os.path.join(dp, f).lstrip("./"))

done, skipped, gtm_removed, missed = [], [], 0, []
for p in sorted(pages):
    h = open(p, encoding="utf-8").read()
    had_gtm = bool(OLD_GTM.search(h))
    if REMOVE:
        new = OLD_GTAG.sub("", OLD_GTM.sub("", h))
        if new != h:
            open(p, "w", encoding="utf-8").write(new)
            done.append(p)
        continue
    if GA in h and not had_gtm:
        skipped.append(p)
        continue
    h2 = OLD_GTM.sub("", OLD_GTAG.sub("", h))
    if had_gtm:
        gtm_removed += 1
    new, n = ANCHOR.subn(lambda m: m.group(1) + BLOCK, h2, count=1)
    if n == 0:
        missed.append(p)
        continue
    open(p, "w", encoding="utf-8").write(new)
    done.append(p)

if REMOVE:
    print("Google tags removed from %d pages" % len(done))
else:
    print("gtag.js (%s) installed on %d pages" % (GA, len(done)))
    if gtm_removed:
        print("GTM container removed from %d pages" % gtm_removed)
if skipped:
    print("already current: %d" % len(skipped))
if missed:
    print("NO ANCHOR (not tagged): %d" % len(missed))
    for p in missed:
        print("   %s" % p)
