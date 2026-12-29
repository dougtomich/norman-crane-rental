#!/usr/bin/env python3
"""SEO + AEO update (Dec 2026) for the crane rental lead sites.

build.py's inputs (extra.py, config/*.json) were never saved, so this edits the
published HTML in place, like tools/seo_update.py before it. Run from repo root:
    python3 tools/seo_aeo_update.py
It picks the site from CNAME. Re-running is safe: every edit checks first.

Scope:
  * 404.html: add viewport (was missing -> broke mobile rendering) + noindex
  * .answer direct-answer block at the top of each service / rate / info page (AEO)
  * expand thin pages (truss setting, HVAC lifts, how it works) EN + ES
  * trim meta descriptions over 165 chars so they stop truncating in SERPs
  * more real FAQ questions, with the FAQPage JSON-LD regenerated to match
  * 3 new page pairs per site, EN + ES, for genuine search intent
  * sitemap.xml lastmod + new URLs; llms.txt new URLs

No invented reviews, addresses, phone numbers, company names or prices. Every
price is labelled a typical estimate and carries its source.
"""
import datetime
import html
import json
import os
import re
import sys

TODAY = datetime.date.today().isoformat()
E = html.escape
DOMAIN = open("CNAME").read().strip()

SITES = {
    "murfreesborocranerental.com": dict(
        C="Murfreesboro", ST="TN", SN="Tennessee", REGION="Middle Tennessee",
        REGION_ES="Middle Tennessee",
        BRAND="Murfreesboro Crane Rental", BRAND_ES="Renta de Grúas Murfreesboro",
        COUNTY="Rutherford County",
        new_town=("Christiana", "crane-rental-christiana-tn/", "renta-de-gruas-christiana-tn/"),
        new_town_blurb_en=(
            "Christiana sits just south of Murfreesboro off US 231, and most of the crane work there is "
            "rural: trusses and beams on new houses on acreage, metal shops and barns, storage "
            "containers set on gravel pads, and the occasional pool or shed lifted over a fence line."),
        new_town_blurb_es=(
            "Christiana queda justo al sur de Murfreesboro por la US 231, y casi todo el trabajo de grúa "
            "ahí es rural: trusses y vigas en casas nuevas en terrenos grandes, talleres metálicos y "
            "graneros, contenedores sobre bases de grava, y de vez en cuando una alberca o caseta que "
            "hay que pasar por encima de una cerca."),
        tree_context_en=(
            "storm damage after spring and summer thunderstorms, and big hardwoods too close to a roof "
            "to drop in one piece"),
        tree_context_es=(
            "daños por tormentas de primavera y verano, y árboles grandes demasiado cerca del techo "
            "para tumbarlos de una pieza"),
    ),
    "normancranerental.com": dict(
        C="Norman", ST="OK", SN="Oklahoma", REGION="central Oklahoma",
        REGION_ES="el centro de Oklahoma",
        BRAND="Norman Crane Rental", BRAND_ES="Renta de Grúas Norman",
        COUNTY="Cleveland County",
        new_town=("Lexington", "crane-rental-lexington-ok/", "renta-de-gruas-lexington-ok/"),
        new_town_blurb_en=(
            "Lexington sits across the Canadian River southeast of Norman, and the crane work there runs "
            "rural: barns and metal buildings on acreage, storm shelters, trusses on new houses, "
            "machinery for shops along SH-39, and trees taken down in pieces after a storm."),
        new_town_blurb_es=(
            "Lexington queda al otro lado del río Canadian, al sureste de Norman, y el trabajo de grúa "
            "ahí es rural: graneros y edificios metálicos en terrenos grandes, refugios para tormentas, "
            "trusses en casas nuevas, maquinaria para talleres sobre la SH-39, y árboles que hay que "
            "bajar por partes después de una tormenta."),
        tree_context_en=(
            "storm and straight-line wind damage, and big trees leaning over a roof that cannot be "
            "dropped in one piece"),
        tree_context_es=(
            "daños por tormentas y vientos fuertes, y árboles grandes inclinados sobre un techo que no "
            "se pueden tumbar de una pieza"),
    ),
}

if DOMAIN not in SITES:
    sys.exit("Unknown domain in CNAME: %s" % DOMAIN)
S = SITES[DOMAIN]
C, ST, SN = S["C"], S["ST"], S["SN"]
BASE = "https://%s" % DOMAIN
changed = []


# ---------------------------------------------------------------- helpers
def read(p):
    return open(p, encoding="utf-8").read()


def write(p, s):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    open(p, "w", encoding="utf-8").write(s)
    if p not in changed:
        changed.append(p)


def sub_once(path, pattern, repl, flags=re.S, must=True):
    """Replace the first match. Returns True if the file changed."""
    if not os.path.exists(path):
        return False
    h = read(path)
    new, n = re.subn(pattern, repl, h, count=1, flags=flags)
    if n == 0:
        if must:
            print("   ! no match in %s for %s" % (path, pattern[:60]))
        return False
    if new == h:
        return False
    write(path, new)
    return True


def set_meta_description(path, desc):
    """Set description + og:description together."""
    if not os.path.exists(path):
        return
    h = read(path)
    h = re.sub(r'(<meta name="description" content=")[^"]*(")',
               lambda m: m.group(1) + E(desc, quote=True) + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
               lambda m: m.group(1) + E(desc, quote=True) + m.group(2), h, count=1)
    write(path, h)


def insert_answer(path, answer_html, label="Short answer:"):
    """Put a direct-answer callout at the very top of <main>, once."""
    if not os.path.exists(path):
        return False
    h = read(path)
    if 'class="answer"' in h:
        return False
    block = '\n<p class="answer"><strong>%s</strong> %s</p>' % (label, answer_html)
    new, n = re.subn(r'(<main><div class="wrap">)', lambda m: m.group(1) + block, h, count=1)
    if n == 0:
        print("   ! no <main> in %s" % path)
        return False
    write(path, new)
    return True


def _faq_details(pairs):
    return "".join(
        "<details><summary>%s</summary><p>%s</p></details>" % (q, a) for q, a in pairs)


def set_faqs(path, pairs, heading="Common questions"):
    """Replace the visible FAQ run AND the FAQPage JSON-LD so they stay in sync."""
    if not os.path.exists(path):
        return False
    h = read(path)

    # 1. visible <details> run that follows the FAQ heading
    pat = r'(<h2>%s</h2>)(?:<details>.*?</details>)+' % re.escape(heading)
    new, n = re.subn(pat, lambda m: m.group(1) + _faq_details(pairs), h, count=1, flags=re.S)
    if n == 0:
        print("   ! no '%s' details run in %s" % (heading, path))
        return False
    h = new

    # 2. the FAQPage node in the JSON-LD graph
    m = re.search(r'(?is)(<script type="application/ld\+json">\s*)(\{.*?\})(\s*</script>)', h)
    if not m:
        print("   ! no ld+json in %s" % path)
        write(path, h)
        return True
    try:
        data = json.loads(m.group(2))
    except Exception as e:
        print("   ! ld+json will not parse in %s: %s" % (path, e))
        write(path, h)
        return True
    graph = data.get("@graph", [data]) if isinstance(data, dict) else data
    lang = "es-US" if "/es/" in path.replace(os.sep, "/") else "en-US"
    entity = [{"@type": "Question", "name": html.unescape(q),
               "acceptedAnswer": {"@type": "Answer", "text": html.unescape(re.sub(r"<[^>]+>", "", a))}}
              for q, a in pairs]
    for node in graph:
        if isinstance(node, dict) and node.get("@type") == "FAQPage":
            node["mainEntity"] = entity
            break
    else:
        graph.append({"@type": "FAQPage", "inLanguage": lang, "mainEntity": entity})
    if isinstance(data, dict) and "@graph" in data:
        data["@graph"] = graph
    else:
        data = {"@context": "https://schema.org", "@graph": graph}
    body = json.dumps(data, indent=1, ensure_ascii=False)
    h = h[:m.start(2)] + body + h[m.end(2):]
    write(path, h)
    return True


def append_sections(path, html_block, before=r'<div class="cta">'):
    """Insert sections ahead of the CTA block, once (keyed on a marker in the block)."""
    if not os.path.exists(path):
        return False
    h = read(path)
    key = re.search(r'<h2>([^<]{6,160})</h2>', html_block)
    if key and key.group(1) in h:
        return False
    new, n = re.subn(r'(' + before + ')', lambda m: html_block + m.group(1), h, count=1)
    if n == 0:
        print("   ! no anchor %r in %s" % (before, path))
        return False
    write(path, new)
    return True


print("Site: %s (%s, %s)" % (DOMAIN, C, ST))

# ---------------------------------------------------------------- 1. styles
css = read("styles.css")
if ".answer{" not in css:
    css = css.rstrip("\n") + (
        "\n.answer{background:#fff8e8;border-left:4px solid #fca311;padding:14px 16px;"
        "margin:0 0 4px;border-radius:0 8px 8px 0;font-size:18px}"
        "\n.answer strong{color:#14213d}"
        "\n.rel{background:#f3f5f9;border-radius:10px;padding:14px 16px;margin:26px 0;font-size:16px}"
        "\n.rel ul{margin:8px 0 0;padding-left:20px}\n")
    write("styles.css", css)
    print(" + styles.css: .answer / .rel")

# ---------------------------------------------------------------- 2. 404
n404 = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>Page not found | %s</title>\n'
        '<meta name="robots" content="noindex,follow">\n'
        '<link rel="stylesheet" href="/styles.css">\n</head>\n<body>\n'
        '<header><div class="wrap top"><a class="brand" href="/">%s</a>\n'
        '<span class="actions"><a href="/get-a-quote/">Get a free quote</a>'
        '<a class="alt" href="tel:+18323900779">Call (832) 390-0779</a></span></div></header>\n'
        '<main><div class="wrap"><h1>Page not found</h1>\n'
        '<p>That page is not here. These are the ones people look for most:</p>\n'
        '<ul><li><a href="/">Crane rental in %s, %s</a></li>'
        '<li><a href="/crane-rental-cost/">What crane rental costs</a></li>'
        '<li><a href="/operated-crane-rental/">Operated crane rental</a></li>'
        '<li><a href="/boom-truck-rental/">Boom truck rental</a></li>'
        '<li><a href="/service-areas/">Service areas</a></li>'
        '<li><a href="/get-a-quote/">Get a free quote</a></li>'
        '<li><a href="/es/">Espanol: Renta de Gruas %s</a></li></ul>\n'
        '</div></main>\n<footer><div class="wrap">(c) 2026 %s &middot; %s, %s</div></footer>\n'
        '</body></html>\n') % (S["BRAND"], S["BRAND"], C, ST, C, S["BRAND"], C, ST)
if read("404.html") != n404:
    write("404.html", n404)
    print(" + 404.html: viewport (was missing), noindex, real navigation")

# ---------------------------------------------------------------- 3. direct answers (AEO)
# One tight paragraph that answers the page's core question in the first screen,
# which is what gets lifted into AI answers and AI Overviews.
CITE = ('<a href="/crane-rental-cost/">typical estimate, see sources</a>')
CITE_ES = ('<a href="/es/costo-renta-de-grua/">estimado t&iacute;pico, ver fuentes</a>')

