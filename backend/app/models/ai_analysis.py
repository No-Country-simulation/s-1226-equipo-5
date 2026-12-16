# =============================================================================
# backend/app/models/ai_analysis.py
# Modelos de dominio: Capa de Inteligencia Artificial y Observabilidad del LLM
# Almacena los resultados, métricas y trazabilidad de las inferencias realizadas
# por el modelo de lenguaje (Gemini) sobre los resultados de conciliación.
# =============================================================================

# Módulo estándar para definición de enumeraciones tipadas
import enum

# Módulo estándar para manejo de fechas y horas
from datetime import datetime

# Componentes del ORM de SQLAlchemy
# JSON: Permite almacenar estructuras NoSQL (como respuestas crudas de LLMs) 
# dentro de PostgreSQL, facilitando la flexibilidad sin perder integridad relacional.
from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey, Text, JSON

# Decorador para establecer relaciones bidireccionales entre modelos
from sqlalchemy.orm import relationship

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# ENUMERACIONES DEL DOMINIO DE IA
# =============================================================================

class PriorityLevel(str, enum.Enum):
    """
    Niveles de prioridad para las hallazgos y recomendaciones de la IA.
    
    Utilizado en flujos de trabajo 'Human-in-the-loop' para triar y priorizar
    la revisión manual de los analistas financieros sobre las alertas de la IA.
    """
    BAJA = "baja"          # Informativo, no requiere acción inmediata
    MEDIA = "media"        # Requiere revisión en el ciclo normal de trabajo
    ALTA = "alta"          # Requiere atención prioritaria (ej: montos altos en riesgo)
    CRITICA = "critica"    # Acción inmediata requerida (ej: fraude detectado o error crítico)


# =============================================================================
# MODELO: AIAnalysis
# Entidad que registra la inferencia, razonamiento y métricas del LLM
# =============================================================================
class AIAnalysis(Base):
    """
    Representa el análisis generado por Inteligencia Artificial sobre un 
    resultado de conciliación financiera.
    
    Responsabilidades:
    - Almacenar el razonamiento (Chain-of-Thought) y recomendaciones del LLM.
    - Garantizar la observabilidad y trazabilidad de las inferencias de IA.
    - Registrar métricas de consumo (tokens) para FinOps y control de costos.
    - Mantener la respuesta cruda para auditoría, debugging y re-evaluación.
    
    Patrón: AI Observability / LLM Audit Trail
    """
    __tablename__ = "ai_analyses"

    # -------------------------------------------------------------------------
    # Identificadores y relaciones
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # FK al resultado de conciliación que está siendo analizado por la IA
    # Indexado para consultas rápidas: "obtener análisis de esta discrepancia"
    reconciliation_result_id = Column(
        Integer, 
        ForeignKey("reconciliation_results.id"), 
        nullable=False, 
        index=True
    )

    # -------------------------------------------------------------------------
    # Metadata del análisis
    # -------------------------------------------------------------------------
    
    # Tipo de análisis realizado (ej: 'explicacion_discrepancia', 'deteccion_fraude', 'sugerencia_conciliacion')
    # Permite filtrar y categorizar las diferentes capacidades del agente de IA.
    analysis_type = Column(String(50), nullable=False)
    
    # Nivel de prioridad asignado por la IA (o ajustado por reglas de negocio)
    # Determina el orden de atención en la bandeja de entrada del analista.
    priority = Column(Enum(PriorityLevel), default=PriorityLevel.MEDIA)

    # -------------------------------------------------------------------------
    # Salida estructurada del LLM (Texto generado)
    # -------------------------------------------------------------------------
    
    # Explicación detallada del razonamiento de la IA (Chain-of-Thought)
    # Describe por qué la IA llegó a esta conclusión basándose en los datos.
    explanation = Column(Text, nullable=False)
    
    # Recomendación accionable para el analista financiero
    # Ej: "Aprobar conciliación manual", "Solicitar comprobante al cliente"
    recommendation = Column(Text, nullable=True)
    
    # Resumen ejecutivo (TL;DR) para visualización rápida en dashboards o UI.
    summary = Column(Text, nullable=True)

    # -------------------------------------------------------------------------
    # Observabilidad, Trazabilidad y FinOps (Métricas del LLM)
    # -------------------------------------------------------------------------
    
    # Respuesta cruda (raw) de la API de Gemini almacenada como JSON
    # ⚠️ CRÍTICO: Permite reproducir el resultado, auditar sesgos, debuggear 
    # errores de parsing y re-evaluar salidas si cambia el prompt en el futuro.
    raw_gemini_response = Column(JSON, nullable=True)
    
    # Identificador del modelo utilizado (ej: 'gemini-1.5-flash', 'gemini-1.5-pro')
    # Esencial para el versionado de modelos y análisis de rendimiento por versión.
    model_used = Column(String(50), default="gemini-1.5-flash")
    
    # Cantidad de tokens consumidos (input + output) en esta inferencia
    # Métrica fundamental para el control de costos (FinOps) y optimización de prompts.
    tokens_used = Column(Integer, nullable=True)

    # -------------------------------------------------------------------------
    # Auditoría temporal
    # -------------------------------------------------------------------------
    
    # Timestamp exacto en que se ejecutó la inferencia
    analyzed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con ReconciliationResult
    # Permite navegar desde el resultado de conciliación hacia sus análisis de IA
    reconciliation_result = relationship("ReconciliationResult", back_populates="ai_analyses")