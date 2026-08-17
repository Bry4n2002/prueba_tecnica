# Prueba Técnica — Resumen de Transacciones Aprobadas

Pipeline en Python que procesa un dataset de transacciones (JSON Lines),
aplana los campos anidados del método de pago, y genera un resumen agregado
de transacciones **aprobadas** por fecha y BIN de tarjeta, exportado en
formato Parquet.

## Estructura del proyecto

```
prueba_tecnica/
├── raw/
│   ├── input/
│   │   └── transactions_50k.jsonl   # dataset de entrada (transacciones crudas)
│   └── output/
│       └── resumen.parquet          # resultado generado por el pipeline
├── src/
│   └── main.py                      # lógica del pipeline
├── run.py                           # punto de entrada
├── requirements.txt
└── README.md
```

## Requisitos

- Python 3.11+
- Dependencias con versiones fijas en `requirements.txt`:
  - `pandas==3.0.5`
  - `pyarrow==25.0.0`

## Instalación

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

## Uso

Coloca el archivo de entrada en `raw/input/transactions_50k.jsonl` y ejecuta:

```bash
python run.py
```

Esto genera `raw/output/resumen.parquet` con las columnas:

| Columna | Descripción |
|---|---|
| `date` | Fecha y hora original de la transacción |
| `anio`, `mes`, `dia` | Componentes de la fecha, extraídos de `created_at` |
| `card_bin` | BIN (primeros dígitos) de la tarjeta |
| `cantidad_transacciones_aprobadas` | Cantidad de transacciones con `status == APPROVED` |
| `monto_total_aprobado` | Suma de `amount_in_cents` de las transacciones aprobadas |

## Pipeline (`src/main.py`)

1. **`load_data`**: lee el `.jsonl` y aplana los campos anidados de
   `payment_method_type` (ej. `payment_method_type.extra.bin`) en columnas planas.
2. **`rename_columns`**: renombra las columnas aplanadas a nombres más legibles
   (`card_bin`, `payment_type`, `installments`, etc.).
3. **`parse_date`**: convierte `created_at` (formato `YYYY-MM-DD HH:MM:SS`) a
   `datetime` y deriva las columnas `dia`, `mes`, `anio`.
4. **`aggregate_data`**: filtra únicamente transacciones con `status == APPROVED`
   y agrega cantidad y monto total por fecha y `card_bin`.
5. **`save_to_parquet`**: guarda el resumen resultante en `raw/output/resumen.parquet`.

## Supuestos

- **Valor de "aprobada"**: se asume que una transacción está aprobada cuando
  `status == "APPROVED"` (valor tomado del dataset provisto). Si la fuente de
  datos usa otro valor u otro idioma para ese estado, hay que ajustarlo en
  `aggregate_data`.
- **Formato de fecha**: se asume que `created_at` llega siempre en formato
  `YYYY-MM-DD HH:MM:SS` (ej. `2024-07-03 16:12:37`) y en una única zona
  horaria implícita (no se hace conversión de timezone).
- **Moneda y unidad de monto**: se asume que `amount_in_cents` está en una
  única moneda para todo el dataset y en centavos, por lo que se suma
  directamente sin conversión de unidades ni de tipo de cambio.
- **Nivel de agregación**: `aggregate_data` agrupa por `date` (marca de
  tiempo completa, con hora/minuto/segundo) además de `anio`, `mes`, `dia` y
  `card_bin`. Esto significa que el resumen agrega por **instante exacto de
  transacción**, no por día calendario; dos transacciones del mismo día pero
  distinto segundo generan filas separadas. Se documenta como supuesto de
  diseño heredado del código original, no como agregación diaria real.
- **Esquema del dataset de entrada**: se asume que todos los registros del
  `.jsonl` tienen la misma estructura anidada bajo `payment_method_type`
  (mismos campos que se listan en `columns_dict` dentro de `main()`). No se
  contemplan registros con campos faltantes o con métodos de pago distintos
  a `CARD`.
- **Volumen de datos**: se asume que el dataset completo cabe en memoria, ya
  que se procesa con pandas sin lectura por chunks (probado con ~50k
  transacciones).
- **Rutas fijas**: se asume una estructura de carpetas fija (`raw/input/` y
  `raw/output/`) relativa al directorio desde donde se ejecuta `run.py`, y
  que `raw/output/` ya existe antes de correr el pipeline (no se crea
  automáticamente).
