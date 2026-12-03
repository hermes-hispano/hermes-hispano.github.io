#!/usr/bin/env python3
"""Genera la web de Hermes Hispano a partir del repositorio de contenido.

Uso: python3 build.py <ruta al repo hermes-hispano> <carpeta de salida>

El contenido se escribe solo en hermes-hispano (guias/, laboratorio/, noticias/,
skills/ y, cuando existan, casos/, articulos/, informes/). Cada .md lleva cabecera
YAML. Esta web lo lee, lo maqueta y genera índice lateral, buscador, RSS y sitemap.
Una carpeta nueva de contenido aparece en la web en cuanto tiene un .md.
"""
import datetime as dt, html, json, math, os, pathlib, re, shutil, sys, urllib.request
import markdown

REPO = pathlib.Path(sys.argv[1]).resolve()
OUT = pathlib.Path(sys.argv[2]).resolve()
AQUI = pathlib.Path(__file__).resolve().parent
PLANTILLA = (AQUI / "plantilla.html").read_text(encoding="utf-8")
SITIO = "https://hermes-hispano.github.io"
GH_REPO = "https://github.com/hermes-hispano/hermes-hispano"
AHORA = dt.datetime.now(dt.timezone.utc)
VERSION = AHORA.strftime("%Y%m%d%H%M")

# Carpeta del repo -> sección de la web. Orden = orden del menú.
# orden "numero": por el número del nombre (rutas de aprendizaje); "fecha": lo más nuevo primero.
SECCIONES = [
    dict(id="guias", nombre="Guías", una="Guía", orden="numero", siempre=True,
         intro="Paso a paso y en orden. Cada guía se publica cuando la hemos seguido de principio a fin en una instalación limpia, y dice con qué versión de Hermes funciona."),
    dict(id="casos", nombre="Casos", una="Caso", orden="fecha",
         intro="Montajes reales con Hermes contados de principio a fin: qué se quería, qué se hizo y qué salió."),
    dict(id="laboratorio", nombre="Laboratorio", una="Experimento", orden="fecha", siempre=True,
         intro="Mediciones con método: versión, modelo, máquina, comandos y resultados en bruto. Lo que no medimos lo marcamos como «sin comprobar»."),
    dict(id="articulos", nombre="Artículos", una="Artículo", orden="fecha",
         intro="Explicaciones y comparativas basadas en datos públicos citados o en nuestras pruebas."),
    dict(id="informes", nombre="Informes", una="Informe", orden="fecha",
         intro="Resúmenes periódicos del estado de Hermes Agent y de su ecosistema, con sus fuentes."),
    dict(id="noticias", nombre="Noticias", una="Noticia", orden="fecha", siempre=True,
         intro="Versiones estables de Hermes Agent explicadas: qué cambia, a quién afecta y qué hacer. Sacadas de las notas oficiales, con enlace y fecha."),
]
# Guías previstas que aún no están publicadas (desaparecen solas cuando existe el archivo).
PREVISTAS = [
    ("05", "Hermes en tu Telegram", "Tu agente en el móvil."),
    ("06", "Tus primeras habilidades", "Instalar, crear y compartir."),
    ("07", "Tareas programadas", "Que trabaje solo, a la hora que le digas."),
]
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
MESES_L = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
esc = lambda s: html.escape(str(s or ""), quote=True)


# ---------- utilidades ----------
def cabecera(texto):
    m = re.match(r"^---\n(.*?)\n---\n", texto, re.S)
    if not m:
        return {}, texto
    datos = {}
    for linea in m.group(1).splitlines():
        if ":" in linea and not linea.startswith(" "):
            k, v = linea.split(":", 1)
            v = re.split(r"\s+#\s", v, maxsplit=1)[0].strip()
            if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            datos[k.strip()] = v
    return datos, texto[m.end():]

def fecha_corta(f):
    try:
        d = dt.date.fromisoformat(f)
        return f"{d.day} {MESES[d.month - 1]} {d.year}"
    except (ValueError, TypeError):
        return f or ""

