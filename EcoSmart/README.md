# EcoSmart

Predicción de consumo eléctrico en casa con Machine Learning (proyecto de Fundamentos de Inteligencia Artificial).

## 1. Qué es EcoSmart
Es una app web en Flask que estima el consumo de electrodomésticos (en Wh cada 10 minutos) usando un modelo Random Forest. Con la hora, el día de la semana, temperatura, humedad y viento, muestra:
- Consumo estimado en Wh (10 minutos) y potencia promedio en W.
- Nivel: bajo, moderado o alto.
- Gráfica del consumo en 24 horas.

## 2. Qué problema resuelve
Muchas familias ven su consumo eléctrico hasta que llega el recibo y no saben en qué horas gastan más. Esto ayuda a ver en qué horarios sube el consumo, planear el uso de aparatos y entender cómo funciona un modelo de regresión. Sirve para estudiantes, profesores y gente interesada en el tema.

## 3. Objetivo general
Hacer una app web con aprendizaje supervisado para estimar el consumo de electrodomésticos según variables de tiempo y clima.
Meta: que Random Forest supere a la línea base (`DummyRegressor` con la media) en MAE, RMSE y R² en datos de prueba posteriores. Cumplido (ver sección 13).

## 4. Técnica de IA
- Tipo: aprendizaje supervisado (regresión), porque el consumo es un número continuo (Wh) y tenemos datos históricos con su valor real.
- Algoritmo: `RandomForestRegressor` de scikit-learn con `n_estimators=200`, `min_samples_leaf=100`, `max_features=0.6` y `random_state=42`. Usa 200 árboles promediados, capta relaciones no lineales y `min_samples_leaf=100` ayuda a no memorizar ruido.
- Líneas base: `DummyRegressor(strategy="mean")` y `DummyRegressor(strategy="median")`.

## 5. Dataset
- Nombre: Appliances Energy Prediction
- Fuente: UCI Machine Learning Repository (`https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction`)
- Autor: Luis Candanedo (14/02/2017), DOI: `https://doi.org/10.24432/C5VC8G`, licencia CC BY 4.0.
- Tamaño: 19,735 registros cada 10 minutos, del 11 de enero al 27 de mayo de 2016 (~4.5 meses), sin valores nulos.
- Origen: una vivienda de bajo consumo en Bélgica (sensores ZigBee dentro, medidor m-bus cada 10 min y clima del aeropuerto de Chièvres).

Cita:
Candanedo, L. (2017). Appliances Energy Prediction [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5VC8G
Candanedo, L. M., Feldheim, V., & Deramaix, D. (2017). Data driven prediction models of energy use of appliances in a low-energy house. Energy and Buildings, 140.

## 6. Variables usadas
Objetivo: `Appliances` -> `consumo_wh` (Wh en 10 minutos).

Entradas (9):
- `hora` (`date`, 0–23)
- `dia_semana` (`date`, 0 = lunes a 6 = domingo)
- `temperatura_cocina` (`T1`, °C)
- `humedad_cocina` (`RH_1`, %)
- `temperatura_sala` (`T2`, °C)
- `humedad_sala` (`RH_2`, %)
- `temperatura_exterior` (`T_out`, °C)
- `humedad_exterior` (`RH_out`, %)
- `velocidad_viento` (`Windspeed`, m/s)

Excluidas:
- `lights`: es parte del consumo de la casa, causaría fuga de datos.
- `rv1` y `rv2`: columnas aleatorias del dataset.
- `date` completa: solo se saca `hora` y `dia_semana` para no depender de fechas exactas.
- Sin valores pasados/futuros (*lags*): solo usa datos del mismo momento.
- Otros sensores (T3–T9, RH_3–RH_9, presión, visibilidad, punto de rocío): se omitieron para mantener simple el formulario sin ganar mejoras grandes en validación.

## 7. Estructura del proyecto
```text
EcoSmart/
├── backend/
│   ├── app.py
│   ├── entrenar.py
│   ├── predecir.py
│   ├── pruebas.py
│   ├── rutas.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── script.js
├── datos/
│   └── energydata_complete.csv
├── resultados/
│   ├── entrenamiento/
│   │   ├── metricas.csv
│   │   ├── salida_entrenamiento.txt
│   │   └── graficas/
│   │       ├── comparacion_modelos.png
│   │       ├── predicciones.png
│   │       └── importancia_variables.png
│   └── pruebas/
│       ├── resultados_pruebas.csv
│       ├── resumen_pruebas.md
│       └── graficas/
│           ├── caso_1_curva_24h.png
│           └── caso_2_curva_24h.png
├── modelo/
│   └── modelo_ecosmart.pkl
├── README.md
└── .gitignore