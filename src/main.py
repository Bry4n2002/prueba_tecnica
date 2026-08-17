"""Pipeline de agregación de transacciones aprobadas por día y BIN de tarjeta.

Lee transacciones en formato JSON Lines, aplana los campos anidados de
``payment_method_type``, deriva columnas de fecha y genera un resumen
(cantidad y monto aprobado) agrupado por fecha y BIN, guardado en Parquet.
"""

import pandas as pd
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)

def load_data(path: str) -> pd.DataFrame:
    """Carga un archivo JSON Lines y aplana sus campos anidados en columnas."""

    data = pd.read_json(path, lines=True)

    data_normalized = pd.json_normalize(data.to_dict("records"))

    return data_normalized


def rename_columns(columns: dict, data: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas de ``data`` según el mapeo {nombre_actual: nombre_nuevo}."""
    for key in columns.keys():
        data.rename(columns={key: columns[key]}, inplace=True)
    return data


def parse_date(data: pd.DataFrame) -> pd.DataFrame:
    """Convierte ``created_at`` a datetime y agrega columnas dia/mes/anio.

    ``created_at`` llega en formato ``YYYY-MM-DD HH:MM:SS`` (ej.
    ``2024-07-03 16:12:37``), por lo que se usa ese formato explícito en
    lugar de ``%d/%m/%Y %H:%M:%S``, que no coincide con los datos y hace
    fallar ``pd.to_datetime`` con ``ValueError``.
    """
    data['date'] = pd.to_datetime(
        data['created_at'],
        format='%Y-%m-%d %H:%M:%S'
    )

    data['dia'] = data['date'].dt.day
    data['mes'] = data['date'].dt.month
    data['anio'] = data['date'].dt.year

    return data


def aggregate_data(list_columns: list, data: pd.DataFrame) -> pd.DataFrame:
    """Filtra transacciones APPROVED y agrega cantidad/monto por ``list_columns``."""
    approve = data[data['status'] == 'APPROVED']
    resumen = (
        approve
        .groupby(list_columns)
        .agg(
            cantidad_transacciones_aprobadas=('id', 'count'),
            monto_total_aprobado=('amount_in_cents', 'sum')
        )
        .reset_index()
    )
    return resumen


def save_to_parquet(data: pd.DataFrame, path_output: str) -> None:
    """Guarda un DataFrame en formato Parquet usando el motor pyarrow."""
    data.to_parquet(path_output, engine='pyarrow', index=False)


def main():
    try:

        """Ejecuta el pipeline completo: carga, transforma, agrega y exporta."""

        logger.info("Iniciando pipeline de agregación de transacciones aprobadas.")
        path = 'raw\\input\\transactions_50k.jsonl'
        logger.info(f"Cargando datos desde {path}.")

        logger.info("Cargando datos desde archivo JSON Lines.")
        data = load_data(path)

        columns_dict = {
            "payment_method_type.type": "payment_type",
            "payment_method_type.extra.bin": "card_bin",
            "payment_method_type.extra.card_holder": "card_holder",
            "payment_method_type.extra.is_three_ds": "is_three_ds",
            "payment_method_type.extra.unique_code": "unique_code",
            "payment_method_type.extra.three_ds_auth_type": "three_ds_auth_type",
            "payment_method_type.extra.external_identifier": "external_identifier",
            "payment_method_type.extra.processor_response_code": "processor_response_code",
            "payment_method_type.extra.authorizer_transaction_id": "authorizer_transaction_id",
            "payment_method_type.installments": "installments",
        }

    
        logger.info("Renombrando columnas.")
        data = rename_columns(columns_dict, data)
        data = parse_date(data)
        logger.info("Agrupando datos")
        resumen = aggregate_data(['date', 'anio', 'mes', 'dia', 'card_bin'], data)
        logger.info("Guardando datos en formato Parquet")
        save_to_parquet(resumen, 'raw\\output\\resumen.parquet')

    except Exception as e:
        logger.error(f"Error: {e}")