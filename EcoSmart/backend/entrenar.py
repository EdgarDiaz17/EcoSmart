"""
entrenar.py - Entrenamiento y evaluación del modelo de EcoSmart.

Este script hace todo el proceso de Machine Learning:
    1. Lee el CSV del dataset "Appliances Energy Prediction" (UCI).
    2. Hace un análisis exploratorio básico.
    3. Limpia los datos.
    4. Crea variables de tiempo (hora y día de la semana).
    5. Selecciona las variables de entrada.
    6. Divide los datos de forma cronológica (pasado = entrenamiento, futuro = prueba).
    7. Entrena un Random Forest y dos modelos de línea base (DummyRegressor).
    8. Evalúa los modelos con MAE, RMSE y R² en datos que no vio al entrenar.
    9. Guarda métricas, gráficas y el modelo entrenado.

Archivos que genera:
    resultados/entrenamiento/metricas.csv
    resultados/entrenamiento/graficas/*.png
    modelo/modelo_ecosmart.pkl

Cómo ejecutarlo (desde la carpeta EcoSmart):
    python backend/entrenar.py
"""

from datetime import datetime

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Usamos un "backend" de matplotlib que solo guarda imágenes (no abre ventanas).
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (debe importarse después de matplotlib.use)

# Rutas del proyecto (definidas en rutas.py para que todos los scripts usen las mismas).
from rutas import (  # noqa: E402
    CARPETA_GRAFICAS_ENTRENAMIENTO,
    CARPETA_MODELO,
    RUTA_DATOS,
    RUTA_METRICAS,
    RUTA_MODELO,
)


# ---------------------------------------------------------------------------
# CONFIGURACIÓN GENERAL
# ---------------------------------------------------------------------------

# Semilla aleatoria: hace que los resultados sean iguales en cada ejecución.
SEMILLA = 42

# Porcentaje de los datos (los más antiguos) que se usan para entrenar.
PORCENTAJE_ENTRENAMIENTO = 0.80

# Columnas originales del dataset que usaremos, con su nombre en español.
# T1/RH_1 = cocina, T2/RH_2 = sala, T_out/RH_out = estación meteorológica.
COLUMNAS_A_RENOMBRAR = {
    "date": "fecha",
    "Appliances": "consumo_wh",
    "T1": "temperatura_cocina",
    "RH_1": "humedad_cocina",
    "T2": "temperatura_sala",
    "RH_2": "humedad_sala",
    "T_out": "temperatura_exterior",
    "RH_out": "humedad_exterior",
    "Windspeed": "velocidad_viento",
}

# Variables de entrada del modelo (el orden importa: el formulario debe enviar las mismas).
VARIABLES_ENTRADA = [
    "hora",
    "dia_semana",
    "temperatura_cocina",
    "humedad_cocina",
    "temperatura_sala",
    "humedad_sala",
    "temperatura_exterior",
    "humedad_exterior",
    "velocidad_viento",
]

# Variable que queremos predecir: consumo de electrodomésticos en Wh (cada 10 minutos).
VARIABLE_OBJETIVO = "consumo_wh"

# Colores de las gráficas (paleta accesible para personas con daltonismo).
COLOR_RANDOM_FOREST = "#257de0"
COLOR_BASE_MEDIA = "#f47230"
COLOR_BASE_MEDIANA = "#00b894"
COLOR_REAL = "#3a3a3a"
COLOR_TEXTO_SECUNDARIO = "#666666"
COLOR_CUADRICULA = "#e7e7e7"


# ---------------------------------------------------------------------------
# 1. LECTURA Y ANÁLISIS EXPLORATORIO
# ---------------------------------------------------------------------------

def cargar_datos(ruta_csv):
    """Lee el archivo CSV y devuelve un DataFrame de pandas."""
    if not ruta_csv.exists():
        raise FileNotFoundError(
            f"No se encontró el dataset en {ruta_csv}. "
            "Descárgalo de https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction"
        )
    datos = pd.read_csv(ruta_csv)
    print(f"Datos cargados: {datos.shape[0]} filas y {datos.shape[1]} columnas.")
    return datos


