#!/usr/bin/env python3
"""One-time SEO update (Dec 2026) for the crane rental lead sites.

The generator inputs (extra.py, config/*.json) were not saved with build.py,
so this script edits the published HTML in place. Run from the repo root:
    python3 tools/seo_update.py
It picks the site from CNAME. Re-running is safe: each edit checks first.
"""
import html, json, os, re, sys, datetime

TODAY = datetime.date.today().isoformat()
E = html.escape
DOMAIN = open("CNAME").read().strip()

SITES = {
 "murfreesborocranerental.com": dict(
   C="Murfreesboro", ST="TN", SN="Tennessee",
   towns_en="Murfreesboro, Smyrna, La Vergne, Rockvale, Christiana, Eagleville, Lascassas, Shelbyville, Lebanon and Woodbury",
   towns_es="Murfreesboro, Smyrna, La Vergne, Rockvale, Christiana, Eagleville, Lascassas, Shelbyville, Lebanon y Woodbury",
   town_pages=[("Smyrna","crane-rental-smyrna-tn/","renta-de-gruas-smyrna-tn/"),("La Vergne","crane-rental-la-vergne-tn/","renta-de-gruas-la-vergne-tn/"),
               ("Rockvale","crane-rental-rockvale-tn/","renta-de-gruas-rockvale-tn/"),("Lebanon","crane-rental-lebanon-tn/","renta-de-gruas-lebanon-tn/"),
               ("Shelbyville","crane-rental-shelbyville-tn/","renta-de-gruas-shelbyville-tn/")],
   plant_town=("Shelbyville","crane-rental-shelbyville-tn/","renta-de-gruas-shelbyville-tn/"),
   mobile_town=None),
 "normancranerental.com": dict(
   C="Norman", ST="OK", SN="Oklahoma",
   towns_en="Norman, Moore, Noble, Newcastle, Blanchard, Purcell, Lexington, Slaughterville, Goldsby and Tuttle",
   towns_es="Norman, Moore, Noble, Newcastle, Blanchard, Purcell, Lexington, Slaughterville, Goldsby y Tuttle",
   town_pages=[("Moore","crane-rental-moore-ok/","renta-de-gruas-moore-ok/"),("Newcastle","crane-rental-newcastle-ok/","renta-de-gruas-newcastle-ok/"),
               ("Noble","crane-rental-noble-ok/","renta-de-gruas-noble-ok/"),("Purcell","crane-rental-purcell-ok/","renta-de-gruas-purcell-ok/"),
               ("Blanchard","crane-rental-blanchard-ok/","renta-de-gruas-blanchard-ok/")],
   plant_town=None,
   mobile_town=("Newcastle","crane-rental-newcastle-ok/","renta-de-gruas-newcastle-ok/")),
}
S = SITES[DOMAIN]; C, ST, SN = S["C"], S["ST"], S["SN"]
BASE = "https://" + DOMAIN
CHANGED = set()   # url paths

BM = '<a href="https://buildermuse.com/commercial/mobile-crane-rental-cost-per-day-2026/" rel="nofollow">'
BR = '<a href="https://www.bigrentz.com/blog/crane-rental-cost" rel="nofollow">'

def li(items): return "<ul>" + "".join("<li>" + i + "</li>" for i in items) + "</ul>"

# ------------------------------------------------------------------ helpers
def load(p): return open(p.strip("/") + "/index.html" if p.strip("/") else "index.html", encoding="utf-8").read()
def save(p, s):
    f = p.strip("/") + "/index.html" if p.strip("/") else "index.html"
    if open(f, encoding="utf-8").read() != s:
        open(f, "w", encoding="utf-8").write(s); CHANGED.add(p)

def ld_get(s):
    m = re.search(r'(<script type="application/ld\+json">\n)(.*?)(\n</script>)', s, re.S)
    return m, json.loads(m.group(2))
def ld_put(s, m, data):
    return s[:m.start(2)] + json.dumps(data, ensure_ascii=False, indent=1) + s[m.end(2):]