ANSWERS_EN = {
 "operated-crane-rental/index.html":
   "Operated crane rental means the crane arrives with its own certified operator, and you are billed "
   "by the hour with a 3 to 4 hour minimum plus travel each way. Around %s most jobs use a 20 to 60 ton "
   "hydraulic truck crane and run about $150 to $450 an hour with the operator included (%s)." % (C, CITE),
 "boom-truck-rental/index.html":
   "A boom truck is the smallest and cheapest operated lift, good for loads up to roughly 10 to 15 tons "
   "at short radius. Published rate sheets put boom trucks at about $145 to $175 an hour with a 3 to 4 "
   "hour minimum (%s). It is the usual pick for signs, HVAC units, trusses and sheds." % CITE,
 "truss-setting/index.html":
   "A crane sets the roof trusses on a typical house in about 3 to 6 hours. Most single-family sets need "
   "a boom truck or a 20 to 40 ton crane, which runs roughly $150 to $450 an hour with the operator and a "
   "3 to 4 hour minimum, so a house truss set commonly lands near $700 to $1,800 (%s)." % CITE,
 "hvac-rooftop-unit-lifts/index.html":
   "Craning a rooftop HVAC unit onto a one or two story building is a 2 to 4 hour job billed at the crane's "
   "4 hour minimum, commonly about $750 to $1,500 for a straightforward swap (%s). Most 3 to 25 ton "
   "rooftop units go up with a 30 to 60 ton truck crane." % CITE,
 "pool-installation-crane/index.html":
   "Setting a fiberglass pool shell takes about 2 to 4 hours of crane time. Shells weigh roughly 1,500 to "
   "4,000 lb, so the crane is sized by how far it has to reach, not by weight: a backyard behind a house "
   "usually needs a 40 to 70 ton crane to clear the roof (%s)." % CITE,
 "sign-installation-crane/index.html":
   "Most business signs, pylon signs and light poles go up with a boom truck at about $145 to $175 an hour "
   "with a 3 to 4 hour minimum (%s). The sign crew does the mounting and wiring; the boom truck holds the "
   "sign in place while they bolt it off." % CITE,
 "shed-and-tiny-home-placement/index.html":
   "Lifting a shed or portable building over a house or fence into a backyard is a 2 to 4 hour crane job. "
   "Sheds run about 2,000 to 8,000 lb and tiny homes 10,000 lb and up, so the reach over the house, not the "
   "weight, usually decides the crane: 40 to 70 ton is common (%s)." % CITE,
 "metal-building-and-steel-erection/index.html":
   "A crane sets the frames on a small metal building or barn in one to three days depending on the span and "
   "the crew. Shop and barn frames usually need a 30 to 60 ton crane, and commercial red iron more, billed "
   "hourly or by the day with the operator included (%s)." % CITE,
 "machinery-and-generator-setting/index.html":
   "Setting a standby generator, machine or tank is priced by weight and reach. A pad-mounted home or small "
   "commercial generator (roughly 500 to 5,000 lb) is usually a boom truck or 20 to 30 ton pick inside the "
   "3 to 4 hour minimum; plant machinery needs a bigger crane and a rigging plan (%s)." % CITE,
 "service-areas/index.html":
   "A local crane company reaches %s and the towns around it, and travel is billed both ways from its yard, "
   "so the closer the job the less you pay to get the crane there. Send the address with your lift details "
   "and the quote comes back with travel already in it." % C,
 "faq/index.html":
   "The questions below cover what a crane costs around %s, what size crane a job needs, who carries the "
   "insurance, when a permit is required, and what to have ready on the day of the lift." % C,
 "how-it-works/index.html":
   "You send the load weight, the reach and the date; an independent, insured crane company that serves %s "
   "replies with a written quote, usually within one business day; you book directly with that company. "
   "Using %s costs you nothing." % (S["REGION"], S["BRAND"]),
 "get-a-quote/index.html":
   "Send the weight of the load, how far the crane has to reach, the address and the date. That is enough for "
   "a local crane company to put a written price on it, usually within one business day. Quotes are free.",
}

ANSWERS_ES = {
 "es/grua-con-operador/index.html":
   "Rentar una gr&uacute;a con operador quiere decir que la gr&uacute;a llega con su propio operador certificado, y se "
   "cobra por hora con un m&iacute;nimo de 3 a 4 horas m&aacute;s el viaje de ida y vuelta. En %s la mayor&iacute;a de los "
   "trabajos usan una gr&uacute;a hidr&aacute;ulica de 20 a 60 toneladas, entre $150 y $450 por hora con operador (%s)." % (C, CITE_ES),
 "es/renta-camion-grua/index.html":
   "El cami&oacute;n gr&uacute;a es el izaje con operador m&aacute;s chico y m&aacute;s barato, para cargas de hasta unas 10 a 15 "
   "toneladas a poco alcance. Las tarifas publicadas van de unos $145 a $175 por hora con m&iacute;nimo de 3 a 4 horas "
   "(%s). Es lo normal para anuncios, aire acondicionado, trusses y casetas." % CITE_ES,
 "es/montaje-de-trusses/index.html":
   "Una gr&uacute;a monta los trusses de techo de una casa normal en unas 3 a 6 horas. Casi todas las casas necesitan "
   "un cami&oacute;n gr&uacute;a o una gr&uacute;a de 20 a 40 toneladas, entre $150 y $450 por hora con operador y m&iacute;nimo de 3 a "
   "4 horas, as&iacute; que el montaje suele quedar entre $700 y $1,800 (%s)." % CITE_ES,
 "es/izaje-unidades-aire-acondicionado/index.html":
   "Subir una unidad de aire acondicionado al techo de un edificio de uno o dos pisos es un trabajo de 2 a 4 "
   "horas que se cobra al m&iacute;nimo de 4 horas, com&uacute;nmente entre $750 y $1,500 por un cambio sencillo (%s). "
   "Las unidades de 3 a 25 toneladas suben con una gr&uacute;a de 30 a 60 toneladas." % CITE_ES,
 "es/grua-para-albercas/index.html":
   "Colocar una alberca de fibra de vidrio lleva unas 2 a 4 horas de gr&uacute;a. Las albercas pesan entre 1,500 y "
   "4,000 libras, as&iacute; que la gr&uacute;a se escoge por el alcance, no por el peso: un patio detr&aacute;s de la casa "
   "normalmente pide una gr&uacute;a de 40 a 70 toneladas para pasar por encima del techo (%s)." % CITE_ES,
 "es/grua-para-anuncios/index.html":
   "Casi todos los anuncios de negocio, anuncios de poste y postes de luz se instalan con cami&oacute;n gr&uacute;a, entre "
   "$145 y $175 por hora con m&iacute;nimo de 3 a 4 horas (%s). La cuadrilla del anuncio hace el montaje y el "
   "cableado; el cami&oacute;n gr&uacute;a sostiene el anuncio mientras lo atornillan." % CITE_ES,
 "es/grua-para-casetas-y-casas-chicas/index.html":
   "Subir una caseta o edificio port&aacute;til por encima de la casa o la cerca al patio es un trabajo de 2 a 4 horas. "
   "Las casetas pesan de 2,000 a 8,000 libras y las casas chicas 10,000 libras o m&aacute;s, as&iacute; que lo que decide la "
   "gr&uacute;a casi siempre es el alcance, no el peso: de 40 a 70 toneladas es lo com&uacute;n (%s)." % CITE_ES,
 "es/grua-para-edificios-metalicos/index.html":
   "Una gr&uacute;a levanta la estructura de un edificio met&aacute;lico o granero chico en uno a tres d&iacute;as, seg&uacute;n el claro y "
   "la cuadrilla. Los talleres y graneros piden una gr&uacute;a de 30 a 60 toneladas, y el acero comercial m&aacute;s, "
   "cobrada por hora o por d&iacute;a con operador incluido (%s)." % CITE_ES,
 "es/grua-para-maquinaria-y-generadores/index.html":
   "Colocar un generador de respaldo, una m&aacute;quina o un tanque se cotiza por peso y alcance. Un generador de "
   "casa o de negocio chico (unas 500 a 5,000 libras) normalmente entra en el m&iacute;nimo de 3 a 4 horas de un "
   "cami&oacute;n gr&uacute;a o una gr&uacute;a de 20 a 30 toneladas; la maquinaria de planta pide m&aacute;s gr&uacute;a y un plan de "
   "aparejos (%s)." % CITE_ES,
 "es/zonas-de-servicio/index.html":
   "Una compa&ntilde;&iacute;a local de gr&uacute;as llega a %s y a los pueblos de alrededor, y el viaje se cobra de ida y vuelta "
   "desde su patio, as&iacute; que entre m&aacute;s cerca el trabajo, menos paga por traer la gr&uacute;a. Mande la direcci&oacute;n con "
   "los datos del izaje y la cotizaci&oacute;n ya viene con el viaje incluido." % C,
 "es/preguntas-frecuentes/index.html":
   "Las preguntas de abajo cubren cu&aacute;nto cuesta una gr&uacute;a en %s, qu&eacute; tama&ntilde;o necesita un trabajo, qui&eacute;n lleva "
   "el seguro, cu&aacute;ndo se necesita permiso, y qu&eacute; hay que tener listo el d&iacute;a del izaje." % C,
 "es/como-funciona/index.html":
   "Usted manda el peso de la carga, el alcance y la fecha; una compa&ntilde;&iacute;a de gr&uacute;as independiente y asegurada "
   "que da servicio en %s le responde con una cotizaci&oacute;n por escrito, normalmente en un d&iacute;a h&aacute;bil; usted reserva "
   "directamente con esa compa&ntilde;&iacute;a. Usar %s no le cuesta nada." % (S["REGION_ES"], S["BRAND_ES"]),
 "es/cotizacion/index.html":
   "Mande el peso de la carga, qu&eacute; tan lejos tiene que alcanzar la gr&uacute;a, la direcci&oacute;n y la fecha. Con eso una "
   "compa&ntilde;&iacute;a local de gr&uacute;as le puede poner precio por escrito, normalmente en un d&iacute;a h&aacute;bil. Las "
   "cotizaciones son gratis.",
}

for rel, ans in ANSWERS_EN.items():
    if insert_answer(rel, ans):
        print(" + answer: %s" % rel)
for rel, ans in ANSWERS_ES.items():
    if insert_answer(rel, ans, label="Respuesta corta:"):
        print(" + answer: %s" % rel)

# town pages: same treatment, generated from whatever town pages exist
for d in sorted(os.listdir(".")):
    if d.startswith("crane-rental-") and d.endswith(("-tn", "-ok")) and os.path.isdir(d):
        town = d[len("crane-rental-"):-3].replace("-", " ").title()
        insert_answer(
            "%s/index.html" % d,
            "Crane rental in %s, %s is handled by the same local crane companies that cover %s, and travel is "
            "billed from their yard, so a %s job is quoted the same way a %s one is: hourly with the operator, "
            "3 to 4 hour minimum, roughly $150 to $450 an hour for a boom truck or small crane (%s)."
            % (town, ST, C, town, C, CITE))
for d in sorted(os.listdir("es")) if os.path.isdir("es") else []:
    if d.startswith("renta-de-gruas-") and d.endswith(("-tn", "-ok")) and os.path.isdir("es/" + d):
        town = d[len("renta-de-gruas-"):-3].replace("-", " ").title()
        insert_answer(
            "es/%s/index.html" % d,
            "La renta de gr&uacute;as en %s, %s la atienden las mismas compa&ntilde;&iacute;as locales que cubren %s, y el viaje se "
            "cobra desde su patio, as&iacute; que un trabajo en %s se cotiza igual que uno en %s: por hora con operador, "
            "m&iacute;nimo de 3 a 4 horas, entre $150 y $450 por hora por un cami&oacute;n gr&uacute;a o una gr&uacute;a chica (%s)."
            % (town, ST, C, town, C, CITE_ES),
            label="Respuesta corta:")

# ---------------------------------------------------------------- 4. expand thin pages
REL_EN = ('<div class="rel"><strong>Related</strong><ul>'
          '<li><a href="/crane-rental-cost/">What crane rental costs in %s</a></li>'
          '<li><a href="/what-size-crane-do-i-need/">What size crane do I need?</a></li>'
          '<li><a href="/operated-crane-rental/">Operated crane rental</a></li>'
          '<li><a href="/boom-truck-rental/">Boom truck rental</a></li>'
          '<li><a href="/service-areas/">Towns we cover</a></li></ul></div>') % C