def analisis_exploratorio(datos):
    """Muestra en consola un resumen básico de los datos."""
    print("\n=== ANÁLISIS EXPLORATORIO ===")
    print(f"Periodo de los datos: {datos['date'].min()}  a  {datos['date'].max()}")

    valores_nulos = datos.isnull().sum().sum()
    print(f"Valores nulos en todo el dataset: {valores_nulos}")

    filas_duplicadas = datos.duplicated().sum()
    print(f"Filas duplicadas: {filas_duplicadas}")

    print("\nEstadísticas del consumo (Appliances, Wh cada 10 minutos):")
    print(datos["Appliances"].describe().round(2).to_string())

    # Correlación de cada variable numérica con el consumo.
    columnas_numericas = datos.select_dtypes(include="number")
    correlaciones = columnas_numericas.corr()["Appliances"].drop("Appliances")
    correlaciones_ordenadas = correlaciones.sort_values(key=abs, ascending=False)
    print("\nCorrelación con el consumo (las 10 más fuertes en valor absoluto):")
    print(correlaciones_ordenadas.head(10).round(3).to_string())


# ---------------------------------------------------------------------------
# 2. LIMPIEZA Y PREPARACIÓN
# ---------------------------------------------------------------------------

def limpiar_datos(datos):
    """Convierte la fecha, elimina nulos y duplicados, y ordena por fecha."""
    datos_limpios = datos.copy()
    datos_limpios["date"] = pd.to_datetime(datos_limpios["date"])

    filas_antes = len(datos_limpios)
    datos_limpios = datos_limpios.dropna()
    datos_limpios = datos_limpios.drop_duplicates(subset="date")
    filas_despues = len(datos_limpios)
    print(f"\nLimpieza: se eliminaron {filas_antes - filas_despues} filas.")

    # Ordenar por fecha es indispensable para la división cronológica.
    datos_limpios = datos_limpios.sort_values("date").reset_index(drop=True)
    return datos_limpios


def seleccionar_variables(datos):
    """
    Se queda solo con las columnas útiles y les pone nombres en español.

    Columnas que NO usamos y por qué:
      - lights: es el consumo eléctrico de las luces. Es parte del consumo de la casa,
        así que usarla sería "hacer trampa" (fuga de información).
      - rv1 y rv2: son números aleatorios que los autores agregaron a propósito.
      - Otros sensores (T3..T9, RH_3..RH_9, presión, visibilidad, punto de rocío): se
        dejaron fuera para que el formulario sea sencillo. En pruebas de validación
        no mejoraron el resultado de forma importante.
    """
    columnas_originales = list(COLUMNAS_A_RENOMBRAR.keys())
    datos_seleccionados = datos[columnas_originales].rename(columns=COLUMNAS_A_RENOMBRAR)
    return datos_seleccionados


def crear_variables_de_tiempo(datos):
    """Agrega la hora (0-23) y el día de la semana (0 = lunes, 6 = domingo)."""
    datos_con_tiempo = datos.copy()
    datos_con_tiempo["hora"] = datos_con_tiempo["fecha"].dt.hour
    datos_con_tiempo["dia_semana"] = datos_con_tiempo["fecha"].dt.day_of_week
    return datos_con_tiempo


def dividir_cronologicamente(datos):
    """
    Divide los datos en entrenamiento (primer 80 %) y prueba (último 20 %).

    No se mezclan las filas al azar: el modelo aprende con el pasado y se evalúa
    con el futuro, igual que pasaría en la vida real. Así se evita usar
    información futura durante el entrenamiento.
    """
    posicion_corte = int(len(datos) * PORCENTAJE_ENTRENAMIENTO)
    datos_entrenamiento = datos.iloc[:posicion_corte]
    datos_prueba = datos.iloc[posicion_corte:]

    print("\n=== DIVISIÓN CRONOLÓGICA ===")
    print(f"Entrenamiento: {len(datos_entrenamiento)} filas, "
          f"del {datos_entrenamiento['fecha'].min()} al {datos_entrenamiento['fecha'].max()}")
    print(f"Prueba:        {len(datos_prueba)} filas, "
          f"del {datos_prueba['fecha'].min()} al {datos_prueba['fecha'].max()}")
    return datos_entrenamiento, datos_prueba


# ---------------------------------------------------------------------------
# 3. MODELOS
# ---------------------------------------------------------------------------

