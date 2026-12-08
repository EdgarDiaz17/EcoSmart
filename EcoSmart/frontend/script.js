// ==========================================================
// EcoSmart - Lógica de la página
// Se comunica con la API de Flask usando fetch():
//   POST /api/predecir  -> predicción del consumo
//   GET  /api/metricas  -> métricas reales e información del modelo
//   GET  /api/pruebas   -> resultado de la última ejecución de pruebas.py
// El historial de predicciones se guarda en el navegador (localStorage).
// ==========================================================

// Nombres de las variables que espera la API (mismos que en predecir.py).
const VARIABLES_FORMULARIO = [
    "hora",
    "dia_semana",
    "temperatura_cocina",
    "humedad_cocina",
    "temperatura_sala",
    "humedad_sala",
    "temperatura_exterior",
    "humedad_exterior",
    "velocidad_viento",
];

// Nombres legibles de cada variable (para la ventana de detalle del historial).
const ETIQUETAS_VARIABLES = {
    hora: "Hora del día",
    dia_semana: "Día de la semana",
    temperatura_cocina: "Temperatura cocina (°C)",
    humedad_cocina: "Humedad cocina (%)",
    temperatura_sala: "Temperatura sala (°C)",
    humedad_sala: "Humedad sala (%)",
    temperatura_exterior: "Temperatura exterior (°C)",
    humedad_exterior: "Humedad exterior (%)",
    velocidad_viento: "Velocidad del viento (m/s)",
};

const DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

// Ejemplos para llenar el formulario rápidamente.
const EJEMPLOS = {
    // Valores cercanos al promedio del dataset (miércoles 18:00).
    normal: {
        hora: 18,
        dia_semana: 2,
        temperatura_cocina: 21.7,
        humedad_cocina: 40.3,
        temperatura_sala: 20.3,
        humedad_sala: 40.4,
        temperatura_exterior: 7.4,
        humedad_exterior: 79.8,
        velocidad_viento: 4.0,
    },
    // Día caluroso y húmedo (sábado 14:00).
    calor: {
        hora: 14,
        dia_semana: 5,
        temperatura_cocina: 26.0,
        humedad_cocina: 60.0,
        temperatura_sala: 28.0,
        humedad_sala: 55.0,
        temperatura_exterior: 26.0,
        humedad_exterior: 95.0,
        velocidad_viento: 2.0,
    },
};

const NOMBRES_NIVEL = {
    bajo: "✔ Bajo",
    moderado: "▲ Moderado",
    alto: "⚠ Alto",
};

const COLORES_NIVEL = {
    bajo: "#0aac23",
    moderado: "#fbb315",
    alto: "#dc3c3d",
};

// Historial: clave en localStorage y número máximo de registros guardados.
const CLAVE_HISTORIAL = "ecosmart_historial";
const MAXIMO_REGISTROS = 30;

// Referencias a elementos de la página.
const formulario = document.getElementById("formulario-prediccion");
const botonPredecir = document.getElementById("boton-predecir");
const mensajeError = document.getElementById("mensaje-error");
const dialogoDetalle = document.getElementById("dialogo-detalle");

// Aquí guardamos la gráfica de Chart.js para poder actualizarla.
let graficaDia = null;

// Estado del historial.
let historial = leerHistorialGuardado();
let graficasMiniatura = [];   // gráficas pequeñas de cada registro
let graficaDetalle = null;    // gráfica grande de la ventana de detalle
let registroAbierto = null;   // registro que se está viendo en la ventana de detalle


// ---------- Utilidades ----------

function formatearNumero(numero, decimales) {
    return Number(numero).toLocaleString("es-MX", {
        minimumFractionDigits: decimales,
        maximumFractionDigits: decimales,
    });
}

function obtenerCampo(nombre) {
    return formulario.elements[nombre];
}

// Crea un elemento HTML con una clase y un texto.
// Usamos textContent (no innerHTML) para que ningún texto se interprete como HTML.
function crearElemento(etiqueta, clase, texto) {
    const elemento = document.createElement(etiqueta);
    if (clase) {
        elemento.className = clase;
    }
    if (texto !== undefined) {
        elemento.textContent = texto;
    }
    return elemento;
}