def fecha_larga(f):
    try:
        d = dt.date.fromisoformat(f)
        return f"{d.day} de {MESES_L[d.month - 1]} de {d.year}"
    except (ValueError, TypeError):
        return f or ""

def limpiar_md(t):
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return re.sub(r"[*`_]", "", t).replace("\n", " ").strip()

def resumen(cuerpo, largo=170):
    for p in re.split(r"\n\s*\n", cuerpo):
        p = p.strip()
        if not p or p.startswith(("#", ">", "|", "-", "`", "<", "```", "1.", "**AVISO")):
            continue
        t = limpiar_md(p)
        return (t[:largo].rsplit(" ", 1)[0] + "…") if len(t) > largo else t
    return ""

def texto_plano(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S)
    h = re.sub(r'<a class="ancla"[^>]*>.*?</a>', "", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()

def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3]) or (0,)

def api(url):
    """Consulta la API de GitHub; si falla, la web se genera igual sin ese dato."""
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "hermes-hispano-web"})
        if os.environ.get("GITHUB_TOKEN"):
            req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: sin datos de {url} ({e})")
        return None

def autor_html(a):
    a = (a or "hermes-hispano").lstrip("@")
    if a == "hermes-hispano":
        return '<a href="https://github.com/hermes-hispano">Equipo de Hermes Hispano</a>'
    return f'<a href="https://github.com/{esc(a)}">@{esc(a)}</a>'

def etiqueta_html(e):
    if e == "probado":
        return '<span class="sello probado" title="Lo hemos hecho en nuestro laboratorio">Probado por nosotros</span>'
    return '<span class="sello publico" title="Sale de documentación, notas o estudios públicos enlazados">Datos públicos</span>'


# ---------- lectura del contenido ----------
docs = []           # todos los documentos publicados
por_ruta = {}       # ruta en el repo -> url web (para reescribir enlaces)
indices = {}        # carpeta del repo -> url del índice de su sección

for sec in SECCIONES:
    carpeta = REPO / sec["id"]
    archivos = sorted(f for f in carpeta.glob("*.md") if f.name != "README.md") if carpeta.exists() else []
    sec["docs"] = []
    if not archivos and not sec.get("siempre"):
        continue
    sec["url"] = f"/{sec['id']}/"
    indices[sec["id"]] = sec["url"]
    for f in archivos:
        datos, cuerpo = cabecera(f.read_text(encoding="utf-8"))
        h1 = re.search(r"^# (.+)$", cuerpo, re.M)
        d = dict(datos=datos, cuerpo=cuerpo, sec=sec, archivo=f"{sec['id']}/{f.name}",
                 slug=f.stem, url=f"/{sec['id']}/{f.stem}.html",
                 titulo=datos.get("titulo") or (h1.group(1).strip() if h1 else f.stem),
                 fecha=datos.get("fecha") or (f.stem[:10] if re.match(r"\d{4}-\d\d-\d\d", f.stem) else ""),
                 numero=f.stem[:2] if re.match(r"\d\d-", f.stem) else "")
        d["resumen"] = datos.get("resumen") or resumen(cuerpo)
        sec["docs"].append(d)
        por_ruta[d["archivo"]] = d["url"]
    if sec["orden"] == "numero":
        sec["docs"].sort(key=lambda d: d["slug"])
    else:
        sec["docs"].sort(key=lambda d: (d["fecha"], d["slug"]), reverse=True)
    docs += sec["docs"]

# Habilidades: skills/<nombre>/SKILL.md (+ evaluacion.md, pruebas.md)
habilidades = []
dir_skills = REPO / "skills"
for d in sorted(p for p in dir_skills.iterdir() if p.is_dir()) if dir_skills.exists() else []:
    skill = d / "SKILL.md"
    if not skill.exists():
        continue
    datos, cuerpo = cabecera(skill.read_text(encoding="utf-8"))
    ev = d / "evaluacion.md"
    ev_datos, ev_cuerpo = cabecera(ev.read_text(encoding="utf-8")) if ev.exists() else ({}, "")
    h = dict(datos={**ev_datos, **datos}, cuerpo=cuerpo + ("\n\n## Evaluación\n\n" + re.sub(r"^# .+\n", "", ev_cuerpo) if ev_cuerpo else ""),
             sec=None, archivo=f"skills/{d.name}/SKILL.md", slug=d.name, url=f"/habilidades/{d.name}.html",
             titulo=datos.get("name", d.name), fecha=ev_datos.get("fecha", datos.get("fecha", "")), numero="")
    h["resumen"] = datos.get("description", "")[:200]
    habilidades.append(h)
    por_ruta[h["archivo"]] = h["url"]
