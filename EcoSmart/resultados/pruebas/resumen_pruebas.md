# Resumen de pruebas de EcoSmart

- Fecha de ejecución: 2026-12-08 15:54:15
- Resultado: **6 de 6 pruebas aprobadas**
- Generado automáticamente por `backend/pruebas.py`.

| Prueba | Descripción | HTTP | Estado |
|---|---|---|---|
| Caso 1 | Valores normales (miércoles 18:00, clima promedio del dataset) | 200 | APROBADA |
| Caso 2 | Temperatura y humedad elevadas (sábado 14:00, 26-28 °C, 55-95 % HR) | 200 | APROBADA |
| Caso 3 | Datos incorrectos (hora 25, texto, humedad 150 %, variable faltante) | 400 | APROBADA |
| Adicional A | Petición sin JSON a /api/predecir | 400 | APROBADA |
| Adicional B | La página principal carga | 200 | APROBADA |
| Adicional C | La ruta /api/metricas devuelve las métricas reales | 200 | APROBADA |

## Detalle de cada prueba

### Caso 1 — APROBADA

- **Descripción:** Valores normales (miércoles 18:00, clima promedio del dataset)
- **Código HTTP:** 200
- **Obtenido:** 179.66 Wh, nivel 'alto', 0 advertencias; modelo directo = 179.66 Wh
- **Esperado:** HTTP 200, consumo entre 10 y 1080 Wh, igual al modelo directo, sin advertencias

![Curva de 24 h de Caso 1](graficas/caso_1_curva_24h.png)

### Caso 2 — APROBADA

- **Descripción:** Temperatura y humedad elevadas (sábado 14:00, 26-28 °C, 55-95 % HR)
- **Código HTTP:** 200
- **Obtenido:** 153.58 Wh, nivel 'alto', 3 advertencias de rango
- **Esperado:** HTTP 200 con predicción válida (se esperan advertencias si se sale del rango de entrenamiento)

![Curva de 24 h de Caso 2](graficas/caso_2_curva_24h.png)

### Caso 3 — APROBADA

- **Descripción:** Datos incorrectos (hora 25, texto, humedad 150 %, variable faltante)
- **Código HTTP:** 400
- **Obtenido:** Datos no válidos. -> 'hora' debe estar entre 0 y 23 h (recibido: 25). | 'temperatura_cocina' debe ser un número. | 'humedad_exterior' debe estar entre 0 y 100 % (recibido: 150). | Falta la variable 'velocidad_viento'.
- **Esperado:** HTTP 400 con 4 mensajes de error y sin predicción

### Adicional A — APROBADA

- **Descripción:** Petición sin JSON a /api/predecir
- **Código HTTP:** 400
- **Obtenido:** Envía los datos en formato JSON.
- **Esperado:** HTTP 400 con mensaje de error

### Adicional B — APROBADA

- **Descripción:** La página principal carga
- **Código HTTP:** 200
- **Obtenido:** 18078 caracteres de HTML, contiene 'EcoSmart': True
- **Esperado:** HTTP 200 y el texto 'EcoSmart'

### Adicional C — APROBADA

- **Descripción:** La ruta /api/metricas devuelve las métricas reales
- **Código HTTP:** 200
- **Obtenido:** Modelos: Línea base (media), Línea base (mediana), Random Forest
- **Esperado:** HTTP 200 e incluye 'Random Forest'
