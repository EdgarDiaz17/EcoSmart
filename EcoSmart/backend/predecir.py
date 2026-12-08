"""
predecir.py - Funciones para validar datos y hacer predicciones con el modelo guardado.

La API (app.py) usa estas funciones. Aquí NO se entrena nada: solo se carga el
archivo modelo_ecosmart.pkl que creó entrenar.py.

También se puede probar solo desde la terminal:
    python backend/predecir.py
"""

import math

import joblib
import pandas as pd

from rutas import RUTA_MODELO

# Límites permitidos para cada variable del formulario.
# Son límites "físicamente razonables": si un valor está fuera, se rechaza.
# (Son más amplios que los datos de entrenamiento; para eso hay advertencias aparte.)
LIMITES_PERMITIDOS = {
    "hora": {"minimo": 0, "maximo": 23, "entero": True, "unidad": "h"},
    "dia_semana": {"minimo": 0, "maximo": 6, "entero": True, "unidad": ""},
    "temperatura_cocina": {"minimo": 0, "maximo": 40, "entero": False, "unidad": "°C"},
    "humedad_cocina": {"minimo": 0, "maximo": 100, "entero": False, "unidad": "%"},
    "temperatura_sala": {"minimo": 0, "maximo": 40, "entero": False, "unidad": "°C"},
    "humedad_sala": {"minimo": 0, "maximo": 100, "entero": False, "unidad": "%"},
    "temperatura_exterior": {"minimo": -30, "maximo": 50, "entero": False, "unidad": "°C"},
    "humedad_exterior": {"minimo": 0, "maximo": 100, "entero": False, "unidad": "%"},
    "velocidad_viento": {"minimo": 0, "maximo": 40, "entero": False, "unidad": "m/s"},
}


def cargar_modelo(ruta_modelo=RUTA_MODELO):
    """Carga el paquete guardado por entrenar.py (modelo + información extra)."""
    if not ruta_modelo.exists():
        raise FileNotFoundError(
            f"No existe {ruta_modelo}. Primero ejecuta: python backend/entrenar.py"
        )
    paquete_modelo = joblib.load(ruta_modelo)
    return paquete_modelo


def convertir_a_numero(valor):
    """Intenta convertir un valor a número decimal. Devuelve None si no se puede."""
    # bool es un tipo de número en Python (True = 1), pero no lo aceptamos.
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    # Rechazamos "nan" e "infinito", que float() sí acepta.
    if not math.isfinite(numero):
        return None
    return numero


def validar_datos(datos_recibidos):
    """
    Revisa que lleguen todas las variables, que sean números y que estén en rango.

    Devuelve dos cosas:
      - valores_validos: diccionario con los números ya convertidos.
      - errores: lista de mensajes. Si está vacía, los datos son correctos.
    """
    valores_validos = {}
    errores = []

    if not isinstance(datos_recibidos, dict):
        errores.append("Los datos deben enviarse como un objeto JSON.")
        return valores_validos, errores

    for nombre_variable, limites in LIMITES_PERMITIDOS.items():
        if nombre_variable not in datos_recibidos:
            errores.append(f"Falta la variable '{nombre_variable}'.")
            continue

        numero = convertir_a_numero(datos_recibidos[nombre_variable])
        if numero is None:
            errores.append(f"'{nombre_variable}' debe ser un número.")
            continue

        if limites["entero"] and not numero.is_integer():
            errores.append(f"'{nombre_variable}' debe ser un número entero.")
            continue

        if numero < limites["minimo"] or numero > limites["maximo"]:
            errores.append(
                f"'{nombre_variable}' debe estar entre {limites['minimo']} y "
                f"{limites['maximo']} {limites['unidad']} (recibido: {numero:g})."
            )
            continue

        valores_validos[nombre_variable] = numero

    return valores_validos, errores