def set_meta(s, title=None, desc=None, h1=None):
    if title:
        s = re.sub(r"<title>.*?</title>", "<title>" + E(title) + "</title>", s, count=1)
        s = re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="' + E(title) + '">', s, 1)
    if desc:
        s = re.sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="' + E(desc) + '">', s, 1)
        s = re.sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="' + E(desc) + '">', s, 1)
    if h1:
        s = re.sub(r"<h1>.*?</h1>", "<h1>" + E(h1) + "</h1>", s, 1)
        m, d = ld_get(s)
        for g in d["@graph"]:
            if g.get("@type") == "BreadcrumbList" and len(g["itemListElement"]) > 1:
                g["itemListElement"][1]["name"] = h1
        s = ld_put(s, m, d)
    return s

def set_lead(s, lead):
    return re.sub(r'<p class="lead">.*?</p>', '<p class="lead">' + E(lead) + "</p>", s, 1)

def faq_h(lang): return "<h2>Common questions</h2>" if lang == "en" else "<h2>Preguntas frecuentes</h2>"

def get_faqs(s):
    m, d = ld_get(s)
    for g in d["@graph"]:
        if g.get("@type") == "FAQPage":
            return [(q["name"], q["acceptedAnswer"]["text"]) for q in g["mainEntity"]]
    return []

def set_faqs(s, faqs, lang):
    m, d = ld_get(s)
    for g in d["@graph"]:
        if g.get("@type") == "FAQPage":
            g["mainEntity"] = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]
    s = ld_put(s, m, d)
    vis = faq_h(lang) + "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in faqs)
    return re.sub(re.escape(faq_h(lang)) + r".*?(?=\n)", lambda _: vis, s, 1)

def set_body(s, body, lang):
    """Replace everything between <main><div class="wrap"> and the FAQ heading."""
    start = s.index('<main><div class="wrap">\n') + len('<main><div class="wrap">\n')
    end = s.index(faq_h(lang), start)
    return s[:start] + body + "\n" + s[end:]

def stamp(s):
    return re.sub(r"Updated \d{4}-\d{2}-\d{2}</div></footer>", f"Updated {TODAY}</div></footer>", s)

def edit(p, fn):
    s = load(p); s2 = fn(s)
    if s2 != s: save(p, stamp(s2))

def towns_links(lang):
    pre = "Crane rental in " if lang == "en" else "Renta de grúas en "
    return ", ".join(f'<a href="/{"" if lang=="en" else "es/"}{en if lang=="en" else es}">{pre}{n}</a>' for n, en, es in S["town_pages"])

# ------------------------------------------------------------------ boom truck page
BOOM_TABLE_EN = """<table><thead><tr><th>Boom truck</th><th>Published rate, operator included</th><th>Minimum</th><th>Rate sheet</th></tr></thead><tbody>
<tr><td>12 ton</td><td>$145 an hour</td><td>4 hours</td><td>Limehouse &amp; Sons, South Carolina</td></tr>
<tr><td>23 ton</td><td>$155 an hour</td><td>3 hours</td><td>North Texas Crane (2025 sheet)</td></tr>
<tr><td>30 ton</td><td>$175 an hour</td><td>4 hours</td><td>North Texas Crane (2025 sheet)</td></tr></tbody></table>"""
BOOM_TABLE_ES = """<table><thead><tr><th>Camión grúa</th><th>Tarifa publicada, con operador</th><th>Mínimo</th><th>Lista de precios</th></tr></thead><tbody>
<tr><td>12 toneladas</td><td>$145 por hora</td><td>4 horas</td><td>Limehouse &amp; Sons, Carolina del Sur</td></tr>
<tr><td>23 toneladas</td><td>$155 por hora</td><td>3 horas</td><td>North Texas Crane (lista 2025)</td></tr>
<tr><td>30 toneladas</td><td>$175 por hora</td><td>4 horas</td><td>North Texas Crane (lista 2025)</td></tr></tbody></table>"""