// Devuelve "—" si el valor no existe (por ejemplo, un campo vacío en un envío con errores).
function valorOGuion(valor) {
    if (valor === null || valor === undefined || Number.isNaN(valor)) {
        return "—";
    }
    return String(valor);
}

function nombreDelDia(valor) {
    return DIAS_SEMANA[valor] || valorOGuion(valor);
}


// ---------- Formulario ----------

function llenarFormulario(valores) {
    for (const nombre of VARIABLES_FORMULARIO) {
        const valor = valores[nombre];
        obtenerCampo(nombre).value = (valor === null || valor === undefined) ? "" : valor;
    }
}

function leerFormulario() {
    const datos = {};
    for (const nombre of VARIABLES_FORMULARIO) {
        const texto = obtenerCampo(nombre).value.trim();
        // Si el campo está vacío enviamos null; la API responderá con un error claro.
        if (texto === "") {
            datos[nombre] = null;
        } else {
            datos[nombre] = Number(texto);
        }
    }
    return datos;
}

function limpiarErrores() {
    mensajeError.hidden = true;
    mensajeError.innerHTML = "";
    for (const nombre of VARIABLES_FORMULARIO) {
        obtenerCampo(nombre).classList.remove("campo-invalido");
    }
}

function mostrarErrores(titulo, detalles) {
    let html = `<strong>${titulo}</strong>`;
    if (detalles.length > 0) {
        html += "<ul>";
        for (const detalle of detalles) {
            html += `<li>${detalle}</li>`;
        }
        html += "</ul>";
    }
    mensajeError.innerHTML = html;
    mensajeError.hidden = false;

    // Marcamos en rojo los campos mencionados en los errores.
    for (const nombre of VARIABLES_FORMULARIO) {
        const tieneError = detalles.some((detalle) => detalle.includes(`'${nombre}'`));
        if (tieneError) {
            obtenerCampo(nombre).classList.add("campo-invalido");
        }
    }
}


// ---------- Comunicación con la API ----------

async function solicitarPrediccion(datos) {
    const respuesta = await fetch("/api/predecir", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(datos),
    });
    const contenido = await respuesta.json();
    return { correcta: respuesta.ok, contenido: contenido };
}

async function manejarEnvio(evento) {
    evento.preventDefault();
    limpiarErrores();

    botonPredecir.disabled = true;
    botonPredecir.textContent = "Calculando…";

    const datos = leerFormulario();

    try {
        const resultado = await solicitarPrediccion(datos);

        if (resultado.correcta) {
            mostrarResultado(resultado.contenido);
            agregarAlHistorial(crearRegistroCorrecto(resultado.contenido));
        } else {
            const titulo = resultado.contenido.error || "Error en la predicción.";
            const detalles = resultado.contenido.detalles || [];
            mostrarErrores(titulo, detalles);
            agregarAlHistorial(crearRegistroConError(datos, titulo, detalles));
        }
    } catch (error) {
        const titulo = "No se pudo conectar con el servidor. ¿Está ejecutándose Flask?";
        mostrarErrores(titulo, []);
        agregarAlHistorial(crearRegistroConError(datos, titulo, []));
    } finally {
        botonPredecir.disabled = false;
        botonPredecir.textContent = "Predecir consumo";
    }
}


// ---------- Mostrar resultados ----------

function mostrarResultado(resultado) {
    document.getElementById("texto-sin-resultado").hidden = true;
    document.getElementById("bloque-resultado").hidden = false;

    document.getElementById("valor-consumo").textContent = formatearNumero(resultado.consumo_wh, 1);
    document.getElementById("valor-potencia").textContent = formatearNumero(resultado.potencia_media_w, 0);

    actualizarIndicador(resultado.consumo_wh, resultado.nivel, resultado.referencias_consumo);
    mostrarAdvertencias(resultado.advertencias);
    dibujarGraficaDia(resultado.curva_diaria_wh, resultado.datos_usados.hora);
}

