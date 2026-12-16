# =============================================================================
# backend/app/models/reconciliation.py
# Modelos de dominio: Motor de conciliación financiera y análisis de coincidencias
# Gestiona el procesamiento por lotes (batch), la evaluación de matches (exactos,
# difusos o asistidos por IA) y la trazabilidad detallada de las operaciones.
# =============================================================================

# Módulo estándar para definición de enumeraciones tipadas
import enum

# Módulo estándar para manejo de fechas y horas
from datetime import datetime

# Componentes del ORM de SQLAlchemy
# Numeric: precisión exacta para diferencias monetarias (evita errores de float)
# ForeignKey: integridad referencial entre lotes, resultados y registros financieros
from sqlalchemy import (
    Column, Integer, String, Enum, DateTime, Numeric,
    ForeignKey, Text
)

# Decorador para establecer relaciones bidireccionales entre modelos
from sqlalchemy.orm import relationship

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# ENUMERACIONES DEL DOMINIO DE CONCILIACIÓN
# =============================================================================

class ReconciliationStatus(str, enum.Enum):
    """
    Ciclo de vida y estado de una coincidencia de conciliación.
    
    Define el flujo de trabajo (workflow) desde la detección automática 
    hasta la resolución manual por parte de un analista financiero.
    """
    CONCILIADO_AUTOMATICAMENTE = "conciliado_automaticamente"  # Match exacto sin intervención humana
    POSIBLE_COINCIDENCIA = "posible_coincidencia"              # Match difuso (requiere validación)
    REQUIERE_REVISION = "requiere_revision"                    # Flagged para revisión manual
    DISCREPANCIA_DETECTADA = "discrepancia_detectada"          # Diferencias en monto/fecha no resueltas
    PENDIENTE_CONCILIACION = "pendiente_conciliacion"          # Estado inicial antes del matching
    RECHAZADO = "rechazado"                                    # Descartado explícitamente por el analista


class MatchType(str, enum.Enum):
    """
    Estrategia o algoritmo utilizado para identificar la coincidencia.
    
    Permite auditar cómo se llegó al match (reglas deterministas vs heurísticas).
    """
    EXACTA = "exacta"                      # Coincidencia 100% en monto, fecha y referencia
    POR_REFERENCIA = "por_referencia"      # Match basado en ID de transacción/CLABE
    POR_IMPORTE = "por_importe"            # Match basado únicamente en el monto
    POR_FECHA_IMPORTE = "por_fecha_importe" # Match basado en monto y ventana de tiempo
    DUPLICADO = "duplicado"                # Identificación de registros duplicados
    SIN_CORRESPONDENCIA = "sin_correspondencia" # No se encontró match en la contraparte


# =============================================================================
# MODELO: ReconciliationBatch
# Entidad agregada que representa una ejecución del motor de conciliación
# =============================================================================
class ReconciliationBatch(Base):
    """
    Representa una ejecución atómica del proceso de conciliación (Batch Processing).
    
    Responsabilidades:
    - Centralizar las métricas y KPIs de una corrida de conciliación.
    - Servir como punto de entrada para dashboards y reportes de eficiencia.
    - Agrupar resultados individuales para facilitar operaciones masivas (rollback, export).
    
    Patrón: Batch Aggregate / Summary Entity
    """
    __tablename__ = "reconciliation_batches"

    # -------------------------------------------------------------------------
    # Identificadores y metadata de ejecución
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Timestamp de ejecución del motor de conciliación
    executed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # -------------------------------------------------------------------------
    # Métricas y KPIs del lote (Contadores normalizados)
    # -------------------------------------------------------------------------
    # Nota: Estos campos se actualizan al finalizar el procesamiento del batch.
    # Permiten calcular métricas como: Tasa de éxito = matched_exact / total_pairs_analyzed
    
    total_pairs_analyzed = Column(Integer, default=0)       # Total de combinaciones evaluadas
    matched_exact = Column(Integer, default=0)              # Coincidencias perfectas (automáticas)
    matched_possible = Column(Integer, default=0)           # Coincidencias probables (IA/Heurística)
    discrepancies = Column(Integer, default=0)              # Diferencias detectadas (monto/fecha)
    pending_review = Column(Integer, default=0)             # Requieren intervención del analista
    duplicates_detected = Column(Integer, default=0)        # Registros duplicados identificados
    unmatched_source_a = Column(Integer, default=0)         # Huérfanos de la Fuente A
    unmatched_source_b = Column(Integer, default=0)         # Huérfanos de la Fuente B

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación uno-a-muchos con los resultados individuales del batch
    # cascade="all, delete-orphan" asegura que al borrar el batch, se limpien sus resultados
    results = relationship(
        "ReconciliationResult", 
        back_populates="batch",
        cascade="all, delete-orphan"
    )