def boom(lang):
    if lang == "en":
        title = f"Boom Truck Rental in {C}, {ST} | Rates & Free Quotes"
        desc = f"Boom truck rental with operator in {C}, {ST}: published rates run about $145 to $175 an hour with a 3 to 4 hour minimum. Sizes, what it lifts, towns served."
        lead = f"A boom truck is a crane mounted on a flatbed truck. It sets up fast, fits tight driveways, and handles most light lifts around homes and small businesses in and near {C}."
        body = f"""<h2>Boom truck rental price</h2>
<p>A boom truck is usually the lowest-cost operated crane for a light lift. Crane company rate sheets compiled by BuilderMuse in 2026 list boom trucks at about $145 to $175 an hour with the operator:</p>
{BOOM_TABLE_EN}
<p>At those rates a simple 4 hour boom truck job comes to about $580 to $700 before travel, fuel surcharge and any riggers. That is arithmetic on published rates, not a quote: each crane company in {SN} sets its own prices, and every job gets a written quote. For bigger cranes, day rates and long reaches, see <a href="/crane-rental-cost/">crane rental rates</a>.</p>
<h2>What a boom truck can lift</h2>
<p>Boom trucks rented for local jobs are commonly rated about 12 to 30 tons. That rating is what the truck lifts close in. Capacity drops quickly as the boom reaches out, so a load 50 or 60 feet from the truck may be limited to a small part of the rated tonnage. The operator checks the load chart against your weight and distance before quoting.</p>
{li(["Setting storage sheds and small buildings, including over a fence or a one-story house","Lifting rooftop HVAC units and condensers on one- and two-story buildings","Setting signs and light poles","Placing light trusses, beams and stacks of material on a roof","Moving equipment that a forklift can't reach"])}
<h2>Boom truck, crane or forklift?</h2>
{li(["<strong>Boom truck:</strong> light loads, quick setup, tight driveways and short lifts over a roof or fence",'<strong>Hydraulic truck crane (20 to 100 ton and up):</strong> heavier loads, longer reaches, big roof truss sets and rooftop units on taller buildings. See <a href="/operated-crane-rental/">operated crane rental</a>',"<strong>Forklift or telehandler:</strong> moving loads along the ground or onto a low deck where there is room to drive"])}
<p>Not sure which you need? Send the weight, the distance and the height, and the crane company recommends the right machine.</p>
<h2>Boom truck rental near {C}</h2>
<p>We take boom truck requests for {S['towns_en']}. Travel time from the crane yard is billed both ways, so it is part of every quote. Town pages: {towns_links('en')}.</p>
<h2>What to send for a boom truck quote</h2>
{li(["What you are lifting and its weight (or the make and model)","How far the load sits from where the truck can park, and how high it goes","The job address and whether the ground is paved, gravel or soft","Power lines, trees or fences near the setup spot","Your preferred date"])}
<h2>Sources</h2><ul><li>{BM}BuilderMuse, mobile crane rental cost per day 2026 (compiles published crane company rate sheets from Texas, South Carolina, California and Colorado)</a></li></ul>"""
        faqs = [
         (f"How much does a boom truck rental cost in {C}?", "Published crane company rate sheets list boom trucks at about $145 to $175 an hour with the operator, usually with a 3 to 4 hour minimum plus travel. A short job often comes to about $580 to $700 before travel and fuel surcharge. You get a written quote for your job."),
         ("Can I rent a boom truck by the day?", "Yes. Most local boom truck work is billed by the hour with a minimum, and longer jobs can be quoted by the day or the week."),
         ("Can I rent a boom truck without an operator?", "Boom trucks are almost always rented with an operator. Bare rentals generally go only to companies with their own certified operators and insurance."),
         ("What size boom truck do I need?", "It depends on the weight and on how far the load sits from the truck. Send both, plus the height, and the operator picks the truck from its load chart. Heavy or far-away loads go to a hydraulic truck crane instead."),
         ("Can a boom truck lift a shed over my house?", "Often yes, if the shed's weight and the distance over the roof fall within the boom truck's chart. Larger sheds can need a 30 to 40 ton crane."),
         (f"How soon can I get a boom truck in {C}?", "Small lifts can often be scheduled within a few days to two weeks. Book as early as you can if the lift is tied to a delivery or framing schedule."),
        ]
    else:
        title = f"Renta de Camión Grúa en {C}, {ST} | Precios y Cotización"
        desc = f"Renta de camión grúa con operador en {C}, {ST}: las tarifas publicadas van de unos $145 a $175 por hora con mínimo de 3 a 4 horas. Tamaños, qué levanta, zonas."
        lead = f"Un camión grúa es una grúa montada en un camión de plataforma. Se instala rápido, cabe en entradas angostas y sirve para casi todos los trabajos ligeros en casas y negocios chicos en {C} y sus alrededores."
        body = f"""<h2>Precio de renta de camión grúa</h2>
<p>El camión grúa normalmente es la grúa con operador más barata para un trabajo ligero. Las listas de precios de compañías de grúas que reunió BuilderMuse en 2026 ponen el camión grúa entre unos $145 y $175 por hora con operador:</p>
{BOOM_TABLE_ES}
<p>Con esas tarifas, un trabajo sencillo de 4 horas sale en unos $580 a $700 antes del viaje, el cargo por combustible y los estrobadores. Es una cuenta con tarifas publicadas, no una cotización: cada compañía de grúas en {SN} pone sus precios, y cada trabajo lleva cotización por escrito. Para grúas más grandes, tarifas por día y alcances largos, vea <a href="/es/costo-renta-de-grua/">precios de renta de grúa</a>.</p>
<h2>Qué puede levantar un camión grúa</h2>
<p>Los camiones grúa que se rentan para trabajos locales normalmente son de unas 12 a 30 toneladas. Esa capacidad es lo que levanta cerca del camión. La capacidad baja rápido cuando la pluma se extiende, así que una carga a 50 o 60 pies del camión puede quedar limitada a una parte chica de esas toneladas. El operador revisa la tabla de carga con su peso y distancia antes de cotizar.</p>
{li(["Colocar casetas y edificios chicos, incluso por encima de una cerca o una casa de un piso","Subir unidades de aire acondicionado y condensadores a edificios de uno y dos pisos","Instalar anuncios y postes de luz","Subir trusses ligeros, vigas y material al techo","Mover equipo donde no llega un montacargas"])}
<h2>¿Camión grúa, grúa o montacargas?</h2>
{li(["<strong>Camión grúa:</strong> cargas ligeras, instalación rápida, entradas angostas y pasar por encima de un techo o una cerca",'<strong>Grúa hidráulica de camión (20 a 100 toneladas o más):</strong> cargas más pesadas, alcances largos, trusses de techos grandes y unidades de aire en edificios altos. Vea <a href="/es/grua-con-operador/">renta de grúa con operador</a>',"<strong>Montacargas o manipulador telescópico:</strong> mover cargas por el piso o a una plataforma baja donde hay espacio para manejar"])}
<p>¿No sabe cuál necesita? Mande el peso, la distancia y la altura, y la compañía de grúas le recomienda la máquina correcta.</p>
<h2>Renta de camión grúa cerca de {C}</h2>
<p>Recibimos solicitudes de camión grúa para {S['towns_es']}. El viaje desde el patio de la grúa se cobra de ida y vuelta, así que va en cada cotización. Páginas por pueblo: {towns_links('es')}.</p>
<h2>Qué mandar para cotizar un camión grúa</h2>
{li(["Qué va a levantar y cuánto pesa (o la marca y el modelo)","Qué tan lejos queda la carga de donde se estaciona el camión, y qué tan alto va","La dirección del trabajo y si el piso es pavimento, grava o tierra suelta","Cables de luz, árboles o cercas cerca del lugar","La fecha que prefiere"])}
<h2>Fuentes</h2><ul><li>{BM}BuilderMuse, costo de renta de grúa móvil por día 2026 (reúne listas de precios publicadas por compañías de grúas de Texas, Carolina del Sur, California y Colorado)</a></li></ul>"""
        faqs = [
         (f"¿Cuánto cuesta rentar un camión grúa en {C}?", "Las listas de precios publicadas ponen el camión grúa entre unos $145 y $175 por hora con operador, normalmente con mínimo de 3 a 4 horas más el viaje. Un trabajo corto muchas veces sale en unos $580 a $700 antes del viaje y el combustible. Usted recibe una cotización por escrito."),
         ("¿Puedo rentar un camión grúa por día?", "Sí. La mayoría de los trabajos locales se cobran por hora con un mínimo, y los trabajos largos se pueden cotizar por día o por semana."),
         ("¿Puedo rentar un camión grúa sin operador?", "Los camiones grúa casi siempre se rentan con operador. La renta sin operador normalmente solo se da a compañías con sus propios operadores certificados y seguro."),
         ("¿Qué tamaño de camión grúa necesito?", "Depende del peso y de qué tan lejos queda la carga del camión. Mande los dos datos y la altura, y el operador escoge el camión con su tabla de carga. Las cargas pesadas o lejanas se hacen con grúa hidráulica de camión."),
         ("¿Un camión grúa puede pasar una caseta por encima de mi casa?", "Muchas veces sí, si el peso de la caseta y la distancia sobre el techo caben en la tabla del camión grúa. Las casetas grandes pueden necesitar una grúa de 30 a 40 toneladas."),
         (f"¿Qué tan pronto consigo un camión grúa en {C}?", "Los trabajos pequeños muchas veces se agendan en unos días o hasta dos semanas. Reserve lo antes posible si el trabajo depende de una entrega o del calendario de la obra."),
        ]
    return title, desc, lead, body, faqs

