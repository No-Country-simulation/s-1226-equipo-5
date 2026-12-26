"""
Script de carga masiva de CSV hacia PostgreSQL.

Carga los archivos:
  - operaciones_sistema.csv -> financial_source = FUENTE_A
  - extracto_bancario.csv   -> financial_source = FUENTE_B

Respeta el esquema real de la base de datos:
  - file_uploads: id (serial), file_name, file_reference (UNIQUE), financial_source,
                  uploaded_by (FK users.id), uploaded_at, status (uploadstatus),
                  total_rows, processed_rows, error_rows, error_message
  - financial_records: id (serial), upload_id (FK file_uploads.id),
                       financial_source (financialsource), transaction_id,
                       invoice_number, transaction_date, amount_original,
                       currency_original, client_name, bank_reference,
                       description, bank_name, movement_type, raw_data, created_at

Comportamiento ante datos inválidos:
  - Las filas sin 'transaction_date' (columna NOT NULL) se omiten para evitar
    violaciones de integridad. Se contabilizan en 'error_rows' y el lote se marca
    como 'PARCIAL' si existen omisiones, o 'EXITOSO' si todas son válidas.

Uso dentro del contenedor:
    python /app/load_csv.py
"""

import sys
import json
import pandas as pd
from datetime import datetime, timezone
from sqlalchemy import text

# Asegura que los módulos de la aplicación sean importables desde /app
sys.path.insert(0, "/app")

from app.core.database import SessionLocal

# ---------------------------------------------------------------------------
# Configuración de mapeo: columnas canónicas -> posibles nombres en cada CSV
# ---------------------------------------------------------------------------
ALIASES = {
    "transaction_id": ["transaction_id", "id_operacion", "id_pago", "id_transaccion"],
    "invoice_number": ["invoice_number", "referencia", "referencia_pago", "numero_factura"],
    "transaction_date": ["transaction_date", "fecha", "fecha_pago"],
    "amount_original": ["amount_original", "importe", "importe_pagado", "monto"],
    "currency_original": ["currency_original", "currency", "moneda"],
    "client_name": ["client_name", "cliente", "customer"],
    "bank_reference": ["bank_reference", "referencia", "referencia_pago"],
    "bank_name": ["bank_name", "banco"],
    "description": ["description", "descripcion", "concepto"],
    "movement_type": ["movement_type", "tipo_movimiento"],
}

# Usuario por defecto para uploaded_by (debe existir en users.id)
DEFAULT_UPLOADER_ID = 3


def pick(row: pd.Series, canonical: str):
    """Devuelve el primer valor no nulo que coincida con los alias de una columna."""
    for alias in ALIASES.get(canonical, []):
        if alias in row and pd.notna(row[alias]) and str(row[alias]).strip() != "":
            return row[alias]
    return None


def parse_date(value):
    """Convierte una fecha en string/objeto a datetime.date para PostgreSQL."""
    if value is None:
        return None
    if isinstance(value, str):
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    return pd.to_datetime(value).date()


