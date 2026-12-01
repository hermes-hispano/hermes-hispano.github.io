#!/usr/bin/env python3
"""Genera la web de Hermes Hispano a partir de las guías del repositorio principal.

Uso: python3 build.py <ruta al repo hermes-hispano> <carpeta de salida>
Las guías se escriben solo en hermes-hispano/guias/*.md; esta web las lee y las maqueta.
"""
import html, pathlib, re, shutil, sys
import markdown

REPO = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2])
AQUI = pathlib.Path(__file__).parent
PLANTILLA = (AQUI / "plantilla.html").read_text(encoding="utf-8")
GH = "https://github.com/hermes-hispano/hermes-hispano/blob/main/guias/"
# Guías previstas que aún no están publicadas (se ocultan solas cuando existe el archivo).
PREVISTAS = [
    ("05", "Hermes en tu Telegram", "Tu agente en el móvil."),
    ("06", "Tus primeras habilidades", "Instalar, crear y compartir."),
    ("07", "Tareas programadas", "Que trabaje solo, a la hora que le digas."),
]

def cabecera(texto):
    m = re.match(r"^---\n(.*?)\n---\n", texto, re.S)
    datos = {}
    if not m:
        return datos, texto
    for linea in m.group(1).splitlines():
        if ":" in linea:
            k, v = linea.split(":", 1)
            datos[k.strip()] = v.split(" #")[0].strip().strip('"')
    return datos, texto[m.end():]

def resumen(cuerpo):
    for p in cuerpo.split("\n\n"):
        p = p.strip()
        if p and not p.startswith(("#", ">", "|", "-", "`", "<")):
            t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", p)
            t = re.sub(r"[*`_]", "", t).replace("\n", " ")
            return (t[:150].rsplit(" ", 1)[0] + "…") if len(t) > 150 else t
    return ""

def pagina(base, titulo, contenido, descripcion=""):
    s = PLANTILLA.replace("{{BASE}}", base)
    s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(titulo)}</title>", s, flags=re.S)
    if descripcion:
        s = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{html.escape(descripcion)}">', s)
    ini, fin = s.index("<main>"), s.index("</main>") + len("</main>")
    return s[:ini] + "<main>" + contenido + "</main>" + s[fin:]

if OUT.exists():
    shutil.rmtree(OUT)
(OUT / "guias").mkdir(parents=True)
shutil.copy(AQUI / "logo.svg", OUT / "logo.svg")

guias = []
for f in sorted((REPO / "guias").glob("[0-9]*.md")):
    datos, cuerpo = cabecera(f.read_text(encoding="utf-8"))
    num = f.name[:2]
    titulo = datos.get("titulo") or f.stem
    # Enlaces relativos entre guías: apuntan a la versión web
    cuerpo = re.sub(r"\]\((?:\./)?(\d\d-[\w-]+)\.md\)", r"](\1.html)", cuerpo)
    cuerpo = re.sub(r"\]\(\.\./([^)]+)\)", r"](https://github.com/hermes-hispano/hermes-hispano/blob/main/\1)", cuerpo)
    cuerpo_html = markdown.markdown(cuerpo, extensions=["tables", "fenced_code", "sane_lists", "toc"])
    cuerpo_html = re.sub(r"^\s*<h1[^>]*>.*?</h1>", "", cuerpo_html, count=1, flags=re.S)
    etiqueta = "Probado por nosotros" if datos.get("etiqueta") == "probado" else "Datos públicos"
    meta = " ".join(f"<span>{html.escape(x)}</span>" for x in [etiqueta, "Hermes " + datos.get("version_hermes", ""), datos.get("sistema", ""), datos.get("fecha", "")] if x.strip())
    art = (f'<article class="article"><a class="back" href="../#guias">← Todas las guías</a>'
           f'<div class="eyebrow">Guía {num}</div><h1>{html.escape(titulo)}</h1><p class="meta">{meta}</p>'
           f'{cuerpo_html}<p class="edit">¿Algo no te funciona o ha cambiado? <a href="https://github.com/hermes-hispano/hermes-hispano/issues/new?template=problema-guia.yml">Avísanos</a> · <a href="{GH}{f.name}">Ver en GitHub</a></p></article>')
    (OUT / "guias" / f"{f.stem}.html").write_text(pagina("../", f"{titulo} · Hermes Hispano", art, resumen(cuerpo)), encoding="utf-8")
    guias.append((num, titulo, resumen(cuerpo), f"guias/{f.stem}.html", datos.get("version_hermes", "")))

hechas = {g[0] for g in guias}
filas = [f'<li><span class="n">{n}</span><h3><a href="{u}">{html.escape(t)}</a></h3><p>{html.escape(r)}</p><span class="tag ready">Publicada · {html.escape(v)}</span></li>' for n, t, r, u, v in guias]
filas += [f'<li><span class="n">{n}</span><h3>{t}</h3><p>{r}</p><span class="tag">En preparación</span></li>' for n, t, r in PREVISTAS if n not in hechas]
ruta = '<ol class="route">' + "".join(filas) + "</ol>"
inicio = PLANTILLA.replace("{{BASE}}", "").replace("{{RUTA}}", ruta)
(OUT / "index.html").write_text(inicio, encoding="utf-8")
(OUT / ".nojekyll").write_text("")
print(f"{len(guias)} guías publicadas, {len(filas) - len(guias)} en preparación")