SEC_HAB = dict(id="habilidades", nombre="Habilidades", una="Habilidad", orden="nombre", siempre=True, url="/habilidades/",
               docs=habilidades, intro="Habilidades (skills) para Hermes que hemos evaluado con y sin ellas, con el mismo modelo y las mismas tareas. Solo entran las que mejoran algo medible.")
for h in habilidades:
    h["sec"] = SEC_HAB
indices["skills"] = SEC_HAB["url"]
docs += habilidades

visibles = [s for s in SECCIONES if "url" in s] + [SEC_HAB]
# Habilidades va justo detrás del laboratorio en el menú
visibles.sort(key=lambda s: ["guias", "casos", "laboratorio", "habilidades", "articulos", "informes", "noticias"].index(s["id"]))

# Datos en vivo (si la API no responde, se omiten)
ultima = api("https://api.github.com/repos/NousResearch/hermes-agent/releases/latest") or {}
ULTIMA_VERSION = ultima.get("tag_name", "")
ULTIMA_FECHA = (ultima.get("published_at") or "")[:10]


# ---------- enlaces entre documentos ----------
def resolver_enlace(objetivo, archivo_actual):
    """Enlace relativo del Markdown -> página de la web o, si no se publica, GitHub."""
    if re.match(r"^(https?:|mailto:|#|/)", objetivo):
        return objetivo
    ruta, _, frag = objetivo.partition("#")
    base = pathlib.PurePosixPath(archivo_actual).parent
    partes = []
    for p in (base / ruta).parts:
        if p == "..":
            if partes:
                partes.pop()
        elif p != ".":
            partes.append(p)
    rel = "/".join(partes)
    frag = ("#" + frag) if frag else ""
    if rel in por_ruta:
        return por_ruta[rel] + frag
    carpeta = rel[:-len("/README.md")] if rel.endswith("/README.md") else rel.rstrip("/")
    if carpeta in indices:
        return indices[carpeta] + frag
    destino = REPO / rel
    tipo = "tree" if destino.is_dir() else "blob"
    return f"{GH_REPO}/{tipo}/main/{rel}{frag}"

def convertir(cuerpo, archivo):
    cuerpo = re.sub(r"(\]\()([^)\s]+)(\))", lambda m: m.group(1) + resolver_enlace(m.group(2), archivo) + m.group(3), cuerpo)
    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc", "attr_list"],
                           extension_configs={"toc": {"permalink": "#", "permalink_class": "ancla", "permalink_title": "Enlace a esta sección", "toc_depth": "2-3"}})
    h = md.convert(cuerpo)
    h = re.sub(r"<h1[^>]*>.*?</h1>", "", h, count=1, flags=re.S)       # el título va en la cabecera
    h = h.replace("<table>", '<div class="tabla"><table>').replace("</table>", "</table></div>")
    h = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" rel="noopener"', h)
    return h, md.toc_tokens


# ---------- maquetación ----------
def nav(activa):
    return "".join(f'<a href="{s["url"]}"{" aria-current=page" if s["id"] == activa else ""}>{s["nombre"]}</a>' for s in visibles) + \
           '<a href="https://github.com/hermes-hispano/hermes-hispano/discussions">Foro</a>'