def load_csv(csv_path: str, filename: str, file_reference: str, financial_source: str):
    """
    Carga un archivo CSV en la base de datos.

    :param csv_path: Ruta absoluta del CSV dentro del contenedor.
    :param filename: Nombre del archivo para file_uploads.file_name.
    :param file_reference: Referencia única para file_uploads.file_reference.
    :param financial_source: Valor del enum 'financialsource' (FUENTE_A / FUENTE_B).
    """
    # 1) Lectura del archivo CSV y diagnóstico inicial de estructura
    df = pd.read_csv(csv_path)
    print(f"[load] {csv_path}: {len(df)} filas, columnas: {list(df.columns)}")

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)

        # 2) Registro del lote en 'file_uploads' para obtener el upload_id (FK)
        #    Se inicializa con estado provisional; se actualizará tras la inserción.
        upload_id = db.execute(
            text(
                """
                INSERT INTO file_uploads
                    (file_name, file_reference, financial_source, uploaded_by,
                     uploaded_at, status, total_rows, processed_rows, error_rows)
                VALUES
                    (:file_name, :file_reference, :financial_source, :uploaded_by,
                     :uploaded_at, CAST(:status AS uploadstatus), :total_rows,
                     :processed_rows, :error_rows)
                RETURNING id
                """
            ),
            {
                "file_name": filename,
                "file_reference": file_reference,
                "financial_source": financial_source,
                "uploaded_by": DEFAULT_UPLOADER_ID,
                "uploaded_at": now,
                "status": "PROCESANDO",
                "total_rows": len(df),
                "processed_rows": 0,
                "error_rows": 0,
            },
        ).scalar()

        # 3) Plantilla SQL de inserción para 'financial_records'
        #    Los enums se castean explícitamente para asegurar compatibilidad de tipos.
        insert_sql = text(
            """
            INSERT INTO financial_records (
                upload_id, financial_source, transaction_id, invoice_number,
                transaction_date, amount_original, currency_original,
                client_name, bank_reference, description, bank_name,
                movement_type, raw_data, created_at
            ) VALUES (
                :upload_id, CAST(:financial_source AS financialsource),
                :transaction_id, :invoice_number,
                :transaction_date, :amount_original,
                CAST(:currency_original AS currency),
                :client_name, :bank_reference, :description, :bank_name,
                :movement_type, :raw_data, :created_at
            )
            """
        )

        # 4) Normalización y validación de filas antes de insertar
        #    - Se preserva la fila original completa en 'raw_data' (JSON) para trazabilidad.
        #    - Se omiten filas sin 'transaction_date' por restricción NOT NULL en BD.
        rows_to_insert = []
        skipped = 0

        for _, row in df.iterrows():
            payload = {
                k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()
            }

            t_date = parse_date(pick(row, "transaction_date"))
            if t_date is None:
                # Fila inválida: sin fecha obligatoria -> se omite y se contabiliza como error
                skipped += 1
                continue

            rows_to_insert.append(
                {
                    "upload_id": upload_id,
                    "financial_source": financial_source,
                    "transaction_id": str(pick(row, "transaction_id") or ""),
                    "invoice_number": pick(row, "invoice_number"),
                    "transaction_date": t_date,
                    "amount_original": pick(row, "amount_original") or 0,
                    "currency_original": pick(row, "currency_original") or "MXN",
                    "client_name": pick(row, "client_name"),
                    "bank_reference": pick(row, "bank_reference"),
                    "description": pick(row, "description"),
                    "bank_name": pick(row, "bank_name"),
                    "movement_type": pick(row, "movement_type"),
                    "raw_data": json.dumps(payload, ensure_ascii=False),
                    "created_at": now,
                }
            )

        # 5) Inserción masiva en 'financial_records'
        if rows_to_insert:
            db.execute(insert_sql, rows_to_insert)

        # 6) Actualización de contadores y estado final del lote en 'file_uploads'
        #    - EXITOSO: todas las filas procesadas sin errores.
        #    - PARCIAL: algunas filas fueron omitidas por datos inválidos.
        db.execute(
            text(
                """
                UPDATE file_uploads
                   SET total_rows = :total,
                       processed_rows = :processed,
                       error_rows = :errors,
                       status = CAST(:status AS uploadstatus)
                 WHERE id = :upload_id
                """
            ),
            {
                "total": len(df),
                "processed": len(rows_to_insert),
                "errors": skipped,
                "status": "PARCIAL" if skipped else "EXITOSO",
                "upload_id": upload_id,
            },
        )

        # 7) Confirmación de la transacción
        db.commit()
        print(
            f"[load] OK: upload_id={upload_id}, insertados={len(rows_to_insert)}, "
            f"omitidos={skipped} ({financial_source})"
        )

    except Exception as exc:
        # Rollback ante cualquier error para no dejar registros parciales huérfanos
        db.rollback()
        print(f"[load] ERROR cargando {csv_path}: {exc}")
        raise
    finally:
        # Cierre garantizado de la sesión de base de datos
        db.close()


if __name__ == "__main__":
    # Orquestación de carga: FUENTE_A (sistema) y FUENTE_B (banco)
    load_csv(
        "/app/operaciones_sistema.csv",
        "operaciones_sistema.csv",
        "OPERACIONES_SISTEMA_001",
        "FUENTE_A",
    )
    load_csv(
        "/app/extracto_bancario.csv",
        "extracto_bancario.csv",
        "EXTRACTO_BANCARIO_001",
        "FUENTE_B",
    )
    print("[load] Carga completada.")