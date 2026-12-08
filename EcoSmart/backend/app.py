"""
app.py - Servidor web de EcoSmart (API con Flask).

Rutas:
    GET  /                      -> página principal (frontend/index.html)
    POST /api/predecir          -> recibe las variables y devuelve el consumo estimado
    GET  /api/metricas          -> métricas reales del modelo e información general
    GET  /api/pruebas           -> resultados de la última ejecución de pruebas.py
    GET  /resultados/<ruta>.png -> gráficas PNG guardadas dentro de resultados/
                                   (ej. /resultados/entrenamiento/graficas/predicciones.png)

Cómo ejecutarlo (desde la carpeta EcoSmart):
    python backend/app.py
Después abre en el navegador: http://127.0.0.1:5000
"""

import pandas as pd
from flask import Flask, jsonify, request, send_from_directory

from predecir import LIMITES_PERMITIDOS, cargar_modelo, hacer_prediccion_completa
from rutas import (
    CARPETA_FRONTEND,
    CARPETA_GRAFICAS_ENTRENAMIENTO,
    CARPETA_RESULTADOS,
    RUTA_METRICAS,
    RUTA_RESULTADOS_PRUEBAS,
)

# Flask servirá los archivos del frontend (styles.css, script.js) automáticamente.
app = Flask(__name__, static_folder=str(CARPETA_FRONTEND), static_url_path="")

# El modelo se carga UNA sola vez al iniciar el servidor (no se reentrena en cada petición).
paquete_modelo = cargar_modelo()
print("Modelo cargado correctamente.")


# ---------------------------------------------------------------------------
# RUTAS
# ---------------------------------------------------------------------------

@app.route("/")
def pagina_principal():
    """Devuelve la página web de EcoSmart."""
    return send_from_directory(CARPETA_FRONTEND, "index.html")


@app.route("/resultados/<path:ruta_archivo>")
def ver_resultado(ruta_archivo):
    """
    Devuelve las gráficas PNG guardadas dentro de resultados/ (incluidas sus subcarpetas).

    send_from_directory impide salir de la carpeta (por ejemplo con "../"), así que
    solo se pueden consultar archivos que estén dentro de resultados/.
    """
    if not ruta_archivo.endswith(".png"):
        return jsonify({"error": "Solo se pueden consultar imágenes PNG."}), 404

    # Compatibilidad con las URLs antiguas (/resultados/predicciones.png):
    # si solo llega el nombre, la gráfica se busca en resultados/entrenamiento/graficas/.
    if "/" not in ruta_archivo:
        return send_from_directory(CARPETA_GRAFICAS_ENTRENAMIENTO, ruta_archivo)

    return send_from_directory(CARPETA_RESULTADOS, ruta_archivo)


@app.route("/api/predecir", methods=["POST"])
def api_predecir():
    """Recibe un JSON con las variables y devuelve la predicción del consumo."""
    datos_recibidos = request.get_json(silent=True)
    if datos_recibidos is None:
        respuesta = {"error": "Envía los datos en formato JSON.", "detalles": []}
        return jsonify(respuesta), 400

    resultado, errores = hacer_prediccion_completa(datos_recibidos, paquete_modelo)
    if errores:
        respuesta = {"error": "Datos no válidos.", "detalles": errores}
        return jsonify(respuesta), 400

    return jsonify(resultado), 200


@app.route("/api/metricas", methods=["GET"])
def api_metricas():
    """Lee metricas.csv (generado por entrenar.py) y lo envía junto con datos del modelo."""
    if not RUTA_METRICAS.exists():
        respuesta = {"error": "No hay métricas. Ejecuta primero backend/entrenar.py"}
        return jsonify(respuesta), 404

    tabla_metricas = pd.read_csv(RUTA_METRICAS, encoding="utf-8-sig")
    lista_metricas = tabla_metricas.to_dict(orient="records")

    respuesta = {
        "metricas": lista_metricas,
        "variables_entrada": paquete_modelo["variables_entrada"],
        "limites_permitidos": LIMITES_PERMITIDOS,
        "rangos_entrenamiento": paquete_modelo["rangos_entrenamiento"],
        "periodo_entrenamiento": paquete_modelo["periodo_entrenamiento"],
        "periodo_prueba": paquete_modelo["periodo_prueba"],
        "filas_entrenamiento": paquete_modelo["filas_entrenamiento"],
        "filas_prueba": paquete_modelo["filas_prueba"],
        "numero_arboles": paquete_modelo["modelo"].n_estimators,
        "semilla": paquete_modelo["semilla"],
    }
    return jsonify(respuesta), 200


@app.route("/api/pruebas", methods=["GET"])
def api_pruebas():
    """Lee resultados_pruebas.csv (generado por pruebas.py) y lo envía en JSON."""
    if not RUTA_RESULTADOS_PRUEBAS.exists():
        respuesta = {"error": "No hay resultados de pruebas. Ejecuta primero backend/pruebas.py"}
        return jsonify(respuesta), 404

    tabla_pruebas = pd.read_csv(RUTA_RESULTADOS_PRUEBAS, encoding="utf-8-sig")
    # Las celdas vacías (por ejemplo, pruebas sin gráfica) se envían como texto vacío.
    tabla_pruebas = tabla_pruebas.fillna("")
    lista_pruebas = tabla_pruebas.to_dict(orient="records")

    aprobadas = sum(1 for fila in lista_pruebas if fila["estado"] == "APROBADA")
    respuesta = {
        "pruebas": lista_pruebas,
        "aprobadas": aprobadas,
        "total": len(lista_pruebas),
        "fecha_ejecucion": lista_pruebas[0]["fecha_ejecucion"] if lista_pruebas else "",
    }
    return jsonify(respuesta), 200


# ---------------------------------------------------------------------------
# MANEJO DE ERRORES (siempre respondemos en JSON para que JavaScript lo entienda)
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def error_no_encontrado(error):
    return jsonify({"error": "Ruta no encontrada."}), 404


@app.errorhandler(405)
def error_metodo_no_permitido(error):
    return jsonify({"error": "Método HTTP no permitido en esta ruta."}), 405


@app.errorhandler(500)
def error_interno(error):
    return jsonify({"error": "Error interno del servidor."}), 500


if __name__ == "__main__":
    # debug=False para que el servidor sea estable; cambia a True mientras programas.
    app.run(host="127.0.0.1", port=5000, debug=False)