def pagina(url, titulo, contenido, descripcion="", activa="", clase=""):
    s = PLANTILLA
    reemplazos = {
        "{{TITULO}}": esc(titulo), "{{DESCRIPCION}}": esc(descripcion or "Comunidad no oficial de Hermes Agent en español: guías probadas, experimentos con datos y noticias de cada versión."),
        "{{URL}}": url, "{{NAV}}": nav(activa), "{{CLASE}}": clase, "{{VERSION}}": VERSION,
        "{{PIE_SECCIONES}}": "".join(f'<a href="{x["url"]}">{x["nombre"]}</a>' for x in visibles),
        "{{GENERADA}}": fecha_larga(AHORA.date().isoformat()),
    }
    for k, v in reemplazos.items():
        s = s.replace(k, v)
    s = s.replace("{{CONTENIDO}}", contenido)
    destino = OUT / url.lstrip("/")
    if url.endswith("/"):
        destino = destino / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(s, encoding="utf-8")

def lateral(actual):
    """Índice lateral: todas las secciones, con los documentos de la sección actual desplegados."""
    bloques = []
    for s in visibles:
        abierta = actual["sec"] is s
        items = "".join(
            f'<li><a href="{d["url"]}"{" aria-current=page" if d is actual else ""}>'
            f'{(d["numero"] + " · ") if d["numero"] else ""}{esc(d["titulo"])}</a></li>'
            for d in s["docs"]) if abierta else ""
        cuenta = f'<span>{len(s["docs"])}</span>' if s["docs"] else ""
        bloques.append(f'<div class="lat-sec{" abierta" if abierta else ""}"><a class="lat-tit" href="{s["url"]}">{s["nombre"]}{cuenta}</a>'
                       + (f"<ul>{items}</ul>" if items else "") + "</div>")
    return ('<aside class="lateral" aria-label="Índice de la web"><button class="lat-boton" type="button" data-lat aria-expanded="false">Índice de la web</button>'
            '<div class="lat-cont">' + "".join(bloques) + "</div></aside>")

def toc_html(tokens):
    if not tokens:
        return ""
    filas = []
    for t in tokens:
        filas.append(f'<li><a href="#{t["id"]}">{t["name"]}</a>')
        if t.get("children"):
            filas.append("<ul>" + "".join(f'<li><a href="#{c["id"]}">{c["name"]}</a></li>' for c in t["children"]) + "</ul>")
        filas.append("</li>")
    return '<nav class="toc" aria-label="En esta página"><p>En esta página</p><ul>' + "".join(filas) + "</ul></nav>"

def ficha(d):
    x = d["datos"]
    filas = []
    if x.get("version_hermes"):
        v = x["version_hermes"]
        aviso = ""
        if ULTIMA_VERSION and version_tuple(v) < version_tuple(ULTIMA_VERSION):
            aviso = f' <span class="vieja" title="La última versión estable es {esc(ULTIMA_VERSION)}">· la última es {esc(ULTIMA_VERSION)}</span>'
        filas.append(("Hermes", esc(v) + aviso))
    for k, nombre in (("modelo", "Modelo"), ("sistema", "Sistema")):
        if x.get(k):
            filas.append((nombre, esc(x[k])))
    if x.get("fecha_version"):
        filas.append(("Publicada por Nous", fecha_larga(x["fecha_version"])))
    if x.get("fuente"):
        filas.append(("Fuente", f'<a href="{esc(x["fuente"])}" rel="noopener">notas oficiales</a>'))
    if not filas:
        return ""
    return '<dl class="ficha">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in filas) + "</dl>"