def crear_modelos():
    """
    Crea los modelos que vamos a comparar.

    - Línea base (media): siempre predice el promedio del entrenamiento.
    - Línea base (mediana): siempre predice la mediana del entrenamiento.
    - Random Forest: muchos árboles de decisión que "votan" el resultado.
      min_samples_leaf=100 obliga a cada hoja a tener al menos 100 ejemplos,
      lo que evita que el modelo memorice ruido. Este valor se eligió con un
      bloque de validación dentro del entrenamiento (no con los datos de prueba).
    """
    modelos = {
        "Línea base (media)": DummyRegressor(strategy="mean"),
        "Línea base (mediana)": DummyRegressor(strategy="median"),
        "Random Forest": RandomForestRegressor(
            n_estimators=200,
            min_samples_leaf=100,
            max_features=0.6,
            random_state=SEMILLA,
            n_jobs=-1,
        ),
    }
    return modelos


def calcular_metricas(valores_reales, valores_predichos):
    """Calcula MAE, RMSE y R² y los devuelve en un diccionario."""
    mae = mean_absolute_error(valores_reales, valores_predichos)
    rmse = np.sqrt(mean_squared_error(valores_reales, valores_predichos))
    r2 = r2_score(valores_reales, valores_predichos)
    return {"MAE": mae, "RMSE": rmse, "R2": r2}


def entrenar_y_evaluar(modelos, x_entrenamiento, y_entrenamiento, x_prueba, y_prueba):
    """Entrena cada modelo con el pasado y lo evalúa con el futuro."""
    filas_metricas = []
    predicciones_por_modelo = {}

    print("\n=== ENTRENAMIENTO Y EVALUACIÓN (datos de prueba) ===")
    for nombre_modelo, modelo in modelos.items():
        modelo.fit(x_entrenamiento, y_entrenamiento)
        predicciones = modelo.predict(x_prueba)
        metricas = calcular_metricas(y_prueba, predicciones)

        print(f"{nombre_modelo:22s} MAE = {metricas['MAE']:7.2f} Wh   "
              f"RMSE = {metricas['RMSE']:7.2f} Wh   R² = {metricas['R2']:7.4f}")

        fila = {"modelo": nombre_modelo}
        fila.update(metricas)
        filas_metricas.append(fila)
        predicciones_por_modelo[nombre_modelo] = predicciones

    tabla_metricas = pd.DataFrame(filas_metricas)
    return tabla_metricas, predicciones_por_modelo


# ---------------------------------------------------------------------------
# 4. GRÁFICAS
# ---------------------------------------------------------------------------

def dar_estilo_a_ejes(eje):
    """Aplica un estilo limpio: cuadrícula suave y sin bordes innecesarios."""
    eje.spines["top"].set_visible(False)
    eje.spines["right"].set_visible(False)
    eje.spines["left"].set_color("#c2c2c2")
    eje.spines["bottom"].set_color("#c2c2c2")
    eje.tick_params(colors=COLOR_TEXTO_SECUNDARIO)
    eje.grid(axis="y", color=COLOR_CUADRICULA, linewidth=0.8)
    eje.set_axisbelow(True)


def graficar_comparacion_modelos(tabla_metricas, ruta_imagen):
    """Gráfica de barras con MAE, RMSE y R² de cada modelo."""
    colores = [COLOR_BASE_MEDIA, COLOR_BASE_MEDIANA, COLOR_RANDOM_FOREST]
    nombres_modelos = tabla_metricas["modelo"].tolist()
    titulos = {
        "MAE": "MAE (Wh) - menor es mejor",
        "RMSE": "RMSE (Wh) - menor es mejor",
        "R2": "R² - mayor es mejor",
    }

    figura, ejes = plt.subplots(1, 3, figsize=(14, 4.8))
    for eje, metrica in zip(ejes, ["MAE", "RMSE", "R2"]):
        valores = tabla_metricas[metrica].tolist()
        barras = eje.bar(nombres_modelos, valores, color=colores, width=0.6)
        eje.set_title(titulos[metrica], fontsize=12)
        eje.axhline(0, color="#c2c2c2", linewidth=1)
        eje.tick_params(axis="x", labelrotation=12, labelsize=9)
        dar_estilo_a_ejes(eje)

        # Escribimos el valor encima (o debajo, si es negativo) de cada barra.
        for barra, valor in zip(barras, valores):
            if metrica == "R2":
                texto = f"{valor:.3f}"
            else:
                texto = f"{valor:.1f}"
            alineacion = "bottom" if valor >= 0 else "top"
            eje.text(barra.get_x() + barra.get_width() / 2, valor, texto,
                     ha="center", va=alineacion, fontsize=10, color="#191919")

    figura.suptitle("EcoSmart - Comparación de modelos con datos de prueba (mayo 2016)",
                    fontsize=13)
    figura.tight_layout()
    figura.savefig(ruta_imagen, dpi=120)
    plt.close(figura)
    print(f"Gráfica guardada: {ruta_imagen}")