REL_ES = ('<div class="rel"><strong>Relacionado</strong><ul>'
          '<li><a href="/es/costo-renta-de-grua/">Cu&aacute;nto cuesta una gr&uacute;a en %s</a></li>'
          '<li><a href="/es/que-tamano-de-grua-necesito/">&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito?</a></li>'
          '<li><a href="/es/grua-con-operador/">Gr&uacute;a con operador</a></li>'
          '<li><a href="/es/renta-camion-grua/">Cami&oacute;n gr&uacute;a</a></li>'
          '<li><a href="/es/zonas-de-servicio/">Pueblos que cubrimos</a></li></ul></div>') % C

SRC = ('<p class="disclose">Rates above are typical estimates, not quotes. Sources: BigRentz national crane '
       'rental rates (April 2026) and published rate sheets from crane companies in TX, SC, CA and CO '
       '(BuilderMuse, 2026). Your written quote comes from the crane company that does the lift.</p>')
SRC_ES = ('<p class="disclose">Los precios de arriba son estimados t&iacute;picos, no cotizaciones. Fuentes: tarifas '
          'nacionales de renta de gr&uacute;as de BigRentz (abril 2026) y listas de precios publicadas por compa&ntilde;&iacute;as de '
          'gr&uacute;as en TX, SC, CA y CO (BuilderMuse, 2026). Su cotizaci&oacute;n por escrito viene de la compa&ntilde;&iacute;a que '
          'hace el izaje.</p>')

TRUSS_EN = (
 '<h2>What size crane sets roof trusses</h2>'
 '<p>Two things pick the crane: how heavy the heaviest bundle is, and how far the crane has to reach to put it '
 'on the walls. Reach is usually what decides it, because a crane loses capacity fast as the boom goes out.</p>'
 '<table><tr><th>Job</th><th>Typical crane</th><th>Why</th></tr>'
 '<tr><td>Single-story house, trusses staged beside the slab</td><td>Boom truck or 20&ndash;30 ton</td>'
 '<td>Short radius, light bundles</td></tr>'
 '<tr><td>Two-story house, or long spans</td><td>30&ndash;40 ton</td><td>More boom to clear the walls</td></tr>'
 '<tr><td>Tight lot, crane has to set back from the build</td><td>40&ndash;60 ton</td>'
 '<td>Capacity at a long radius</td></tr>'
 '<tr><td>Commercial or long-span trusses, girder trusses</td><td>60 ton and up</td>'
 '<td>Heavy single picks</td></tr></table>'
 '<h2>What a truss set costs around %s</h2>'
 '<p>Truss sets are billed as crane time, not per truss. At roughly $150 to $450 an hour with the operator and a '
 '3 to 4 hour minimum, a house set commonly lands between $700 and $1,800. Add travel both ways from the crane '
 'company&rsquo;s yard and a fuel surcharge, which published rate sheets often put at 7 to 8 percent. A long or '
 'cut-up roof that keeps the crane on site past the minimum costs more; a simple gable that is rigged and ready '
 'can finish inside it.</p>'
 '<h2>What to have ready before the crane arrives</h2>'
 '<p>Crane time is the expensive part, so the goal is that nothing waits on you. Have the trusses delivered as '
 'close to the crane&rsquo;s setup spot as the lot allows, and stacked in the order they go on. Walls should be '
 'braced, plumb and nailed off. The framing crew should be on site when the crane shows up, not an hour later. '
 'Clear a firm, level pad for the outriggers, keep the overhead power lines in mind when you pick that spot, and '
 'tell the crane company up front if the only setup is in the street, since that can mean a lane closure.</p>'
 + SRC) % C

TRUSS_ES = (
 '<h2>Qu&eacute; tama&ntilde;o de gr&uacute;a monta trusses de techo</h2>'
 '<p>Dos cosas escogen la gr&uacute;a: cu&aacute;nto pesa el bulto m&aacute;s pesado, y qu&eacute; tan lejos tiene que alcanzar la gr&uacute;a '
 'para ponerlo sobre los muros. Casi siempre lo que decide es el alcance, porque la gr&uacute;a pierde capacidad '
 'r&aacute;pido conforme sale la pluma.</p>'
 '<table><tr><th>Trabajo</th><th>Gr&uacute;a t&iacute;pica</th><th>Por qu&eacute;</th></tr>'
 '<tr><td>Casa de un piso, trusses a un lado de la losa</td><td>Cami&oacute;n gr&uacute;a o 20&ndash;30 ton</td>'
 '<td>Poco alcance, bultos ligeros</td></tr>'
 '<tr><td>Casa de dos pisos, o claros largos</td><td>30&ndash;40 ton</td><td>M&aacute;s pluma para librar los muros</td></tr>'
 '<tr><td>Terreno apretado, la gr&uacute;a se tiene que alejar</td><td>40&ndash;60 ton</td>'
 '<td>Capacidad a mucho alcance</td></tr>'
 '<tr><td>Trusses comerciales o de claro largo</td><td>60 ton o m&aacute;s</td><td>Izajes pesados de una pieza</td></tr></table>'
 '<h2>Cu&aacute;nto cuesta montar trusses en %s</h2>'
 '<p>El montaje se cobra por tiempo de gr&uacute;a, no por truss. Entre $150 y $450 por hora con operador y m&iacute;nimo de 3 '
 'a 4 horas, una casa normalmente queda entre $700 y $1,800. Agregue el viaje de ida y vuelta desde el patio de '
 'la compa&ntilde;&iacute;a y el cargo por combustible, que las listas publicadas suelen poner en 7 u 8 por ciento. Un techo '
 'largo o muy cortado que deja la gr&uacute;a en obra despu&eacute;s del m&iacute;nimo cuesta m&aacute;s; un techo sencillo ya aparejado '
 'puede terminar dentro del m&iacute;nimo.</p>'
 '<h2>Qu&eacute; tener listo antes de que llegue la gr&uacute;a</h2>'
 '<p>El tiempo de gr&uacute;a es lo caro, as&iacute; que la idea es que nada espere por usted. Pida que los trusses se '
 'entreguen lo m&aacute;s cerca posible del punto donde se va a parar la gr&uacute;a, y apilados en el orden en que suben. '
 'Los muros deben estar arriostrados, a plomo y bien clavados. La cuadrilla de armado debe estar en obra cuando '
 'llega la gr&uacute;a, no una hora despu&eacute;s. Deje una base firme y nivelada para los estabilizadores, tome en cuenta '
 'los cables de luz al escoger ese punto, y avise desde el principio si la &uacute;nica forma de pararla es en la '
 'calle, porque eso puede significar cerrar un carril.</p>'
 + SRC_ES) % C

HVAC_EN = (
 '<h2>Sizing the crane for a rooftop unit</h2>'
 '<p>Rooftop units are not heavy by crane standards. What costs you boom is the setback: how far the crane has to '
 'stand from the building and how far across the roof the curb sits.</p>'
 '<table><tr><th>Unit</th><th>Building</th><th>Typical crane</th></tr>'
 '<tr><td>3&ndash;5 ton RTU (about 700&ndash;1,200 lb)</td><td>One story, parking next to the wall</td>'
 '<td>Boom truck or 20&ndash;30 ton</td></tr>'
 '<tr><td>5&ndash;10 ton RTU (about 1,200&ndash;2,500 lb)</td><td>One to two story</td><td>30&ndash;40 ton</td></tr>'
 '<tr><td>10&ndash;25 ton RTU (about 2,500&ndash;6,000 lb)</td><td>Two story, or curb set back from the edge</td>'
 '<td>40&ndash;70 ton</td></tr>'
 '<tr><td>Any unit, crane has to reach over the building</td><td>Deep roof, no close setup</td>'
 '<td>70 ton and up</td></tr></table>'
 '<h2>Scheduling and parking lot access</h2>'
 '<p>Most rooftop swaps around %s go early: the crane sets up at first light, the old unit comes off, the new one '
 'goes on, and the lot is clear before the business opens. That matters more on retail and restaurant work than '
 'the crane rate does. Tell the crane company what hours the lot can be blocked, whether you need cones or a '
 'flagger, where the dumpster or the delivery truck will be, and whether the roof curb needs an adapter. If the '
 'unit is coming off a roof on a busy street, ask early about a lane closure, because that is a permit and a '
 'lead time, not a same-day decision.</p>'
 '<h2>What to send for a rooftop quote</h2>'
 '<p>Send the unit weight from the spec sheet, the curb adapter weight if there is one, the building height, the '
 'distance from where a crane can park to the curb, whether the old unit comes down on the same trip, and the '
 'date. That is enough for a written price. Sending a photo of the building and the parking lot saves a site '
 'visit more often than not.</p>'
 + SRC) % C

HVAC_ES = (
 '<h2>C&oacute;mo se escoge la gr&uacute;a para una unidad de techo</h2>'
 '<p>Las unidades de techo no son pesadas para una gr&uacute;a. Lo que cuesta pluma es la distancia: qu&eacute; tan lejos se '
 'tiene que parar la gr&uacute;a del edificio y qu&eacute; tan adentro del techo queda la base.</p>'
 '<table><tr><th>Unidad</th><th>Edificio</th><th>Gr&uacute;a t&iacute;pica</th></tr>'
 '<tr><td>3&ndash;5 toneladas (unas 700&ndash;1,200 lb)</td><td>Un piso, estacionamiento pegado al muro</td>'
 '<td>Cami&oacute;n gr&uacute;a o 20&ndash;30 ton</td></tr>'
 '<tr><td>5&ndash;10 toneladas (unas 1,200&ndash;2,500 lb)</td><td>Uno a dos pisos</td><td>30&ndash;40 ton</td></tr>'
 '<tr><td>10&ndash;25 toneladas (unas 2,500&ndash;6,000 lb)</td><td>Dos pisos, o base lejos de la orilla</td>'
 '<td>40&ndash;70 ton</td></tr>'
 '<tr><td>Cualquier unidad, hay que pasar por encima del edificio</td><td>Techo profundo, sin lugar cerca</td>'
 '<td>70 ton o m&aacute;s</td></tr></table>'
 '<h2>Horario y acceso al estacionamiento</h2>'
 '<p>Casi todos los cambios de unidad en %s se hacen temprano: la gr&uacute;a se para al amanecer, baja la unidad '
 'vieja, sube la nueva, y el estacionamiento queda libre antes de que abra el negocio. En tiendas y '
 'restaurantes eso importa m&aacute;s que la tarifa de la gr&uacute;a. D&iacute;gale a la compa&ntilde;&iacute;a a qu&eacute; horas se puede bloquear '
 'el estacionamiento, si necesita conos o banderero, d&oacute;nde va a estar el cont&eacute;n de basura o el cami&oacute;n de '
 'entrega, y si la base del techo necesita adaptador. Si la unidad sale de un techo sobre una calle con mucho '
 'tr&aacute;fico, pregunte desde temprano por el cierre de carril, porque eso es permiso y tiempo de espera, no algo '
 'que se decide el mismo d&iacute;a.</p>'
 '<h2>Qu&eacute; mandar para cotizar un izaje de techo</h2>'
 '<p>Mande el peso de la unidad de la hoja t&eacute;cnica, el peso del adaptador si lleva, la altura del edificio, la '
 'distancia de donde se puede parar la gr&uacute;a hasta la base, si la unidad vieja baja en el mismo viaje, y la '
 'fecha. Con eso alcanza para un precio por escrito. Mandar una foto del edificio y del estacionamiento casi '
 'siempre evita una visita.</p>'
 + SRC_ES) % C