function actualizarIndicador(consumo, nivel, referencias) {
    // La barra llega al 100 % en el percentil 95 del consumo histórico.
    const maximoBarra = referencias.percentil_95;
    const porcentaje = Math.min(consumo / maximoBarra, 1) * 100;

    const relleno = document.getElementById("relleno-indicador");
    relleno.style.width = `${porcentaje}%`;
    relleno.style.background = COLORES_NIVEL[nivel];

    const etiqueta = document.getElementById("etiqueta-nivel");
    etiqueta.textContent = NOMBRES_NIVEL[nivel];
    etiqueta.className = `etiqueta-nivel ${nivel}`;

    // Marcas blancas en la barra para la mediana (p50) y el percentil 80.
    const posicionP50 = (referencias.percentil_50 / maximoBarra) * 100;
    const posicionP80 = (referencias.percentil_80 / maximoBarra) * 100;
    document.getElementById("marca-p50").style.left = `${posicionP50}%`;
    document.getElementById("marca-p80").style.left = `${posicionP80}%`;

    document.getElementById("texto-referencias").textContent =
        `Referencias del consumo real histórico: mediana ${formatearNumero(referencias.percentil_50, 0)} Wh · ` +
        `percentil 80 ${formatearNumero(referencias.percentil_80, 0)} Wh · ` +
        `percentil 95 ${formatearNumero(referencias.percentil_95, 0)} Wh.`;
}

function mostrarAdvertencias(advertencias) {
    const lista = document.getElementById("lista-advertencias");
    lista.innerHTML = "";
    for (const advertencia of advertencias) {
        const elemento = document.createElement("li");
        elemento.textContent = advertencia;
        lista.appendChild(elemento);
    }
}


// ---------- Gráficas de la curva de 24 horas (Chart.js) ----------

// Crea una gráfica de línea con la curva de 24 h.
// esMiniatura = true dibuja una versión pequeña, sin ejes ni interacción (para el historial).
function crearGraficaCurva(lienzo, curva, horaSeleccionada, esMiniatura) {
    const etiquetasHoras = [];
    const tamanosPuntos = [];
    for (let hora = 0; hora < 24; hora++) {
        etiquetasHoras.push(`${hora}:00`);
        let tamano = 0;
        if (hora === horaSeleccionada) {
            tamano = esMiniatura ? 3.5 : 7;
        }
        tamanosPuntos.push(tamano);
    }

    const conjuntoDatos = {
        label: "Consumo estimado (Wh / 10 min)",
        data: curva,
        borderColor: "#338ced",
        backgroundColor: "rgba(51, 140, 237, 0.15)",
        borderWidth: esMiniatura ? 1.5 : 2,
        fill: true,
        tension: 0.3,
        pointRadius: tamanosPuntos,
        pointHoverRadius: esMiniatura ? 0 : 6,
        pointBackgroundColor: "#22c55e",
        pointBorderColor: "#121b24",
        pointBorderWidth: esMiniatura ? 1 : 2,
    };

    let opciones;
    if (esMiniatura) {
        opciones = {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            events: [],   // la miniatura no responde al ratón
            plugins: { legend: { display: false }, tooltip: { enabled: false } },
            scales: {
                x: { display: false },
                y: { display: false, beginAtZero: true, grace: "10%" },
            },
        };
    } else {
        opciones = {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: (contexto) => `${formatearNumero(contexto.parsed.y, 1)} Wh`,
                    },
                },
            },
            scales: {
                x: {
                    ticks: { color: "#9fb0bf", maxTicksLimit: 12 },
                    grid: { color: "rgba(255, 255, 255, 0.05)" },
                },
                y: {
                    beginAtZero: true,
                    grace: "10%",
                    title: { display: true, text: "Wh / 10 min", color: "#9fb0bf" },
                    ticks: { color: "#9fb0bf" },
                    grid: { color: "rgba(255, 255, 255, 0.07)" },
                },
            },
        };
    }

    return new Chart(lienzo, {
        type: "line",
        data: { labels: etiquetasHoras, datasets: [conjuntoDatos] },
        options: opciones,
    });
}