for lang, p in (("en", "/boom-truck-rental/"), ("es", "/es/renta-camion-grua/")):
    t, d, l, b, f = boom(lang)
    edit(p, lambda s: set_faqs(set_body(set_lead(set_meta(s, t, d), l), b, lang), f, lang))

# ------------------------------------------------------------------ cost page
def cost_en(s):
    s = set_meta(s, f"Crane Rental Rates in {C}, {ST}: Cost per Hour (2026)",
                 f"Crane rental rates for {C}, {ST}: about $150 to $450 an hour for a small operated crane, plus day rates, 200 ton cranes and tower crane costs, with sources.",
                 f"Crane rental rates in {C}: cost per hour and per day (2026)")
    s = s.replace("National averages published by BigRentz in April 2026 put a small crane with an operator at about $200 to $450 an hour and a mid-sized mobile crane at about $400 to $750 an hour, with an operator adding roughly $50 to $150 an hour to a bare rental. Published 2026 rate sheets from Texas crane companies, compiled by BuilderMuse, run lower:",
                  "National figures published by BigRentz in April 2026 put a small crane at about $200 to $500 an hour on average. For the crane alone, BigRentz lists about $150 to $350 an hour for a small crane and $250 to $600 for a mid-sized mobile crane, with an operator adding roughly $50 to $150 an hour. Published crane company rate sheets compiled by BuilderMuse in 2026 (Texas, South Carolina, California and Colorado) run lower:")
    if "<h2>Crane rental cost per day</h2>" not in s:
        new = f"""<h2>Crane rental cost per day</h2>
<p>Operated cranes are usually billed by the hour with a minimum, so a day rate is mostly the hourly rate times the hours on the job. BigRentz publishes these day ranges for the crane alone (April 2026):</p>
<table><thead><tr><th>Crane</th><th>Per day (crane only)</th></tr></thead><tbody>
<tr><td>Small crane</td><td>$300 to $600</td></tr>
<tr><td>Mid-sized mobile crane</td><td>$800 to $1,500</td></tr>
<tr><td>100 ton crane</td><td>$1,500 to $3,500</td></tr>
<tr><td>200 ton crane</td><td>$2,500 to $12,000</td></tr></tbody></table>
<p>For an operated crane, an 8 hour day on a 75 ton crane at a published $310 an hour comes to about $2,480 before travel and surcharges.</p>
<h2>200 ton crane rental</h2>
<p>BigRentz puts a 200 ton crane at about $500 to $1,000 an hour, or $2,500 to $12,000 a day. The rate sheets BuilderMuse compiled have no 200 ton class; the closest, a 210 ton crane, is listed at $470 an hour with an 8 hour minimum (Limehouse &amp; Sons, South Carolina) and $550 an hour with a 4 hour minimum (North Texas Crane). Cranes this size can also need road permits, extra trucks to haul counterweight and a written lift plan, so they are quoted job by job. Few jobs around {C} need one; most steel and machinery lifts here use 50 to 100 ton cranes.</p>
<h2>Tower crane cost per day and month</h2>
<p>Tower cranes are rented by the month for long building projects. BigRentz lists about $15,000 to $60,000 a month and notes that tower crane pricing is usually quote-based. Spread over a 30 day month, that is roughly $500 to $2,000 a day. Transport, the foundation, erection and dismantling are usually quoted on top. Homes, shops, rooftop units and metal buildings around {C} use a mobile crane billed by the hour instead.</p>
"""
        s = s.replace("<h2>What adds to the bill</h2>", new + "<h2>What adds to the bill</h2>", 1)
    if 'href="/boom-truck-rental/">Boom truck job' not in s:
        s = s.replace("<h2>Typical costs by job</h2><ul>", '<h2>Typical costs by job</h2><ul><li><a href="/boom-truck-rental/">Boom truck job</a>: about $580 to $700 for 4 hours at published boom truck rates, before travel</li>', 1)
    s = s.replace("BuilderMuse, mobile crane rental cost per day 2026 (compiles Texas crane company rate sheets)",
                  "BuilderMuse, mobile crane rental cost per day 2026 (compiles crane company rate sheets from Texas, South Carolina, California and Colorado)")
    f = get_faqs(s)
    f = [(q, a.replace("Mid-sized mobile cranes run about $400 to $750 an hour by national averages.",
                       "For the crane alone, BigRentz lists $250 to $600 an hour for a mid-sized mobile crane, plus about $50 to $150 an hour for the operator.")) for q, a in f]
    add = [
     ("What is the crane rental cost per hour?", "About $145 to $175 an hour for a boom truck and $185 to $355 for a 20 to 100 ton crane on published rate sheets, operator included. National figures from BigRentz run higher, about $200 to $500 an hour for a small crane."),
     ("How much does a 200 ton crane rental cost?", "BigRentz lists about $500 to $1,000 an hour or $2,500 to $12,000 a day. Published sheets list 210 ton cranes at $470 to $550 an hour with 4 to 8 hour minimums, plus permits and counterweight trucks."),
     ("How much does a tower crane cost per day?", "Tower cranes are rented by the month, about $15,000 to $60,000 a month by BigRentz figures, or roughly $500 to $2,000 a day over a 30 day month. Erection and dismantling are quoted separately."),
     ("What does a crane fee include?", "Usually the hourly rate for the crane and operator, a minimum number of hours, travel both ways and a fuel surcharge. Riggers, signal persons, permits and special rigging are added when the job needs them."),
    ]
    have = {q for q, _ in f}
    f += [x for x in add if x[0] not in have]
    return set_faqs(s, f, "en")