def graficar_predicciones(fechas_prueba, y_prueba, predicciones_rf, ruta_imagen):
    """Dos gráficas: serie de tiempo (3 días) y dispersión real vs. predicho."""
    figura, (eje_tiempo, eje_dispersion) = plt.subplots(
        2, 1, figsize=(12, 9), gridspec_kw={"height_ratios": [1, 1.2]}
    )

    # --- Parte 1: primeros 3 días del periodo de prueba (432 registros de 10 min) ---
    registros_tres_dias = 6 * 24 * 3
    eje_tiempo.plot(fechas_prueba[:registros_tres_dias], y_prueba[:registros_tres_dias],
                    color=COLOR_REAL, linewidth=1.2, label="Consumo real")
    eje_tiempo.plot(fechas_prueba[:registros_tres_dias], predicciones_rf[:registros_tres_dias],
                    color=COLOR_RANDOM_FOREST, linewidth=2, label="Predicción Random Forest")
    eje_tiempo.set_title("Consumo real vs. predicho (primeros 3 días del periodo de prueba)")
    eje_tiempo.set_ylabel("Wh cada 10 minutos")
    eje_tiempo.legend(frameon=False)
    dar_estilo_a_ejes(eje_tiempo)

    # --- Parte 2: dispersión de todo el periodo de prueba ---
    eje_dispersion.scatter(y_prueba, predicciones_rf, s=10, alpha=0.35,
                           color=COLOR_RANDOM_FOREST, edgecolors="none")
    limite = max(y_prueba.max(), predicciones_rf.max())
    eje_dispersion.plot([0, limite], [0, limite], color=COLOR_REAL, linestyle="--",
                        linewidth=1, label="Predicción perfecta (y = x)")
    eje_dispersion.set_title("Todos los datos de prueba: valor real vs. valor predicho")
    eje_dispersion.set_xlabel("Consumo real (Wh)")
    eje_dispersion.set_ylabel("Consumo predicho (Wh)")
    eje_dispersion.legend(frameon=False)
    dar_estilo_a_ejes(eje_dispersion)

    figura.tight_layout()
    figura.savefig(ruta_imagen, dpi=120)
    plt.close(figura)
    print(f"Gráfica guardada: {ruta_imagen}")


def graficar_importancia_variables(modelo_rf, ruta_imagen):
    """Barras horizontales con la importancia de cada variable en el Random Forest."""
    importancias = pd.Series(modelo_rf.feature_importances_, index=VARIABLES_ENTRADA)
    importancias = importancias.sort_values()

    figura, eje = plt.subplots(figsize=(9, 5))
    eje.barh(importancias.index, importancias.values, color=COLOR_RANDOM_FOREST, height=0.6)
    eje.set_title("Importancia de cada variable en el Random Forest")
    eje.set_xlabel("Importancia relativa (suma = 1)")
    dar_estilo_a_ejes(eje)
    eje.grid(axis="y", visible=False)
    eje.grid(axis="x", color=COLOR_CUADRICULA, linewidth=0.8)

    figura.tight_layout()
    figura.savefig(ruta_imagen, dpi=120)
    plt.close(figura)
    print(f"Gráfica guardada: {ruta_imagen}")


# ---------------------------------------------------------------------------
# 5. GUARDADO DEL MODELO
# ---------------------------------------------------------------------------

def calcular_rangos_entrenamiento(x_entrenamiento):
    """Guarda el mínimo y máximo de cada variable vista durante el entrenamiento."""
    rangos = {}
    for variable in VARIABLES_ENTRADA:
        rangos[variable] = {
            "minimo": float(x_entrenamiento[variable].min()),
            "maximo": float(x_entrenamiento[variable].max()),
        }
    return rangos