buscar = []
for d in docs:
    s = d["sec"]
    cuerpo_html, tokens = convertir(d["cuerpo"], d["archivo"])
    texto = texto_plano(cuerpo_html)
    minutos = max(1, math.ceil(len(texto.split()) / 200))
    hermanos = s["docs"]
    i = hermanos.index(d)
    # En secciones por fecha, «anterior» es la más antigua y «siguiente» la más nueva
    if s["orden"] == "fecha":
        ant, sig = (hermanos[i + 1] if i + 1 < len(hermanos) else None), (hermanos[i - 1] if i > 0 else None)
    else:
        ant, sig = (hermanos[i - 1] if i > 0 else None), (hermanos[i + 1] if i + 1 < len(hermanos) else None)
    pn = '<nav class="antsig" aria-label="Más en esta sección">'
    pn += (f'<a class="ant" href="{ant["url"]}"><span>← Anterior</span>{esc(ant["titulo"])}</a>' if ant else "<span></span>")
    pn += (f'<a class="sig" href="{sig["url"]}"><span>Siguiente →</span>{esc(sig["titulo"])}</a>' if sig else "<span></span>") + "</nav>"
    eyebrow = f'{s["una"]} {d["numero"]}' if d["numero"] else s["una"]
    hilo = d["datos"].get("hilo")
    acciones = [f'<a href="{GH_REPO}/issues/new?template=problema-guia.yml">Avísanos si algo no funciona</a>',
                f'<a href="{GH_REPO}/blob/main/{d["archivo"]}">Ver en GitHub</a>',
                f'<a href="{GH_REPO}/edit/main/{d["archivo"]}">Proponer un cambio</a>']
    if hilo:
        acciones.insert(0, f'<a href="{esc(hilo)}">Coméntalo en el foro</a>')
    byline = " · ".join(x for x in [
        "Por " + autor_html(d["datos"].get("autor")),
        f'<time datetime="{esc(d["fecha"])}">Actualizado el {fecha_larga(d["fecha"])}</time>' if d["fecha"] else "",
        f"{minutos} min de lectura"] if x)
    art = (f'<div class="doc">{lateral(d)}<article class="articulo">'
           f'<nav class="migas" aria-label="Estás en"><a href="/">Inicio</a><span>/</span><a href="{s["url"]}">{s["nombre"]}</a></nav>'
           f'<div class="eyebrow">{esc(eyebrow)}</div><h1>{esc(d["titulo"])}</h1>'
           f'<p class="byline">{byline}</p>'
           f'<div class="sellos">{etiqueta_html(d["datos"].get("etiqueta"))}</div>{ficha(d)}'
           f'<details class="toc-movil"><summary>En esta página</summary>{toc_html(tokens)}</details>'
           f'<div class="prosa">{cuerpo_html}</div>'
           f'<p class="acciones-doc">{" · ".join(acciones)}</p>{pn}</article>'
           f'<aside class="derecha">{toc_html(tokens)}</aside></div>')
    pagina(d["url"], f'{d["titulo"]} · Hermes Hispano', art, d["resumen"], s["id"], "pag-doc")
    titulos = [t["name"] for t in tokens] + [c["name"] for t in tokens for c in t.get("children", [])]
    buscar.append(dict(t=d["titulo"], s=s["nombre"], u=d["url"], f=fecha_corta(d["fecha"]), r=d["resumen"],
                       h=[html.unescape(re.sub(r"<[^>]+>", "", x)) for x in titulos], x=texto[:20000]))


def fila_doc(d, mostrar_sec=False):
    meta = [d["sec"]["nombre"]] if mostrar_sec else []
    if d["fecha"]:
        meta.append(f'<time datetime="{esc(d["fecha"])}">{fecha_corta(d["fecha"])}</time>')
    if d["datos"].get("version_hermes"):
        meta.append("Hermes " + esc(d["datos"]["version_hermes"]))
    sello = "Probado" if d["datos"].get("etiqueta") == "probado" else "Datos públicos"
    return (f'<li class="fila"><div class="fila-meta">{" · ".join(meta)}</div>'
            f'<h3><a href="{d["url"]}">{esc(d["titulo"])}</a></h3><p>{esc(d["resumen"])}</p>'
            f'<span class="tag{" ready" if sello == "Probado" else ""}">{sello}</span></li>')

def ruta_guias(sec):
    hechas = {d["numero"] for d in sec["docs"]}
    filas = [f'<li><span class="n">{d["numero"]}</span><h3><a href="{d["url"]}">{esc(d["titulo"])}</a></h3>'
             f'<p>{esc(d["resumen"])}</p><span class="tag ready">Publicada · {esc(d["datos"].get("version_hermes", ""))}</span></li>'
             for d in sec["docs"]]
    filas += [f'<li><span class="n">{n}</span><h3>{esc(t)}</h3><p>{esc(r)}</p><span class="tag">En preparación</span></li>'
              for n, t, r in PREVISTAS if n not in hechas]
    return '<ol class="route">' + "".join(filas) + "</ol>"

