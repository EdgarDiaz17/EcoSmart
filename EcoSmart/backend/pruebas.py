"""
pruebas.py - Pruebas reales de la API y del modelo de EcoSmart.

Usa el cliente de pruebas de Flask: envía peticiones HTTP reales a la aplicación
(app.py) con el modelo entrenado de verdad, sin necesidad de abrir el navegador.

Casos de prueba principales:
    1. Caso normal: valores dentro del rango del dataset.
    2. Temperatura y humedad elevadas.
    3. Datos incorrectos y fuera de los límites permitidos.
Además se revisa que la página principal y la ruta de métricas respondan.

Cómo ejecutarlo (desde la carpeta EcoSmart, con el modelo ya entrenado):
    python backend/pruebas.py

Archivos que genera (en resultados/pruebas/):
    resultados_pruebas.csv   -> tabla con el resultado de cada prueba
    resumen_pruebas.md       -> el mismo resultado en formato legible
    graficas/*.png           -> curva de 24 h devuelta por la API en los casos 1 y 2
                                (evidencia gráfica de cada caso de prueba)
"""

from datetime import datetime

import matplotlib
import pandas as pd

# Backend de matplotlib que solo guarda imágenes (no abre ventanas).
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app import app, paquete_modelo  # noqa: E402
from predecir import predecir_consumo  # noqa: E402
from rutas import (  # noqa: E402
    CARPETA_GRAFICAS_PRUEBAS,
    RUTA_RESULTADOS_PRUEBAS,
    RUTA_RESUMEN_PRUEBAS,
    url_de_resultado,
)

# Cliente de pruebas de Flask: simula un navegador que hace peticiones a la API.
cliente = app.test_client()

# Aquí se van guardando los resultados de cada prueba.
resultados_pruebas = []


def registrar_resultado(nombre, descripcion, codigo_http, obtenido, esperado, aprobada,
                        evidencia=""):
    """
    Guarda el resultado de una prueba y lo muestra en la consola.
    'evidencia' es la URL de la gráfica asociada a la prueba (vacía si no tiene).
    """
    estado = "APROBADA" if aprobada else "FALLIDA"
    resultados_pruebas.append({
        "prueba": nombre,
        "descripcion": descripcion,
        "codigo_http": codigo_http,
        "resultado_obtenido": obtenido,
        "resultado_esperado": esperado,
        "estado": estado,
        "evidencia": evidencia,
    })
    print(f"\n[{estado}] {nombre}: {descripcion}")
    print(f"   Código HTTP: {codigo_http}")
    print(f"   Obtenido:    {obtenido}")
    print(f"   Esperado:    {esperado}")
    if evidencia:
        print(f"   Evidencia:   {evidencia}")


# ---------------------------------------------------------------------------
# EVIDENCIA GRÁFICA: curva de 24 h que devolvió la API
# ---------------------------------------------------------------------------

def guardar_grafica_curva(nombre_archivo, titulo, contenido):
    """
    Dibuja la curva de 24 h que devolvió la API (no se recalcula nada) y la guarda
    como PNG en resultados/pruebas/graficas/. Devuelve la URL de la imagen.
    """
    curva = contenido["curva_diaria_wh"]
    hora_probada = int(contenido["datos_usados"]["hora"])
    horas = list(range(24))

    # Colores del tema oscuro de la página web.
    color_fondo = "#121b24"
    color_texto = "#9fb0bf"

    figura, eje = plt.subplots(figsize=(8, 3.6))
    figura.patch.set_facecolor(color_fondo)
    eje.set_facecolor(color_fondo)

    eje.plot(horas, curva, color="#338ced", linewidth=2)
    eje.fill_between(horas, curva, color="#338ced", alpha=0.15)
    eje.scatter([hora_probada], [curva[hora_probada]], s=70, color="#22c55e",
                edgecolors=color_fondo, linewidths=2, zorder=3,
                label=f"Hora probada ({hora_probada}:00) = {contenido['consumo_wh']} Wh")

    eje.set_title(titulo, color="#eef3f7", fontsize=11)
    eje.set_xlabel("Hora del día", color=color_texto)
    eje.set_ylabel("Wh / 10 min", color=color_texto)
    eje.set_xticks(range(0, 24, 2))
    eje.set_ylim(bottom=0)
    eje.tick_params(colors=color_texto)
    for borde in eje.spines.values():
        borde.set_color("#2a3642")
    eje.grid(axis="y", color="#1f2a35", linewidth=0.8)
    eje.set_axisbelow(True)
    eje.legend(frameon=False, labelcolor=color_texto, fontsize=9, loc="upper left")

    ruta_imagen = CARPETA_GRAFICAS_PRUEBAS / nombre_archivo
    figura.tight_layout()
    figura.savefig(ruta_imagen, dpi=110, facecolor=color_fondo)
    plt.close(figura)
    return url_de_resultado(ruta_imagen)