# =============================================================================
# MODELO: ReconciliationResult
# Entidad central que representa el "Match" o coincidencia entre dos registros
# =============================================================================
class ReconciliationResult(Base):
    """
    Representa el resultado de comparar dos registros financieros (Source A vs Source B).
    
    Responsabilidades:
    - Almacenar los IDs de los registros comparados.
    - Cuantificar las diferencias (monto, días) para el análisis de discrepancias.
    - Integrar el puntaje de confianza (confidence_score) generado por el motor de IA.
    - Mantener el historial de estados y explicaciones para la auditoría del analista.
    """
    __tablename__ = "reconciliation_results"

    # -------------------------------------------------------------------------
    # Identificadores y referencias cruzadas
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # FK al lote de conciliación al que pertenece este resultado
    batch_id = Column(
        Integer, 
        ForeignKey("reconciliation_batches.id"), 
        nullable=False, 
        index=True
    )
    
    # FKs a los registros financieros comparados
    # Nullable=True: permite registrar resultados unilaterales (ej: sin_correspondencia)
    source_a_record_id = Column(Integer, ForeignKey("financial_records.id"), nullable=True)
    source_b_record_id = Column(Integer, ForeignKey("financial_records.id"), nullable=True)

    # -------------------------------------------------------------------------
    # Estado y evaluación de la coincidencia
    # -------------------------------------------------------------------------
    
    # Estado actual en el workflow de conciliación
    status = Column(
        Enum(ReconciliationStatus), 
        nullable=False, 
        default=ReconciliationStatus.PENDIENTE_CONCILIACION
    )
    
    # Estrategia/algoritmo que determinó la coincidencia
    match_type = Column(Enum(MatchType), nullable=True)
    
    # Puntaje de confianza (0.00 a 100.00) generado por el modelo de IA/ML
    # Numeric(5,2): permite valores hasta 999.99, ideal para porcentajes con 2 decimales
    confidence_score = Column(Numeric(5, 2), nullable=True)

    # -------------------------------------------------------------------------
    # Métricas de discrepancia (Delta Analysis)
    # -------------------------------------------------------------------------
    
    # Diferencia monetaria absoluta entre Source A y Source B
    # Numeric(15,2): alineado con la precisión de los montos originales
    amount_difference = Column(Numeric(15, 2), nullable=True)
    
    # Diferencia en días entre las fechas de transacción
    # Útil para detectar pagos extemporáneos o errores de fecha
    date_difference_days = Column(Integer, nullable=True)
    
    # Indicador de si las referencias bancarias coinciden textualmente
    reference_match = Column(String(50), nullable=True)  # Ej: 'EXACTA', 'PARCIAL', 'NULA'

    # -------------------------------------------------------------------------
    # Contexto y auditoría
    # -------------------------------------------------------------------------
    
    # Explicación legible (humana o generada por IA) del resultado
    # Ej: "Monto coincide, pero la fecha difiere en 2 días. Referencia parcial."
    explanation = Column(Text, nullable=True)
    
    # Timestamps de ciclo de vida del resultado
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con el Batch
    batch = relationship("ReconciliationBatch", back_populates="results")
    
    # Relación uno-a-muchos con detalles (ver observación arquitectónica abajo)
    details = relationship("ReconciliationDetail", back_populates="result")
    
    # Relación uno-a-muchos con análisis de IA
    # Permite almacenar el razonamiento (chain-of-thought) del modelo de IA
    ai_analyses = relationship("AIAnalysis", back_populates="reconciliation_result")


# =============================================================================
# MODELO: ReconciliationDetail
# Tabla de detalle/associación para mapeo flexible de registros
# =============================================================================
class ReconciliationDetail(Base):
    """
    Entidad de detalle para relaciones de conciliación complejas.
    
    Responsabilidades:
    - Soportar escenarios de matching N-a-M (ej: 1 pago de Source A concilia con 3 facturas de Source B).
    - Asignar un "rol" específico al registro dentro de la conciliación (ej: 'pago', 'factura', 'nota_de_credito').
    
    Nota Arquitectónica: 
    Dado que `ReconciliationResult` ya posee las FKs directas (source_a_record_id, source_b_record_id),
    esta tabla es redundante para matches 1-a-1 simples, pero crítica para la escalabilidad del motor
    hacia conciliaciones uno-a-muchos (One-to-Many) o muchos-a-muchos (Many-to-Many).
    """
    __tablename__ = "reconciliation_details"

    # -------------------------------------------------------------------------
    # Identificadores y referencias
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # FK al resultado de conciliación padre
    result_id = Column(Integer, ForeignKey("reconciliation_results.id"), nullable=False)
    
    # FK al registro financiero involucrado en este detalle
    financial_record_id = Column(Integer, ForeignKey("financial_records.id"), nullable=False)
    
    # Rol del registro en esta conciliación específica
    # Ej: 'source_a', 'source_b', 'matched_invoice', 'offsetting_entry'
    role = Column(String(20), nullable=False)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con ReconciliationResult
    result = relationship("ReconciliationResult", back_populates="details")
    
    # Relación muchos-a-uno con FinancialRecord
    financial_record = relationship("FinancialRecord", back_populates="reconciliation_details")