from datetime import datetime, timezone
import pandas as pd
from sqlalchemy.orm import Session

from app.models.upload import FinancialRecord, UploadBatch
from app.schemas.upload import (
    RowValidationError,
    SourceType,
    StructureValidationErrorDetail,
    UploadResponse,
    UploadStatus,
    ValidationIssue,
)
from app.services.reconciliation.amount_validator import validate_amount
from app.services.reconciliation.currency_validator import validate_currency
from app.services.reconciliation.date_normalizer import DatePolicy, normalize_date
from app.services.reconciliation.identifier_normalizer import normalize_identifier

# Mapeo canónico RF-08 -> alias aceptados en columnas del archivo
CANONICAL_COLUMN_ALIASES: dict[str, list[str]] = {
    "transaction_id": ["transaction_id", "id_transaccion", "identificador_transaccion"],
    "invoice_number": ["invoice_number", "numero_factura", "nro_factura", "factura"],
    "operation_date": ["operation_date", "fecha", "fecha_operacion"],
    "amount": ["amount", "monto", "importe"],
    "currency": ["currency", "moneda"],
    "customer": ["customer", "cliente"],
    "bank_reference": ["bank_reference", "referencia_bancaria", "referencia"],
    "payment_status": ["payment_status", "estado_pago", "estado_del_pago", "estado"],
}

# Campos obligatorios por fuente antes de permitir conciliación (RF-10)
REQUIRED_FIELDS_BY_SOURCE: dict[SourceType, list[str]] = {
    SourceType.SOURCE_A: [
        "transaction_id",
        "invoice_number",
        "operation_date",
        "amount",
        "currency",
        "customer",
        "payment_status",
    ],
    SourceType.SOURCE_B: [
        "transaction_id",
        "operation_date",
        "amount",
        "currency",
        "bank_reference",
        "payment_status",
    ],
}


def _resolve_column_mapping(found_columns: list[str]) -> tuple[dict[str, str], list[str]]:
    """
    Comprueba existencia de las 8 columnas esperadas en RF-08 (RF-09).
    Retorna (mapa_canonico_a_columna_archivo, lista_columnas_faltantes).
    """
    resolved: dict[str, str] = {}
    missing: list[str] = []

    for canonical_field, aliases in CANONICAL_COLUMN_ALIASES.items():
        match = next((col for col in found_columns if col in aliases), None)
        if match:
            resolved[canonical_field] = match
        else:
            missing.append(canonical_field)

    return resolved, missing