def cost_es(s):
    s = set_meta(s, f"Precios de Renta de Grúa en {C}, {ST}: Costo por Hora (2026)",
                 f"Precios de renta de grúa en {C}, {ST}: unos $150 a $450 por hora por una grúa chica con operador, más tarifas por día, grúas de 200 toneladas y grúas torre, con fuentes.",
                 f"Precios de renta de grúa en {C}: costo por hora y por día (2026)")
    s = re.sub(r"<p>Los promedios nacionales que publicó BigRentz.*?</p>",
               "<p>Las cifras nacionales publicadas por BigRentz en abril de 2026 ponen una grúa chica en unos $200 a $500 por hora en promedio. Solo por la grúa, BigRentz da unos $150 a $350 por hora para una grúa chica y $250 a $600 para una grúa móvil mediana, y el operador suma unos $50 a $150 por hora. Las listas de precios de compañías de grúas que reunió BuilderMuse en 2026 (Texas, Carolina del Sur, California y Colorado) salen más bajas:</p>", s, 1, re.S)
    if "<h2>Costo de renta de grúa por día</h2>" not in s:
        new = f"""<h2>Costo de renta de grúa por día</h2>
<p>Las grúas con operador normalmente se cobran por hora con un mínimo, así que el costo por día es casi siempre la tarifa por hora por las horas del trabajo. BigRentz publica estos rangos por día solo por la grúa (abril de 2026):</p>
<table><thead><tr><th>Grúa</th><th>Por día (solo la grúa)</th></tr></thead><tbody>
<tr><td>Grúa chica</td><td>$300 a $600</td></tr>
<tr><td>Grúa móvil mediana</td><td>$800 a $1,500</td></tr>
<tr><td>Grúa de 100 toneladas</td><td>$1,500 a $3,500</td></tr>
<tr><td>Grúa de 200 toneladas</td><td>$2,500 a $12,000</td></tr></tbody></table>
<p>Con operador, un día de 8 horas en una grúa de 75 toneladas a una tarifa publicada de $310 por hora sale en unos $2,480 antes del viaje y los cargos extra.</p>
<h2>Renta de grúa de 200 toneladas</h2>
<p>BigRentz pone una grúa de 200 toneladas en unos $500 a $1,000 por hora, o de $2,500 a $12,000 por día. Las listas que reunió BuilderMuse no tienen grúa de 200 toneladas; la más cercana, de 210 toneladas, aparece a $470 por hora con mínimo de 8 horas (Limehouse &amp; Sons, Carolina del Sur) y a $550 por hora con mínimo de 4 horas (North Texas Crane). Las grúas de este tamaño pueden necesitar permisos de carretera, camiones extra para el contrapeso y un plan de izaje por escrito, así que se cotizan por trabajo. Pocos trabajos en {C} necesitan una; la mayoría del acero y la maquinaria aquí se levanta con grúas de 50 a 100 toneladas.</p>
<h2>Costo de grúa torre por día y por mes</h2>
<p>Las grúas torre se rentan por mes para obras largas. BigRentz da unos $15,000 a $60,000 por mes y dice que normalmente se cotizan por proyecto. En un mes de 30 días son más o menos $500 a $2,000 por día. El transporte, la base, el montaje y el desmontaje normalmente se cotizan aparte. Casas, talleres, unidades de aire y edificios metálicos en {C} usan una grúa móvil cobrada por hora.</p>
"""
        s = s.replace("<h2>Lo que sube la cuenta</h2>", new + "<h2>Lo que sube la cuenta</h2>", 1)
    s = s.replace("(reúne tarifas de compañías de Texas, en inglés)", "(reúne tarifas de compañías de Texas, Carolina del Sur, California y Colorado, en inglés)")
    if 'href="/es/renta-camion-grua/">Camión grúa' not in s:
        s = s.replace("<h2>Costos típicos por trabajo</h2><ul>", '<h2>Costos típicos por trabajo</h2><ul><li><a href="/es/renta-camion-grua/">Camión grúa</a>: unos $580 a $700 por 4 horas con tarifas publicadas de camión grúa, antes del viaje</li>', 1)
    f = get_faqs(s)
    f = [(q, a.replace("Las grúas móviles medianas cuestan de $400 a $750 por hora según promedios nacionales.",
                       "Solo por la grúa, BigRentz da $250 a $600 por hora para una grúa móvil mediana, más unos $50 a $150 por hora por el operador.")) for q, a in f]
    add = [
     ("¿Cuál es el costo de renta de grúa por hora?", "Unos $145 a $175 por hora por un camión grúa y $185 a $355 por una grúa de 20 a 100 toneladas en listas de precios publicadas, con operador. Las cifras nacionales de BigRentz salen más altas, unos $200 a $500 por hora por una grúa chica."),
     ("¿Cuánto cuesta rentar una grúa de 200 toneladas?", "BigRentz da unos $500 a $1,000 por hora o $2,500 a $12,000 por día. Las listas publicadas ponen grúas de 210 toneladas entre $470 y $550 por hora con mínimos de 4 a 8 horas, más permisos y camiones de contrapeso."),
     ("¿Cuánto cuesta una grúa torre por día?", "Las grúas torre se rentan por mes, unos $15,000 a $60,000 por mes según BigRentz, o más o menos $500 a $2,000 por día en un mes de 30 días. El montaje y el desmontaje se cotizan aparte."),
     ("¿Qué incluye el cobro de una grúa?", "Normalmente la tarifa por hora de la grúa y el operador, un mínimo de horas, el viaje de ida y vuelta y un cargo por combustible. Estrobadores, señaleros, permisos y aparejos especiales se agregan cuando el trabajo los necesita."),
    ]
    have = {q for q, _ in f}
    f += [x for x in add if x[0] not in have]
    return set_faqs(s, f, "es")

