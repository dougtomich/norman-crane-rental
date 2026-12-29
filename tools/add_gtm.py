#!/usr/bin/env python3
"""Install the Google Tag Manager container snippet on every page.

Uses the current (2025+) one-block GTM snippet, not the old two-part one, so
there is no <noscript> iframe to add. Run from repo root with the container ID:

    python3 tools/add_gtm.py GTM-XXXXXXXX

Re-running is safe: a page that already has the container is skipped. Pass
--remove to strip it back out.
"""
import os
import re
import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
REMOVE = "--remove" in sys.argv
if not args and not REMOVE:
    sys.exit("usage: add_gtm.py GTM-XXXXXXXX [--remove]")
GTM = args[0] if args else ""
if GTM and not re.fullmatch(r"GTM-[A-Z0-9]{6,12}", GTM):
    sys.exit("That does not look like a GTM container ID: %r" % GTM)

BLOCK = (
    '\n<!-- Google Tag Manager -->\n'
    '<script async src="https://www.googletagmanager.com/gtm.js?id=%s"></script>\n'
    '<script>\n'
    '  window.dataLayer = window.dataLayer || [];\n'
    '  function gtag(){dataLayer.push(arguments);}\n'
    "  gtag('js', new Date());\n"
    '</script>\n'
    '<!-- End Google Tag Manager -->' % GTM
)
# Anchor: straight after the charset/viewport line, so the snippet sits as high
# in <head> as it can without displacing the charset declaration.
ANCHOR = re.compile(r'(<meta name="viewport" content="width=device-width,initial-scale=1">)')
EXISTING = re.compile(
    r'\n?<!-- Google Tag Manager -->.*?<!-- End Google Tag Manager -->', re.S)

pages = []
for dp, _, fs in os.walk("."):
    if ".git" in dp.split(os.sep):
        continue
    for f in fs:
        if f.endswith(".html"):
            pages.append(os.path.join(dp, f).lstrip("./"))

done, skipped, missed = [], [], []
for p in sorted(pages):
    h = open(p, encoding="utf-8").read()
    if REMOVE:
        new = EXISTING.sub("", h)
        if new != h:
            open(p, "w", encoding="utf-8").write(new)
            done.append(p)
        continue
    if GTM in h:
        skipped.append(p)
        continue
    h = EXISTING.sub("", h)          # replace any older container cleanly
    new, n = ANCHOR.subn(lambda m: m.group(1) + BLOCK, h, count=1)
    if n == 0:
        missed.append(p)
        continue
    open(p, "w", encoding="utf-8").write(new)
    done.append(p)

verb = "removed from" if REMOVE else "added to"
print("GTM %s %d pages" % (verb, len(done)))
if skipped:
    print("already had it: %d" % len(skipped))
if missed:
    print("NO ANCHOR (not tagged): %d" % len(missed))
    for p in missed:
        print("   %s" % p)
