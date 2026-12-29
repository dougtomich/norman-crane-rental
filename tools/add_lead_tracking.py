#!/usr/bin/env python3
"""Wire lead events into GA4 on every page: phone taps, text taps, form submits.

GA4 as installed counts pageviews. For a lead-gen site pageviews are close to
useless; what matters is how many people tried to make contact. This fires a
GA4 event on each contact action so the analytics become a lead ledger:

    phone_call   - a tap on a tel: link
    text_message - a tap on an sms: link
    generate_lead - a quote form submit (GA4 recommended event name)

The listeners are delegated off document, so they also catch links added later
(e.g. the quote form). Runs from repo root, idempotent:

    python3 tools/add_lead_tracking.py        # add / refresh
    python3 tools/add_lead_tracking.py --remove
"""
import os
import re
import sys

REMOVE = "--remove" in sys.argv

SNIPPET = """
<!-- Lead tracking -->
<script>
(function () {
  function ev(name, params) {
    if (typeof gtag === 'function') { gtag('event', name, params || {}); }
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="tel:"], a[href^="sms:"]');
    if (!a) return;
    var tel = a.getAttribute('href').indexOf('tel:') === 0;
    ev(tel ? 'phone_call' : 'text_message', {
      method: tel ? 'phone' : 'sms',
      link_url: a.getAttribute('href'),
      page_path: location.pathname
    });
  }, true);
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (f && f.matches && f.matches('form[data-lead]')) {
      ev('generate_lead', { form_id: f.getAttribute('id') || 'quote', page_path: location.pathname });
    }
  }, true);
})();
</script>
<!-- End lead tracking -->"""

BLOCK = re.compile(r'\n?<!-- Lead tracking -->.*?<!-- End lead tracking -->', re.S)

pages = []
for dp, _, fs in os.walk("."):
    if ".git" in dp.split(os.sep):
        continue
    for f in fs:
        if f.endswith(".html"):
            pages.append(os.path.join(dp, f).lstrip("./"))

done, missed = [], []
for p in sorted(pages):
    h = open(p, encoding="utf-8").read()
    stripped = BLOCK.sub("", h)
    if REMOVE:
        if stripped != h:
            open(p, "w", encoding="utf-8").write(stripped)
            done.append(p)
        continue
    if "</body>" not in stripped:
        missed.append(p)
        continue
    new = stripped.replace("</body>", SNIPPET + "\n</body>", 1)
    if new != h:
        open(p, "w", encoding="utf-8").write(new)
        done.append(p)

print(("removed from" if REMOVE else "wired on") + " %d pages" % len(done))
if missed:
    print("NO </body> (skipped): %d" % len(missed))
    for p in missed:
        print("   " + p)