edit("/crane-rental-cost/", lambda s: cost_en(s).replace("Last checked December 23, 2026", "Last checked December 29, 2026"))
edit("/es/costo-renta-de-grua/", lambda s: cost_es(s).replace("Revisado el 23 de diciembre de 2026", "Revisado el 29 de diciembre de 2026"))

# ------------------------------------------------------------------ titles on job pages that match search terms
edit("/metal-building-and-steel-erection/", lambda s: set_meta(s, f"Metal Building Erection Crane in {C}, {ST}", None, f"Crane for metal building erection and steel in {C}"))
edit("/es/grua-para-edificios-metalicos/", lambda s: set_meta(s, f"Grúa para Montaje de Edificios Metálicos en {C}, {ST}", None, f"Grúa para montaje de edificios metálicos y acero en {C}"))
edit("/truss-setting/", lambda s: set_meta(s, f"Roof Truss Crane in {C}, {ST} | Truss Setting Service",
     f"Roof truss crane service in {C}, {ST}: set trusses and beams in hours instead of a day. Builders and owner-builders book the crane to match the framing schedule.",
     f"Roof truss crane for truss setting in {C}"))
edit("/es/montaje-de-trusses/", lambda s: set_meta(s, f"Grúa para Trusses de Techo en {C}, {ST} | Montaje de Trusses",
     f"Grúa para montar trusses de techo en {C}, {ST}: trusses y vigas en unas horas en vez de un día. Constructores y dueños reservan la grúa según su calendario de obra.",
     f"Grúa para montar trusses de techo en {C}"))