function dibujarGraficaDia(curva, horaSeleccionada) {
    document.getElementById("texto-grafica-vacia").hidden = true;

    // Si no hay internet, Chart.js (CDN) no carga: avisamos en lugar de fallar.
    if (typeof Chart === "undefined") {
        document.getElementById("texto-grafica-vacia").hidden = false;
        document.getElementById("texto-grafica-vacia").textContent =
            "No se pudo cargar Chart.js (se necesita conexión a internet para la gráfica).";
        return;
    }

    // Si la gráfica ya existe, solo actualizamos sus datos.
    if (graficaDia !== null) {
        const tamanosPuntos = [];
        for (let hora = 0; hora < 24; hora++) {
            tamanosPuntos.push(hora === horaSeleccionada ? 7 : 0);
        }
        graficaDia.data.datasets[0].data = curva;
        graficaDia.data.datasets[0].pointRadius = tamanosPuntos;
        graficaDia.update();
        return;
    }

    const lienzo = document.getElementById("grafica-dia");
    graficaDia = crearGraficaCurva(lienzo, curva, horaSeleccionada, false);
}


// ---------- Historial de predicciones (guardado en localStorage) ----------

function leerHistorialGuardado() {
    try {
        const texto = localStorage.getItem(CLAVE_HISTORIAL);
        const lista = texto ? JSON.parse(texto) : [];
        if (!Array.isArray(lista)) {
            return [];
        }
        // Solo conservamos registros con la forma esperada.
        return lista.filter((registro) =>
            registro && typeof registro.datos === "object" && registro.datos !== null &&
            Array.isArray(registro.errores) && Array.isArray(registro.advertencias));
    } catch (error) {
        // Si el navegador bloquea localStorage o el contenido está dañado, empezamos vacío.
        return [];
    }
}

function guardarHistorial() {
    try {
        localStorage.setItem(CLAVE_HISTORIAL, JSON.stringify(historial));
    } catch (error) {
        console.warn("No se pudo guardar el historial en este navegador.", error);
    }
}

// Registro de una predicción correcta: se guardan los datos que devolvió la API.
function crearRegistroCorrecto(resultado) {
    return {
        id: Date.now(),
        fecha: new Date().toISOString(),
        correcta: true,
        datos: resultado.datos_usados,
        consumo_wh: resultado.consumo_wh,
        potencia_media_w: resultado.potencia_media_w,
        nivel: resultado.nivel,
        advertencias: resultado.advertencias,
        curva: resultado.curva_diaria_wh,
        errores: [],
    };
}

// Registro de una predicción fallida: se guardan los datos enviados y los errores.
function crearRegistroConError(datosEnviados, titulo, detalles) {
    return {
        id: Date.now(),
        fecha: new Date().toISOString(),
        correcta: false,
        datos: datosEnviados,
        error: titulo,
        errores: detalles,
        advertencias: [],
    };
}

function agregarAlHistorial(registro) {
    historial.unshift(registro);   // el más reciente va primero
    historial = historial.slice(0, MAXIMO_REGISTROS);
    guardarHistorial();
    dibujarHistorial();
}

function limpiarHistorial() {
    if (historial.length === 0) {
        return;
    }
    if (!confirm("¿Borrar todo el historial de predicciones de este navegador?")) {
        return;
    }
    historial = [];
    guardarHistorial();
    dibujarHistorial();
}

function dibujarHistorial() {
    // Antes de volver a dibujar, destruimos las gráficas anteriores para liberar memoria.
    for (const grafica of graficasMiniatura) {
        grafica.destroy();
    }
    graficasMiniatura = [];

    const lista = document.getElementById("lista-historial");
    lista.innerHTML = "";

    const cantidad = historial.length;
    document.getElementById("historial-vacio").hidden = cantidad > 0;
    document.getElementById("contador-historial").textContent =
        cantidad === 1 ? "1 registro" : `${cantidad} registros`;
    document.getElementById("boton-limpiar-historial").disabled = cantidad === 0;

    historial.forEach((registro, posicion) => {
        const numero = cantidad - posicion;   // #1 es la primera predicción
        const tarjeta = crearTarjetaRegistro(registro, numero);
        lista.appendChild(tarjeta);

        // La miniatura se crea cuando la tarjeta ya está en la página (así Chart.js conoce su tamaño).
        const lienzo = tarjeta.querySelector("canvas");
        if (lienzo && typeof Chart !== "undefined") {
            graficasMiniatura.push(crearGraficaCurva(lienzo, registro.curva, registro.datos.hora, true));
        }
    });
}

