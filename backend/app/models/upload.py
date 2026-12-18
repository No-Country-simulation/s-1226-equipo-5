# =============================================================================
# backend/app/models/upload.py
# Modelos ORM para la Ingesta y Almacenamiento de Datos Financieros
# =============================================================================
# Propósito:
#   Define las entidades de base de datos encargadas de registrar los lotes de
#   archivos cargados (Excel/CSV) y las transacciones financieras extraídas,
#   preservando la trazabilidad completa (RF-08, RF-11, RF-12).
# =============================================================================

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

# Importación de la Base declarativa compartida del proyecto.
# CRÍTICO: No crear una declarative_base() local; de lo contrario, SQLAlchemy
# generaría metadatos separados y Alembic no detectaría las tablas en conjunto.
from app.core.database import Base

# Importación de enumeraciones de dominio desde la capa de esquemas (Pydantic/DTO)
from app.schemas.upload import SourceType, UploadStatus


class UploadBatch(Base):
    """
    Historial y auditoría de cargas de archivos (RF-12).

    Representa un lote de importación (un archivo y una hoja específica)
    junto con sus métricas de procesamiento, estado actual y trazabilidad
    del usuario que realizó la carga.
    """

    __tablename__ = "upload_batches"

    # --- Identificación y Metadatos del Archivo ---
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Identificador único del lote de carga (UUID v4).",
    )
    filename = Column(
        String(255),
        nullable=False,
        comment="Nombre original del archivo cargado por el usuario.",
    )
    sheet_name = Column(
        String(100),
        nullable=True,
        comment="Nombre de la hoja de cálculo procesada (si aplica para Excel).",
    )
    source_type = Column(
        Enum(SourceType, name="financial_source_type"),
        nullable=False,
        index=True,
        comment="Fuente de origen: Facturación/CxC o Bancos/Pagos (RF-07).",
    )
    status = Column(
        Enum(UploadStatus, name="upload_batch_status"),
        nullable=False,
        index=True,
        comment="Estado actual del ciclo de vida del procesamiento del lote.",
    )

    # --- Trazabilidad y Auditoría de Usuario ---
    uploaded_by = Column(
        String(120),
        nullable=False,
        index=True,
        comment="Usuario o identificador que realizó la carga (auditoría).",
    )
    uploaded_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Marca de tiempo UTC de la carga del archivo.",
    )

    # --- Métricas de Procesamiento ---
    total_rows = Column(
        Integer,
        default=0,
        nullable=False,
        comment="Total de filas detectadas en el archivo fuente.",
    )
    valid_rows = Column(
        Integer,
        default=0,
        nullable=False,
        comment="Cantidad de filas que pasaron las validaciones de formato/negocio.",
    )
    error_rows = Column(
        Integer,
        default=0,
        nullable=False,
        comment="Cantidad de filas rechazadas por errores de formato o negocio.",
    )
    ready_for_reconciliation = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="Flag que indica si el lote está listo para el motor de conciliación.",
    )

    # Almacena resumen estructurado de errores de columnas o filas para trazabilidad
    processing_summary = Column(
        JSONB,
        nullable=True,
        comment="Resumen JSON con detalles de errores y advertencias del procesamiento.",
    )

    # --- Relaciones ORM ---
    # Relación uno-a-muchos con los registros financieros extraídos.
    # 'cascade="all, delete-orphan"' asegura que al eliminar un lote se eliminen sus registros.
    records = relationship(
        "FinancialRecord",
        back_populates="batch",
        cascade="all, delete-orphan",
        doc="Registros financieros asociados a este lote de carga.",
    )

    # Relación unidireccional de solo lectura con User.
    # Se enlaza por coincidencia entre uploaded_by (String) y User.email (String).
    # No usa back_populates para evitar conflictos de mapeo con User.uploads.
    user = relationship(
        "User",
        primaryjoin="foreign(UploadBatch.uploaded_by) == User.email",
        viewonly=True,
        doc="Usuario que realizó la carga (relación de solo lectura por email).",
    )


class FinancialRecord(Base):
    """
    Registros financieros importados conservando fuente de origen (RF-08, RF-11).

    Almacena cada fila individual extraída de un lote, manteniendo los campos
    en bruto antes de la normalización avanzada (RF-13..RF-20) para auditoría.
    """

    __tablename__ = "financial_records"

    # --- Identificación y Relación con el Lote ---
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Identificador único del registro financiero (UUID v4).",
    )
    batch_id = Column(
        UUID(as_uuid=True),
        ForeignKey("upload_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="FK al lote de carga al que pertenece este registro.",
    )
    row_number = Column(
        Integer,
        nullable=False,
        comment="Número de fila original dentro del archivo fuente (trazabilidad).",
    )

    # Diferenciación explícita Fuente A (Facturación/CxC) vs Fuente B (Bancos/Pagos) (RF-07)
    source_type = Column(
        Enum(SourceType, name="financial_source_type"),
        nullable=False,
        index=True,
        comment="Fuente de origen del registro (Facturación o Bancos).",
    )

    # --- Campos de Negocio (RF-08) ---
    # Almacenados en texto antes de la normalización avanzada para preservar el dato original.
    transaction_id = Column(
        String(120),
        nullable=True,
        index=True,
        comment="ID de transacción bancaria o interna.",
    )
    invoice_number = Column(
        String(120),
        nullable=True,
        index=True,
        comment="Número de factura o documento de cuenta por cobrar.",
    )
    operation_date = Column(
        String(60),
        nullable=True,
        comment="Fecha de operación en formato original del archivo.",
    )
    amount = Column(
        String(60),
        nullable=True,
        comment="Monto de la transacción en formato original (sin normalizar).",
    )
    currency = Column(
        String(20),
        nullable=True,
        comment="Código o símbolo de moneda original.",
    )
    customer = Column(
        String(255),
        nullable=True,
        comment="Nombre o identificador del cliente/proveedor.",
    )
    bank_reference = Column(
        String(150),
        nullable=True,
        index=True,
        comment="Referencia bancaria o número de confirmación.",
    )
    payment_status = Column(
        String(80),
        nullable=True,
        comment="Estado de pago reportado en el archivo fuente.",
    )

    # --- Datos Crudos y Auditoría ---
    # Snapshot crudo de la fila para auditoría e investigación de excepciones
    raw_payload = Column(
        JSONB,
        nullable=True,
        comment="Copia exacta de la fila original en formato JSON para auditoría.",
    )
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Marca de tiempo UTC de creación del registro en base de datos.",
    )

    # --- Relaciones ORM ---
    batch = relationship(
        "UploadBatch",
        back_populates="records",
        doc="Lote de carga al que pertenece este registro.",
    )


# =============================================================================
# Alias de Compatibilidad y Exportación Pública
# =============================================================================
# Se exporta 'UploadFile' como alias de 'UploadBatch' para satisfacer la
# importación centralizada en app/models/__init__.py y evitar rupturas en
# módulos que esperen dicho nombre (verificado según requerimiento).
UploadFile = UploadBatch

# Definición de la API pública del módulo para evitar contaminación de namespace.
__all__ = [
    "Base",
    "UploadBatch",
    "UploadFile",
    "FinancialRecord",
]