if S["mobile_town"]:
    n, en, es = S["mobile_town"]
    edit("/" + en, lambda s: set_meta(s, f"Mobile Crane Rental in {n}, {ST} | Cranes & Boom Trucks"))
    edit("/es/" + es, lambda s: set_meta(s, f"Renta de Grúa Móvil en {n}, {ST} | Grúa con Operador y Camión Grúa"))

if S["plant_town"]:
    n, en, es = S["plant_town"]
    def plant(lang):
        if lang == "en":
            h, p = f"<h2>Crane installation help for {n} plants</h2>", f"<p>Plants in {n} that are installing an overhead bridge crane, a hoist or a large machine often book a mobile crane to lift the beams or equipment into place. The overhead crane installer handles the crane system itself; the mobile crane and operator do the lift. Send the weights, the building height and the door or roof opening for a quote. More on <a href=\"/machinery-and-generator-setting/\">machinery setting</a>.</p>"
            anchor = "<h2>What it costs in"
        else:
            h, p = f"<h2>Ayuda con grúa para instalaciones en plantas de {n}</h2>", f"<p>Las plantas de {n} que van a instalar una grúa viajera, un polipasto o una máquina grande muchas veces rentan una grúa móvil para subir las vigas o el equipo a su lugar. El instalador de la grúa viajera se encarga del sistema; la grúa móvil y su operador hacen el izaje. Mande los pesos, la altura del edificio y la apertura de la puerta o el techo para cotizar. Más en <a href=\"/es/grua-para-maquinaria-y-generadores/\">grúa para maquinaria</a>.</p>"
            anchor = "<h2>Cuánto cuesta en"
        def fn(s):
            if h in s or anchor not in s: return s
            return s.replace(anchor, h + p + "\n" + anchor, 1)
        return fn
    edit("/" + en, plant("en"))
    edit("/es/" + es, plant("es"))