def validate_and_persist_records(
    *,
    db: Session,
    df: pd.DataFrame,
    filename: str,
    sheet_name: str | None,
    source_type: SourceType,
    uploaded_by: str,
) -> UploadResponse:
    """
    Valida estructura (RF-09), campos obligatorios por fila (RF-10),
    persiste registros financieros con fuente de origen (RF-11)
    y registra el evento en el historial de cargas (RF-12).
    """
    found_columns = [c for c in df.columns if not c.startswith("__")]
    col_mapping, missing_columns = _resolve_column_mapping(found_columns)

    # 1. Validación estructural (RF-09)
    if missing_columns:
        structure_err = StructureValidationErrorDetail(
            expected_columns=list(CANONICAL_COLUMN_ALIASES.keys()),
            missing_columns=missing_columns,
            found_columns=found_columns,
        )
        batch = UploadBatch(
            filename=filename,
            sheet_name=sheet_name,
            source_type=source_type,
            status=UploadStatus.FAILED,
            uploaded_by=uploaded_by,
            uploaded_at=datetime.now(timezone.utc),
            total_rows=len(df),
            valid_rows=0,
            error_rows=len(df),
            ready_for_reconciliation=False,
            processing_summary={"structure_error": structure_err.model_dump()},
        )
        db.add(batch)
        db.commit()
        db.refresh(batch)

        return UploadResponse(
            batch_id=batch.id,
            filename=batch.filename,
            sheet_name=batch.sheet_name,
            source_type=batch.source_type,
            status=batch.status,
            uploaded_by=batch.uploaded_by,
            uploaded_at=batch.uploaded_at,
            total_rows=batch.total_rows,
            valid_rows=0,
            error_rows=batch.error_rows,
            ready_for_reconciliation=False,
            message="Error de estructura: faltan columnas esperadas. No se puede iniciar la conciliación.",
            structure_error=structure_err,
        )

    # 2. Validación de campos obligatorios fila por fila (RF-10)
    required_fields = REQUIRED_FIELDS_BY_SOURCE[source_type]
    row_errors: list[RowValidationError] = []
    records_to_insert: list[FinancialRecord] = []

    for _, row in df.iterrows():
        excel_row = int(row["__excel_row_number__"])
        canonical_row: dict[str, str | None] = {
            canonical: (None if pd.isna(row[file_col]) else str(row[file_col]))
            for canonical, file_col in col_mapping.items()
        }

        missing_in_row = [
            field for field in required_fields
            if canonical_row.get(field) is None or str(canonical_row.get(field)).strip() == ""
        ]

        date_result = normalize_date(canonical_row.get("operation_date"), DatePolicy.STRICT)
        amount_result = validate_amount(canonical_row.get("amount"))
        currency_result = validate_currency(canonical_row.get("currency"))
        normalized_identifiers = {
            field: normalize_identifier(canonical_row[field])
            for field in ("transaction_id", "invoice_number", "bank_reference")
            if canonical_row.get(field) is not None and str(canonical_row[field]).strip()
        }

        field_results = {
            "operation_date": date_result,
            "amount": amount_result,
            "currency": currency_result,
            **normalized_identifiers,
        }
        issues = [
            ValidationIssue(
                field=field,
                error_code=result.error_code,
                message=result.message,
                original_value=canonical_row.get(field),
            )
            for field, result in field_results.items()
            if not result.valid
        ]
        if missing_in_row or issues:
            row_errors.append(
                RowValidationError(
                    row_number=excel_row,
                    missing_fields=missing_in_row,
                    issues=issues,
                    raw_values=canonical_row,
                )
            )

        # Keep original source values in the model columns and raw_payload.
        # Canonical working values and findings live under a separate key.
        validation_snapshot = {
            "normalized": {
                "operation_date": date_result.value,
                "amount": amount_result.value,
                "currency": currency_result.value,
                **{field: result.value for field, result in normalized_identifiers.items()},
            },
            "issues": [issue.model_dump() for issue in issues],
        }
        raw_payload = {**canonical_row, "_validation": validation_snapshot}
        records_to_insert.append(
            FinancialRecord(
                row_number=excel_row,
                source_type=source_type,
                transaction_id=canonical_row.get("transaction_id"),
                invoice_number=canonical_row.get("invoice_number"),
                operation_date=canonical_row.get("operation_date"),
                amount=canonical_row.get("amount"),
                currency=canonical_row.get("currency"),
                customer=canonical_row.get("customer"),
                bank_reference=canonical_row.get("bank_reference"),
                payment_status=canonical_row.get("payment_status"),
                raw_payload=raw_payload,
            )
        )

    total_rows = len(df)
    valid_count = total_rows - len(row_errors)
    error_count = len(row_errors)

    # Bloquea el paso automático a conciliación si existen errores obligatorios (RF-10)
    has_errors = error_count > 0
    batch_status = UploadStatus.COMPLETED_WITH_ERRORS if has_errors else UploadStatus.COMPLETED
    ready_for_reconciliation = not has_errors and valid_count > 0

    # 3. Persistencia atómica en PostgreSQL (RF-11 y RF-12)
    batch = UploadBatch(
        filename=filename,
        sheet_name=sheet_name,
        source_type=source_type,
        status=batch_status,
        uploaded_by=uploaded_by,
        uploaded_at=datetime.now(timezone.utc),
        total_rows=total_rows,
        valid_rows=valid_count,
        error_rows=error_count,
        ready_for_reconciliation=ready_for_reconciliation,
        processing_summary={
            "row_errors_count": error_count,
            "row_errors_preview": [err.model_dump() for err in row_errors[:100]],
        },
    )

    db.add(batch)
    db.flush()  # Obtiene batch.id antes de asociar registros

    for record in records_to_insert:
        record.batch_id = batch.id

    if records_to_insert:
        db.bulk_save_objects(records_to_insert)

    db.commit()
    db.refresh(batch)

    message = (
        "Archivo procesado correctamente y listo para normalización/conciliación."
        if ready_for_reconciliation
        else f"Se detectaron {error_count} fila(s) con campos faltantes o valores inválidos. Revise las incidencias antes de conciliar."
    )

    return UploadResponse(
        batch_id=batch.id,
        filename=batch.filename,
        sheet_name=batch.sheet_name,
        source_type=batch.source_type,
        status=batch.status,
        uploaded_by=batch.uploaded_by,
        uploaded_at=batch.uploaded_at,
        total_rows=total_rows,
        valid_rows=valid_count,
        error_rows=error_count,
        ready_for_reconciliation=ready_for_reconciliation,
        message=message,
        row_errors=row_errors,
    )