function crearEtiquetaEstado(registro) {
    if (!registro.correcta) {
        return crearElemento("span", "etiqueta-nivel error", "✖ Error");
    }
    return crearElemento("span", `etiqueta-nivel ${registro.nivel}`, NOMBRES_NIVEL[registro.nivel]);
}

function describirEntrada(datos) {
    return `${nombreDelDia(datos.dia_semana)} ${valorOGuion(datos.hora)}:00 · ` +
        `Ext. ${valorOGuion(datos.temperatura_exterior)} °C / ${valorOGuion(datos.humedad_exterior)} %`;
}

function crearTarjetaRegistro(registro, numero) {
    const tarjeta = crearElemento("article", registro.correcta ? "registro" : "registro registro-error");

    const hora = new Date(registro.fecha).toLocaleTimeString("es-MX");
    const cabecera = crearElemento("div", "registro-cabecera");
    cabecera.append(crearElemento("span", "registro-numero", `#${numero} · ${hora}`), crearEtiquetaEstado(registro));
    tarjeta.append(cabecera);

    tarjeta.append(crearElemento("p", "registro-entrada", describirEntrada(registro.datos)));

    let textoPie;
    if (registro.correcta) {
        const valor = crearElemento("p", "registro-valor");
        valor.append(
            crearElemento("strong", "", `${formatearNumero(registro.consumo_wh, 1)} Wh`),
            document.createTextNode(` · ${formatearNumero(registro.potencia_media_w, 0)} W`),
        );
        const miniatura = crearElemento("div", "miniatura");
        miniatura.append(document.createElement("canvas"));
        tarjeta.append(valor, miniatura);

        const numeroAdvertencias = registro.advertencias.length;
        textoPie = numeroAdvertencias === 0 ? "Sin advertencias" : `⚠ ${numeroAdvertencias} advertencia(s)`;
    } else {
        tarjeta.append(
            crearElemento("p", "registro-valor registro-valor-error", registro.error),
            crearElemento("div", "miniatura miniatura-vacia", "Sin gráfica: no se hizo la predicción."),
        );
        textoPie = `${registro.errores.length} error(es) de validación`;
    }

    const pie = crearElemento("div", "registro-pie");
    pie.append(
        crearElemento("span", "", textoPie),
        crearElemento("button", "boton-enlace", "Ver detalle →"),
    );
    tarjeta.append(pie);

    // Clic en cualquier parte de la tarjeta (o en "Ver detalle") abre la ventana de detalle.
    tarjeta.addEventListener("click", () => abrirDetalle(registro));
    return tarjeta;
}


// ---------- Ventana de detalle de un registro ----------

function abrirDetalle(registro) {
    registroAbierto = registro;

    document.getElementById("detalle-titulo").textContent =
        registro.correcta ? "Detalle de la predicción" : "Detalle de la predicción con errores";
    document.getElementById("detalle-fecha").textContent =
        `Ejecutada el ${new Date(registro.fecha).toLocaleString("es-MX")}`;

    // Resumen: consumo, potencia y nivel (o el mensaje de error).
    const resumen = document.getElementById("detalle-resumen");
    resumen.innerHTML = "";
    if (registro.correcta) {
        resumen.append(
            crearDatoResumen("Consumo estimado", `${formatearNumero(registro.consumo_wh, 2)} Wh`),
            crearDatoResumen("Potencia equivalente", `${formatearNumero(registro.potencia_media_w, 1)} W`),
        );
        const bloqueNivel = crearElemento("div", "dato-resumen");
        bloqueNivel.append(crearElemento("span", "dato-titulo", "Nivel"), crearEtiquetaEstado(registro));
        resumen.append(bloqueNivel);
    } else {
        resumen.append(crearDatoResumen("Resultado", registro.error));
    }

    // Tabla con los datos de entrada; las filas con error se marcan en rojo.
    const cuerpo = document.getElementById("detalle-datos");
    cuerpo.innerHTML = "";
    for (const nombre of VARIABLES_FORMULARIO) {
        const valor = registro.datos[nombre];
        const texto = nombre === "dia_semana" ? nombreDelDia(valor) : valorOGuion(valor);
        const fila = document.createElement("tr");
        if (registro.errores.some((detalle) => detalle.includes(`'${nombre}'`))) {
            fila.className = "fila-con-error";
        }
        fila.append(crearElemento("td", "", ETIQUETAS_VARIABLES[nombre]), crearElemento("td", "", texto));
        cuerpo.append(fila);
    }

    // Advertencias (amarillo) o errores (rojo).
    const mensajes = document.getElementById("detalle-mensajes");
    mensajes.innerHTML = "";
    mensajes.className = registro.correcta ? "lista-advertencias" : "lista-advertencias lista-errores";
    const textos = registro.correcta ? registro.advertencias : registro.errores;
    for (const texto of textos) {
        mensajes.append(crearElemento("li", "", texto));
    }

    const contenedorGrafica = document.getElementById("detalle-contenedor-grafica");
    contenedorGrafica.hidden = !registro.correcta;

    dialogoDetalle.showModal();

    // La gráfica se crea después de abrir la ventana para que tenga tamaño.
    if (registro.correcta && typeof Chart !== "undefined") {
        const lienzo = document.getElementById("grafica-detalle");
        graficaDetalle = crearGraficaCurva(lienzo, registro.curva, registro.datos.hora, false);
    }
}