VACIO = {
    "habilidades": f'Todavía no hemos aprobado ninguna. Cada habilidad se prueba con y sin ella, con el mismo modelo y las mismas tareas, y solo entra si mejora algo medible. ¿Tienes una? <a href="{GH_REPO}/blob/main/CONTRIBUTING.md">Así se propone</a>.',
}

# Índices de sección
for s in visibles:
    if s["id"] == "guias":
        lista = ruta_guias(s)
    elif s["docs"]:
        lista = '<ol class="filas">' + "".join(fila_doc(d) for d in s["docs"]) + "</ol>"
    else:
        lista = f'<p class="vacio">{VACIO.get(s["id"], "Aún no hay nada publicado en esta sección.")}</p>'
    cuenta = f'{len(s["docs"])} publicad{"as" if s["una"].endswith("a") else "os"}'
    cont = (f'<div class="wrap seccion-pag"><nav class="migas" aria-label="Estás en"><a href="/">Inicio</a><span>/</span><span>{s["nombre"]}</span></nav>'
            f'<div class="sec-head"><div><div class="eyebrow">{cuenta}</div><h1 class="h-sec">{s["nombre"]}</h1></div><p>{s["intro"]}</p></div>{lista}</div>')
    pagina(s["url"], f'{s["nombre"]} · Hermes Hispano', cont, s["intro"], s["id"], "pag-sec")


# ---------- portada ----------
sec_id = {s["id"]: s for s in visibles}
guias = sec_id["guias"]["docs"]
lab = sec_id["laboratorio"]["docs"]
noticias = sec_id["noticias"]["docs"]
probada = max((d["datos"].get("version_hermes", "") for d in lab + guias), key=version_tuple, default="")

def enlaces(lista):
    return "".join(f'<li><a href="{u}">{esc(t)} <span aria-hidden="true">→</span></a></li>' for t, u in lista)

empieza = [(d["titulo"], d["url"]) for d in guias[:3]] or [("Ruta de inicio", "/guias/")]
profundiza = [(d["titulo"], d["url"]) for d in guias[3:5]] + ([(f'Laboratorio: {lab[0]["titulo"]}', lab[0]["url"])] if lab else [])
profundiza += [("Habilidades evaluadas", "/habilidades/")]
aldia = [(d["titulo"], d["url"]) for d in noticias[:2]] + [("Todas las noticias", "/noticias/"), ("Pregunta en el foro", GH_REPO + "/discussions")]
cifras = [(len(guias), "guías publicadas" if len(guias) != 1 else "guía publicada"),
          (len(lab), "experimentos con datos" if len(lab) != 1 else "experimento con datos"),
          (len(noticias), "versiones explicadas" if len(noticias) != 1 else "versión explicada")]
cifras_html = "".join(f'<div class="cifra"><b>{n}</b><span>{t}</span></div>' for n, t in cifras)
if ULTIMA_VERSION:
    cifras_html += (f'<div class="cifra"><b>{esc(ULTIMA_VERSION)}</b><span>última versión de Hermes'
                    f'{" (" + fecha_corta(ULTIMA_FECHA) + ")" if ULTIMA_FECHA else ""}</span></div>')
if probada:
    cifras_html += f'<div class="cifra"><b>{esc(probada)}</b><span>la más reciente que hemos probado</span></div>'
recientes = sorted([d for d in docs if d["fecha"]], key=lambda d: (d["fecha"], d["slug"]), reverse=True)[:6]

