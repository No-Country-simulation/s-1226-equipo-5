# =============================================================================
# backend/app/models/audit.py
# Modelos de dominio: Trazabilidad, Auditoría y Flujo Humano (Human-in-the-loop)
# Gestiona el registro inmutable de las acciones realizadas por analistas 
# financieros sobre los resultados de conciliación, garantizando cumplimiento 
# normativo (Compliance) y reproducibilidad de las decisiones.
# =============================================================================

# Módulo estándar para definición de enumeraciones tipadas
import enum

# Módulo estándar para manejo de fechas y horas
from datetime import datetime

# Componentes del ORM de SQLAlchemy
# JSON: Almacenamiento flexible de snapshots de estado (state diffs) para auditoría forense
from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey, Text, JSON

# Decorador para establecer relaciones bidireccionales entre modelos
from sqlalchemy.orm import relationship

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# ENUMERACIONES DEL DOMINIO DE AUDITORÍA Y DECISIÓN HUMANA
# =============================================================================

class HumanDecision(str, enum.Enum):
    """
    Resultado de negocio o decisión final tomada por el analista humano.
    
    Representa el estado final de la resolución de una discrepancia o 
    revisión sugerida por el motor de IA.
    """
    APROBADO = "aprobado"          # El analista valida y acepta la conciliación
    RECHAZADO = "rechazado"        # El analista descarta la conciliación propuesta
    CORREGIDO = "corregido"        # El analista ajusta datos (monto/fecha) y aprueba
    ESCALADO = "escalado"          # Requiere intervención de un administrador o supervisor


class AuditAction(str, enum.Enum):
    """
    Acción técnica o evento del sistema registrado en el log.
    
    A diferencia de HumanDecision (que es el resultado de negocio), 
    AuditAction describe el evento específico que detonó el registro.
    """
    REVISION = "revision"              # El analista abrió/visualizó el detalle
    APROBACION = "aprobacion"          # Acción de aprobar
    RECHAZO = "rechazo"                # Acción de rechazar
    CORRECCION_DATOS = "correccion_datos" # Acción de modificar campos antes de aprobar
    ESCALADO = "escalado"              # Acción de reasignar a un rol superior


# =============================================================================
# MODELO: AuditLog
# Entidad de registro inmutable para trazabilidad y cumplimiento (Compliance)
# =============================================================================
class AuditLog(Base):
    """
    Representa un evento de auditoría inmutable en el sistema.
    
    Responsabilidades:
    - Registrar quién (user_id), qué (action), cuándo (created_at) y por qué (observations).
    - Capturar el "Antes" y "Después" (previous_state / new_state) de los registros modificados.
    - Soportar el patrón "Human-in-the-loop" (HITL) documentando la intersección 
      entre las sugerencias de la IA y la decisión final humana.
    
    Principio de Diseño: Inmutabilidad. Los registros de auditoría NUNCA deben 
    actualizarse ni eliminarse (soft-delete tampoco aplica aquí).
    """
    __tablename__ = "audit_logs"

    # -------------------------------------------------------------------------
    # Identificadores y Trazabilidad de Actores
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # FK al resultado de conciliación auditado
    # Indexado para reconstruir rápidamente el historial de un caso específico
    reconciliation_result_id = Column(
        Integer, 
        ForeignKey("reconciliation_results.id"), 
        nullable=False, 
        index=True
    )
    
    # FK al usuario (analista/admin) que ejecutó la acción
    # Crucial para responsabilidad individual (Non-repudiation)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # -------------------------------------------------------------------------
    # Clasificación de la Acción y Decisión
    # -------------------------------------------------------------------------
    
    # Evento técnico registrado en el sistema
    action = Column(Enum(AuditAction), nullable=False)
    
    # Resultado de negocio de la intervención humana
    # Nullable: algunas acciones (como 'revision' o 'escalado') pueden no tener 
    # una decisión de cierre inmediata.
    decision = Column(Enum(HumanDecision), nullable=True)

    # -------------------------------------------------------------------------
    # Contexto, Justificación y State Diffs (Diferencias de Estado)
    # -------------------------------------------------------------------------
    
    # Comentarios u observaciones libres del analista
    # Útil para justificar decisiones subjetivas o escalados
    observations = Column(Text, nullable=True)
    
    # Snapshot del estado del registro ANTES de la modificación (JSON)
    # Permite reproducir exactamente qué datos existían antes de la intervención
    previous_state = Column(JSON, nullable=True)
    
    # Snapshot del estado del registro DESPUÉS de la modificación (JSON)
    # Facilita la generación automática de reportes de cambios (diffs)
    new_state = Column(JSON, nullable=True)
    
    # Detalle específico de los campos corregidos (JSON)
    # Ej: {"monto_original": 1500.00, "monto_corregido": 1500.50, "motivo": "Error de tipeo banco"}
    corrections_applied = Column(JSON, nullable=True)

    # -------------------------------------------------------------------------
    # Auditoría Temporal
    # -------------------------------------------------------------------------
    
    # Timestamp exacto de la acción. Inmutable y generado en la inserción.
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con User (autor de la acción)
    user = relationship("User", back_populates="audits")
    
    # Relación muchos-a-uno con ReconciliationResult (objeto auditado)
    # Nota: No se usa back_populates aquí porque ReconciliationResult no necesita 
    # navegar hacia todos sus logs de auditoría por defecto (se consulta vía repositorio).
    reconciliation_result = relationship("ReconciliationResult")