HOW_EN = (
 '<h2>What to send</h2>'
 '<p>A crane company can price almost any ordinary lift from four things: what the load weighs, how far the crane '
 'has to reach to place it, the address, and the date. If you do not know the weight, send the make and model, or '
 'a photo of the spec plate. If you do not know the reach, send a photo of where the crane would park and where '
 'the load has to land. Guessing low on either one is the main reason a quote changes on the day.</p>'
 '<h2>How long it takes</h2>'
 '<p>Requests usually get a written quote back within one business day. Booking depends on the crane: a boom truck '
 'or small crane can often be scheduled within a week, and sometimes same-week for a morning slot, while a larger '
 'crane in the middle of building season books further out. Weather moves lifts more than scheduling does, so ask '
 'what the company&rsquo;s wind limit is and what happens if the day gets called off.</p>'
 '<h2>Insurance and who is responsible</h2>'
 '<p>The crane company carries its own general liability and the operator&rsquo;s certification, and it is normal to '
 'ask for a certificate of insurance before the job. Ask who is rigging the load, because that is the line that '
 'matters: if the crane company rigs it, that is on them, and if your crew rigs it, that is on you. For anything '
 'over a building, over a road, or near power lines, ask what the company needs from you in writing before the '
 'crane rolls.</p>')

HOW_ES = (
 '<h2>Qu&eacute; mandar</h2>'
 '<p>Una compa&ntilde;&iacute;a de gr&uacute;as puede cotizar casi cualquier izaje normal con cuatro datos: cu&aacute;nto pesa la carga, '
 'qu&eacute; tan lejos tiene que alcanzar la gr&uacute;a para colocarla, la direcci&oacute;n y la fecha. Si no sabe el peso, mande '
 'la marca y el modelo, o una foto de la placa de datos. Si no sabe el alcance, mande una foto de d&oacute;nde se '
 'parar&iacute;a la gr&uacute;a y d&oacute;nde tiene que quedar la carga. Calcular de menos en cualquiera de los dos es la raz&oacute;n '
 'principal de que una cotizaci&oacute;n cambie el mismo d&iacute;a.</p>'
 '<h2>Cu&aacute;nto tarda</h2>'
 '<p>Las solicitudes normalmente reciben cotizaci&oacute;n por escrito en un d&iacute;a h&aacute;bil. La fecha depende de la gr&uacute;a: un '
 'cami&oacute;n gr&uacute;a o una gr&uacute;a chica muchas veces se agenda dentro de una semana, y a veces la misma semana para un '
 'turno de la ma&ntilde;ana, mientras que una gr&uacute;a grande en plena temporada de construcci&oacute;n se agenda con m&aacute;s '
 'tiempo. El clima mueve los izajes m&aacute;s que la agenda, as&iacute; que pregunte cu&aacute;l es el l&iacute;mite de viento de la '
 'compa&ntilde;&iacute;a y qu&eacute; pasa si se cancela el d&iacute;a.</p>'
 '<h2>Seguro y de qui&eacute;n es la responsabilidad</h2>'
 '<p>La compa&ntilde;&iacute;a de gr&uacute;as lleva su propia responsabilidad civil y la certificaci&oacute;n del operador, y es normal '
 'pedir el certificado de seguro antes del trabajo. Pregunte qui&eacute;n apareja la carga, porque esa es la l&iacute;nea que '
 'importa: si la apareja la compa&ntilde;&iacute;a, es de ellos, y si la apareja su cuadrilla, es de usted. Para cualquier '
 'cosa por encima de un edificio, sobre una calle o cerca de cables de luz, pregunte qu&eacute; necesitan de usted por '
 'escrito antes de que salga la gr&uacute;a.</p>')

for path, block, rel in (
    ("truss-setting/index.html", TRUSS_EN, REL_EN),
    ("es/montaje-de-trusses/index.html", TRUSS_ES, REL_ES),
    ("hvac-rooftop-unit-lifts/index.html", HVAC_EN, REL_EN),
    ("es/izaje-unidades-aire-acondicionado/index.html", HVAC_ES, REL_ES),
    ("how-it-works/index.html", HOW_EN, REL_EN),
    ("es/como-funciona/index.html", HOW_ES, REL_ES),
):
    if append_sections(path, block):
        print(" + expanded: %s" % path)
    if append_sections(path, rel, before=r'<p class="disclose">'):
        print(" + related links: %s" % path)

# ---------------------------------------------------------------- 5. real FAQ questions
# Phrased the way people actually ask them, which is what AEO surfaces.
set_faqs("truss-setting/index.html", [
 ("How long does a truss set take?",
  "A typical single-family house takes about 3 to 6 hours of crane time, depending on the roof and the crew."),
 ("How much does it cost to crane roof trusses?",
  "Crane time runs roughly $150 to $450 an hour with the operator and a 3 to 4 hour minimum, so most house "
  "truss sets land between $700 and $1,800 plus travel. That is a typical estimate, not a quote."),
 ("What size crane do I need to set trusses?",
  "A single-story house with trusses staged beside the slab is usually a boom truck or a 20 to 30 ton crane. "
  "Two-story houses and tight lots where the crane has to set back need 30 to 60 ton."),
 ("Do I need my own rigging for trusses?",
  "Most crane companies bring standard slings and spreader bars. Ask when you book."),
 ("Can one crane set trusses on two houses in a day?",
  "Often yes, if the houses are close together and both framing crews are ready. Ask for it to be quoted as "
  "one mobilization with two setups, which is cheaper than two separate minimums."),
 ("Who guides the trusses into place?",
  "Your framing crew. The operator runs the crane and the crew sets and braces each truss, so the crew needs "
  "to be on site when the crane arrives."),
])

set_faqs("es/montaje-de-trusses/index.html", [
 ("&iquest;Cu&aacute;nto tarda montar los trusses?",
  "Una casa normal lleva unas 3 a 6 horas de gr&uacute;a, seg&uacute;n el techo y la cuadrilla."),
 ("&iquest;Cu&aacute;nto cuesta subir trusses con gr&uacute;a?",
  "El tiempo de gr&uacute;a va de unos $150 a $450 por hora con operador y m&iacute;nimo de 3 a 4 horas, as&iacute; que casi "
  "todas las casas quedan entre $700 y $1,800 m&aacute;s el viaje. Es un estimado t&iacute;pico, no una cotizaci&oacute;n."),
 ("&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito para trusses?",
  "Una casa de un piso con los trusses a un lado de la losa normalmente es cami&oacute;n gr&uacute;a o gr&uacute;a de 20 a 30 "
  "toneladas. Las casas de dos pisos y los terrenos apretados piden de 30 a 60 toneladas."),
 ("&iquest;Necesito mis propios aparejos?",
  "Casi todas las compa&ntilde;&iacute;as llevan eslingas y barras separadoras est&aacute;ndar. Preg&uacute;ntelo al reservar."),
 ("&iquest;Una gr&uacute;a puede montar trusses en dos casas el mismo d&iacute;a?",
  "Muchas veces s&iacute;, si las casas est&aacute;n cerca y las dos cuadrillas est&aacute;n listas. Pida que se cotice como una "
  "sola movilizaci&oacute;n con dos posiciones, que sale m&aacute;s barato que dos m&iacute;nimos aparte."),
 ("&iquest;Qui&eacute;n gu&iacute;a los trusses a su lugar?",
  "Su cuadrilla de armado. El operador maneja la gr&uacute;a y la cuadrilla coloca y arriostra cada truss, por eso "
  "la cuadrilla tiene que estar en obra cuando llega la gr&uacute;a."),
], heading="Preguntas frecuentes")

set_faqs("hvac-rooftop-unit-lifts/index.html", [
 ("How much does a crane cost to lift a rooftop unit?",
  "Expect the crane's hourly rate with a 4 hour minimum, roughly $750 to $1,500 for a simple lift, more for "
  "long reaches or two-crane picks. That is a typical estimate, not a quote."),
 ("Can the crane remove the old unit too?",
  "Yes. Plan both picks for the same visit to save a second minimum charge."),
 ("How long does a rooftop HVAC swap take?",
  "The crane part is usually 2 to 4 hours for one unit, including setup and teardown. The mechanical "
  "connection afterwards is your contractor's time, not crane time."),
 ("What size crane lifts a rooftop AC unit?",
  "Most 3 to 25 ton rooftop units on one and two story buildings go up with a 30 to 60 ton truck crane. If "
  "the crane has to reach over the building to a curb set back from the edge, it takes more."),
 ("Do you need to close the parking lot?",
  "Usually just the part the crane sets up in, plus the swing path. Most lifts are booked early in the "
  "morning so the lot is clear before the business opens."),
 ("Is a permit needed to crane a unit onto a roof?",
  "Not for a lift inside private property in most cases. If the crane has to set up in the street or block a "
  "lane, that is a permit through the city and needs lead time, so raise it early."),
])

set_faqs("es/izaje-unidades-aire-acondicionado/index.html", [
 ("&iquest;Cu&aacute;nto cuesta subir una unidad al techo con gr&uacute;a?",
  "Cuente la tarifa por hora con m&iacute;nimo de 4 horas, unos $750 a $1,500 por un izaje sencillo, m&aacute;s si hay "
  "mucho alcance o se necesitan dos gr&uacute;as. Es un estimado t&iacute;pico, no una cotizaci&oacute;n."),
 ("&iquest;La gr&uacute;a tambi&eacute;n baja la unidad vieja?",
  "S&iacute;. Programe los dos izajes en la misma visita para no pagar un segundo m&iacute;nimo."),
 ("&iquest;Cu&aacute;nto tarda un cambio de unidad de techo?",
  "La parte de gr&uacute;a normalmente es de 2 a 4 horas por unidad, contando armado y desarmado. La conexi&oacute;n "
  "mec&aacute;nica despu&eacute;s es tiempo de su contratista, no de la gr&uacute;a."),
 ("&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a sube un aire acondicionado de techo?",
  "Las unidades de 3 a 25 toneladas en edificios de uno y dos pisos suben con una gr&uacute;a de 30 a 60 toneladas. "
  "Si la gr&uacute;a tiene que pasar por encima del edificio hasta una base lejos de la orilla, se necesita m&aacute;s."),
 ("&iquest;Hay que cerrar el estacionamiento?",
  "Normalmente solo la parte donde se para la gr&uacute;a y por donde gira la carga. Casi todos los izajes se "
  "agendan temprano para dejar libre el estacionamiento antes de que abra el negocio."),
 ("&iquest;Se necesita permiso para subir una unidad al techo?",
  "En la mayor&iacute;a de los casos no, si el izaje es dentro de propiedad privada. Si la gr&uacute;a se tiene que parar "
  "en la calle o bloquear un carril, eso es un permiso de la ciudad y necesita tiempo, as&iacute; que av&iacute;selo pronto."),
], heading="Preguntas frecuentes")

set_faqs("how-it-works/index.html", [
 ("Does it cost anything to request a quote?",
  "No. Requests are free, and you are under no obligation to book."),
 ("Who actually does the lift?",
  "An independent, insured crane company with certified operators. %s does not own cranes and is not party "
  "to the job you book." % S["BRAND"]),
 ("How fast do I hear back?",
  "Usually within one business day with a written quote."),
 ("Can I talk to the crane company directly?",
  "Yes, and you should. The quote comes from that company and you book, schedule and pay it directly."),
])

