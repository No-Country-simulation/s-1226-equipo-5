"""
Carga los CSV del dataset en las tablas reales:
  - file_uploads
  - financial_records
Usa el esquema real de PostgreSQL (enums FUENTE_A/FUENTE_B, currency COP, paymentstatus).
Ejecutar dentro del contenedor api:
    docker compose exec api python /app/load_csv.py
"""

import json
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, "/app")

from app.core.database import SessionLocal
from sqlalchemy import text

UPLOADED_BY_USER_ID = 3  # id real en tabla users
DEFAULT_CURRENCY = "COP"

SOURCE_A = {
    "file": "/app/operaciones_sistema.csv",
    "file_name": "operaciones_sistema.csv",
    "file_reference": "CSV-FUENTE-A-20261219",
    "financial_source": "FUENTE_A",
    "id_col": "id_operacion",
    "date_col": "fecha",
    "amount_col": "importe",
    "invoice_col": "referencia",
    "client_col": "cliente",
    "desc_col": "descripcion",
    "bank_col": None,
    "bank_ref_col": None,
    "mov_col": None,
    "payment_status": "PENDIENTE",
}

SOURCE_B = {
    "file": "/app/extracto_bancario.csv",
    "file_name": "extracto_bancario.csv",
    "file_reference": "CSV-FUENTE-B-20261219",
    "financial_source": "FUENTE_B",
    "id_col": "id_pago",
    "date_col": "fecha_pago",
    "amount_col": "importe_pagado",
    "invoice_col": "referencia_pago",
    "client_col": None,
    "desc_col": "concepto",
    "bank_col": "banco",
    "bank_ref_col": "referencia_pago",
    "mov_col": "tipo_movimiento",
    "payment_status": "CONCILIADO",
}


def clean(v):
    if pd.isna(v):
        return None
    s = str(v).strip()
    return s if s != "" else None


def load_source(db, cfg):
    df = pd.read_csv(cfg["file"], encoding="utf-8")
    print(f"[load] {cfg['file_name']}: {len(df)} filas, columnas={list(df.columns)}")

    # Insertar cabecera en file_uploads y obtener id
    insert_upload_sql = text("""
        INSERT INTO file_uploads
            (file_name, file_reference, financial_source, uploaded_by, uploaded_at,
             status, total_rows, processed_rows, error_rows, error_message)
        VALUES
            (:file_name, :file_reference, CAST(:financial_source AS financialsource),
             :uploaded_by, :uploaded_at, CAST(:status AS uploadstatus),
             :total_rows, :processed_rows, :error_rows, NULL)
        RETURNING id
    """)
    upload_id = db.execute(insert_upload_sql, {
        "file_name": cfg["file_name"],
        "file_reference": cfg["file_reference"],
        "financial_source": cfg["financial_source"],
        "uploaded_by": UPLOADED_BY_USER_ID,
        "uploaded_at": datetime.now(),
        "status": "EXITOSO",
        "total_rows": len(df),
        "processed_rows": len(df),
        "error_rows": 0,
    }).scalar_one()

    insert_record_sql = text("""
        INSERT INTO financial_records
            (upload_id, financial_source, transaction_id, invoice_number,
             transaction_date, amount_original, currency_original,
             amount_converted, exchange_rate, currency_converted,
             client_name, bank_reference, description, bank_name,
             movement_type, payment_status, raw_data, created_at)
        VALUES
            (:upload_id, CAST(:financial_source AS financialsource),
             :transaction_id, :invoice_number,
             CAST(:transaction_date AS date), :amount_original,
             CAST(:currency_original AS currency),
             :amount_converted, :exchange_rate,
             CAST(:currency_converted AS currency),
             :client_name, :bank_reference, :description, :bank_name,
             :movement_type, CAST(:payment_status AS paymentstatus),
             :raw_data, :created_at)
    """)

    records = []
    for _, row in df.iterrows():
        raw = {k: clean(v) for k, v in row.to_dict().items()}
        tx_id = clean(row[cfg["id_col"]])
        inv = clean(row[cfg["invoice_col"]]) if cfg["invoice_col"] else None
        date_val = clean(row[cfg["date_col"]])
        amount_val = float(row[cfg["amount_col"]])
        client = clean(row[cfg["client_col"]]) if cfg["client_col"] else None
        desc = clean(row[cfg["desc_col"]]) if cfg["desc_col"] else None
        bank = clean(row[cfg["bank_col"]]) if cfg["bank_col"] else None
        bank_ref = clean(row[cfg["bank_ref_col"]]) if cfg["bank_ref_col"] else None
        mov = clean(row[cfg["mov_col"]]) if cfg["mov_col"] else None

        records.append({
            "upload_id": upload_id,
            "financial_source": cfg["financial_source"],
            "transaction_id": tx_id,
            "invoice_number": inv,
            "transaction_date": date_val,
            "amount_original": amount_val,
            "currency_original": DEFAULT_CURRENCY,
            "amount_converted": None,
            "exchange_rate": None,
            "currency_converted": None,
            "client_name": client,
            "bank_reference": bank_ref,
            "description": desc,
            "bank_name": bank,
            "movement_type": mov,
            "payment_status": cfg["payment_status"],
            "raw_data": json.dumps(raw, ensure_ascii=False),
            "created_at": datetime.now(),
        })

    db.execute(insert_record_sql, records)
    db.commit()
    print(f"[load] OK {cfg['file_name']} -> upload_id={upload_id}, registros={len(records)}")
    return upload_id, len(records)


def main():
    db = SessionLocal()
    try:
        load_source(db, SOURCE_A)
        load_source(db, SOURCE_B)
        print("[load] Carga completada.")
    except Exception as e:
        db.rollback()
        print(f"[load] ERROR: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()