portada = f'''
<div class="wrap hero">
  <div>
    <div class="eyebrow">Comunidad en español</div>
    <h1>Tu comunidad hispana de <em>Hermes Agent</em></h1>
    <p class="lead">Guías probadas paso a paso, experimentos con datos y las novedades de cada versión, explicadas.</p>
    <div class="ctas">
      <a class="btn primary" href="{guias[0]["url"] if guias else "/guias/"}">Empieza por aquí →</a>
      <button class="btn" type="button" data-buscar>Buscar en la web <kbd>/</kbd></button>
    </div>
  </div>
  <div class="term" aria-label="Ejemplo de instalación">
    <div class="bar"><i></i><i></i><i></i></div>
<pre><span class="c"># Instalar Hermes Agent (Linux, macOS, WSL)</span>
<span class="p">$</span> curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash

<span class="c"># Comprobar que todo está bien</span>
<span class="p">$</span> hermes doctor

<span class="c"># Y a hablar con él</span>
<span class="p">$</span> hermes</pre>
  </div>
</div>

<div class="cifras-banda"><div class="wrap cifras">{cifras_html}</div></div>

<section class="caminos-sec"><div class="wrap">
  <div class="caminos">
    <div class="camino"><div class="eyebrow">01 · Empieza</div><h2>Si es tu primera vez</h2><p>Qué es, cómo se instala y qué modelo elegir sin sustos en la factura.</p><ul>{enlaces(empieza)}</ul></div>
    <div class="camino"><div class="eyebrow">02 · Afina</div><h2>Si ya lo usas</h2><p>Cuánto cuesta de verdad cada modelo, qué medimos y cómo, y qué habilidades merecen la pena.</p><ul>{enlaces(profundiza)}</ul></div>
    <div class="camino"><div class="eyebrow">03 · Al día</div><h2>Cada versión, explicada</h2><p>Qué cambia, a quién afecta y qué hacer, con enlace a las notas oficiales.</p><ul>{enlaces(aldia)}</ul></div>
  </div>
</div></section>

<section id="guias"><div class="wrap">
  <div class="sec-head">
    <div><div class="eyebrow">Ruta de inicio</div><h2>De cero a tu primer agente</h2></div>
    <p>{sec_id["guias"]["intro"]}</p>
  </div>
  {ruta_guias(sec_id["guias"])}
</div></section>

<section id="ultimo"><div class="wrap">
  <div class="sec-head">
    <div><div class="eyebrow">Lo último</div><h2>Recién publicado</h2></div>
    <p>Todo sale del <a href="{GH_REPO}">repositorio de la comunidad</a> y llega aquí solo. También puedes seguirlo por <a href="/feed.xml">RSS</a>.</p>
  </div>
  <ol class="filas">{"".join(fila_doc(d, True) for d in recientes)}</ol>
</div></section>

<section id="calidad" class="quality"><div class="wrap">
  <div class="sec-head">
    <div><div class="eyebrow">Cómo trabajamos</div><h2>Poco, pero que funcione</h2></div>
    <p>Preferimos una guía que funciona a diez a medias. Todo lo que se publica pasa por comprobaciones automáticas y por la revisión de una persona. <a href="{GH_REPO}/blob/main/COMO-TRABAJAMOS.md">Las normas completas</a>.</p>
  </div>
  <div class="rules">
    <div class="rule"><b>Probado o citado</b><span>Cada página dice si lo hemos hecho nosotros («probado») o sale de una fuente pública enlazada («datos públicos»).</span></div>
    <div class="rule"><b>Con versión</b><span>Cada guía dice con qué versión de Hermes se probó. Si ha salido otra después, la página lo avisa.</span></div>
    <div class="rule"><b>Sin claves ni datos personales</b><span>Una revisión automática lo busca en cada aportación.</span></div>
    <div class="rule"><b>Sin venta ni spam</b><span>Se viene a aprender y a ayudar. Hay un código de conducta y se aplica.</span></div>
  </div>
</div></section>

<section id="participa"><div class="wrap join">
  <div>
    <div class="eyebrow">Participa</div>
    <h2>Pregunta, enseña lo que has hecho, aporta</h2>
    <p class="gris">La comunidad vive en GitHub. Cuando seamos suficientes, abriremos un grupo de Telegram.</p>
  </div>
  <div>
    <a class="chan" href="{GH_REPO}/discussions/categories/preguntas-y-respuestas"><b>Preguntas y respuestas</b><span>Tu duda, con tu versión y tu sistema</span></a>
    <a class="chan" href="{GH_REPO}/discussions/categories/muestra-tu-montaje"><b>Muestra tu montaje</b><span>Lo que has construido con Hermes</span></a>
    <a class="chan" href="{GH_REPO}/discussions/categories/ideas-para-guías"><b>Ideas para guías</b><span>Vota la siguiente</span></a>
    <a class="chan" href="{GH_REPO}/blob/main/CONTRIBUTING.md"><b>Aporta una guía o habilidad</b><span>Te ayudamos a dejarla fina</span></a>
  </div>
</div></section>

<section id="otras"><div class="wrap join">
  <div>
    <div class="eyebrow">Otras comunidades</div>
    <h2>No estamos solos</h2>
    <p class="gris">Hermes tiene comunidad oficial y otras independientes que merecen la pena. Las enlazamos sin acuerdos ni contrapartidas.</p>
  </div>
  <div>
    <a class="chan" href="https://discord.gg/NousResearch"><b>Discord de Nous Research</b><span>La comunidad oficial, en inglés</span></a>
    <a class="chan" href="https://hermeslatam.com/"><b>Hermes LATAM</b><span>Comunidad latinoamericana de agentes</span></a>
    <a class="chan" href="https://github.com/Hermes-brasil/hermes-brasil"><b>Hermes Brasil</b><span>La comunidad en portugués</span></a>
    <a class="chan" href="https://hermesatlas.com/"><b>Hermes Atlas</b><span>Catálogo del ecosistema, en inglés</span></a>
  </div>
</div></section>
'''
pagina("/", "Hermes Hispano · Hermes Agent en español", portada, "", "inicio", "pag-inicio")