set_faqs("es/como-funciona/index.html", [
 ("&iquest;Cuesta algo pedir una cotizaci&oacute;n?",
  "No. Las solicitudes son gratis y usted no queda obligado a reservar."),
 ("&iquest;Qui&eacute;n hace el izaje?",
  "Una compa&ntilde;&iacute;a de gr&uacute;as independiente y asegurada con operadores certificados. %s no es due&ntilde;a de gr&uacute;as ni "
  "es parte del trabajo que usted reserva." % S["BRAND_ES"]),
 ("&iquest;Qu&eacute; tan r&aacute;pido me responden?",
  "Normalmente en un d&iacute;a h&aacute;bil, con cotizaci&oacute;n por escrito."),
 ("&iquest;Puedo hablar directo con la compa&ntilde;&iacute;a de gr&uacute;as?",
  "S&iacute;, y conviene. La cotizaci&oacute;n viene de esa compa&ntilde;&iacute;a, y usted reserva, agenda y paga directamente con ella."),
], heading="Preguntas frecuentes")
print(" + FAQ sets rewritten (visible + FAQPage schema in sync)")

# ---------------------------------------------------------------- 6. meta descriptions over 165 chars
def trim_descriptions(limit=165, floor=120, only_over=175):
    hits = 0
    for dirpath, _, files in os.walk("."):
        if ".git" in dirpath.split(os.sep):
            continue
        for f in files:
            if f != "index.html":
                continue
            p = os.path.join(dirpath, f).lstrip("./")
            h = read(p)
            m = re.search(r'<meta name="description" content="([^"]*)"', h)
            raw = m.group(1)
            if not m or len(html.unescape(raw)) <= only_over:
                continue
            d = html.unescape(raw)
            # keep whole sentences, drop from the end until it fits
            parts = re.split(r'(?<=[.!?])\s+', d)
            out = ""
            for s in parts:
                if len(out) + len(s) + 1 > limit:
                    break
                out = (out + " " + s).strip()
            if len(out) < floor:
                out = d[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "."
            set_meta_description(p, out)
            hits += 1
            print("   trimmed %s (%d -> %d chars rendered)"
                  % (p, len(html.unescape(raw)), len(out)))
    return hits

n = trim_descriptions()
print(" + %d meta descriptions trimmed under 165 chars" % n)

# privacy pages had 35-char descriptions
set_meta_description("privacy/index.html",
 "How %s handles the lift details you send: what is collected, who it is shared with, and how to ask for it "
 "to be deleted." % S["BRAND"])
set_meta_description("es/privacidad/index.html",
 "C&oacute;mo %s maneja los datos del izaje que usted manda: qu&eacute; se recopila, con qui&eacute;n se comparte y c&oacute;mo pedir "
 "que se borre." % S["BRAND_ES"])
print(" + privacy descriptions filled out")

# ---------------------------------------------------------------- 7. new pages
# Reuse the live header/nav/footer and the real areaServed list so new pages
# cannot drift from the rest of the site.
_src_en = read("truss-setting/index.html")
_src_es = read("es/montaje-de-trusses/index.html")
NAV_EN = re.search(r'(?s)<nav><div class="wrap">.*?</div></nav>', _src_en).group(0)
NAV_ES = re.search(r'(?s)<nav><div class="wrap">.*?</div></nav>', _src_es).group(0)
FOOT_EN = re.sub(r'Updated \d{4}-\d{2}-\d{2}', 'Updated %s' % TODAY,
                 re.search(r'(?s)<footer>.*?</footer>', _src_en).group(0))
FOOT_ES = re.sub(r'Actualizado \d{4}-\d{2}-\d{2}|Updated \d{4}-\d{2}-\d{2}', 'Updated %s' % TODAY,
                 re.search(r'(?s)<footer>.*?</footer>', _src_es).group(0))
AREA = json.loads(re.search(r'(?s)<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                            _src_en).group(1))["@graph"][0]["areaServed"]
DISC_EN = re.search(r'(?s)<p class="disclose">.*?</p>', _src_en).group(0)
DISC_ES = re.search(r'(?s)<p class="disclose">.*?</p>', _src_es).group(0)
CTA_EN = re.search(r'(?s)<div class="cta">.*?</div>', _src_en).group(0)
CTA_ES = re.search(r'(?s)<div class="cta">.*?</div>', _src_es).group(0)


def header(es, alt_href, alt_label):
    brand = S["BRAND_ES"] if es else S["BRAND"]
    home = "/es/" if es else "/"
    quote = "/es/cotizacion/" if es else "/get-a-quote/"
    qlabel = "Pida cotizaci&oacute;n gratis" if es else "Get a free quote"
    return ('<header><div class="wrap top"><a class="brand" href="%s">%s</a>\n'
            '<span class="actions"><a href="%s">%s</a>'
            '<a class="alt" href="tel:+18323900779">Call (832) 390-0779</a>'
            '<a class="alt" href="sms:+18323900779">Text</a>'
            '<a class="alt" href="%s" hreflang="%s">%s</a></span></div>\n%s</header>'
            % (home, brand, quote, qlabel, alt_href, "es" if not es else "en",
               alt_label, NAV_ES if es else NAV_EN))


def build_page(slug_en, slug_es, es, title, desc, h1, lead, body, faqs,
               service_name, breadcrumb):
    """Write one page. slug_* are directory paths with trailing slash."""
    path = (("es/" + slug_es) if es else slug_en).rstrip("/") + "/index.html"
    url_en, url_es = BASE + "/" + slug_en, BASE + "/es/" + slug_es
    me, other = (url_es, url_en) if es else (url_en, url_es)
    lang = "es-US" if es else "en-US"
    graph = [
        {"@type": "Organization", "@id": BASE + "/#org", "name": S["BRAND"],
         "alternateName": S["BRAND_ES"], "url": BASE + "/",
         "description": re.sub(r"<[^>]+>", "", DISC_EN).strip(),
         "areaServed": AREA, "telephone": "+18323900779"},
        {"@type": "Service", "name": service_name, "serviceType": service_name,
         "areaServed": AREA, "broker": {"@id": BASE + "/#org"}, "url": me,
         "inLanguage": lang,
         "offers": {"@type": "Offer", "priceCurrency": "USD",
                    "description": ("Tarifa por hora con operador; cotizaci\u00f3n por escrito por trabajo"
                                    if es else "Hourly rate with operator; written quote per job")}},
        {"@type": "FAQPage", "inLanguage": lang, "mainEntity": [
            {"@type": "Question", "name": html.unescape(q),
             "acceptedAnswer": {"@type": "Answer", "text": html.unescape(re.sub(r"<[^>]+>", "", a))}}
            for q, a in faqs]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio" if es else "Home",
             "item": (BASE + "/es/") if es else (BASE + "/")},
            {"@type": "ListItem", "position": 2, "name": html.unescape(breadcrumb), "item": me}]},
    ]
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=1, ensure_ascii=False)
    alt_href = ("/" + slug_en) if es else ("/es/" + slug_es)
    alt_label = "English" if es else "Espa&ntilde;ol"
    doc = (
        '<!doctype html>\n<html lang="%s">\n<head>\n'
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>%s</title>\n<meta name="description" content="%s">\n'
        '<link rel="canonical" href="%s">\n'
        '<link rel="alternate" hreflang="en-US" href="%s">\n'
        '<link rel="alternate" hreflang="es-US" href="%s">\n'
        '<link rel="alternate" hreflang="x-default" href="%s">\n'
        '<meta property="og:title" content="%s"><meta property="og:description" content="%s">\n'
        '<meta property="og:url" content="%s"><meta property="og:type" content="website">'
        '<meta property="og:locale" content="%s">\n'
        '<meta name="geo.region" content="US-%s"><meta name="geo.placename" content="%s">\n'
        '<link rel="stylesheet" href="/styles.css">\n'
        '<script type="application/ld+json">\n%s\n</script>\n</head>\n<body>\n%s\n'
        '<section class="hero"><div class="wrap"><h1>%s</h1><p class="lead">%s</p></div></section>\n'
        '<main><div class="wrap">\n%s\n<h2>%s</h2>%s\n%s\n%s\n</div></main>\n%s\n</body></html>\n'
        % (lang, title, desc, me, url_en, url_es, url_en, title, desc, me,
           "es_US" if es else "en_US", ST, C, ld,
           header(es, alt_href, alt_label), h1, lead, body,
           "Preguntas frecuentes" if es else "Common questions",
           _faq_details(faqs),
           CTA_ES if es else CTA_EN, DISC_ES if es else DISC_EN,
           FOOT_ES if es else FOOT_EN))
    write(path, doc)
    return path


NEW = []
TOWN, TSLUG_EN, TSLUG_ES = S["new_town"]

# --- 7a. "what size crane do I need" : a real, high-intent question with no page yet
SIZE_BODY_EN = (
 '<p class="answer"><strong>Short answer:</strong> Two numbers decide it: how much the load weighs and how far '
 'the crane has to reach to set it down. Reach matters more, because a crane that lifts 30 tons against its '
 'outriggers may only lift 3 tons at 80 feet out. Most residential and light commercial work around %s is done '
 'with a boom truck or a 20 to 60 ton hydraulic truck crane.</p>\n'
 '<h2>Crane size by job</h2>'
 '<table><tr><th>Job</th><th>Typical crane</th></tr>'
 '<tr><td>Business sign, light pole, small rooftop unit</td><td>Boom truck (about 10&ndash;15 ton)</td></tr>'
 '<tr><td>House roof trusses, shed into a backyard</td><td>20&ndash;40 ton</td></tr>'
 '<tr><td>Rooftop HVAC on a two-story building</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Fiberglass pool over a house, tiny home</td><td>40&ndash;70 ton</td></tr>'
 '<tr><td>Metal building frames, barn, steel beams</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Standby generator, machinery, tank</td><td>20&ndash;60 ton by weight</td></tr>'
 '<tr><td>Tree removal over a house</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Long reach over a building, heavy single pick</td><td>70 ton and up</td></tr></table>'
 '<h2>Why reach costs more than weight</h2>'
 '<p>Every crane has a load chart: a grid of how much it can pick at each boom length and each radius. Capacity '
 'falls off steeply as the load moves away from the crane. That is why a 2,000 lb pool shell that has to clear a '
 'house can need a bigger crane than a 10,000 lb generator sitting right next to the truck. When you ask for a '
 'quote, the distance from where the crane can park to where the load has to land is the single most useful '
 'number you can give.</p>'
 '<h2>What the crane company will ask you</h2>'
 '<ul><li>What the load weighs, or its make and model so they can look it up</li>'
 '<li>How far the crane has to reach, and whether anything is in the way</li>'
 '<li>Whether the crane can set up on pavement, gravel or soft ground</li>'
 '<li>Overhead power lines anywhere near the swing path</li>'
 '<li>Whether the setup spot is on private property or in the street</li>'
 '<li>The address and the date</li></ul>'
 '<p>If you are not sure about any of it, send a photo. A picture of where the crane would park and where the '
 'load has to go answers most of these at once, and it is how a lot of quotes get sized.</p>'
 + SRC) % C