def buscar_advertencias(valores, paquete_modelo):
    """
    Avisa si algún valor está fuera del rango visto durante el entrenamiento.
    El modelo puede responder, pero la predicción es menos confiable.
    """
    advertencias = []
    rangos = paquete_modelo["rangos_entrenamiento"]
    for nombre_variable, valor in valores.items():
        minimo = rangos[nombre_variable]["minimo"]
        maximo = rangos[nombre_variable]["maximo"]
        if valor < minimo or valor > maximo:
            advertencias.append(
                f"'{nombre_variable}' = {valor:g} está fuera del rango de entrenamiento "
                f"({minimo:.1f} a {maximo:.1f}). La predicción es menos confiable."
            )
    return advertencias


def crear_tabla_entrada(lista_de_valores, paquete_modelo):
    """Convierte una lista de diccionarios en un DataFrame con las columnas en orden."""
    columnas = paquete_modelo["variables_entrada"]
    tabla = pd.DataFrame(lista_de_valores, columns=columnas)
    return tabla


def predecir_consumo(valores, paquete_modelo):
    """Devuelve el consumo estimado en Wh (para un intervalo de 10 minutos)."""
    tabla = crear_tabla_entrada([valores], paquete_modelo)
    prediccion = paquete_modelo["modelo"].predict(tabla)[0]
    return float(prediccion)


def predecir_curva_diaria(valores, paquete_modelo):
    """
    Predice el consumo para las 24 horas del día, dejando fijas las demás variables.
    Sirve para dibujar la gráfica de la página web.
    """
    lista_de_valores = []
    for hora in range(24):
        valores_de_esa_hora = dict(valores)
        valores_de_esa_hora["hora"] = hora
        lista_de_valores.append(valores_de_esa_hora)

    tabla = crear_tabla_entrada(lista_de_valores, paquete_modelo)
    predicciones = paquete_modelo["modelo"].predict(tabla)

    curva = []
    for prediccion in predicciones:
        curva.append(round(float(prediccion), 2))
    return curva


def clasificar_consumo(consumo_wh, paquete_modelo):
    """
    Clasifica el consumo comparándolo con el consumo REAL histórico del entrenamiento:
      - Bajo: menor que la mediana (percentil 50).
      - Moderado: entre el percentil 50 y el 80.
      - Alto: mayor que el percentil 80.
    """
    referencias = paquete_modelo["referencias_consumo"]
    if consumo_wh < referencias["percentil_50"]:
        return "bajo"
    if consumo_wh < referencias["percentil_80"]:
        return "moderado"
    return "alto"


def hacer_prediccion_completa(datos_recibidos, paquete_modelo):
    """
    Junta todos los pasos: validar, predecir, clasificar y crear la curva diaria.
    Devuelve (resultado, errores). Si hay errores, resultado es None.
    """
    valores, errores = validar_datos(datos_recibidos)
    if errores:
        return None, errores

    consumo_wh = predecir_consumo(valores, paquete_modelo)

    # Potencia media: energía (Wh) dividida entre el tiempo (10 min = 1/6 de hora).
    potencia_media_w = consumo_wh * 6

    resultado = {
        "consumo_wh": round(consumo_wh, 2),
        "potencia_media_w": round(potencia_media_w, 1),
        "nivel": clasificar_consumo(consumo_wh, paquete_modelo),
        "referencias_consumo": paquete_modelo["referencias_consumo"],
        "curva_diaria_wh": predecir_curva_diaria(valores, paquete_modelo),
        "advertencias": buscar_advertencias(valores, paquete_modelo),
        "datos_usados": valores,
    }
    return resultado, []


# Pequeña prueba manual: python backend/predecir.py
if __name__ == "__main__":
    paquete = cargar_modelo()
    ejemplo = {
        "hora": 18,
        "dia_semana": 2,
        "temperatura_cocina": 21.5,
        "humedad_cocina": 40,
        "temperatura_sala": 20.3,
        "humedad_sala": 40,
        "temperatura_exterior": 7.4,
        "humedad_exterior": 80,
        "velocidad_viento": 4,
    }
    resultado_ejemplo, errores_ejemplo = hacer_prediccion_completa(ejemplo, paquete)
    if errores_ejemplo:
        print("Errores:", errores_ejemplo)
    else:
        print(f"Consumo estimado: {resultado_ejemplo['consumo_wh']} Wh "
              f"(nivel {resultado_ejemplo['nivel']})")