function crearDatoResumen(titulo, valor) {
    const bloque = crearElemento("div", "dato-resumen");
    bloque.append(crearElemento("span", "dato-titulo", titulo), crearElemento("strong", "", valor));
    return bloque;
}

function alCerrarDetalle() {
    if (graficaDetalle !== null) {
        graficaDetalle.destroy();
        graficaDetalle = null;
    }
    registroAbierto = null;
}

function cargarRegistroEnFormulario() {
    if (registroAbierto === null) {
        return;
    }
    limpiarErrores();
    llenarFormulario(registroAbierto.datos);
    dialogoDetalle.close();
    document.getElementById("prediccion").scrollIntoView({ behavior: "smooth" });
}


// ---------- Pruebas automáticas (resultado de pruebas.py) ----------

async function cargarPruebas() {
    const lista = document.getElementById("lista-pruebas");
    const resumen = document.getElementById("resumen-pruebas");
    try {
        const respuesta = await fetch("/api/pruebas");
        const datos = await respuesta.json();
        if (!respuesta.ok) {
            resumen.textContent = "Sin ejecutar";
            lista.append(crearElemento("p", "texto-ayuda", datos.error));
            return;
        }

        resumen.textContent = `${datos.aprobadas} de ${datos.total} aprobadas · ${datos.fecha_ejecucion}`;
        resumen.classList.add(datos.aprobadas === datos.total ? "insignia-correcta" : "insignia-error");
        for (const prueba of datos.pruebas) {
            lista.append(crearTarjetaPrueba(prueba, datos.fecha_ejecucion));
        }
    } catch (error) {
        resumen.textContent = "No disponible";
        lista.append(crearElemento("p", "texto-ayuda", "No se pudieron cargar los resultados de las pruebas."));
    }
}

function crearTarjetaPrueba(prueba, fechaEjecucion) {
    const aprobada = prueba.estado === "APROBADA";
    const tarjeta = crearElemento("article", aprobada ? "registro" : "registro registro-error");

    const cabecera = crearElemento("div", "registro-cabecera");
    cabecera.append(
        crearElemento("span", "registro-numero", `${prueba.prueba} · HTTP ${prueba.codigo_http}`),
        crearElemento("span", aprobada ? "etiqueta-nivel bajo" : "etiqueta-nivel alto",
            aprobada ? "✔ Aprobada" : "✖ Fallida"),
    );
    tarjeta.append(cabecera, crearElemento("p", "registro-entrada", prueba.descripcion));

    // Solo se muestran imágenes servidas por nuestra propia ruta /resultados/.
    const evidencia = String(prueba.evidencia || "");
    if (evidencia.startsWith("/resultados/")) {
        // "?v=fecha" evita que el navegador muestre una imagen vieja de otra ejecución.
        const urlImagen = `${evidencia}?v=${encodeURIComponent(fechaEjecucion)}`;
        const enlace = crearElemento("a", "miniatura miniatura-imagen");
        enlace.href = urlImagen;
        enlace.target = "_blank";
        enlace.rel = "noopener";
        enlace.title = "Abrir la gráfica en tamaño completo";
        const imagen = document.createElement("img");
        imagen.src = urlImagen;
        imagen.alt = `Curva de 24 h obtenida en ${prueba.prueba}`;
        imagen.loading = "lazy";
        enlace.append(imagen);
        tarjeta.append(enlace);
    } else {
        tarjeta.append(crearElemento("div", "miniatura miniatura-vacia", "Esta prueba no genera curva de 24 h."));
    }

    const detalles = document.createElement("details");
    detalles.append(
        crearElemento("summary", "", "Obtenido vs. esperado"),
        crearElemento("p", "", `Obtenido: ${prueba.resultado_obtenido}`),
        crearElemento("p", "", `Esperado: ${prueba.resultado_esperado}`),
    );
    tarjeta.append(detalles);
    return tarjeta;
}


