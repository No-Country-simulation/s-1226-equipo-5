# =============================================================================
# backend/app/models/reconciliation.py
# Modelos ORM para conciliación financiera
# =============================================================================
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models import Base
import enum


# =============================================================================
# ENUMS de conciliación
# =============================================================================
class ReconciliationStatus(str, enum.Enum):
    """Estados oficiales del resultado de conciliación (RF-28)."""
    CONCILIADO_AUTOMATICAMENTE = "CONCILIADO_AUTOMATICAMENTE"
    POSIBLE_COINCIDENCIA = "POSIBLE_COINCIDENCIA"
    REQUIERE_REVISION = "REQUIERE_REVISION"
    DISCREPANCIA_DETECTADA = "DISCREPANCIA_DETECTADA"
    PENDIENTE_CONCILIACION = "PENDIENTE_CONCILIACION"
    RECHAZADO = "RECHAZADO"


class MatchType(str, enum.Enum):
    """Tipos de coincidencia en conciliación."""
    EXACTA = "EXACTA"
    POR_REFERENCIA = "POR_REFERENCIA"
    POR_IMPORTE = "POR_IMPORTE"
    POR_FECHA_IMPORTE = "POR_FECHA_IMPORTE"
    DUPLICADO = "DUPLICADO"
    SIN_CORRESPONDENCIA = "SIN_CORRESPONDENCIA"


# =============================================================================
# MODELO: ReconciliationBatch
# =============================================================================
class ReconciliationBatch(Base):
    """Lote de ejecución de conciliación."""
    __tablename__ = "reconciliation_batches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    executed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    total_pairs_analyzed = Column(Integer, nullable=True)
    matched_exact = Column(Integer, nullable=True)
    matched_possible = Column(Integer, nullable=True)
    discrepancies = Column(Integer, nullable=True)
    pending_review = Column(Integer, nullable=True)
    duplicates_detected = Column(Integer, nullable=True)
    unmatched_source_a = Column(Integer, nullable=True)
    unmatched_source_b = Column(Integer, nullable=True)


# =============================================================================
# MODELO: ReconciliationResult
# =============================================================================
class ReconciliationResult(Base):
    """Resultado de conciliación por par de registros."""
    __tablename__ = "reconciliation_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(Integer, ForeignKey("reconciliation_batches.id"), nullable=False)
    source_a_record_id = Column(Integer, nullable=True)
    source_b_record_id = Column(Integer, nullable=True)
    status = Column(Enum(ReconciliationStatus, name="reconciliationstatus"), nullable=False)
    match_type = Column(Enum(MatchType, name="matchtype"), nullable=True)
    confidence_score = Column(Integer, nullable=True)
    amount_difference = Column(Integer, nullable=True)
    date_difference_days = Column(Integer, nullable=True)
    reference_match = Column(String(100), nullable=True)
    explanation = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =============================================================================
# MODELO: ReconciliationDetail
# =============================================================================
class ReconciliationDetail(Base):
    """Detalle de campos comparados en la conciliación."""
    __tablename__ = "reconciliation_details"

    id = Column(Integer, primary_key=True, autoincrement=True)
    result_id = Column(Integer, ForeignKey("reconciliation_results.id"), nullable=False)
    financial_record_id = Column(Integer, nullable=False)
    role = Column(String(20), nullable=False)