# ------------------------------------------------------------------ home page: link boom truck
edit("/", lambda s: s.replace("use a boom truck or a 20 to 40 ton hydraulic truck crane", 'use a <a href="/boom-truck-rental/">boom truck</a> or a 20 to 40 ton hydraulic truck crane', 1) if 'href="/boom-truck-rental/">boom truck</a> or a 20' not in s else s)
edit("/es/", lambda s: s.replace("se hacen con camión grúa o con una grúa hidráulica", 'se hacen con <a href="/es/renta-camion-grua/">camión grúa</a> o con una grúa hidráulica', 1) if 'renta-camion-grua/">camión grúa</a> o con' not in s else s)

# ------------------------------------------------------------------ sitemap + llms.txt
sm = open("sitemap.xml", encoding="utf-8").read()
for p in CHANGED:
    sm = re.sub(r"(<loc>" + re.escape(BASE + p) + r"</loc><lastmod>)[^<]*", r"\g<1>" + TODAY, sm)
open("sitemap.xml", "w", encoding="utf-8").write(sm)

def page_meta(p):
    s = load(p)
    h1 = html.unescape(re.search(r"<h1>(.*?)</h1>", s).group(1))
    d = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', s).group(1))
    return h1, d
ll = open("llms.txt", encoding="utf-8").read()
for p in CHANGED:
    h1, d = page_meta(p)
    ll = re.sub(r"^- \[[^\]]*\]\(" + re.escape(BASE + p) + r"\): .*$", lambda _: f"- [{h1}]({BASE + p}): {d}", ll, flags=re.M)
ll = ll.replace("National averages (BigRentz, Apr 2026): small crane with operator $200-$450/hr, mid-size mobile $400-$750/hr. Texas rate sheets (BuilderMuse 2026): boom truck $145-$175/hr;",
                "National figures (BigRentz, Apr 2026): small crane $200-$500/hr on average; crane only, small $150-$350/hr and mid-size mobile $250-$600/hr, operator adds $50-$150/hr; 200 ton $500-$1,000/hr or $2,500-$12,000/day; tower crane $15,000-$60,000/month. Published rate sheets from TX, SC, CA and CO crane companies (BuilderMuse 2026): boom truck $145-$175/hr;")
open("llms.txt", "w", encoding="utf-8").write(ll)

print("changed:", *sorted(CHANGED), sep="\n  ")