// ---------- Información y métricas del modelo ----------

async function cargarMetricas() {
    const cuerpoTabla = document.getElementById("cuerpo-tabla-metricas");
    try {
        const respuesta = await fetch("/api/metricas");
        const datos = await respuesta.json();
        if (!respuesta.ok) {
            cuerpoTabla.innerHTML = `<tr><td colspan="4">${datos.error}</td></tr>`;
            return;
        }
        llenarTablaMetricas(datos.metricas);
        llenarInformacionModelo(datos);
    } catch (error) {
        cuerpoTabla.innerHTML = '<tr><td colspan="4">No se pudieron cargar las métricas.</td></tr>';
    }
}

function llenarTablaMetricas(metricas) {
    const cuerpoTabla = document.getElementById("cuerpo-tabla-metricas");
    cuerpoTabla.innerHTML = "";
    for (const fila of metricas) {
        const filaHtml = document.createElement("tr");
        if (fila.modelo === "Random Forest") {
            filaHtml.className = "fila-destacada";
        }
        filaHtml.innerHTML =
            `<td>${fila.modelo}</td>` +
            `<td>${formatearNumero(fila.MAE, 2)}</td>` +
            `<td>${formatearNumero(fila.RMSE, 2)}</td>` +
            `<td>${formatearNumero(fila.R2, 4)}</td>`;
        cuerpoTabla.appendChild(filaHtml);
    }
}

function soloFecha(textoFecha) {
    // "2016-01-11 17:00:00" -> "2016-01-11"
    return textoFecha.split(" ")[0];
}

function llenarInformacionModelo(datos) {
    document.getElementById("info-arboles").textContent =
        `${datos.numero_arboles} árboles · semilla ${datos.semilla}`;
    document.getElementById("info-filas-entrenamiento").textContent =
        `${formatearNumero(datos.filas_entrenamiento, 0)} registros`;
    document.getElementById("info-periodo-entrenamiento").textContent =
        `${soloFecha(datos.periodo_entrenamiento[0])} a ${soloFecha(datos.periodo_entrenamiento[1])}`;
    document.getElementById("info-filas-prueba").textContent =
        `${formatearNumero(datos.filas_prueba, 0)} registros`;
    document.getElementById("info-periodo-prueba").textContent =
        `${soloFecha(datos.periodo_prueba[0])} a ${soloFecha(datos.periodo_prueba[1])}`;
    document.getElementById("info-numero-variables").textContent =
        `${datos.variables_entrada.length} variables`;
}


// ---------- Inicio ----------

formulario.addEventListener("submit", manejarEnvio);

for (const boton of document.querySelectorAll("[data-ejemplo]")) {
    boton.addEventListener("click", () => {
        limpiarErrores();
        llenarFormulario(EJEMPLOS[boton.dataset.ejemplo]);
    });
}

// Historial
document.getElementById("boton-limpiar-historial").addEventListener("click", limpiarHistorial);
document.getElementById("boton-cerrar-detalle").addEventListener("click", () => dialogoDetalle.close());
document.getElementById("boton-cargar-registro").addEventListener("click", cargarRegistroEnFormulario);
dialogoDetalle.addEventListener("close", alCerrarDetalle);
// Clic en el fondo oscuro (fuera de la ventana) también la cierra.
dialogoDetalle.addEventListener("click", (evento) => {
    if (evento.target === dialogoDetalle) {
        dialogoDetalle.close();
    }
});

dibujarHistorial();
cargarMetricas();
cargarPruebas();