def calcular_referencias_consumo(y_entrenamiento):
    """Percentiles del consumo real, usados para clasificar en bajo / moderado / alto."""
    referencias = {
        "percentil_50": float(np.percentile(y_entrenamiento, 50)),
        "percentil_80": float(np.percentile(y_entrenamiento, 80)),
        "percentil_95": float(np.percentile(y_entrenamiento, 95)),
    }
    return referencias


def guardar_modelo(modelo_rf, datos_entrenamiento, datos_prueba):
    """
    Guarda en un solo archivo .pkl el modelo y la información que necesita la API.
    Así la aplicación web no tiene que volver a entrenar nada.
    """
    x_entrenamiento = datos_entrenamiento[VARIABLES_ENTRADA]
    y_entrenamiento = datos_entrenamiento[VARIABLE_OBJETIVO]

    paquete_modelo = {
        "modelo": modelo_rf,
        "variables_entrada": VARIABLES_ENTRADA,
        "rangos_entrenamiento": calcular_rangos_entrenamiento(x_entrenamiento),
        "referencias_consumo": calcular_referencias_consumo(y_entrenamiento),
        "periodo_entrenamiento": [
            str(datos_entrenamiento["fecha"].min()),
            str(datos_entrenamiento["fecha"].max()),
        ],
        "periodo_prueba": [
            str(datos_prueba["fecha"].min()),
            str(datos_prueba["fecha"].max()),
        ],
        "filas_entrenamiento": len(datos_entrenamiento),
        "filas_prueba": len(datos_prueba),
        "semilla": SEMILLA,
        "fecha_creacion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    CARPETA_MODELO.mkdir(exist_ok=True)
    joblib.dump(paquete_modelo, RUTA_MODELO, compress=3)
    print(f"Modelo guardado: {RUTA_MODELO}")


# ---------------------------------------------------------------------------
# PROGRAMA PRINCIPAL
# ---------------------------------------------------------------------------

def main():
    np.random.seed(SEMILLA)
    # Crea resultados/entrenamiento/graficas/ (y las carpetas intermedias) si no existen.
    CARPETA_GRAFICAS_ENTRENAMIENTO.mkdir(parents=True, exist_ok=True)

    # 1. Leer y explorar
    datos_originales = cargar_datos(RUTA_DATOS)
    analisis_exploratorio(datos_originales)

    # 2. Limpiar y preparar
    datos_limpios = limpiar_datos(datos_originales)
    datos_seleccionados = seleccionar_variables(datos_limpios)
    datos_preparados = crear_variables_de_tiempo(datos_seleccionados)

    # 3. Dividir en pasado (entrenamiento) y futuro (prueba)
    datos_entrenamiento, datos_prueba = dividir_cronologicamente(datos_preparados)
    x_entrenamiento = datos_entrenamiento[VARIABLES_ENTRADA]
    y_entrenamiento = datos_entrenamiento[VARIABLE_OBJETIVO]
    x_prueba = datos_prueba[VARIABLES_ENTRADA]
    y_prueba = datos_prueba[VARIABLE_OBJETIVO]

    # 4. Entrenar y evaluar
    modelos = crear_modelos()
    tabla_metricas, predicciones = entrenar_y_evaluar(
        modelos, x_entrenamiento, y_entrenamiento, x_prueba, y_prueba
    )

    # 5. Guardar métricas
    # utf-8-sig permite que Excel muestre bien los acentos.
    tabla_metricas.round(4).to_csv(RUTA_METRICAS, index=False, encoding="utf-8-sig")
    print(f"\nMétricas guardadas: {RUTA_METRICAS}")

    # 6. Gráficas (se guardan en resultados/entrenamiento/graficas/)
    graficar_comparacion_modelos(
        tabla_metricas, CARPETA_GRAFICAS_ENTRENAMIENTO / "comparacion_modelos.png"
    )
    graficar_predicciones(
        datos_prueba["fecha"].to_numpy(),
        y_prueba.to_numpy(),
        predicciones["Random Forest"],
        CARPETA_GRAFICAS_ENTRENAMIENTO / "predicciones.png",
    )
    modelo_rf = modelos["Random Forest"]
    graficar_importancia_variables(
        modelo_rf, CARPETA_GRAFICAS_ENTRENAMIENTO / "importancia_variables.png"
    )

    # 7. Guardar el modelo entrenado
    guardar_modelo(modelo_rf, datos_entrenamiento, datos_prueba)
    print("\nEntrenamiento terminado correctamente.")


if __name__ == "__main__":
    main()
