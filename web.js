/* Hermes Hispano · buscador, tema, índice de la página y botones de copiar. Sin dependencias. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* Tema claro / oscuro */
  $$("[data-tema-btn]").forEach(function (b) {
    b.addEventListener("click", function () {
      var oscuro = document.documentElement.dataset.tema !== "oscuro";
      if (oscuro) document.documentElement.dataset.tema = "oscuro"; else delete document.documentElement.dataset.tema;
      localStorage.setItem("tema", oscuro ? "oscuro" : "claro");
    });
  });

  /* Índice lateral en el móvil */
  $$("[data-lat]").forEach(function (b) {
    b.addEventListener("click", function () {
      var a = b.parentNode.classList.toggle("abierto");
      b.setAttribute("aria-expanded", a ? "true" : "false");
    });
  });

  /* Copiar bloques de código */
  $$(".prosa pre").forEach(function (pre) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "copiar"; b.textContent = "Copiar";
    b.addEventListener("click", function () {
      var code = pre.querySelector("code") || pre;
      navigator.clipboard.writeText(code.innerText).then(function () {
        b.textContent = "Copiado"; setTimeout(function () { b.textContent = "Copiar"; }, 1600);
      });
    });
    pre.appendChild(b);
  });

  /* «En esta página»: marca la sección que se está leyendo */
  var enlaces = $$(".derecha .toc a");
  if (enlaces.length && "IntersectionObserver" in window) {
    var porId = {};
    enlaces.forEach(function (a) { porId[decodeURIComponent(a.hash.slice(1))] = a; });
    var titulos = $$(".prosa h2[id], .prosa h3[id]");
    var visibles = {};
    var obs = new IntersectionObserver(function (es) {
      es.forEach(function (e) { visibles[e.target.id] = e.isIntersecting; });
      var actual = null;
      for (var i = 0; i < titulos.length; i++) {
        if (titulos[i].getBoundingClientRect().top < 140) actual = titulos[i].id;
      }
      if (!actual && titulos.length) actual = titulos[0].id;
      enlaces.forEach(function (a) { a.classList.remove("activo"); });
      if (porId[actual]) porId[actual].classList.add("activo");
    }, { rootMargin: "0px 0px -70% 0px" });
    titulos.forEach(function (t) { obs.observe(t); });
  }

  /* Buscador */
  var caja = $("[data-buscador]"), input = $("[data-buscar-input]"), res = $("[data-buscar-res]");
  if (!caja) return;
  var indice = null, cargando = null, sel = 0, anterior = null;
  var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); };
  var escapar = function (s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var CLASES = { a: "[aáàä]", e: "[eéèë]", i: "[iíìï]", o: "[oóòö]", u: "[uúùü]", n: "[nñ]" };
  function patron(terms) {
    var partes = terms.map(function (t) {
      return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/[aeioun]/g, function (c) { return CLASES[c]; });
    });
    return new RegExp("(" + partes.join("|") + ")", "gi");
  }
  function cargar() {
    if (!cargando) {
      cargando = fetch("/buscar.json").then(function (r) { return r.json(); }).then(function (d) {
        indice = d.map(function (x) {
          x.nt = norm(x.t); x.nh = norm(x.h.join(" · ")); x.nx = norm(x.x); x.nr = norm(x.r); return x;
        });
      });
    }
    return cargando;
  }
  function abrir() {
    anterior = document.activeElement;
    caja.hidden = false; document.body.style.overflow = "hidden";
    input.focus(); input.select();
    cargar().then(buscar);
  }
  function cerrar() {
    caja.hidden = true; document.body.style.overflow = "";
    if (anterior && anterior.focus) anterior.focus();
  }
  function trozo(x, terms) {
    var n = norm(x.x), pos = -1;
    for (var i = 0; i < terms.length && pos < 0; i++) pos = n.indexOf(terms[i]);
    if (pos < 0) return x.r;
    var ini = Math.max(0, pos - 70), fin = Math.min(x.x.length, pos + 130);
    return (ini > 0 ? "…" : "") + x.x.slice(ini, fin).trim() + (fin < x.x.length ? "…" : "");
  }
  function buscar() {
    if (!indice) return;
    var q = norm(input.value.trim());
    var terms = q.split(/\s+/).filter(function (t) { return t.length > 1; });
    var lista;
    if (!terms.length) {
      lista = indice.slice(0, 8).map(function (x) { return { x: x, txt: x.r }; });
    } else {
      lista = [];
      indice.forEach(function (x) {
        var p = 0, ok = true;
        terms.forEach(function (t) {
          var en = (x.nt.indexOf(t) >= 0 ? 12 : 0) + (x.nh.indexOf(t) >= 0 ? 5 : 0) + (x.nr.indexOf(t) >= 0 ? 3 : 0);
          var veces = x.nx.split(t).length - 1;
          if (!en && !veces) ok = false;
          p += en + Math.min(veces, 10);
        });
        if (ok) lista.push({ x: x, p: p, txt: trozo(x, terms) });
      });
      lista.sort(function (a, b) { return b.p - a.p; });
      lista = lista.slice(0, 12);
    }
    var rx = terms.length ? patron(terms) : null;
    var marcar = function (s) { s = escapar(s); return rx ? s.replace(rx, "<mark>$1</mark>") : s; };
    sel = 0;
    res.innerHTML = lista.length ? lista.map(function (r, i) {
      return '<li><a href="' + r.x.u + '"' + (i === 0 ? ' aria-selected="true"' : "") + '><span class="r-sec">' + escapar(r.x.s) + (r.x.f ? " · " + escapar(r.x.f) : "") +
        '</span><span class="r-tit">' + marcar(r.x.t) + '</span><span class="r-txt">' + marcar(r.txt || "") + "</span></a></li>";
    }).join("") : '<li class="r-nada">Sin resultados para «' + escapar(input.value) + '». Prueba con otra palabra o pregunta en el <a href="https://github.com/hermes-hispano/hermes-hispano/discussions">foro</a>.</li>';
  }
  function mover(d) {
    var as = $$("a", res).filter(function (a) { return !a.closest(".r-nada"); });
    if (!as.length) return;
    sel = (sel + d + as.length) % as.length;
    as.forEach(function (a, i) { a.setAttribute("aria-selected", i === sel ? "true" : "false"); });
    as[sel].scrollIntoView({ block: "nearest" });
  }
  $$("[data-buscar]").forEach(function (b) { b.addEventListener("click", abrir); });
  $("[data-cerrar]").addEventListener("click", cerrar);
  caja.addEventListener("click", function (e) { if (e.target === caja) cerrar(); });
  input.addEventListener("input", buscar);
  input.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown") { e.preventDefault(); mover(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); mover(-1); }
    else if (e.key === "Enter") {
      var a = $('a[aria-selected="true"]', res); if (a) { e.preventDefault(); location.href = a.href; }
    }
  });
  document.addEventListener("keydown", function (e) {
    var escribiendo = /input|textarea|select/i.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
    if (e.key === "Escape" && !caja.hidden) cerrar();
    else if ((e.key === "/" && !escribiendo) || (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey))) {
      e.preventDefault(); abrir();
    }
  });
  /* ?q=texto abre el buscador con esa búsqueda (útil para enlazar) */
  var q = new URLSearchParams(location.search).get("q");
  if (q) { input.value = q; abrir(); }
})();