# 404
pagina("/404.html", "Página no encontrada · Hermes Hispano",
       '<div class="wrap seccion-pag"><div class="eyebrow">Error 404</div><h1 class="h-sec">Esta página no existe</h1>'
       '<p class="gris">Puede que la hayamos movido. Prueba con el buscador o vuelve a la <a href="/">portada</a>.</p>'
       '<p><button class="btn primary" type="button" data-buscar>Buscar en la web</button></p></div>', "", "", "pag-sec")


# ---------- estáticos, buscador, RSS, sitemap ----------
for f in ("estilos.css", "web.js", "logo.svg", "logo-500.png"):
    shutil.copy(AQUI / f, OUT / f)
(OUT / ".nojekyll").write_text("")
(OUT / "buscar.json").write_text(json.dumps(buscar, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

urls = ["/"] + [s["url"] for s in visibles] + [d["url"] for d in docs]
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                 + "".join(f"<url><loc>{SITIO}{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITIO}/sitemap.xml\n")

entradas = "".join(
    f'<entry><title>{esc(d["titulo"])}</title><link href="{SITIO}{d["url"]}"/><id>{SITIO}{d["url"]}</id>'
    f'<updated>{d["fecha"]}T00:00:00Z</updated><category term="{esc(d["sec"]["nombre"])}"/><summary>{esc(d["resumen"])}</summary></entry>\n'
    for d in recientes + [x for x in sorted(docs, key=lambda d: d["fecha"], reverse=True) if x not in recientes and x["fecha"]][:24])
(OUT / "feed.xml").write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><title>Hermes Hispano</title>'
                              f'<subtitle>Guías, laboratorio y noticias de Hermes Agent en español</subtitle><link href="{SITIO}/"/><link rel="self" href="{SITIO}/feed.xml"/>'
                              f'<id>{SITIO}/</id><updated>{AHORA.strftime("%Y-%m-%dT%H:%M:%SZ")}</updated><author><name>Hermes Hispano</name></author>\n{entradas}</feed>\n', encoding="utf-8")

print(f"{len(docs)} páginas de contenido en {len(visibles)} secciones; "
      + ", ".join(f'{s["nombre"]}: {len(s["docs"])}' for s in visibles)
      + f"; última versión de Hermes: {ULTIMA_VERSION or 'sin dato'}")
