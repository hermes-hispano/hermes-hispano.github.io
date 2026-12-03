# Web de Hermes Hispano

https://hermes-hispano.github.io se genera sola con `build.py` a partir del repositorio de contenido [hermes-hispano/hermes-hispano](https://github.com/hermes-hispano/hermes-hispano). Aquí no se escribe contenido: solo el diseño.

| Archivo | Qué es |
|---|---|
| `build.py` | Lee los `.md` (con su cabecera YAML) y genera las páginas, el buscador (`buscar.json`), el RSS (`feed.xml`), `sitemap.xml` y la página 404 |
| `plantilla.html` | Cabecera, menú, pie y caja del buscador comunes a todas las páginas |
| `estilos.css` | Diseño (colores de la marca, tema claro y oscuro, móvil) |
| `web.js` | Buscador, tema, índice «En esta página» y botón de copiar código. Sin dependencias |

## Secciones

Cada carpeta del repo de contenido es una sección: `guias/`, `laboratorio/`, `noticias/`, `skills/` (Habilidades) y, cuando tengan su primer `.md`, `casos/`, `articulos/` e `informes/`. Para añadir otra, se añade una línea a `SECCIONES` en `build.py`.

Las direcciones no cambian: `/<carpeta>/<nombre-del-archivo>.html` (por ejemplo `/guias/02-instalar-hermes.html`).

## Publicación

El workflow «Publicar la web» se ejecuta al cambiar este repositorio, cada 30 minutos, a mano desde Actions y con el aviso `guias-actualizadas` (repository_dispatch) que manda el repo de contenido.

## Probar en local

```bash
pip install markdown
python3 build.py ../hermes-hispano /tmp/_site
cd /tmp/_site && python3 -m http.server 8000
```