# ---------------------------------------------------------------------------
# CASO 1: valores normales
# ---------------------------------------------------------------------------

def prueba_caso_normal():
    datos = {
        "hora": 18,
        "dia_semana": 2,
        "temperatura_cocina": 21.7,
        "humedad_cocina": 40.3,
        "temperatura_sala": 20.3,
        "humedad_sala": 40.4,
        "temperatura_exterior": 7.4,
        "humedad_exterior": 79.8,
        "velocidad_viento": 4.0,
    }
    respuesta = cliente.post("/api/predecir", json=datos)
    contenido = respuesta.get_json()

    # Comprobamos también que la API da el mismo número que el modelo usado directamente.
    prediccion_directa = predecir_consumo(datos, paquete_modelo)

    aprobada = (
        respuesta.status_code == 200
        and 10 <= contenido["consumo_wh"] <= 1080
        and abs(contenido["consumo_wh"] - prediccion_directa) < 0.01
        and len(contenido["curva_diaria_wh"]) == 24
        and len(contenido["advertencias"]) == 0
    )
    obtenido = (
        f"{contenido['consumo_wh']} Wh, nivel '{contenido['nivel']}', "
        f"{len(contenido['advertencias'])} advertencias; modelo directo = {prediccion_directa:.2f} Wh"
    )
    evidencia = ""
    if respuesta.status_code == 200:
        evidencia = guardar_grafica_curva(
            "caso_1_curva_24h.png", "Caso 1 · Valores normales (miércoles)", contenido
        )
    registrar_resultado(
        "Caso 1", "Valores normales (miércoles 18:00, clima promedio del dataset)",
        respuesta.status_code, obtenido,
        "HTTP 200, consumo entre 10 y 1080 Wh, igual al modelo directo, sin advertencias",
        aprobada, evidencia,
    )


# ---------------------------------------------------------------------------
# CASO 2: temperatura y humedad elevadas
# ---------------------------------------------------------------------------

def prueba_calor_y_humedad():
    datos = {
        "hora": 14,
        "dia_semana": 5,
        "temperatura_cocina": 26.0,
        "humedad_cocina": 60.0,
        "temperatura_sala": 28.0,
        "humedad_sala": 55.0,
        "temperatura_exterior": 26.0,
        "humedad_exterior": 95.0,
        "velocidad_viento": 2.0,
    }
    respuesta = cliente.post("/api/predecir", json=datos)
    contenido = respuesta.get_json()

    aprobada = (
        respuesta.status_code == 200
        and 10 <= contenido["consumo_wh"] <= 1080
    )
    obtenido = (
        f"{contenido['consumo_wh']} Wh, nivel '{contenido['nivel']}', "
        f"{len(contenido['advertencias'])} advertencias de rango"
    )
    evidencia = ""
    if respuesta.status_code == 200:
        evidencia = guardar_grafica_curva(
            "caso_2_curva_24h.png", "Caso 2 · Temperatura y humedad elevadas (sábado)", contenido
        )
    registrar_resultado(
        "Caso 2", "Temperatura y humedad elevadas (sábado 14:00, 26-28 °C, 55-95 % HR)",
        respuesta.status_code, obtenido,
        "HTTP 200 con predicción válida (se esperan advertencias si se sale del rango de entrenamiento)",
        aprobada, evidencia,
    )
    for advertencia in contenido["advertencias"]:
        print(f"   Advertencia: {advertencia}")


# ---------------------------------------------------------------------------
# CASO 3: datos incorrectos o fuera de límites
# ---------------------------------------------------------------------------

def prueba_datos_incorrectos():
    datos = {
        "hora": 25,                     # fuera de 0-23
        "dia_semana": 2,
        "temperatura_cocina": "abc",    # no es un número
        "humedad_cocina": 40,
        "temperatura_sala": 20,
        "humedad_sala": 40,
        "temperatura_exterior": 7,
        "humedad_exterior": 150,        # humedad mayor a 100 %
        # falta "velocidad_viento"
    }
    respuesta = cliente.post("/api/predecir", json=datos)
    contenido = respuesta.get_json()

    aprobada = (
        respuesta.status_code == 400
        and len(contenido["detalles"]) == 4
        and "consumo_wh" not in contenido
    )
    obtenido = f"{contenido['error']} -> " + " | ".join(contenido["detalles"])
    registrar_resultado(
        "Caso 3", "Datos incorrectos (hora 25, texto, humedad 150 %, variable faltante)",
        respuesta.status_code, obtenido,
        "HTTP 400 con 4 mensajes de error y sin predicción",
        aprobada,
    )


# ---------------------------------------------------------------------------
# PRUEBAS ADICIONALES DEL SISTEMA
# ---------------------------------------------------------------------------