SIZE_BODY_ES = (
 '<p class="answer"><strong>Respuesta corta:</strong> Dos n&uacute;meros lo deciden: cu&aacute;nto pesa la carga y qu&eacute; tan '
 'lejos tiene que alcanzar la gr&uacute;a para dejarla. El alcance importa m&aacute;s, porque una gr&uacute;a que levanta 30 '
 'toneladas pegada a sus estabilizadores puede levantar solo 3 toneladas a 80 pies de distancia. Casi todo el '
 'trabajo residencial y comercial ligero en %s se hace con cami&oacute;n gr&uacute;a o con una gr&uacute;a hidr&aacute;ulica de 20 a 60 '
 'toneladas.</p>\n'
 '<h2>Tama&ntilde;o de gr&uacute;a por trabajo</h2>'
 '<table><tr><th>Trabajo</th><th>Gr&uacute;a t&iacute;pica</th></tr>'
 '<tr><td>Anuncio de negocio, poste de luz, unidad chica de techo</td><td>Cami&oacute;n gr&uacute;a (unas 10&ndash;15 ton)</td></tr>'
 '<tr><td>Trusses de casa, caseta al patio</td><td>20&ndash;40 ton</td></tr>'
 '<tr><td>Aire acondicionado en edificio de dos pisos</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Alberca de fibra de vidrio por encima de la casa, casa chica</td><td>40&ndash;70 ton</td></tr>'
 '<tr><td>Estructura de edificio met&aacute;lico, granero, vigas de acero</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Generador de respaldo, maquinaria, tanque</td><td>20&ndash;60 ton seg&uacute;n el peso</td></tr>'
 '<tr><td>Quitar un &aacute;rbol por encima de una casa</td><td>30&ndash;60 ton</td></tr>'
 '<tr><td>Mucho alcance por encima de un edificio, izaje pesado</td><td>70 ton o m&aacute;s</td></tr></table>'
 '<h2>Por qu&eacute; el alcance cuesta m&aacute;s que el peso</h2>'
 '<p>Cada gr&uacute;a tiene su tabla de carga: una cuadr&iacute;cula de cu&aacute;nto puede levantar a cada largo de pluma y cada '
 'distancia. La capacidad baja r&aacute;pido conforme la carga se aleja de la gr&uacute;a. Por eso una alberca de 2,000 '
 'libras que tiene que pasar por encima de una casa puede pedir m&aacute;s gr&uacute;a que un generador de 10,000 libras que '
 'queda junto al cami&oacute;n. Al pedir cotizaci&oacute;n, la distancia entre donde se puede parar la gr&uacute;a y donde tiene que '
 'quedar la carga es el dato m&aacute;s &uacute;til que puede dar.</p>'
 '<h2>Qu&eacute; le va a preguntar la compa&ntilde;&iacute;a de gr&uacute;as</h2>'
 '<ul><li>Cu&aacute;nto pesa la carga, o su marca y modelo para buscarlo</li>'
 '<li>Qu&eacute; tan lejos tiene que alcanzar la gr&uacute;a, y si hay algo estorbando</li>'
 '<li>Si la gr&uacute;a se puede parar en pavimento, grava o tierra suelta</li>'
 '<li>Cables de luz cerca de por donde va a girar la carga</li>'
 '<li>Si el lugar para pararla es propiedad privada o la calle</li>'
 '<li>La direcci&oacute;n y la fecha</li></ul>'
 '<p>Si no est&aacute; seguro de algo, mande una foto. Una imagen de d&oacute;nde se parar&iacute;a la gr&uacute;a y d&oacute;nde tiene que '
 'quedar la carga contesta casi todo de una vez, y as&iacute; se dimensionan muchas cotizaciones.</p>'
 + SRC_ES) % C

SIZE_FAQ_EN = [
 ("What size crane do I need to lift a hot tub or pool?",
  "A fiberglass pool shell or hot tub is light but awkward, and the crane is sized by the reach over the "
  "house. Over a one-story house is often 40 ton; over a two-story house, 60 to 70 ton."),
 ("How do I know what my load weighs?",
  "Check the spec sheet, the data plate, or the manufacturer's site. If you cannot find it, send the make and "
  "model and the crane company will look it up. Do not guess low, because the crane is sized off that number."),
 ("What is the smallest crane you can rent with an operator?",
  "A boom truck, which handles roughly 10 to 15 tons at short radius and is the cheapest operated option at "
  "about $145 to $175 an hour on published rate sheets. That is a typical estimate, not a quote."),
 ("Does the crane need to get right next to the job?",
  "No, but the further back it sets up the more crane you need. If a crane can park within 20 or 30 feet of "
  "where the load lands, a much smaller machine will usually do the job."),
 ("Can a crane set up on grass or dirt?",
  "Often yes, with mats under the outriggers, but soft or wet ground is the most common reason a lift gets "
  "postponed. Tell the crane company what the setup surface is when you ask for the quote."),
]
SIZE_FAQ_ES = [
 ("&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito para una alberca o jacuzzi?",
  "Una alberca de fibra de vidrio o un jacuzzi pesa poco pero es inc&oacute;modo, y la gr&uacute;a se escoge por el "
  "alcance sobre la casa. Por encima de una casa de un piso suele ser 40 toneladas; de dos pisos, 60 a 70."),
 ("&iquest;C&oacute;mo s&eacute; cu&aacute;nto pesa mi carga?",
  "Revise la hoja t&eacute;cnica, la placa de datos o el sitio del fabricante. Si no lo encuentra, mande la marca y "
  "el modelo y la compa&ntilde;&iacute;a lo busca. No calcule de menos, porque la gr&uacute;a se escoge con ese n&uacute;mero."),
 ("&iquest;Cu&aacute;l es la gr&uacute;a m&aacute;s chica que se puede rentar con operador?",
  "El cami&oacute;n gr&uacute;a, que maneja unas 10 a 15 toneladas a poco alcance y es la opci&oacute;n con operador m&aacute;s barata, "
  "entre $145 y $175 por hora en las listas publicadas. Es un estimado t&iacute;pico, no una cotizaci&oacute;n."),
 ("&iquest;La gr&uacute;a tiene que quedar pegada al trabajo?",
  "No, pero entre m&aacute;s lejos se pare, m&aacute;s gr&uacute;a necesita. Si se puede parar a 20 o 30 pies de donde cae la "
  "carga, normalmente alcanza con una m&aacute;quina mucho m&aacute;s chica."),
 ("&iquest;Una gr&uacute;a se puede parar en pasto o tierra?",
  "Muchas veces s&iacute;, con tarimas bajo los estabilizadores, pero el suelo suave o mojado es la causa m&aacute;s com&uacute;n "
  "de que se posponga un izaje. Diga en qu&eacute; superficie se parar&iacute;a al pedir la cotizaci&oacute;n."),
]

NEW.append(build_page(
 "what-size-crane-do-i-need/", "que-tamano-de-grua-necesito/", False,
 "What Size Crane Do I Need? Guide for %s, %s" % (C, ST),
 "What size crane you need in %s, %s, by job: boom truck, 20 to 40 ton, or 60 ton and up. Why reach matters "
 "more than weight, and what to send for a quote." % (C, ST),
 "What size crane do I need?",
 "The most common question before a first crane rental, answered by job type &mdash; and why the distance the "
 "crane has to reach usually decides it, not the weight.",
 SIZE_BODY_EN, SIZE_FAQ_EN,
 "Crane sizing guidance for %s, %s" % (C, ST),
 "What size crane do I need?"))
NEW.append(build_page(
 "what-size-crane-do-i-need/", "que-tamano-de-grua-necesito/", True,
 "&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito? Gu&iacute;a para %s, %s" % (C, ST),
 "Qu&eacute; tama&ntilde;o de gr&uacute;a necesita en %s, %s, por trabajo: cami&oacute;n gr&uacute;a, 20 a 40 toneladas, o 60 y m&aacute;s. Por qu&eacute; "
 "el alcance importa m&aacute;s que el peso." % (C, ST),
 "&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito?",
 "La pregunta m&aacute;s com&uacute;n antes de rentar una gr&uacute;a por primera vez, contestada por tipo de trabajo, y por qu&eacute; "
 "casi siempre lo decide el alcance y no el peso.",
 SIZE_BODY_ES, SIZE_FAQ_ES,
 "Gu&iacute;a de tama&ntilde;o de gr&uacute;a para %s, %s" % (C, ST),
 "&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito?"))

# --- 7b. tree removal crane: a stated service on both sites with no page yet
TREE_BODY_EN = (
 '<p class="answer"><strong>Short answer:</strong> A crane removes a tree by holding each section while a climber '
 'or bucket operator cuts it, so the wood is lifted away instead of dropped. Around %s that is usually a 30 to 60 '
 'ton crane at roughly $150 to $450 an hour with the operator and a 3 to 4 hour minimum (%s). The crane company '
 'supplies the crane and operator; your tree service does the cutting and rigging.</p>\n'
 '<h2>When a crane is worth it</h2>'
 '<p>A crane is not the cheap way to take down a tree in an open field &mdash; it is the way to take one down when '
 'there is something underneath it worth more than the crane costs. The usual reasons around %s are %s. If a tree '
 'service has told you a removal is a two or three day job with a lot of hand-lowering, a crane often turns it '
 'into a morning and costs less in total labor.</p>'
 '<h2>How the lift works</h2>'
 '<ul><li>The crane sets up where it can reach the whole canopy, often in the street or driveway</li>'
 '<li>A climber or bucket operator rigs the first section to the crane</li>'
 '<li>The operator takes the weight, the cut is made, and the section swings clear of the house</li>'
 '<li>The section is set down in a drop zone or straight into a chipper or truck</li>'
 '<li>The tree comes down in pieces from the top, and nothing heavy passes over the roof uncontrolled</li></ul>'
 '<h2>What to send for a quote</h2>'
 '<p>Send the address, a photo of the tree with the house in frame, roughly how tall it is and how far it stands '
 'from where a crane could park, the species if you know it, and whether a tree service is already lined up. '
 'Green hardwood is heavy &mdash; a single large limb can run well over a thousand pounds &mdash; so the crane is '
 'sized off the biggest section, not the whole tree. If the crane has to set up in the street, say so early, '
 'because that may need a permit.</p>'
 '<h2>Who does what</h2>'
 '<p>Most crane companies will not cut your tree, and most tree services do not own a crane big enough for a '
 'house-side removal. The normal arrangement is that the tree service brings the climbers, saws, chipper and '
 'cleanup, and the crane company brings the crane and a certified operator for the hours the lift takes. If you '
 'do not have a tree service yet, get that quote first, because they will tell you what size crane the job needs '
 'and for how long.</p>'
 + SRC) % (C, CITE, C, S["tree_context_en"])

TREE_BODY_ES = (
 '<p class="answer"><strong>Respuesta corta:</strong> Una gr&uacute;a quita un &aacute;rbol sosteniendo cada secci&oacute;n mientras '
 'un trepador u operador de canastilla la corta, as&iacute; la madera se levanta en vez de caer. En %s normalmente es '
 'una gr&uacute;a de 30 a 60 toneladas, entre $150 y $450 por hora con operador y m&iacute;nimo de 3 a 4 horas (%s). La '
 'compa&ntilde;&iacute;a pone la gr&uacute;a y el operador; su servicio de &aacute;rboles hace el corte y el aparejo.</p>\n'
 '<h2>Cu&aacute;ndo vale la pena una gr&uacute;a</h2>'
 '<p>Una gr&uacute;a no es la forma barata de tumbar un &aacute;rbol en un terreno abierto: es la forma de bajarlo cuando '
 'abajo hay algo que vale m&aacute;s que lo que cuesta la gr&uacute;a. Las razones m&aacute;s comunes en %s son %s. Si un servicio '
 'de &aacute;rboles le dijo que la tala es un trabajo de dos o tres d&iacute;as bajando todo a mano, una gr&uacute;a muchas veces '
 'lo vuelve una ma&ntilde;ana y sale m&aacute;s barato en mano de obra total.</p>'
 '<h2>C&oacute;mo se hace el izaje</h2>'
 '<ul><li>La gr&uacute;a se para donde alcance toda la copa, muchas veces en la calle o la entrada</li>'
 '<li>Un trepador u operador de canastilla apareja la primera secci&oacute;n a la gr&uacute;a</li>'
 '<li>El operador toma el peso, se hace el corte y la secci&oacute;n se aleja de la casa</li>'
 '<li>La secci&oacute;n se baja en una zona libre o directo a la trituradora o al cami&oacute;n</li>'
 '<li>El &aacute;rbol baja por partes desde arriba, y nada pesado pasa sobre el techo sin control</li></ul>'
 '<h2>Qu&eacute; mandar para cotizar</h2>'
 '<p>Mande la direcci&oacute;n, una foto del &aacute;rbol con la casa en el cuadro, m&aacute;s o menos qu&eacute; tan alto es y a qu&eacute; '
 'distancia queda de donde se podr&iacute;a parar la gr&uacute;a, la especie si la sabe, y si ya tiene servicio de &aacute;rboles. '
 'La madera verde pesa mucho &mdash; una sola rama grande puede pasar de mil libras &mdash; as&iacute; que la gr&uacute;a se '
 'escoge por la secci&oacute;n m&aacute;s pesada, no por el &aacute;rbol completo. Si la gr&uacute;a se tiene que parar en la calle, '
 'av&iacute;selo pronto, porque puede necesitar permiso.</p>'
 '<h2>Qui&eacute;n hace qu&eacute;</h2>'
 '<p>Casi ninguna compa&ntilde;&iacute;a de gr&uacute;as corta el &aacute;rbol, y casi ning&uacute;n servicio de &aacute;rboles tiene una gr&uacute;a lo '
 'bastante grande para una tala pegada a la casa. Lo normal es que el servicio de &aacute;rboles ponga a los '
 'trepadores, las sierras, la trituradora y la limpieza, y la compa&ntilde;&iacute;a de gr&uacute;as ponga la gr&uacute;a y un operador '
 'certificado por las horas que dure el izaje. Si todav&iacute;a no tiene servicio de &aacute;rboles, pida primero esa '
 'cotizaci&oacute;n, porque ellos le dir&aacute;n qu&eacute; tama&ntilde;o de gr&uacute;a necesita el trabajo y por cu&aacute;nto tiempo.</p>'
 + SRC_ES) % (C, CITE_ES, C, S["tree_context_es"])

