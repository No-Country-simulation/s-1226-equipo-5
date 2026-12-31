from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    SOURCE_A = "SOURCE_A"  # Facturación y cuentas por cobrar
    SOURCE_B = "SOURCE_B"  # Movimientos bancarios y pagos procesados


class UploadStatus(str, Enum):
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
    FAILED = "FAILED"


class ValidationIssue(BaseModel):
    field: str
    error_code: str
    message: str
    original_value: Any = None


class RowValidationError(BaseModel):
    row_number: int = Field(..., description="Fila exacta en el archivo Excel (considerando encabezado en fila 1)")
    missing_fields: list[str] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)
    raw_values: dict[str, Any] | None = None


class StructureValidationErrorDetail(BaseModel):
    expected_columns: list[str]
    missing_columns: list[str]
    found_columns: list[str]


class UploadResponse(BaseModel):
    batch_id: UUID
    filename: str
    sheet_name: str | None = None
    source_type: SourceType
    status: UploadStatus
    uploaded_by: str
    uploaded_at: datetime
    total_rows: int
    valid_rows: int
    error_rows: int
    ready_for_reconciliation: bool
    message: str
    structure_error: StructureValidationErrorDetail | None = None
    row_errors: list[RowValidationError] = Field(default_factory=list)

    class Config:
        from_attributes = True