def prueba_peticion_sin_json():
    respuesta = cliente.post("/api/predecir", data="esto no es JSON", content_type="text/plain")
    contenido = respuesta.get_json()
    aprobada = respuesta.status_code == 400
    registrar_resultado(
        "Adicional A", "Petición sin JSON a /api/predecir",
        respuesta.status_code, contenido["error"], "HTTP 400 con mensaje de error", aprobada,
    )


def prueba_pagina_principal():
    respuesta = cliente.get("/")
    html = respuesta.get_data(as_text=True)
    aprobada = respuesta.status_code == 200 and "EcoSmart" in html
    registrar_resultado(
        "Adicional B", "La página principal carga",
        respuesta.status_code, f"{len(html)} caracteres de HTML, contiene 'EcoSmart': {'EcoSmart' in html}",
        "HTTP 200 y el texto 'EcoSmart'", aprobada,
    )


def prueba_ruta_metricas():
    respuesta = cliente.get("/api/metricas")
    contenido = respuesta.get_json()
    nombres_modelos = [fila["modelo"] for fila in contenido["metricas"]]
    aprobada = respuesta.status_code == 200 and "Random Forest" in nombres_modelos
    registrar_resultado(
        "Adicional C", "La ruta /api/metricas devuelve las métricas reales",
        respuesta.status_code, f"Modelos: {', '.join(nombres_modelos)}",
        "HTTP 200 e incluye 'Random Forest'", aprobada,
    )


def guardar_resultados(fecha_ejecucion):
    """Guarda la tabla de resultados en resultados/pruebas/resultados_pruebas.csv"""
    tabla = pd.DataFrame(resultados_pruebas)
    tabla["fecha_ejecucion"] = fecha_ejecucion
    tabla.to_csv(RUTA_RESULTADOS_PRUEBAS, index=False, encoding="utf-8-sig")
    print(f"\nResultados guardados en: {RUTA_RESULTADOS_PRUEBAS}")


def texto_para_tabla(texto):
    """Evita que el carácter '|' rompa las columnas de una tabla Markdown."""
    return str(texto).replace("|", "\\|")


def guardar_resumen(fecha_ejecucion):
    """
    Escribe resultados/pruebas/resumen_pruebas.md: un informe legible con el
    estado de cada prueba, lo obtenido frente a lo esperado y su gráfica (si tiene).
    """
    aprobadas = sum(1 for fila in resultados_pruebas if fila["estado"] == "APROBADA")
    lineas = [
        "# Resumen de pruebas de EcoSmart",
        "",
        f"- Fecha de ejecución: {fecha_ejecucion}",
        f"- Resultado: **{aprobadas} de {len(resultados_pruebas)} pruebas aprobadas**",
        "- Generado automáticamente por `backend/pruebas.py`.",
        "",
        "| Prueba | Descripción | HTTP | Estado |",
        "|---|---|---|---|",
    ]
    for fila in resultados_pruebas:
        lineas.append(
            f"| {fila['prueba']} | {texto_para_tabla(fila['descripcion'])} | "
            f"{fila['codigo_http']} | {fila['estado']} |"
        )

    lineas += ["", "## Detalle de cada prueba", ""]
    for fila in resultados_pruebas:
        lineas += [
            f"### {fila['prueba']} — {fila['estado']}",
            "",
            f"- **Descripción:** {fila['descripcion']}",
            f"- **Código HTTP:** {fila['codigo_http']}",
            f"- **Obtenido:** {fila['resultado_obtenido']}",
            f"- **Esperado:** {fila['resultado_esperado']}",
            "",
        ]
        if fila["evidencia"]:
            # La imagen está en graficas/, junto a este archivo .md
            nombre_imagen = fila["evidencia"].split("/")[-1]
            lineas += [f"![Curva de 24 h de {fila['prueba']}](graficas/{nombre_imagen})", ""]

    RUTA_RESUMEN_PRUEBAS.write_text("\n".join(lineas), encoding="utf-8")
    print(f"Resumen legible guardado en: {RUTA_RESUMEN_PRUEBAS}")


def main():
    print("=== PRUEBAS DE ECOSMART ===")
    # Crea resultados/pruebas/graficas/ (y las carpetas intermedias) si no existen.
    CARPETA_GRAFICAS_PRUEBAS.mkdir(parents=True, exist_ok=True)

    prueba_caso_normal()
    prueba_calor_y_humedad()
    prueba_datos_incorrectos()
    prueba_peticion_sin_json()
    prueba_pagina_principal()
    prueba_ruta_metricas()

    fecha_ejecucion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    guardar_resultados(fecha_ejecucion)
    guardar_resumen(fecha_ejecucion)

    aprobadas = sum(1 for fila in resultados_pruebas if fila["estado"] == "APROBADA")
    print(f"\nResumen: {aprobadas} de {len(resultados_pruebas)} pruebas aprobadas.")


if __name__ == "__main__":
    main()
