/* ==========================================================================
   Certus — capa visual
   --------------------------------------------------------------------------
   Este archivo NO contiene lógica criptográfica ni código Python nuevo.
   Carga script.py y cripto.py tal cual en el navegador (con Pyodide) y llama
   a sus funciones: registro(), autenticacion(), guardar_credencial() y
   consultar_credenciales().

   Como esas funciones piden los datos con input() y getpass(), aquí se
   sustituyen por una "cola" que entrega lo escrito en los formularios. Lo que
   Python imprime con print() se recoge y se muestra en pantalla y en la consola.

   El segundo factor usa dos_factores.py: enviar_codigo() genera el código y
   comprobar_codigo() lo verifica. La interfaz solo lee el código que Python
   imprime en la línea [MOVIL SIMULADO] y lo dibuja en un móvil de mentira.
   ========================================================================== */

(() => {
  "use strict";

  const ARCHIVOS_PYTHON = ["cripto.py", "dos_factores.py", "script.py"];
  const CARPETA_PYTHON = "../";               // los .py están en la carpeta del proyecto, un nivel por encima
  const CARPETA_DATOS = "/datos";             // aquí vive usuarios.json (persistente en el navegador)
  const ARCHIVO_USUARIOS = CARPETA_DATOS + "/usuarios.json";

  let py = null;          // intérprete de Python (Pyodide)
  let script = null;      // el módulo script.py importado
  let dosFactores = null; // el módulo dos_factores.py importado
  let sesion = null;      // tupla devuelta por autenticacion()
  let pendiente = null;   // tupla de autenticacion() a la espera del segundo factor
  let colaEntradas = [];  // respuestas para input() / getpass()
  let salida = [];        // líneas impresas por Python en la llamada actual

  const $ = (id) => document.getElementById(id);

  // ---------------------------------------------------------------- utilidades
  const esperarPintado = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 40)));
  const hora = () => new Date().toLocaleTimeString("es-ES", { hour12: false });

  function mostrar(vista) {
    $("vista-acceso").hidden = vista !== "acceso";
    $("vista-boveda").hidden = vista !== "boveda";
    $("consola").hidden = false;
  }

  function aviso(id, texto, tipo) {
    const el = $(id);
    if (!texto) { el.hidden = true; return; }
    el.textContent = texto;
    el.className = "aviso" + (tipo ? " aviso--" + tipo : "");
    el.hidden = false;
  }

  let tostadaTimer;
  function tostada(texto) {
    const el = $("tostada");
    el.textContent = texto;
    el.classList.add("visible");
    clearTimeout(tostadaTimer);
    tostadaTimer = setTimeout(() => el.classList.remove("visible"), 2200);
  }

  function ocupado(boton, si) {
    if (si) {
      boton.dataset.texto = boton.innerHTML;
      boton.innerHTML = '<span class="giro" aria-hidden="true"></span> Procesando…';
      boton.disabled = true;
    } else if (boton.dataset.texto) {
      boton.innerHTML = boton.dataset.texto;
      boton.disabled = false;
    }
  }

  // ---------------------------------------------------------------- consola
  function claseLinea(l) {
    if (/RECHAZADA|incorrect|Error|no puede|ya existente|No hay|FALLID|caducado|denegado/i.test(l)) return "mal";
    if (/correct|exito|guardada|verificad|generada|Verificacion realizada/i.test(l)) return "ok";
    return "";
  }

  function consola(linea, clase) {
    const pre = $("consola-lineas");
    const fila = document.createElement("div");
    const t = document.createElement("span");
    t.className = "t";
    t.textContent = hora() + "  ";
    const txt = document.createElement("span");
    txt.className = clase ?? claseLinea(linea);
    // La contraseña descifrada nunca se escribe en el registro
    txt.textContent = /^Contraseña: /.test(linea) ? "Contraseña: ••••••••" : linea;
    fila.append(t, txt);
    pre.append(fila);
    pre.scrollTop = pre.scrollHeight;
    actualizarContador();
    // Si la consola está cerrada, el botón da un pequeño salto para avisar de que hay líneas nuevas
    const caja = $("consola");
    if (!caja.classList.contains("abierta")) {
      caja.classList.remove("nueva");
      void caja.offsetWidth;
      caja.classList.add("nueva");
    }
  }

  function actualizarContador() {
    $("consola-contador").textContent = $("consola-lineas").childElementCount;
  }

  // ---------------------------------------------------------------- puente con Python
  // Las llamadas a Python se ejecutan de una en una para que no se mezclen sus entradas y salidas
  let turno = Promise.resolve();
  function llamar(nombre, entradas, ...args) {
    return llamarEn("script", nombre, entradas, ...args);
  }
  function llamarEn(modulo, nombre, entradas, ...args) {
    const ejecucion = turno.then(() => ejecutar(modulo, nombre, entradas, args));
    turno = ejecucion.catch(() => {});
    return ejecucion;
  }

  /** Ejecuta una función de un módulo Python dándole las respuestas que pedirá con input()/getpass(). */
  async function ejecutar(modulo, nombre, entradas, args) {
    consola(`>>> ${modulo}.${nombre}()`, "cmd");
    await esperarPintado();
    colaEntradas = [...entradas];
    salida = [];
    try {
      const resultado = (modulo === "script" ? script : dosFactores)[nombre](...args);
      return { resultado, lineas: salida.filter((l) => l.trim() !== "") };
    } catch (e) {
      const msg = String(e.message || e).trim().split("\n").pop();
      consola("Excepción en Python: " + msg, "mal");
      return { resultado: null, lineas: ["Error inesperado en Python: " + msg], error: true };
    } finally {
      colaEntradas = [];
    }
  }

  const guardarEnDisco = () => new Promise((r) => py.FS.syncfs(false, () => r()));

  // ---------------------------------------------------------------- arranque
  async function arrancar() {
    if (location.protocol === "file:") {
      throw new Error("FILE");
    }
    const paso = (texto, pct) => { $("carga-paso").textContent = texto; $("carga-barra").style.width = pct + "%"; };

    paso("Arrancando Python en el navegador…", 10);
    py = await loadPyodide();

    paso("Instalando pycryptodome…", 50);
    await py.loadPackage("pycryptodome");

    paso("Cargando script.py y cripto.py…", 75);
    for (const archivo of ARCHIVOS_PYTHON) {
      const resp = await fetch(CARPETA_PYTHON + archivo, { cache: "no-store" });
      if (!resp.ok) throw new Error("No se encontró " + archivo);
      py.FS.writeFile("/home/pyodide/" + archivo, await resp.text());
    }

    // Carpeta persistente: usuarios.json se conserva al recargar la página
    py.FS.mkdirTree(CARPETA_DATOS);
    py.FS.mount(py.FS.filesystems.IDBFS, {}, CARPETA_DATOS);
    await new Promise((r) => py.FS.syncfs(true, () => r()));
    py.pyimport("os").chdir(CARPETA_DATOS); // PATH = "./usuarios.json" apunta aquí

    // input() y getpass() leen de la cola; print() se recoge línea a línea
    const siguiente = () => (colaEntradas.length ? colaEntradas.shift() : "");
    py.pyimport("builtins").input = siguiente;
    py.pyimport("getpass").getpass = siguiente;
    py.setStdout({ batched: (l) => { salida.push(l); if (l.trim()) consola(l); } });
    py.setStderr({ batched: (l) => consola(l, "mal") });

    paso("Importando la aplicación…", 92);
    script = py.pyimport("script");
    dosFactores = py.pyimport("dos_factores");

    paso("Listo", 100);
    consola(`Python ${py.runPython("import sys; sys.version.split()[0]")} · pycryptodome ${py.pyimport("Crypto").__version__} · script.py, cripto.py y dos_factores.py cargados`, "ok");
  }

  // ---------------------------------------------------------------- acceso
  function cambiarPestana(cual) {
    const entrar = cual === "entrar";
    $("tab-entrar").setAttribute("aria-selected", entrar);
    $("tab-registro").setAttribute("aria-selected", !entrar);
    $("form-entrar").hidden = !entrar;
    $("form-registro").hidden = entrar;
    aviso("aviso-entrar"); aviso("aviso-registro");
    (entrar ? $("entrar-usuario") : $("registro-usuario")).focus();
  }

  // Indicador visual de los mismos requisitos que comprueba registro() en Python
  function comprobarRequisitos() {
    const p = $("registro-password").value;
    const reglas = {
      largo: p.length >= 8,
      mayus: /[A-Z]/.test(p),
      minus: /[a-z]/.test(p),
      numero: /[0-9]/.test(p),
      simbolo: /[!"#$%&'()*+,\-./:;<=>?@[\\\]^_`{|}~]/.test(p),
    };
    document.querySelectorAll("#requisitos li").forEach((li) => li.classList.toggle("cumple", reglas[li.dataset.req]));
  }

  async function alRegistrar(ev) {
    ev.preventDefault();
    const boton = ev.submitter || ev.target.querySelector("button[type=submit]");
    const usuario = $("registro-usuario").value;
    const password = $("registro-password").value;
    ocupado(boton, true);
    const { resultado, lineas } = await llamar("registro", [usuario, password]);
    ocupado(boton, false);
    if (resultado === true) {
      await guardarEnDisco();
      $("form-registro").reset(); comprobarRequisitos();
      cambiarPestana("entrar");
      $("entrar-usuario").value = usuario;
      $("entrar-password").focus();
      aviso("aviso-entrar", lineas.join(" ") + ". Ya puedes entrar.", "ok");
    } else {
      aviso("aviso-registro", lineas.join(" ") || "No se pudo crear la cuenta.", "error");
    }
  }

  async function alEntrar(ev) {
    ev.preventDefault();
    const boton = ev.submitter || ev.target.querySelector("button[type=submit]");
    const usuario = $("entrar-usuario").value;
    const password = $("entrar-password").value;
    ocupado(boton, true);
    const { resultado, lineas } = await llamar("autenticacion", [usuario, password]);
    ocupado(boton, false);
    const ok = resultado && resultado.get(0) === true;
    if (!ok) {
      if (resultado && resultado.destroy) resultado.destroy();
      aviso("aviso-entrar", lineas.join(" ") || "No se pudo iniciar sesión.", "error");
      return;
    }
    // Contraseña correcta: la bóveda NO se abre hasta superar el segundo factor
    pendiente = resultado; // (ok, usuario, password, clave_boveda, privada_pem, publica_pem)
    $("form-entrar").reset();
    aviso("aviso-entrar");
    await iniciarSegundoFactor(pendiente.get(1));
  }

  async function abrirBoveda() {
    $("chip-nombre").textContent = sesion.get(1);
    $("chip-inicial").textContent = sesion.get(1).charAt(0).toUpperCase();
    mostrar("boveda");
    $("cred-servicio").focus();
    await refrescarBoveda();
  }

  // ---------------------------------------------------------------- segundo factor
  let cuentaAtras = null;

  async function iniciarSegundoFactor(usuario) {
    const { lineas } = await llamarEn("dos_factores", "enviar_codigo", [], usuario);
    // Python imprime: "[MOVIL SIMULADO] Certus: tu codigo de acceso es 123456"
    const linea = lineas.find((l) => l.startsWith("[MOVIL SIMULADO]")) || "";
    const codigo = (linea.match(/(\d{6})\s*$/) || [])[1];
    if (!codigo) {
      cancelarSegundoFactor();
      aviso("aviso-entrar", "No se pudo generar el código de verificación.", "error");
      return;
    }
    $("codigo-usuario").textContent = usuario;
    $("codigo-input").value = "";
    aviso("aviso-codigo");
    pasoCodigo(true);
    mostrarMovil(codigo);
    arrancarCuentaAtras(Number(dosFactores.VALIDEZ_SEGUNDOS) || 300);
    $("codigo-input").focus({ preventScroll: true });
    // En pantallas estrechas el móvil flota encima: se sube la tarjeta para que no tape el campo
    $("form-codigo").closest(".tarjeta-acceso").scrollIntoView({ block: innerWidth <= 960 ? "start" : "center", behavior: "smooth" });
  }

  async function alVerificarCodigo(ev) {
    ev.preventDefault();
    const boton = ev.submitter || ev.target.querySelector("button[type=submit]");
    const usuario = pendiente.get(1);
    const codigo = $("codigo-input").value.trim();
    if (!codigo) { aviso("aviso-codigo", "Escribe el código que ha llegado al móvil.", "error"); return; }
    ocupado(boton, true);
    const { resultado, lineas } = await llamarEn("dos_factores", "comprobar_codigo", [], usuario, codigo);
    ocupado(boton, false);

    if (resultado === true) {
      sesion = pendiente; pendiente = null;
      terminarSegundoFactor();
      tostada("Verificación en dos pasos superada");
      await abrirBoveda();
      return;
    }
    const sigue = (await llamarEn("dos_factores", "hay_codigo_pendiente", [], usuario)).resultado === true;
    if (sigue) {
      aviso("aviso-codigo", lineas.join(" "), "error");
      $("codigo-input").select();
    } else {
      // Caducado o sin intentos: se descarta la sesión y hay que volver a poner la contraseña
      cancelarSegundoFactor();
      aviso("aviso-entrar", lineas.join(". ") + ". Acceso denegado.", "error");
    }
  }

  function arrancarCuentaAtras(segundos) {
    clearInterval(cuentaAtras);
    const fin = Date.now() + segundos * 1000;
    const pintar = () => {
      const quedan = Math.max(0, Math.round((fin - Date.now()) / 1000));
      const el = $("codigo-caduca");
      el.textContent = quedan > 0
        ? `Caduca en ${Math.floor(quedan / 60)}:${String(quedan % 60).padStart(2, "0")} · ${dosFactores.MAX_INTENTOS} intentos como máximo`
        : "El código ha caducado. Vuelve a iniciar sesión.";
      el.classList.toggle("urgente", quedan <= 30);
      if (!quedan) clearInterval(cuentaAtras);
    };
    pintar();
    cuentaAtras = setInterval(pintar, 1000);
  }

  function pasoCodigo(activo) {
    $("form-codigo").hidden = !activo;
    $("form-entrar").hidden = activo;
    document.querySelector(".pestanas").hidden = activo;
  }

  /** Sale del segundo factor sin abrir la bóveda (botón Volver, caducado o sin intentos). */
  function cancelarSegundoFactor() {
    if (pendiente) { pendiente.destroy(); pendiente = null; }
    terminarSegundoFactor();
    cambiarPestana("entrar");
  }

  function terminarSegundoFactor() {
    clearInterval(cuentaAtras);
    pasoCodigo(false);
    $("form-codigo").reset();
    ocultarMovil();
  }

  // ---------------------------------------------------------------- móvil simulado
  function mostrarMovil(codigo) {
    const movil = $("movil");
    const ahora = new Date();
    const hhmm = ahora.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
    $("movil-hora").textContent = hhmm;
    $("movil-hora-mini").textContent = hhmm;
    const fecha = ahora.toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long" });
    $("movil-fecha").textContent = fecha.charAt(0).toUpperCase() + fecha.slice(1);
    $("movil-codigo").textContent = codigo.slice(0, 3) + " " + codigo.slice(3);
    $("movil-notificacion").dataset.codigo = codigo;
    movil.classList.remove("saliendo", "vibra");
    movil.hidden = false;
    document.body.classList.add("con-movil");
    // Vibra cuando "llega" la notificación (a la vez que su animación de entrada)
    setTimeout(() => { if (!movil.hidden) movil.classList.add("vibra"); }, 900);
  }

  function ocultarMovil() {
    const movil = $("movil");
    document.body.classList.remove("con-movil");
    if (movil.hidden) return;
    movil.classList.add("saliendo");
    setTimeout(() => { movil.hidden = true; movil.classList.remove("saliendo", "vibra"); }, 680);
  }

  // Tocar la notificación rellena el código, como el autocompletado de SMS del móvil
  function rellenarDesdeNotificacion() {
    const codigo = $("movil-notificacion").dataset.codigo;
    if (!codigo || $("form-codigo").hidden) return;
    $("codigo-input").value = codigo;
    $("codigo-input").focus();
  }

  function cerrarSesion() {
    if (sesion) { sesion.destroy(); sesion = null; }
    $("rejilla").replaceChildren();
    $("form-credencial").reset();
    aviso("aviso-credencial");
    consola("Sesión cerrada: claves eliminadas de memoria", "");
    mostrar("acceso");
    cambiarPestana("entrar");
  }

  // ---------------------------------------------------------------- bóveda
  async function alGuardarCredencial(ev) {
    ev.preventDefault();
    const boton = ev.submitter || ev.target.querySelector("button[type=submit]");
    const servicio = $("cred-servicio").value;
    const usuarioServicio = $("cred-usuario").value;
    const passwordServicio = $("cred-password").value;
    ocupado(boton, true);
    const { lineas } = await llamar(
      "guardar_credencial",
      [servicio, usuarioServicio, passwordServicio],
      sesion.get(1), sesion.get(2), sesion.get(3), sesion.get(4)
    );
    ocupado(boton, false);
    const guardada = lineas.some((l) => /guardada/i.test(l));
    if (guardada) {
      await guardarEnDisco();
      $("form-credencial").reset();
      aviso("aviso-credencial");
      tostada("Credencial cifrada, firmada y guardada");
      $("cred-servicio").focus();
      await refrescarBoveda();
    } else {
      aviso("aviso-credencial", lineas.filter((l) => !l.startsWith("[")).join(" ") || "No se pudo guardar.", "error");
    }
  }

  /** Interpreta lo que imprime consultar_credenciales() y lo convierte en tarjetas. */
  function interpretarConsulta(lineas) {
    const items = [];
    let actual = null;
    for (const l of lineas) {
      const cab = l.match(/^--- (.*) ---$/);
      if (cab) { actual = { servicio: cab[1], estado: "ok", firma: false, gcm: false }; items.push(actual); continue; }
      if (!actual) continue;
      if (/^Verificacion realizada/.test(l)) actual.firma = true;
      else if (/^\[AES-256-GCM\] tag verificado/.test(l)) actual.gcm = true;
      else if (/^RECHAZADA/.test(l)) { actual.estado = "rechazada"; actual.motivo = l.replace(/^RECHAZADA:\s*/, ""); }
      else if (l.startsWith("Usuario: ")) actual.usuario = l.slice(9);
      else if (l.startsWith("Contraseña: ")) actual.password = l.slice(12);
    }
    return items;
  }

  async function refrescarBoveda() {
    const { lineas } = await llamar("consultar_credenciales", [], sesion.get(1), sesion.get(3), sesion.get(5));
    const items = interpretarConsulta(lineas);
    const rejilla = $("rejilla");
    rejilla.replaceChildren(...items.map(tarjeta));
    $("vacio").hidden = items.length > 0;
    const rechazadas = items.filter((i) => i.estado === "rechazada").length;
    $("contador").textContent = `${items.length} ${items.length === 1 ? "credencial" : "credenciales"}` + (rechazadas ? ` · ${rechazadas} rechazada${rechazadas > 1 ? "s" : ""}` : "");
  }

  const ICONO = {
    copiar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>',
    ver: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>',
    ocultar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18M10.6 5.1A10.7 10.7 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.1 3.9M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a9.8 9.8 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    alerta: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20L12 3Z"/><path d="M12 10v4M12 17h.01"/></svg>',
  };

  function elemento(etiqueta, clase, texto) {
    const el = document.createElement(etiqueta);
    if (clase) el.className = clase;
    if (texto != null) el.textContent = texto;
    return el;
  }

  function botonIcono(icono, etiqueta, accion) {
    const b = elemento("button", "icono-boton");
    b.type = "button";
    b.innerHTML = icono;
    b.setAttribute("aria-label", etiqueta);
    b.title = etiqueta;
    b.addEventListener("click", accion);
    return b;
  }

  async function copiar(texto, que) {
    try { await navigator.clipboard.writeText(texto); tostada(que + " copiado"); }
    catch { tostada("No se pudo copiar"); }
  }

  function tarjeta(item) {
    const art = elemento("article", "credencial" + (item.estado === "rechazada" ? " credencial--rechazada" : ""));
    const cabeza = elemento("div", "credencial__cabeza");
    cabeza.append(elemento("span", "credencial__inicial", item.servicio.trim().charAt(0) || "?"), elemento("h3", "credencial__nombre", item.servicio));
    art.append(cabeza);

    if (item.estado === "rechazada") {
      const motivo = elemento("p", "credencial__motivo");
      motivo.innerHTML = ICONO.alerta;
      motivo.append(elemento("span", null, "Bloqueada: " + item.motivo + ". No se ha descifrado."));
      art.append(motivo);
      return art;
    }

    // Usuario
    const datoU = elemento("div", "credencial__dato");
    const u = elemento("div");
    u.append(elemento("small", null, "Usuario"), elemento("span", "credencial__valor", item.usuario || "—"));
    const bu = elemento("div", "credencial__botones");
    bu.append(botonIcono(ICONO.copiar, "Copiar usuario", () => copiar(item.usuario || "", "Usuario")));
    datoU.append(u, bu);

    // Contraseña (oculta por defecto)
    const datoP = elemento("div", "credencial__dato");
    const p = elemento("div");
    const valor = elemento("span", "credencial__valor", "••••••••••");
    p.append(elemento("small", null, "Contraseña"), valor);
    const bp = elemento("div", "credencial__botones");
    let visible = false;
    const ojo = botonIcono(ICONO.ver, "Mostrar contraseña", () => {
      visible = !visible;
      valor.textContent = visible ? item.password : "••••••••••";
      ojo.innerHTML = visible ? ICONO.ocultar : ICONO.ver;
      ojo.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
    });
    bp.append(ojo, botonIcono(ICONO.copiar, "Copiar contraseña", () => copiar(item.password || "", "Contraseña")));
    datoP.append(p, bp);

    const sellos = elemento("div", "sellos");
    if (item.firma) { const s = elemento("span", "sello"); s.innerHTML = ICONO.check; s.append("Firma ECDSA verificada"); sellos.append(s); }
    if (item.gcm) { const s = elemento("span", "sello"); s.innerHTML = ICONO.check; s.append("AES-256-GCM íntegro"); sellos.append(s); }

    art.append(datoU, datoP, sellos);
    return art;
  }

  // ---------------------------------------------------------------- usuarios.json
  function leerUsuariosJson() {
    try { return py.FS.readFile(ARCHIVO_USUARIOS, { encoding: "utf8" }); }
    catch { return null; }
  }

  function abrirInspector() {
    const contenido = leerUsuariosJson();
    $("inspector-texto").value = contenido ?? "// Todavía no existe: se crea al registrar el primer usuario.";
    aviso("aviso-inspector");
    $("inspector").hidden = false;
    $("inspector-texto").focus();
  }

  async function guardarInspector() {
    const texto = $("inspector-texto").value;
    try { JSON.parse(texto); }
    catch { aviso("aviso-inspector", "El JSON no es válido: revisa comas y comillas.", "error"); return; }
    py.FS.writeFile(ARCHIVO_USUARIOS, texto);
    await guardarEnDisco();
    $("inspector").hidden = true;
    consola("usuarios.json modificado manualmente desde el inspector", "cmd");
    tostada("usuarios.json actualizado");
    if (sesion) await refrescarBoveda();
  }

  function descargarUsuariosJson() {
    const contenido = leerUsuariosJson();
    if (contenido == null) { tostada("Aún no hay usuarios.json"); return; }
    const url = URL.createObjectURL(new Blob([contenido], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "usuarios.json" });
    a.click();
    URL.revokeObjectURL(url);
  }

  // ---------------------------------------------------------------- eventos
  function conectarEventos() {
    $("tab-entrar").addEventListener("click", () => cambiarPestana("entrar"));
    $("tab-registro").addEventListener("click", () => cambiarPestana("registro"));
    $("form-entrar").addEventListener("submit", alEntrar);
    $("form-registro").addEventListener("submit", alRegistrar);
    $("form-credencial").addEventListener("submit", alGuardarCredencial);
    $("form-codigo").addEventListener("submit", alVerificarCodigo);
    $("btn-codigo-volver").addEventListener("click", cancelarSegundoFactor);
    $("movil-notificacion").addEventListener("click", rellenarDesdeNotificacion);
    $("codigo-input").addEventListener("input", (e) => { e.target.value = e.target.value.replace(/\D/g, "").slice(0, 6); });
    $("registro-password").addEventListener("input", comprobarRequisitos);
    $("btn-salir").addEventListener("click", cerrarSesion);

    document.querySelectorAll("[data-ojo]").forEach((b) => {
      const input = $(b.dataset.ojo);
      b.innerHTML = ICONO.ver;
      b.addEventListener("click", () => {
        const mostrarTexto = input.type === "password";
        input.type = mostrarTexto ? "text" : "password";
        b.innerHTML = mostrarTexto ? ICONO.ocultar : ICONO.ver;
        b.setAttribute("aria-label", mostrarTexto ? "Ocultar contraseña" : "Mostrar contraseña");
      });
    });

    $("consola-cabeza").addEventListener("click", () => {
      const abierta = $("consola").classList.toggle("abierta");
      $("consola-cabeza").setAttribute("aria-expanded", abierta);
      $("consola-accion").textContent = abierta ? "Ocultar" : "Ver registro";
    });
    $("btn-limpiar").addEventListener("click", () => { $("consola-lineas").replaceChildren(); actualizarContador(); });
    $("btn-inspector").addEventListener("click", abrirInspector);
    $("btn-descargar").addEventListener("click", descargarUsuariosJson);
    $("inspector-cerrar").addEventListener("click", () => ($("inspector").hidden = true));
    $("inspector-guardar").addEventListener("click", guardarInspector);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("inspector").hidden) $("inspector").hidden = true; });
  }

  // ---------------------------------------------------------------- inicio
  conectarEventos();
  arrancar()
    .then(() => {
      $("carga").classList.add("oculta");
      mostrar("acceso");
      $("entrar-usuario").focus();
    })
    .catch((e) => {
      $("carga-paso").hidden = true;
      $("carga-barra").parentElement.hidden = true;
      const caja = $("carga-error");
      caja.hidden = false;
      if (e.message === "FILE") {
        caja.innerHTML =
          "<strong>Abre Certus con <code>Abrir Certus.bat</code>.</strong><br>El navegador no deja leer <code>script.py</code> abriendo este HTML con doble clic. " +
          "En la carpeta <code>criptografia</code>, haz doble clic en <code>Abrir Certus.bat</code>: arranca el servidor local y abre la interfaz.<br><br>" +
          "También puedes ejecutar <code>python -m http.server 8000</code> en esa carpeta y abrir <code>http://localhost:8000/interfaz/interfaz.html</code>";
      } else {
        caja.textContent = "No se pudo arrancar Certus: " + (e.message || e) + ". Comprueba tu conexión a internet (Pyodide se descarga la primera vez).";
      }
    });
})();
