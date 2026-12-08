"""
rutas.py - Todas las rutas de carpetas y archivos de EcoSmart en un solo lugar.

Los demás scripts (entrenar.py, predecir.py, app.py y pruebas.py) importan las
rutas desde aquí. Si alguna carpeta cambia de nombre, solo se edita este archivo.

Estructura de la carpeta resultados/:
    resultados/
    ├── entrenamiento/          <- lo genera entrenar.py
    │   ├── metricas.csv
    │   ├── salida_entrenamiento.txt
    │   └── graficas/           (comparacion_modelos.png, predicciones.png, importancia_variables.png)
    └── pruebas/                <- lo genera pruebas.py
        ├── resultados_pruebas.csv
        ├── resumen_pruebas.md
        └── graficas/           (curvas de 24 h de los casos de prueba)
"""

from pathlib import Path

# Carpeta principal del proyecto (EcoSmart/), calculada a partir de este archivo.
CARPETA_PROYECTO = Path(__file__).resolve().parent.parent

# Datos, modelo y página web
RUTA_DATOS = CARPETA_PROYECTO / "datos" / "energydata_complete.csv"
CARPETA_MODELO = CARPETA_PROYECTO / "modelo"
RUTA_MODELO = CARPETA_MODELO / "modelo_ecosmart.pkl"
CARPETA_FRONTEND = CARPETA_PROYECTO / "frontend"

# Carpeta general de resultados
CARPETA_RESULTADOS = CARPETA_PROYECTO / "resultados"

# Resultados del entrenamiento (entrenar.py)
CARPETA_ENTRENAMIENTO = CARPETA_RESULTADOS / "entrenamiento"
CARPETA_GRAFICAS_ENTRENAMIENTO = CARPETA_ENTRENAMIENTO / "graficas"
RUTA_METRICAS = CARPETA_ENTRENAMIENTO / "metricas.csv"

# Resultados de las pruebas (pruebas.py)
CARPETA_PRUEBAS = CARPETA_RESULTADOS / "pruebas"
CARPETA_GRAFICAS_PRUEBAS = CARPETA_PRUEBAS / "graficas"
RUTA_RESULTADOS_PRUEBAS = CARPETA_PRUEBAS / "resultados_pruebas.csv"
RUTA_RESUMEN_PRUEBAS = CARPETA_PRUEBAS / "resumen_pruebas.md"


def url_de_resultado(ruta_archivo):
    """
    Convierte la ruta de un archivo dentro de resultados/ en la URL con la que
    Flask lo sirve. Ejemplo:
        .../resultados/pruebas/graficas/caso_1.png -> /resultados/pruebas/graficas/caso_1.png
    """
    ruta_relativa = Path(ruta_archivo).relative_to(CARPETA_RESULTADOS)
    return "/resultados/" + ruta_relativa.as_posix()
