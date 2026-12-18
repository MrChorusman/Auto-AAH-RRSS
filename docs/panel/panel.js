/* Panel de contenidos de A Altas Horas.
 *
 * Lee y escribe contenido.json en la rama de datos del repo (por defecto "panel-datos")
 * con la API de GitHub, y lanza el workflow panel-publicar.yml para publicar.
 * Sin token funciona en modo lectura. Con ?demo=1 usa datos de ejemplo guardados
 * solo en este navegador.
 *
 * Todo texto que viene de los datos (RSS, copies) se pinta con textContent.
 */
(() => {
  "use strict";

  // ------------------------------------------------------------------ constantes

  const REDES = {
    x: { nombre: "X", max: 280 },
    instagram: { nombre: "Instagram", max: 2200 },
    tiktok: { nombre: "TikTok", max: 4000 },
  };
  const ESTADOS = {
    idea: "Idea",
    borrador: "Borrador",
    aprobado: "Aprobado",
    programado: "Programado",
    publicado: "Publicado",
    error: "Con errores",
    descartado: "Descartado",
  };
  const ESTADOS_RED = {
    pendiente: "Pendiente",
    publicado: "Publicado",
    error: "Error",
  };
  const TIPOS = { episodio: "Episodio", idea: "Idea", viral: "Viral" };
  const WORKFLOW = "panel-publicar.yml";
  const API = "https://api.github.com";
  const params = new URLSearchParams(location.search);
  const DEMO = params.has("demo");

  // ------------------------------------------------------------------ estado

  const cfg = {
    token: localStorage.getItem("aah-token") || "",
    repo: localStorage.getItem("aah-repo") || "MrChorusman/Auto-AAH-RRSS",
    rama: localStorage.getItem("aah-rama") || "panel-datos",
  };
  const st = {
    datos: { version: 1, items: [] },
    vista: (location.hash || "#semana").slice(1),
    cargado: false,
    sinDatos: false,
    previas: {}, // ruta -> objectURL de imágenes recién subidas
    sondeo: null,
  };

  const modo = () => (DEMO ? "demo" : cfg.token ? "github" : "lectura");
  const puedeEditar = () => modo() !== "lectura";

  // ------------------------------------------------------------------ utilidades DOM

  function h(tag, attrs, ...hijos) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if (v === true) el.setAttribute(k, "");
      else el.setAttribute(k, String(v));
    }
    for (const hijo of hijos.flat()) {
      if (hijo === null || hijo === undefined || hijo === false) continue;
      el.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
    }
    return el;
  }
  const $ = (sel, raiz = document) => raiz.querySelector(sel);

  function aviso(texto, tipo = "info", ms = 5000) {
    const el = $("#aviso");
    el.textContent = texto;
    el.className = `aviso ${tipo}`;
    el.hidden = false;
    clearTimeout(aviso._t);
    if (ms) aviso._t = setTimeout(() => (el.hidden = true), ms);
  }

  const copia = (o) => JSON.parse(JSON.stringify(o));
  const ahoraISO = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");

  function fecha(iso, conHora = true) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d)) return "";
    return d.toLocaleString("es-ES", {
      weekday: "short",
      day: "numeric",
      month: "short",
      ...(conHora ? { hour: "2-digit", minute: "2-digit" } : {}),
    });
  }

  function nuevoId(prefijo) {
    const d = new Date();
    const f = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
    return `${prefijo}-${f}-${Math.random().toString(16).slice(2, 8)}`;
  }

  function hashtagsATexto(tags) {
    return (tags || []).join(" ");
  }
  function textoAHashtags(texto) {
    return texto
      .split(/[\s,]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .map((t) => (t.startsWith("#") ? t : `#${t}`));
  }
  function textoFinal(red) {
    const copy = (red.copy || "").trim();
    const tags = hashtagsATexto(red.hashtags);
    return tags ? `${copy}\n\n${tags}`.trim() : copy;
  }
  // X cuenta cada enlace como 23 caracteres
  function longitud(red, texto) {
    if (red === "x") return texto.replace(/https?:\/\/\S+/g, "x".repeat(23)).length;
    return [...texto].length;
  }

  function b64DeTexto(texto) {
    const bytes = new TextEncoder().encode(texto);
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }
  function textoDeB64(b64) {
    const bin = atob(b64.replace(/\n/g, ""));
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    return new TextDecoder().decode(bytes);
  }
  function b64DeArchivo(archivo) {
    return new Promise((ok, mal) => {
      const r = new FileReader();
      r.onload = () => ok(String(r.result).split(",")[1]);
      r.onerror = mal;
      r.readAsDataURL(archivo);
    });
  }

  function urlImagen(ruta) {
    if (!ruta) return "";
    if (st.previas[ruta]) return st.previas[ruta];
    if (/^(https?:|data:|blob:)/.test(ruta) || ruta.startsWith("demo/")) return ruta;
    return `https://raw.githubusercontent.com/${cfg.repo}/${encodeURIComponent(cfg.rama)}/${ruta}`;
  }

  // ------------------------------------------------------------------ GitHub

  async function gh(ruta, opciones = {}) {
    const r = await fetch(`${API}${ruta}`, {
      ...opciones,
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${cfg.token}`,
        "X-GitHub-Api-Version": "2022-11-28",
        ...(opciones.body ? { "Content-Type": "application/json" } : {}),
        ...(opciones.headers || {}),
      },
    });
    if (!r.ok) {
      let msg = `${r.status}`;
      try {
        msg += ` ${(await r.json()).message || ""}`;
      } catch (_) {}
      const e = new Error(`GitHub: ${msg}`);
      e.status = r.status;
      throw e;
    }
    return r.status === 204 ? null : r.json();
  }

  async function asegurarRama() {
    try {
      await gh(`/repos/${cfg.repo}/git/ref/heads/${encodeURIComponent(cfg.rama)}`);
      return;
    } catch (e) {
      if (e.status !== 404) throw e;
    }
    const repo = await gh(`/repos/${cfg.repo}`);
    const base = await gh(`/repos/${cfg.repo}/git/ref/heads/${encodeURIComponent(repo.default_branch)}`);
    try {
      await gh(`/repos/${cfg.repo}/git/refs`, {
        method: "POST",
        body: JSON.stringify({ ref: `refs/heads/${cfg.rama}`, sha: base.object.sha }),
      });
    } catch (e) {
      if (e.status !== 422) throw e; // ya existe
    }
  }

  async function leerRemoto() {
    try {
      const j = await gh(`/repos/${cfg.repo}/contents/contenido.json?ref=${encodeURIComponent(cfg.rama)}`, {
        cache: "no-store",
      });
      let texto;
      if (j.content) texto = textoDeB64(j.content);
      else {
        // > 1 MB: pedirlo en bruto
        const r = await fetch(`${API}/repos/${cfg.repo}/contents/contenido.json?ref=${encodeURIComponent(cfg.rama)}`, {
          headers: { Accept: "application/vnd.github.raw+json", Authorization: `Bearer ${cfg.token}` },
          cache: "no-store",
        });
        texto = await r.text();
      }
      return { datos: JSON.parse(texto), sha: j.sha };
    } catch (e) {
      if (e.status === 404) return { datos: null, sha: null };
      throw e;
    }
  }

  async function leerPublico() {
    const url = `https://raw.githubusercontent.com/${cfg.repo}/${encodeURIComponent(cfg.rama)}/contenido.json?t=${Date.now()}`;
    const r = await fetch(url, { cache: "no-store" });
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`No se pudo leer contenido.json (${r.status})`);
    return r.json();
  }

  // ------------------------------------------------------------------ datos

  async function cargarDatos() {
    st.sinDatos = false;
    if (modo() === "demo") {
      const guardado = localStorage.getItem("aah-demo");
      if (guardado && !params.has("reset")) st.datos = JSON.parse(guardado);
      else {
        st.datos = await (await fetch("demo/datos.json", { cache: "no-store" })).json();
        localStorage.setItem("aah-demo", JSON.stringify(st.datos));
      }
    } else if (modo() === "github") {
      const { datos } = await leerRemoto();
      st.sinDatos = !datos;
      st.datos = datos || { version: 1, items: [] };
    } else {
      const datos = await leerPublico();
      st.sinDatos = !datos;
      st.datos = datos || { version: 1, items: [] };
    }
    st.datos.items = st.datos.items || [];
    st.cargado = true;
  }

  /** Aplica mutador(datos) sobre la última versión y guarda. Reintenta si hubo otro cambio a la vez. */
  async function guardarDatos(mutador, mensaje) {
    if (modo() === "demo") {
      mutador(st.datos);
      st.datos.actualizado = ahoraISO();
      localStorage.setItem("aah-demo", JSON.stringify(st.datos));
      return;
    }
    if (modo() !== "github") throw new Error("Añade tu token en Ajustes para guardar.");
    for (let intento = 0; intento < 3; intento++) {
      let { datos, sha } = await leerRemoto();
      if (!datos) {
        await asegurarRama();
        datos = { version: 1, items: [] };
      }
      mutador(datos);
      datos.actualizado = ahoraISO();
      try {
        await gh(`/repos/${cfg.repo}/contents/contenido.json`, {
          method: "PUT",
          body: JSON.stringify({
            message: `panel: ${mensaje}`,
            content: b64DeTexto(JSON.stringify(datos, null, 2) + "\n"),
            branch: cfg.rama,
            ...(sha ? { sha } : {}),
          }),
        });
        st.datos = datos;
        st.sinDatos = false;
        return;
      } catch (e) {
        if (e.status === 409 || e.status === 422) continue; // alguien guardó entre medias
        throw e;
      }
    }
    throw new Error("Otro proceso está guardando a la vez. Prueba de nuevo en unos segundos.");
  }

  async function guardarItem(item, mensaje) {
    item.actualizado = ahoraISO();
    await guardarDatos((d) => {
      const i = d.items.findIndex((x) => x.id === item.id);
      if (i >= 0) d.items[i] = item;
      else d.items.unshift(item);
    }, mensaje);
  }

  async function borrarItem(id) {
    await guardarDatos((d) => {
      d.items = d.items.filter((x) => x.id !== id);
    }, `eliminar ${id}`);
  }

  async function subirImagen(itemId, archivo) {
    const nombre = archivo.name.replace(/[^A-Za-z0-9._-]/g, "_");
    const ruta = `media/${itemId}/${Date.now()}-${nombre}`;
    const previa = URL.createObjectURL(archivo);
    if (modo() === "demo") {
      // en demo guardamos la imagen como data: para que sobreviva a recargar
      const b64 = await b64DeArchivo(archivo);
      return `data:${archivo.type};base64,${b64}`;
    }
    await asegurarRama();
    await gh(`/repos/${cfg.repo}/contents/${ruta}`, {
      method: "PUT",
      body: JSON.stringify({ message: `panel: imagen ${ruta}`, content: await b64DeArchivo(archivo), branch: cfg.rama }),
    });
    st.previas[ruta] = previa;
    return ruta;
  }

  async function lanzarPublicacion(item, redes) {
    if (modo() === "demo") {
      setTimeout(async () => {
        await guardarDatos((d) => {
          const it = d.items.find((x) => x.id === item.id);
          if (!it) return;
          for (const r of redes) {
            Object.assign(it.redes[r], { estado: "publicado", publicado_en: ahoraISO(), error: null, url: "#demo" });
            (it.historial = it.historial || []).push({ fecha: ahoraISO(), evento: `Publicado en ${r} (demo)` });
          }
          const activas = Object.values(it.redes).filter((r) => r.activa !== false);
          if (activas.every((r) => r.estado === "publicado")) it.estado = "publicado";
        }, "demo");
        render();
        refrescarModal(item.id);
        aviso("Publicado (simulado en la demo).", "ok");
      }, 1500);
      return;
    }
    const repo = await gh(`/repos/${cfg.repo}`);
    await gh(`/repos/${cfg.repo}/actions/workflows/${WORKFLOW}/dispatches`, {
      method: "POST",
      body: JSON.stringify({ ref: repo.default_branch, inputs: { item: item.id, redes: redes.join(",") } }),
    });
    sondear(item.id, redes);
  }

  /** Tras pedir publicar, recarga cada 20 s hasta ver el resultado (máx. 5 min). */
  function sondear(itemId, redes) {
    clearInterval(st.sondeo);
    const inicio = Date.now();
    aviso("Publicando… el resultado aparecerá aquí en uno o dos minutos.", "info", 0);
    st.sondeo = setInterval(async () => {
      try {
        await cargarDatos();
      } catch (_) {
        return;
      }
      const it = st.datos.items.find((x) => x.id === itemId);
      const hechas = it && redes.every((r) => ["publicado", "error"].includes(it.redes[r]?.estado));
      if (hechas || Date.now() - inicio > 5 * 60 * 1000) {
        clearInterval(st.sondeo);
        if (hechas) {
          const fallos = redes.filter((r) => it.redes[r].estado === "error");
          aviso(
            fallos.length
              ? `Hubo errores en: ${fallos.map((r) => REDES[r].nombre).join(", ")}. Mira el detalle en la publicación.`
              : "Publicado.",
            fallos.length ? "error" : "ok",
            8000,
          );
        } else {
          aviso("Sigue en marcha. Revisa la pestaña Actions del repo si no aparece.", "info", 8000);
        }
        render();
        refrescarModal(itemId);
      }
    }, 20000);
  }

  // ------------------------------------------------------------------ items

  function redVacia() {
    return { activa: true, copy: "", hashtags: [], estado: "pendiente", publicado_en: null, url: null, error: null };
  }

  function itemNuevo() {
    const ahora = ahoraISO();
    return {
      id: nuevoId("idea"),
      tipo: "idea",
      estado: "idea",
      titulo: "",
      episodio: null,
      redes: { x: redVacia(), instagram: redVacia(), tiktok: redVacia() },
      imagenes: [],
      imagen_principal: null,
      programado_para: null,
      notas: "",
      creado: ahora,
      actualizado: ahora,
      historial: [{ fecha: ahora, evento: "Idea creada en el panel" }],
    };
  }

  const porFecha = (campo) => (a, b) => (b[campo] || "").localeCompare(a[campo] || "");

  function grupos() {
    const it = st.datos.items;
    return {
      semana: it.filter((x) => x.tipo === "episodio" && x.estado !== "descartado").sort(porFecha("creado"))[0] || null,
      borradores: it.filter((x) => x.estado === "borrador").sort(porFecha("actualizado")),
      ideas: it.filter((x) => x.estado === "idea").sort(porFecha("actualizado")),
      cola: it
        .filter((x) => ["aprobado", "programado", "error"].includes(x.estado))
        .sort((a, b) => (a.programado_para || "9").localeCompare(b.programado_para || "9")),
      publicado: it.filter((x) => x.estado === "publicado").sort((a, b) => ultimaPublicacion(b).localeCompare(ultimaPublicacion(a))),
      descartado: it.filter((x) => x.estado === "descartado").sort(porFecha("actualizado")),
    };
  }
  function ultimaPublicacion(item) {
    return Object.values(item.redes || {})
      .map((r) => r.publicado_en || "")
      .sort()
      .pop() || item.actualizado || "";
  }

  // ------------------------------------------------------------------ componentes

  function badgeEstado(estado) {
    return h("span", { class: `badge e-${estado}`, text: ESTADOS[estado] || estado });
  }
  function badgeTipo(tipo) {
    return h("span", { class: `badge t-${tipo}`, text: TIPOS[tipo] || tipo });
  }
  function chipsRedes(item) {
    return h(
      "div",
      { class: "chips" },
      Object.entries(REDES).map(([k, r]) => {
        const red = item.redes?.[k];
        if (!red || red.activa === false) return h("span", { class: "chip off", title: `${r.nombre}: desactivada`, text: r.nombre });
        return h("span", { class: `chip r-${red.estado}`, title: `${r.nombre}: ${ESTADOS_RED[red.estado] || red.estado}`, text: r.nombre });
      }),
    );
  }

  function tarjeta(item) {
    const img = urlImagen(item.imagen_principal);
    const texto = item.redes?.instagram?.copy || item.redes?.x?.copy || item.notas || "";
    const meta =
      item.estado === "programado" && item.programado_para
        ? `Programado: ${fecha(item.programado_para)}`
        : item.estado === "publicado"
          ? `Publicado: ${fecha(ultimaPublicacion(item))}`
          : `Actualizado: ${fecha(item.actualizado)}`;
    return h(
      "article",
      { class: "tarjeta", tabindex: "0", role: "button", "aria-label": `Abrir ${item.titulo || "sin título"}`, onclick: () => abrirEditor(item.id), onkeydown: (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), abrirEditor(item.id)) },
      h("div", { class: "tarjeta-img" }, img ? h("img", { src: img, alt: "", loading: "lazy" }) : h("span", { class: "sin-img", text: TIPOS[item.tipo] || "" })),
      h(
        "div",
        { class: "tarjeta-cuerpo" },
        h("div", { class: "fila-badges" }, badgeTipo(item.tipo), badgeEstado(item.estado)),
        h("h3", { text: item.titulo || "Sin título" }),
        texto ? h("p", { class: "extracto", text: texto }) : null,
        h("div", { class: "tarjeta-pie" }, chipsRedes(item), h("span", { class: "meta", text: meta })),
      ),
    );
  }

  function vacio(titulo, texto, ...extra) {
    return h("div", { class: "vacio" }, h("p", { class: "vacio-titulo", text: titulo }), h("p", { class: "vacio-texto", text: texto }), ...extra);
  }

  // ------------------------------------------------------------------ editor

  /** Pinta el editor de un item en contenedor. Trabaja sobre una copia hasta guardar. */
  function editor(itemOriginal, contenedor, { modal = false } = {}) {
    const item = copia(itemOriginal);
    item.redes = item.redes || {};
    for (const k of Object.keys(REDES)) item.redes[k] = { ...redVacia(), ...(item.redes[k] || {}) };
    let sucio = false;
    const editable = puedeEditar();
    const bloqueado = !editable || item.estado === "publicado";

    const marcar = () => {
      sucio = true;
      estadoGuardado.textContent = "Cambios sin guardar";
      estadoGuardado.className = "guardado sucio";
    };

    // --- imagen
    const imgGrande = h("img", { alt: "Imagen principal", src: urlImagen(item.imagen_principal) || "" });
    const marcoImg = h("div", { class: "img-principal" }, item.imagen_principal ? imgGrande : h("span", { class: "sin-img", text: "Sin imagen" }));
    const miniaturas = h("div", { class: "miniaturas" });
    function pintarMiniaturas() {
      miniaturas.replaceChildren(
        ...(item.imagenes || []).map((ruta) =>
          h(
            "button",
            {
              type: "button",
              class: `mini${ruta === item.imagen_principal ? " sel" : ""}`,
              title: "Usar como imagen principal",
              disabled: bloqueado,
              onclick: () => {
                item.imagen_principal = ruta;
                imgGrande.src = urlImagen(ruta);
                marcoImg.replaceChildren(imgGrande);
                pintarMiniaturas();
                marcar();
              },
            },
            h("img", { src: urlImagen(ruta), alt: "" }),
          ),
        ),
      );
    }
    pintarMiniaturas();
    const inputArchivo = h("input", {
      type: "file",
      accept: "image/jpeg,image/png",
      hidden: true,
      onchange: async (e) => {
        const f = e.target.files[0];
        if (!f) return;
        if (f.size > 8 * 1024 * 1024) return aviso("La imagen pesa más de 8 MB.", "error");
        aviso("Subiendo imagen…", "info", 0);
        try {
          const ruta = await subirImagen(item.id, f);
          item.imagenes = [...(item.imagenes || []), ruta];
          item.imagen_principal = ruta;
          imgGrande.src = urlImagen(ruta);
          marcoImg.replaceChildren(imgGrande);
          pintarMiniaturas();
          marcar();
          aviso("Imagen subida. Guarda para conservarla.", "ok");
        } catch (err) {
          aviso(err.message, "error", 8000);
        }
        e.target.value = "";
      },
    });

    // --- datos generales
    const inTitulo = h("input", { type: "text", class: "titulo-input", value: item.titulo || "", placeholder: "Título", disabled: bloqueado, oninput: (e) => ((item.titulo = e.target.value), marcar()) });
    const selTipo = h(
      "select",
      { disabled: bloqueado || item.tipo === "episodio", onchange: (e) => ((item.tipo = e.target.value), marcar()) },
      Object.entries(TIPOS)
        .filter(([k]) => k !== "episodio" || item.tipo === "episodio")
        .map(([k, v]) => h("option", { value: k, selected: k === item.tipo, text: v })),
    );
    const txtNotas = h("textarea", { rows: 3, placeholder: "Notas, enlaces, referencias…", disabled: !editable, oninput: (e) => ((item.notas = e.target.value), marcar()) });
    txtNotas.value = item.notas || "";

    const ep = item.episodio;
    const bloqueEpisodio = ep
      ? h(
          "div",
          { class: "bloque" },
          h("h4", { text: "Episodio" }),
          h("p", { class: "meta" }, ep.fecha ? `Publicado el ${fecha(ep.fecha, false)}` : "", ep.enlace ? " · " : "", ep.enlace && /^https?:\/\//.test(ep.enlace) ? h("a", { href: ep.enlace, target: "_blank", rel: "noopener", text: "Escuchar" }) : null),
          ep.bandas?.length ? h("ul", { class: "bandas" }, ep.bandas.map((b) => h("li", { text: b }))) : h("p", { class: "meta", text: "No se detectaron bandas en la descripción." }),
        )
      : null;

    // --- redes
    const bloquesRedes = Object.entries(REDES).map(([k, cfgRed]) => {
      const red = item.redes[k];
      const yaPublicada = red.estado === "publicado";
      const bloqRed = bloqueado || yaPublicada;
      const contador = h("span", { class: "contador" });
      const vista = h("pre", { class: "vista-final" });
      const actualizar = () => {
        const t = textoFinal(red);
        const n = longitud(k, t);
        contador.textContent = `${n} / ${cfgRed.max}`;
        contador.classList.toggle("pasado", n > cfgRed.max);
        vista.textContent = t || "—";
        tarjetaRed.classList.toggle("off", !red.activa);
      };
      const txt = h("textarea", { rows: k === "x" ? 4 : 6, disabled: bloqRed, "aria-label": `Texto para ${cfgRed.nombre}`, oninput: (e) => ((red.copy = e.target.value), actualizar(), marcar()) });
      txt.value = red.copy || "";
      const tags = h("input", { type: "text", value: hashtagsATexto(red.hashtags), disabled: bloqRed, "aria-label": `Hashtags para ${cfgRed.nombre}`, placeholder: "#indie #podcast …", oninput: (e) => ((red.hashtags = textoAHashtags(e.target.value)), actualizar(), marcar()) });
      const activa = h("input", { type: "checkbox", checked: red.activa !== false, disabled: bloqRed, onchange: (e) => ((red.activa = e.target.checked), actualizar(), marcar()) });
      const tarjetaRed = h(
        "section",
        { class: `red red-${k}` },
        h(
          "header",
          {},
          h("label", { class: "toggle" }, activa, h("strong", { text: cfgRed.nombre })),
          h("span", { class: `chip r-${red.estado}`, text: ESTADOS_RED[red.estado] || red.estado }),
          h("span", { class: "hueco" }),
          contador,
        ),
        red.error ? h("p", { class: "error-red", text: red.error }) : null,
        yaPublicada
          ? h("p", { class: "meta" }, `Publicado ${fecha(red.publicado_en)}`, red.url && /^https?:\/\//.test(red.url) ? [" · ", h("a", { href: red.url, target: "_blank", rel: "noopener", text: "Ver publicación" })] : null)
          : null,
        h("label", { class: "campo" }, h("span", { text: "Texto" }), txt),
        h("label", { class: "campo" }, h("span", { text: "Hashtags" }), tags),
        h(
          "details",
          { class: "previa" },
          h("summary", {}, "Cómo quedará", h("button", { type: "button", class: "btn mini-btn", onclick: (e) => (e.preventDefault(), copiarTexto(textoFinal(red))) }, "Copiar")),
          vista,
        ),
      );
      actualizar();
      return tarjetaRed;
    });

    // --- historial
    const historial = (item.historial || []).slice().reverse();
    const bloqueHistorial = historial.length
      ? h("details", { class: "bloque historial" }, h("summary", { text: `Historial (${historial.length})` }), h("ul", {}, historial.map((x) => h("li", {}, h("span", { class: "meta", text: fecha(x.fecha) }), " ", x.evento))))
      : null;

    // --- acciones
    const estadoGuardado = h("span", { class: "guardado", text: editable ? "" : "Modo lectura" });
    async function guardar(cambios = {}, mensaje = "editar", evento = null) {
      const nuevo = { ...item, ...cambios };
      if (evento) nuevo.historial = [...(nuevo.historial || []), { fecha: ahoraISO(), evento }];
      estadoGuardado.textContent = "Guardando…";
      estadoGuardado.className = "guardado";
      botonera.querySelectorAll("button").forEach((b) => (b.disabled = true));
      try {
        await guardarItem(nuevo, `${mensaje} · ${nuevo.titulo || nuevo.id}`.slice(0, 90));
        Object.assign(item, nuevo);
        sucio = false;
        aviso("Guardado.", "ok", 2500);
        render();
        if (modal) {
          const actual = st.datos.items.find((x) => x.id === item.id);
          if (actual) editor(actual, contenedor, { modal: true });
        }
        return true;
      } catch (err) {
        aviso(err.message, "error", 10000);
        estadoGuardado.textContent = "No se pudo guardar";
        estadoGuardado.className = "guardado sucio";
        botonera.querySelectorAll("button").forEach((b) => (b.disabled = false));
        return false;
      }
    }

    const B = (texto, clase, fn, titulo) => h("button", { type: "button", class: `btn ${clase || ""}`, title: titulo, onclick: fn, text: texto });
    const botones = [];
    if (editable) {
      if (item.estado !== "publicado") botones.push(B("Guardar", "", () => guardar({}, "editar")));
      if (item.estado === "idea") botones.push(B("Pasar a borrador", "primario", () => guardar({ estado: "borrador" }, "a borrador", "Pasado a borrador")));
      if (item.estado === "borrador") botones.push(B("Aprobar", "primario", () => guardar({ estado: "aprobado" }, "aprobar", "Aprobado")));
      if (["borrador", "aprobado", "programado", "error"].includes(item.estado)) {
        botones.push(B(item.estado === "programado" ? "Cambiar hora…" : "Programar…", "", () => pedirProgramacion(item, guardar)));
        botones.push(B(item.estado === "error" ? "Reintentar…" : "Publicar ahora…", "peligro", () => pedirPublicar(item, guardar)));
      }
      if (["aprobado", "programado", "error"].includes(item.estado)) botones.push(B("Volver a borrador", "", () => guardar({ estado: "borrador", programado_para: null }, "a borrador", "Devuelto a borrador")));
      if (!["publicado", "descartado"].includes(item.estado)) botones.push(B("Descartar", "fantasma", () => guardar({ estado: "descartado", programado_para: null }, "descartar", "Descartado")));
      if (item.estado === "descartado") botones.push(B("Recuperar", "", () => guardar({ estado: item.tipo === "episodio" ? "borrador" : "idea" }, "recuperar", "Recuperado")));
      if (item.estado === "publicado") botones.push(B("Guardar notas", "", () => guardar({}, "notas")));
      if (["idea", "descartado"].includes(item.estado) && st.datos.items.some((x) => x.id === item.id)) {
        let confirmar = false;
        const bEliminar = B("Eliminar", "fantasma", async () => {
          if (!confirmar) {
            confirmar = true;
            bEliminar.textContent = "¿Seguro? Pulsa otra vez";
            return;
          }
          try {
            await borrarItem(item.id);
            aviso("Eliminado.", "ok");
            if (modal) $("#dlg-editor").close();
            render();
          } catch (err) {
            aviso(err.message, "error", 8000);
          }
        });
        botones.push(bEliminar);
      }
    }
    let cerrarSinGuardar = false;
    const bCerrar = modal
      ? B("Cerrar", "fantasma", () => {
          if (sucio && !cerrarSinGuardar) {
            cerrarSinGuardar = true;
            bCerrar.textContent = "Cerrar sin guardar";
            return;
          }
          $("#dlg-editor").close();
        })
      : null;
    const botonera = h("div", { class: "botonera" }, estadoGuardado, h("span", { class: "hueco" }), botones, bCerrar);

    const programado =
      item.programado_para && item.estado === "programado"
        ? h("p", { class: "programado" }, "Se publicará el ", h("strong", { text: fecha(item.programado_para) }))
        : null;

    contenedor.replaceChildren(
      h(
        "div",
        { class: `editor${modal ? " en-modal" : ""}` },
        h(
          "div",
          { class: "editor-cabecera" },
          h("div", { class: "fila-badges" }, badgeTipo(item.tipo), badgeEstado(item.estado), item.tipo !== "episodio" ? selTipo : null),
          inTitulo,
          programado,
        ),
        h(
          "div",
          { class: "editor-cuerpo" },
          h(
            "aside",
            { class: "col-izq" },
            marcoImg,
            miniaturas,
            editable && !bloqueado ? h("button", { type: "button", class: "btn mini-btn", onclick: () => inputArchivo.click() }, "Subir imagen…") : null,
            inputArchivo,
            bloqueEpisodio,
            h("div", { class: "bloque" }, h("h4", { text: "Notas" }), txtNotas),
            bloqueHistorial,
          ),
          h("div", { class: "col-der" }, bloquesRedes),
        ),
        botonera,
      ),
    );
  }

  async function copiarTexto(t) {
    try {
      await navigator.clipboard.writeText(t);
      aviso("Texto copiado.", "ok", 2000);
    } catch (_) {
      aviso("No se pudo copiar.", "error");
    }
  }

  function aLocalInput(iso) {
    const d = iso ? new Date(iso) : new Date(Date.now() + 3600e3);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  function pedirProgramacion(item, guardar) {
    const dlg = $("#dlg-programar");
    const input = $("#programar-fecha");
    input.value = aLocalInput(item.programado_para);
    $("#programar-quitar").hidden = !item.programado_para;
    $("#programar-quitar").onclick = () => {
      dlg.close("cancel");
      guardar({ estado: "aprobado", programado_para: null }, "quitar programación", "Programación quitada");
    };
    dlg.onclose = () => {
      if (dlg.returnValue !== "ok" || !input.value) return;
      const d = new Date(input.value);
      if (d < new Date()) return aviso("Esa hora ya ha pasado.", "error");
      guardar({ estado: "programado", programado_para: d.toISOString().replace(/\.\d{3}Z$/, "Z") }, "programar", `Programado para ${fecha(d.toISOString())}`);
    };
    dlg.returnValue = "";
    dlg.showModal();
  }

  function pedirPublicar(item, guardar) {
    const dlg = $("#dlg-publicar");
    const caja = $("#publicar-redes");
    const posibles = Object.keys(REDES).filter((k) => item.redes[k].activa !== false && item.redes[k].estado !== "publicado");
    if (!posibles.length) return aviso("No hay redes activas pendientes de publicar.", "error");
    caja.replaceChildren(
      ...posibles.map((k) => {
        const n = longitud(k, textoFinal(item.redes[k]));
        const pasado = n > REDES[k].max;
        const vacio = !(item.redes[k].copy || "").trim();
        return h(
          "label",
          { class: "check" },
          h("input", { type: "checkbox", value: k, checked: !pasado && !vacio, disabled: vacio }),
          h("span", { text: REDES[k].nombre }),
          vacio ? h("span", { class: "meta", text: " · sin texto" }) : pasado ? h("span", { class: "meta pasado", text: ` · ${n}/${REDES[k].max}, demasiado largo` }) : null,
        );
      }),
    );
    if (!item.imagen_principal) caja.append(h("p", { class: "meta pasado", text: "Sin imagen: Instagram y TikTok fallarán." }));
    dlg.onclose = async () => {
      if (dlg.returnValue !== "ok") return;
      const redes = [...caja.querySelectorAll("input:checked")].map((i) => i.value);
      if (!redes.length) return;
      const cambios = ["borrador", "error"].includes(item.estado) ? { estado: "aprobado" } : {};
      const ok = await guardar(cambios, "publicar", `Publicación pedida: ${redes.map((r) => REDES[r].nombre).join(", ")}`);
      if (!ok) return;
      try {
        await lanzarPublicacion(item, redes);
      } catch (err) {
        aviso(
          err.status === 404
            ? "No encuentro el workflow panel-publicar.yml en la rama principal, o el token no tiene permiso de Actions."
            : err.message,
          "error",
          12000,
        );
      }
    };
    dlg.returnValue = "";
    dlg.showModal();
  }

  /** Si el editor del modal muestra este item, lo repinta con los datos nuevos. */
  function refrescarModal(id) {
    const dlg = $("#dlg-editor");
    if (!dlg.open || dlg.dataset.item !== id) return;
    const it = st.datos.items.find((x) => x.id === id);
    if (it) editor(it, $("#editor-modal"), { modal: true });
  }

  function abrirEditor(id) {
    const item = id ? st.datos.items.find((x) => x.id === id) : itemNuevo();
    if (!item) return;
    editor(item, $("#editor-modal"), { modal: true });
    const dlg = $("#dlg-editor");
    dlg.dataset.item = item.id;
    if (!dlg.open) dlg.showModal();
  }

  // ------------------------------------------------------------------ vistas

  function cabeceraVista(titulo, texto, ...extra) {
    return h("div", { class: "cab-vista" }, h("div", {}, h("h2", { text: titulo }), texto ? h("p", { class: "meta", text: texto }) : null), h("span", { class: "hueco" }), ...extra);
  }

  function rejilla(items) {
    return h("div", { class: "rejilla" }, items.map(tarjeta));
  }

  function vistaSemana(g) {
    const contenedor = h("div", {});
    if (!g.semana) {
      return h(
        "div",
        {},
        cabeceraVista("Esta semana", ""),
        vacio(
          "Aún no hay episodio en el panel",
          "Cada lunes, cuando sale un episodio nuevo en Ivoox, el generador crea aquí el borrador con la imagen y los textos para X, Instagram y TikTok.",
        ),
      );
    }
    editor(g.semana, contenedor);
    const proximas = g.cola.filter((x) => x.id !== g.semana.id).slice(0, 4);
    return h(
      "div",
      {},
      cabeceraVista("Esta semana", g.semana.episodio?.fecha ? `Episodio del ${fecha(g.semana.episodio.fecha, false)}` : ""),
      h("div", { class: "panel-semana" }, contenedor),
      proximas.length ? h("div", {}, h("h3", { class: "subtitulo", text: "Próximas en la cola" }), rejilla(proximas)) : null,
    );
  }

  function vistaLista(clave, g) {
    const textos = {
      borradores: ["Borradores", "Contenido pendiente de revisar y aprobar.", "No hay borradores", "Los episodios nuevos y las ideas que pases a borrador aparecen aquí."],
      ideas: ["Ideas", "Contenido viral y propuestas sobre bandas y artistas independientes.", "Todavía no hay ideas", "Apunta aquí ideas de contenido: un aniversario de un disco, un directo, una recomendación… Luego pásalas a borrador."],
      cola: ["Cola", "Aprobado y programado, por orden de salida.", "La cola está vacía", "Cuando apruebes o programes algo, aparecerá aquí."],
      publicado: ["Publicado", "Histórico de lo que ya ha salido.", "Aún no se ha publicado nada desde el panel", ""],
    }[clave];
    const items = g[clave];
    const extra = clave === "ideas" && puedeEditar() ? [h("button", { class: "btn primario", onclick: () => abrirEditor(null), text: "+ Nueva idea" })] : [];
    const partes = [cabeceraVista(textos[0], textos[1], ...extra)];
    if (clave === "cola" && items.length) {
      partes.push(
        h(
          "div",
          { class: "lista-cola" },
          items.map((it) =>
            h(
              "div",
              { class: "fila-cola", tabindex: "0", role: "button", onclick: () => abrirEditor(it.id), onkeydown: (e) => e.key === "Enter" && abrirEditor(it.id) },
              h("div", { class: "cola-fecha" }, it.programado_para ? fecha(it.programado_para) : "Sin hora"),
              h("div", { class: "cola-img" }, it.imagen_principal ? h("img", { src: urlImagen(it.imagen_principal), alt: "" }) : null),
              h("div", { class: "cola-txt" }, h("strong", { text: it.titulo || "Sin título" }), h("div", { class: "fila-badges" }, badgeTipo(it.tipo), badgeEstado(it.estado))),
              chipsRedes(it),
            ),
          ),
        ),
      );
    } else {
      partes.push(items.length ? rejilla(items) : vacio(textos[2], textos[3]));
    }
    if (clave === "publicado" && g.descartado.length) {
      partes.push(h("details", { class: "descartados" }, h("summary", { text: `Descartados (${g.descartado.length})` }), rejilla(g.descartado)));
    }
    return h("div", {}, partes);
  }

  function render() {
    const g = grupos();
    for (const [k, n] of Object.entries({ borradores: g.borradores.length, ideas: g.ideas.length, cola: g.cola.length, publicado: g.publicado.length })) {
      const el = $(`[data-cuenta="${k}"]`);
      if (el) el.textContent = n ? String(n) : "";
    }
    document.querySelectorAll("#pestanas button").forEach((b) => b.classList.toggle("activa", b.dataset.vista === st.vista));
    $("#btn-nuevo").hidden = !puedeEditar();

    const vista = $("#vista");
    const banda = [];
    if (modo() === "demo") banda.push(h("div", { class: "banda demo" }, "Modo demo: datos de ejemplo guardados solo en este navegador. ", h("a", { href: "?demo=1&reset=1", text: "Reiniciar demo" }), " · ", h("a", { href: "./", text: "Salir de la demo" })));
    else if (modo() === "lectura") banda.push(h("div", { class: "banda" }, "Modo lectura. Para editar y publicar, añade tu token de GitHub en ", h("button", { class: "enlace", onclick: abrirAjustes, text: "Ajustes" }), ". ", h("a", { href: "?demo=1", text: "Ver la demo" })));
    if (st.sinDatos) banda.push(h("div", { class: "banda" }, `Aún no hay datos en la rama "${cfg.rama}". Se crearán con el primer borrador del lunes o al guardar la primera idea.`));

    // No repintar "Esta semana" si el usuario tiene el editor del modal abierto: no hace falta
    let contenido;
    if (!st.cargado) contenido = h("p", { class: "cargando", text: "Cargando…" });
    else if (st.vista === "semana") contenido = vistaSemana(g);
    else contenido = vistaLista(st.vista, g);
    vista.replaceChildren(...banda, contenido);
  }

  // ------------------------------------------------------------------ ajustes y arranque

  function abrirAjustes() {
    $("#cfg-token").value = cfg.token;
    $("#cfg-repo").value = cfg.repo;
    $("#cfg-rama").value = cfg.rama;
    const dlg = $("#dlg-ajustes");
    dlg.returnValue = "";
    dlg.showModal();
  }

  async function recargar() {
    try {
      await cargarDatos();
    } catch (e) {
      st.cargado = true;
      aviso(e.status === 401 ? "El token no es válido o ha caducado. Revísalo en Ajustes." : e.message, "error", 10000);
    }
    render();
  }

  function iniciar() {
    $("#pestanas").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-vista]");
      if (!b) return;
      st.vista = b.dataset.vista;
      history.replaceState(null, "", `${location.search}#${st.vista}`);
      render();
    });
    $("#btn-nuevo").addEventListener("click", () => abrirEditor(null));
    $("#btn-recargar").addEventListener("click", async () => {
      await recargar();
      aviso("Actualizado.", "ok", 1500);
    });
    $("#btn-ajustes").addEventListener("click", abrirAjustes);
    $("#cfg-borrar").addEventListener("click", () => {
      $("#cfg-token").value = "";
    });
    $("#dlg-ajustes").addEventListener("close", async () => {
      if ($("#dlg-ajustes").returnValue !== "ok") return;
      cfg.token = $("#cfg-token").value.trim();
      cfg.repo = $("#cfg-repo").value.trim() || "MrChorusman/Auto-AAH-RRSS";
      cfg.rama = $("#cfg-rama").value.trim() || "panel-datos";
      cfg.token ? localStorage.setItem("aah-token", cfg.token) : localStorage.removeItem("aah-token");
      localStorage.setItem("aah-repo", cfg.repo);
      localStorage.setItem("aah-rama", cfg.rama);
      await recargar();
      if (modo() === "github") aviso("Conectado a GitHub.", "ok");
    });
    $("#dlg-editor").addEventListener("close", () => $("#editor-modal").replaceChildren());
    if (!["semana", "borradores", "ideas", "cola", "publicado"].includes(st.vista)) st.vista = "semana";
    render();
    recargar();
  }

  iniciar();
})();
