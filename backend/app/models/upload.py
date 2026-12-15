import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()
from app.schemas.upload import SourceType, UploadStatus


class UploadBatch(Base):
    """Historial y auditoría de cargas de archivos (RF-12)."""
    __tablename__ = "upload_batches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    sheet_name = Column(String(100), nullable=True)
    source_type = Column(Enum(SourceType, name="financial_source_type"), nullable=False, index=True)
    status = Column(Enum(UploadStatus, name="upload_batch_status"), nullable=False, index=True)

    uploaded_by = Column(String(120), nullable=False, index=True)
    uploaded_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    total_rows = Column(Integer, default=0, nullable=False)
    valid_rows = Column(Integer, default=0, nullable=False)
    error_rows = Column(Integer, default=0, nullable=False)
    ready_for_reconciliation = Column(Boolean, default=False, nullable=False)

    # Almacena resumen estructurado de errores de columnas o filas para trazabilidad
    processing_summary = Column(JSONB, nullable=True)

    records = relationship("FinancialRecord", back_populates="batch", cascade="all, delete-orphan")


class FinancialRecord(Base):
    """Registros financieros importados conservando fuente de origen (RF-08, RF-11)."""
    __tablename__ = "financial_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id = Column(UUID(as_uuid=True), ForeignKey("upload_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)

    # Diferenciación explícita Fuente A (Facturación/CxC) vs Fuente B (Bancos/Pagos) (RF-07)
    source_type = Column(Enum(SourceType, name="financial_source_type"), nullable=False, index=True)

    # Campos definidos en RF-08 (almacenados antes de normalización avanzada RF-13..RF-20)
    transaction_id = Column(String(120), nullable=True, index=True)
    invoice_number = Column(String(120), nullable=True, index=True)
    operation_date = Column(String(60), nullable=True)
    amount = Column(String(60), nullable=True)
    currency = Column(String(20), nullable=True)
    customer = Column(String(255), nullable=True)
    bank_reference = Column(String(150), nullable=True, index=True)
    payment_status = Column(String(80), nullable=True)

    # Snapshot crudo de la fila para auditoría e investigación de excepciones
    raw_payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    batch = relationship("UploadBatch", back_populates="records")