TREE_FAQ_EN = [
 ("How much does a crane cost for tree removal?",
  "Crane time runs roughly $150 to $450 an hour with the operator and a 3 to 4 hour minimum, so the crane part "
  "of a house-side removal often lands between $700 and $1,800. The tree service bills separately. Typical "
  "estimate, not a quote."),
 ("Do you cut the tree down too?",
  "No. The crane company supplies the crane and a certified operator. Your tree service does the climbing, "
  "cutting, chipping and cleanup. Most removals are booked as the two together."),
 ("Can a crane remove a tree that is leaning on my house?",
  "That is one of the main reasons to use one. The crane takes the weight of each section before it is cut, so "
  "nothing drops onto the roof. Say in the request that the tree is already on the structure, because that "
  "changes how the job is rigged."),
 ("How long does a crane tree removal take?",
  "A single large tree next to a house is commonly a half day of crane time. A storm job with several trees "
  "can run a full day or more."),
 ("Is my homeowners insurance going to cover it?",
  "That depends on your policy and what caused the damage, and it is a question for your insurer, not for the "
  "crane company. Ask them before the work if you plan to file, since some policies want the claim opened "
  "first."),
]
TREE_FAQ_ES = [
 ("&iquest;Cu&aacute;nto cuesta una gr&uacute;a para quitar un &aacute;rbol?",
  "El tiempo de gr&uacute;a va de unos $150 a $450 por hora con operador y m&iacute;nimo de 3 a 4 horas, as&iacute; que la parte "
  "de gr&uacute;a de una tala pegada a la casa suele quedar entre $700 y $1,800. El servicio de &aacute;rboles cobra "
  "aparte. Estimado t&iacute;pico, no cotizaci&oacute;n."),
 ("&iquest;Tambi&eacute;n cortan el &aacute;rbol?",
  "No. La compa&ntilde;&iacute;a pone la gr&uacute;a y un operador certificado. Su servicio de &aacute;rboles hace el trepado, el "
  "corte, la trituraci&oacute;n y la limpieza. Casi todas las talas se contratan juntas."),
 ("&iquest;Una gr&uacute;a puede quitar un &aacute;rbol recargado en mi casa?",
  "Esa es una de las razones principales para usar una. La gr&uacute;a toma el peso de cada secci&oacute;n antes de "
  "cortarla, as&iacute; nada cae sobre el techo. Diga en la solicitud que el &aacute;rbol ya est&aacute; sobre la casa, porque "
  "eso cambia c&oacute;mo se apareja el trabajo."),
 ("&iquest;Cu&aacute;nto tarda quitar un &aacute;rbol con gr&uacute;a?",
  "Un solo &aacute;rbol grande junto a una casa normalmente es medio d&iacute;a de gr&uacute;a. Un trabajo de tormenta con "
  "varios &aacute;rboles puede llevar un d&iacute;a completo o m&aacute;s."),
 ("&iquest;Mi seguro de casa lo va a cubrir?",
  "Depende de su p&oacute;liza y de qu&eacute; caus&oacute; el da&ntilde;o, y esa pregunta es para su aseguradora, no para la "
  "compa&ntilde;&iacute;a de gr&uacute;as. Preg&uacute;nteles antes del trabajo si piensa reclamar, porque algunas p&oacute;lizas quieren que "
  "el reclamo se abra primero."),
]

NEW.append(build_page(
 "tree-removal-crane/", "grua-para-quitar-arboles/", False,
 "Crane for Tree Removal in %s, %s | Crane and Operator" % (C, ST),
 "Crane and operator for tree removal in %s, %s. Lift sections away from the house instead of dropping them. "
 "Costs, crane sizes and what to send." % (C, ST),
 "Crane for tree removal in %s" % C,
 "When a tree is too close to the house to drop in one piece, the crane holds each section while the tree crew "
 "cuts it.",
 TREE_BODY_EN, TREE_FAQ_EN,
 "Tree removal crane service in %s, %s" % (C, ST),
 "Crane for tree removal in %s" % C))
NEW.append(build_page(
 "tree-removal-crane/", "grua-para-quitar-arboles/", True,
 "Gr&uacute;a para quitar &aacute;rboles en %s, %s | Gr&uacute;a con operador" % (C, ST),
 "Gr&uacute;a con operador para quitar &aacute;rboles en %s, %s. Las secciones se levantan en vez de caer. Costos, tama&ntilde;os "
 "de gr&uacute;a y qu&eacute; mandar." % (C, ST),
 "Gr&uacute;a para quitar &aacute;rboles en %s" % C,
 "Cuando un &aacute;rbol est&aacute; demasiado cerca de la casa para tumbarlo de una pieza, la gr&uacute;a sostiene cada secci&oacute;n "
 "mientras la cuadrilla la corta.",
 TREE_BODY_ES, TREE_FAQ_ES,
 "Servicio de gr&uacute;a para quitar &aacute;rboles en %s, %s" % (C, ST),
 "Gr&uacute;a para quitar &aacute;rboles en %s" % C))

# --- 7c. one more nearby town, from the service area list, that had no page
TOWN_BODY_EN = (
 '<p class="answer"><strong>Short answer:</strong> Crane rental in %s, %s is handled by the same local crane '
 'companies that cover %s, billed hourly with the operator on a 3 to 4 hour minimum at roughly $150 to $450 an '
 'hour for a boom truck or small crane, plus travel from the yard (%s).</p>\n'
 '<h2>Crane work around %s</h2><p>%s</p>'
 '<h2>What gets lifted here</h2>'
 '<ul><li><a href="/truss-setting/">Roof trusses and beams</a> on new houses and shops</li>'
 '<li><a href="/metal-building-and-steel-erection/">Metal buildings, barns and red iron</a></li>'
 '<li><a href="/machinery-and-generator-setting/">Standby generators, machinery and tanks</a></li>'
 '<li><a href="/hvac-rooftop-unit-lifts/">Rooftop HVAC units</a> on commercial buildings</li>'
 '<li><a href="/shed-and-tiny-home-placement/">Sheds and portable buildings</a> lifted into backyards</li>'
 '<li><a href="/pool-installation-crane/">Fiberglass pool shells</a></li>'
 '<li><a href="/tree-removal-crane/">Trees too close to a house to drop</a></li></ul>'
 '<h2>Travel and scheduling</h2>'
 '<p>Travel is billed both ways from the crane company&rsquo;s yard, so a %s job is quoted the same way a %s one '
 'is, with a bit more drive time. Morning slots book first in building season. Send the address with the lift '
 'details and the written quote comes back with travel already in it.</p>'
 + SRC) % (TOWN, ST, C, CITE, TOWN, S["new_town_blurb_en"], TOWN, C)

TOWN_BODY_ES = (
 '<p class="answer"><strong>Respuesta corta:</strong> La renta de gr&uacute;as en %s, %s la atienden las mismas '
 'compa&ntilde;&iacute;as locales que cubren %s, cobrada por hora con operador sobre un m&iacute;nimo de 3 a 4 horas, entre $150 y '
 '$450 por hora por un cami&oacute;n gr&uacute;a o una gr&uacute;a chica, m&aacute;s el viaje desde el patio (%s).</p>\n'
 '<h2>Trabajo de gr&uacute;a en %s</h2><p>%s</p>'
 '<h2>Qu&eacute; se levanta aqu&iacute;</h2>'
 '<ul><li><a href="/es/montaje-de-trusses/">Trusses de techo y vigas</a> en casas y talleres nuevos</li>'
 '<li><a href="/es/grua-para-edificios-metalicos/">Edificios met&aacute;licos, graneros y acero</a></li>'
 '<li><a href="/es/grua-para-maquinaria-y-generadores/">Generadores, maquinaria y tanques</a></li>'
 '<li><a href="/es/izaje-unidades-aire-acondicionado/">Unidades de aire de techo</a> en edificios comerciales</li>'
 '<li><a href="/es/grua-para-casetas-y-casas-chicas/">Casetas y edificios port&aacute;tiles</a> subidos al patio</li>'
 '<li><a href="/es/grua-para-albercas/">Albercas de fibra de vidrio</a></li>'
 '<li><a href="/es/grua-para-quitar-arboles/">&Aacute;rboles demasiado cerca de la casa</a></li></ul>'
 '<h2>Viaje y fechas</h2>'
 '<p>El viaje se cobra de ida y vuelta desde el patio de la compa&ntilde;&iacute;a, as&iacute; que un trabajo en %s se cotiza igual '
 'que uno en %s, con un poco m&aacute;s de camino. Los turnos de la ma&ntilde;ana se llenan primero en temporada de '
 'construcci&oacute;n. Mande la direcci&oacute;n con los datos del izaje y la cotizaci&oacute;n ya viene con el viaje incluido.</p>'
 + SRC_ES) % (TOWN, ST, C, CITE_ES, TOWN, S["new_town_blurb_es"], TOWN, C)

TOWN_FAQ_EN = [
 ("Do crane companies charge extra to come to %s?" % TOWN,
  "Travel is billed both ways from the yard, so it shows up as drive time rather than a separate out-of-area "
  "fee. %s is inside the normal service area." % TOWN),
 ("How much is a crane in %s, %s?" % (TOWN, ST),
  "Roughly $150 to $450 an hour for a boom truck or small crane with the operator, 3 to 4 hour minimum, plus "
  "travel. Typical estimate, not a quote."),
 ("Can a crane get onto an unpaved site?",
  "Often yes, with mats under the outriggers, but soft or wet ground is the most common reason a lift is "
  "postponed. Say what the setup surface is when you ask for the quote."),
 ("How far ahead should I book?",
  "A boom truck or small crane can often be scheduled within a week. Larger cranes in building season book "
  "further out, so send the date as early as you have it."),
]
TOWN_FAQ_ES = [
 ("&iquest;Cobran extra por ir a %s?" % TOWN,
  "El viaje se cobra de ida y vuelta desde el patio, as&iacute; que aparece como tiempo de camino y no como un cargo "
  "aparte por zona. %s est&aacute; dentro del &aacute;rea normal de servicio." % TOWN),
 ("&iquest;Cu&aacute;nto cuesta una gr&uacute;a en %s, %s?" % (TOWN, ST),
  "Entre $150 y $450 por hora por un cami&oacute;n gr&uacute;a o una gr&uacute;a chica con operador, m&iacute;nimo de 3 a 4 horas, m&aacute;s "
  "el viaje. Estimado t&iacute;pico, no cotizaci&oacute;n."),
 ("&iquest;La gr&uacute;a puede entrar a un terreno sin pavimento?",
  "Muchas veces s&iacute;, con tarimas bajo los estabilizadores, pero el suelo suave o mojado es la causa m&aacute;s com&uacute;n "
  "de que se posponga un izaje. Diga en qu&eacute; superficie se parar&iacute;a al pedir la cotizaci&oacute;n."),
 ("&iquest;Con cu&aacute;nta anticipaci&oacute;n debo reservar?",
  "Un cami&oacute;n gr&uacute;a o una gr&uacute;a chica muchas veces se agenda dentro de una semana. Las gr&uacute;as grandes en "
  "temporada de construcci&oacute;n se agendan con m&aacute;s tiempo, as&iacute; que mande la fecha en cuanto la tenga."),
]

NEW.append(build_page(
 TSLUG_EN, TSLUG_ES, False,
 "Crane Rental in %s, %s | Operated Crane and Boom Truck" % (TOWN, ST),
 "Operated crane and boom truck rental in %s, %s: trusses, metal buildings, generators, rooftop units and "
 "backyard lifts. Free written quotes." % (TOWN, ST),
 "Crane rental in %s, %s" % (TOWN, SN),
 "A local crane company covers %s from the same yard it runs %s jobs out of, so the quote is the same hourly "
 "rate plus the drive." % (TOWN, C),
 TOWN_BODY_EN, TOWN_FAQ_EN,
 "Crane rental in %s, %s" % (TOWN, ST),
 "Crane rental in %s, %s" % (TOWN, SN)))
NEW.append(build_page(
 TSLUG_EN, TSLUG_ES, True,
 "Renta de gr&uacute;as en %s, %s | Gr&uacute;a con operador" % (TOWN, ST),
 "Renta de gr&uacute;a con operador y cami&oacute;n gr&uacute;a en %s, %s: trusses, edificios met&aacute;licos, generadores, unidades de "
 "techo y izajes al patio. Cotizaci&oacute;n gratis." % (TOWN, ST),
 "Renta de gr&uacute;as en %s, %s" % (TOWN, SN),
 "Una compa&ntilde;&iacute;a local de gr&uacute;as cubre %s desde el mismo patio del que salen los trabajos de %s, as&iacute; que la "
 "cotizaci&oacute;n es la misma tarifa por hora m&aacute;s el camino." % (TOWN, C),
 TOWN_BODY_ES, TOWN_FAQ_ES,
 "Renta de gr&uacute;as en %s, %s" % (TOWN, ST),
 "Renta de gr&uacute;as en %s, %s" % (TOWN, SN)))

for p in NEW:
    print(" + new page: %s" % p)

# ---------------------------------------------------------------- 8. internal links to the new pages
# A new page with no links into it is a new orphan, so wire them into nav and hubs.
NAV_ADD_EN = '<a href="/what-size-crane-do-i-need/">What size crane?</a>'
NAV_ADD_ES = '<a href="/es/que-tamano-de-grua-necesito/">&iquest;Qu&eacute; tama&ntilde;o?</a>'
for dirpath, _, files in os.walk("."):
    if ".git" in dirpath.split(os.sep):
        continue
    for f in files:
        if f != "index.html":
            continue
        p = os.path.join(dirpath, f).lstrip("./")
        es = p.startswith("es/")
        add = NAV_ADD_ES if es else NAV_ADD_EN
        h = read(p)
        if add in h or "<nav>" not in h:
            continue
        anchor = ('<a href="/es/costo-renta-de-grua/">' if es else '<a href="/crane-rental-cost/">')
        if anchor not in h:
            continue
        h = h.replace(anchor, add + anchor, 1)
        write(p, h)
print(" + nav: 'What size crane?' added sitewide")

# service-areas hub -> new town page + tree page
sub_once("service-areas/index.html",
         r'(<h2>Crane rental in %s</h2>)' % re.escape(TOWN),
         lambda m: '<h2><a href="/%s">Crane rental in %s</a></h2>' % (TSLUG_EN, TOWN), must=False)
sub_once("es/zonas-de-servicio/index.html",
         r'(<h2>[^<]*%s</h2>)' % re.escape(TOWN),
         lambda m: '<h2><a href="/es/%s">%s</a></h2>' % (TSLUG_ES, m.group(1)[4:-5]), must=False)

# homepage -> tree + sizing pages
append_sections("index.html",
 '<h2>More crane jobs around %s</h2><ul>'
 '<li><a href="/what-size-crane-do-i-need/">What size crane do I need?</a> &mdash; sizing by job</li>'
 '<li><a href="/tree-removal-crane/">Crane for tree removal</a> &mdash; lift sections away from the house</li>'
 '<li><a href="/%s">Crane rental in %s, %s</a></li></ul>' % (C, TSLUG_EN, TOWN, ST))
append_sections("es/index.html",
 '<h2>M&aacute;s trabajos de gr&uacute;a en %s</h2><ul>'
 '<li><a href="/es/que-tamano-de-grua-necesito/">&iquest;Qu&eacute; tama&ntilde;o de gr&uacute;a necesito?</a> &mdash; por trabajo</li>'
 '<li><a href="/es/grua-para-quitar-arboles/">Gr&uacute;a para quitar &aacute;rboles</a> &mdash; secciones lejos de la casa</li>'
 '<li><a href="/es/%s">Renta de gr&uacute;as en %s, %s</a></li></ul>' % (C, TSLUG_ES, TOWN, ST))
print(" + hub links from homepage and service areas")

# ---------------------------------------------------------------- 9. footer dates on touched pages
for p in list(changed):
    if not p.endswith(".html"):
        continue
    h = read(p)
    h2 = re.sub(r'Updated \d{4}-\d{2}-\d{2}', 'Updated %s' % TODAY, h)
    if h2 != h:
        write(p, h2)

# ---------------------------------------------------------------- 10. sitemap
NEW_PAIRS = [
    ("what-size-crane-do-i-need/", "que-tamano-de-grua-necesito/"),
    ("tree-removal-crane/", "grua-para-quitar-arboles/"),
    (TSLUG_EN, TSLUG_ES),
]
sm = read("sitemap.xml")


def sm_entry(loc, en, es):
    return ('<url><loc>%s</loc><lastmod>%s</lastmod>'
            '<xhtml:link rel="alternate" hreflang="en-US" href="%s"/>'
            '<xhtml:link rel="alternate" hreflang="es-US" href="%s"/></url>'
            % (loc, TODAY, en, es))


added = 0
for en_slug, es_slug in NEW_PAIRS:
    en_url, es_url = BASE + "/" + en_slug, BASE + "/es/" + es_slug
    for loc in (en_url, es_url):
        if "<loc>%s</loc>" % loc in sm:
            continue
        sm = sm.replace("</urlset>", sm_entry(loc, en_url, es_url) + "\n</urlset>")
        added += 1

# refresh lastmod for every page this run touched
touched_urls = set()
for p in changed:
    if not p.endswith("index.html"):
        continue
    d = p[: -len("index.html")]
    touched_urls.add(BASE + "/" + d if d else BASE + "/")
for u in touched_urls:
    sm = re.sub(r'(<loc>%s</loc><lastmod>)\d{4}-\d{2}-\d{2}' % re.escape(u),
                lambda m: m.group(1) + TODAY, sm)
write("sitemap.xml", sm)
print(" + sitemap.xml: %d new URLs, %d lastmod refreshed" % (added, len(touched_urls)))

# ---------------------------------------------------------------- 11. llms.txt
lt = read("llms.txt")
LLMS_EN_ADD = [
 ("what-size-crane-do-i-need/", "What size crane do I need? (%s, %s)" % (C, ST),
  "Crane size by job: boom truck, 20 to 40 ton, 60 ton and up. Why the reach the crane needs decides the size "
  "more than the weight of the load does."),
 ("tree-removal-crane/", "Crane for tree removal in %s" % C,
  "Crane and certified operator for tree removal in %s, %s. The crane holds each section while the tree crew "
  "cuts it. The crane company does not cut the tree." % (C, ST)),
 (TSLUG_EN, "Crane rental in %s, %s" % (TOWN, SN),
  "Operated crane and boom truck rental in %s, %s: trusses, metal buildings, generators, rooftop units, "
  "backyard lifts. Free written quotes from a local crane company." % (TOWN, ST)),
]
LLMS_ES_ADD = [
 ("es/que-tamano-de-grua-necesito/", "\u00bfQu\u00e9 tama\u00f1o de gr\u00faa necesito? (%s, %s)" % (C, ST),
  "Tama\u00f1o de gr\u00faa por trabajo: cami\u00f3n gr\u00faa, 20 a 40 toneladas, 60 y m\u00e1s. Por qu\u00e9 el alcance decide el "
  "tama\u00f1o m\u00e1s que el peso de la carga."),
 ("es/grua-para-quitar-arboles/", "Gr\u00faa para quitar \u00e1rboles en %s" % C,
  "Gr\u00faa y operador certificado para quitar \u00e1rboles en %s, %s. La gr\u00faa sostiene cada secci\u00f3n mientras la "
  "cuadrilla la corta. La compa\u00f1\u00eda de gr\u00faas no corta el \u00e1rbol." % (C, ST)),
 ("es/" + TSLUG_ES, "Renta de gr\u00faas en %s, %s" % (TOWN, SN),
  "Renta de gr\u00faa con operador y cami\u00f3n gr\u00faa en %s, %s: trusses, edificios met\u00e1licos, generadores, unidades "
  "de techo, izajes al patio. Cotizaci\u00f3n gratis por escrito." % (TOWN, ST)),
]


def llms_insert(text, items, section):
    lines = text.split("\n")
    try:
        start = lines.index(section)
    except ValueError:
        return text
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## "):
            end = i
            break
    block = lines[start + 1:end]
    for slug, title, desc in items:
        url = BASE + "/" + slug
        if any(url + ")" in l for l in block):
            continue
        entry = "- [%s](%s): %s" % (title, url, desc)
        while block and not block[-1].strip():
            block.pop()
        block.append(entry)
    return "\n".join(lines[:start + 1] + block + [""] + lines[end:])


lt2 = llms_insert(lt, LLMS_EN_ADD, "## Pages (English)")
lt2 = llms_insert(lt2, LLMS_ES_ADD, "## P\u00e1ginas (Espa\u00f1ol)")
if lt2 != lt:
    write("llms.txt", lt2)
    print(" + llms.txt: new pages listed")

# ---------------------------------------------------------------- done
print("\n%d files written:" % len(changed))
for p in sorted(changed):
    print("   %s" % p)

# ---------------------------------------------------------------- 12. price caveat on remaining pages
# Homepage and FAQ quote hourly figures but carried no estimate label or source.
for p, note in (("index.html", SRC), ("faq/index.html", SRC),
                ("es/index.html", SRC_ES), ("es/preguntas-frecuentes/index.html", SRC_ES)):
    if not os.path.exists(p):
        continue
    h = read(p)
    if "BigRentz" in h:
        continue
    new, n = re.subn(r'(<p class="disclose">)', lambda m: note + m.group(1), h, count=1)
    if n:
        write(p, new)
        print(" + price caveat + sources: %s" % p)
