# =============================================================================
# backend/app/models/ai_analysis.py
# Modelo ORM para la tabla de análisis de IA (Gemini)
# =============================================================================
# Propósito:
#   Mapear la tabla `ai_analyses` de PostgreSQL a un objeto Python (ORM)
#   para que la aplicación pueda crear, leer, actualizar y eliminar registros
#   de análisis de IA usando SQLAlchemy en lugar de SQL crudo.
#
# Contexto de negocio:
#   Cada vez que el motor de conciliación detecta un caso ambiguo (pago parcial,
#   diferencia de moneda, posible duplicado), se invoca a Gemini para que
#   analice el caso y genere una recomendación. Este modelo persiste ese
#   análisis con trazabilidad completa: qué dijo la IA, qué modelo usó,
#   cuántos tokens consumió y cuándo lo hizo.
#
# Relación con otros modelos:
#   - Pertenece a ReconciliationResult (N:1) a nivel de BASE DE DATOS mediante
#     la FK `reconciliation_result_id` (con ON DELETE CASCADE).
#   - ⚠️ La relación ORM bidireccional (relationship()) está DESACTIVADA de
#     forma temporal porque la clase `ReconciliationResult` aún no existe en
#     el proyecto (módulo `app.models.reconciliation` pendiente). Incluir el
#     relationship() provocaba en el arranque:
#       "expression 'ReconciliationResult' failed to locate a name"
#     Ver el bloque TODO al final del archivo para reactivarla.
#   - La integridad referencial NO se pierde: la FK, el índice y el CASCADE
#     siguen definidos a nivel de esquema PostgreSQL.
#
# Convenciones del proyecto:
#   - Hereda de Base (declarative_base) definido en app/models/__init__.py.
#   - Usa Column, Integer, String, Text, JSON, DateTime, ForeignKey de SQLAlchemy.
#   - Define __tablename__ explícitamente para mapear a la tabla existente.
#   - Incluye __repr__ para debugging en logs y consola.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias necesarias
# =============================================================================
# datetime: para manejar marcas de tiempo (analyzed_at).
from datetime import datetime

# Column, Integer, String, Text, JSON, DateTime, ForeignKey:
# tipos de datos y constructores de columnas de SQLAlchemy.
from sqlalchemy import Column, Integer, String, Text, JSON, DateTime, ForeignKey

# relationship: se importa para documentar la reactivación futura del
# vínculo ORM con ReconciliationResult (ver TODO al final de la clase).
# Si en esta versión no se usa, el import queda como preparación explícita.
from sqlalchemy.orm import relationship  # noqa: F401 (uso futuro documentado)

# Base: clase base declarativa compartida por todos los modelos del proyecto.
# Está definida en app/models/__init__.py y expone metadata común.
from app.models import Base


# =============================================================================
# CLASE AIAnalysis: mapeo ORM de la tabla `ai_analyses`
# =============================================================================
class AIAnalysis(Base):
    """
    Representa un análisis generado por IA (Gemini) sobre un resultado
    de conciliación.

    Cada instancia corresponde a una fila en la tabla `ai_analyses` de
    PostgreSQL. Los campos reflejan exactamente la estructura de la tabla
    creada en las migraciones del proyecto.

    Atributos principales:
        id: identificador único autoincremental (PK).
        reconciliation_result_id: FK al resultado de conciliación analizado.
        analysis_type: categoría del análisis (discrepancy, duplicate, etc.).
        priority: nivel de urgencia asignado por la IA (alta, media, baja).
        explanation: explicación detallada en lenguaje natural.
        recommendation: acción sugerida para el analista humano.
        summary: resumen ejecutivo (1-2 oraciones).
        raw_gemini_response: respuesta cruda del modelo (JSON, auditoría).
        model_used: identificador del modelo (ej: gemini-1.5-flash).
        tokens_used: cantidad de tokens consumidos (control de costos).
        analyzed_at: marca de tiempo UTC del análisis.

    Nota sobre relaciones:
        La relación ORM hacia ReconciliationResult está desactivada
        temporalmente (la clase destino no existe aún). La navegación
        padre-hijo se realiza por ahora mediante consultas explícitas:
            db.query(ReconciliationResult).get(analysis.reconciliation_result_id)
    """

    # Nombre exacto de la tabla en PostgreSQL (debe coincidir con el dump).
    __tablename__ = "ai_analyses"

    # --------------------------------------------------------------------------
    # IDENTIDAD Y RELACIÓN (a nivel de esquema)
    # --------------------------------------------------------------------------
    # id: clave primaria autoincremental.
    # - Integer: tipo de dato (entero de 32 bits).
    # - primary_key=True: identifica esta columna como PK.
    # - autoincrement=True: PostgreSQL asigna el siguiente valor automáticamente.
    # - comment: documentación en el esquema de BD (visible en pgAdmin/DBeaver).
    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
        comment="Identificador único del análisis de IA.",
    )

    # reconciliation_result_id: clave foránea que vincula este análisis
    # con un resultado de conciliación específico.
    # - ForeignKey("reconciliation_results.id"): referencia a la PK de la tabla padre.
    #   NOTA: la tabla reconciliation_results YA existe en el esquema (dump),
    #   por lo que la FK se crea correctamente aunque la CLASE ORM aún no exista.
    # - ondelete="CASCADE": si se borra el resultado padre, se borran sus análisis.
    # - nullable=False: todo análisis DEBE pertenecer a un resultado (integridad).
    # - index=True: optimiza consultas por este campo (muy frecuente en el flujo).
    reconciliation_result_id = Column(
        Integer,
        ForeignKey("reconciliation_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="FK al resultado de conciliación que fue analizado.",
    )

    # --------------------------------------------------------------------------
    # CAMPOS DE CLASIFICACIÓN DEL ANÁLISIS
    # --------------------------------------------------------------------------
    # analysis_type: categoría del problema detectado.
    # - String(50): longitud máxima 50 caracteres (suficiente para categorías).
    # - nullable=True: puede estar vacío si el análisis falló parcialmente.
    # - Valores típicos: 'discrepancy', 'duplicate', 'partial_payment', 'unmatched'.
    analysis_type = Column(
        String(50),
        nullable=True,
        comment="Tipo de análisis: discrepancy, anomaly, duplicate, partial_payment, unmatched.",
    )

    # priority: nivel de urgencia asignado por la IA.
    # - String(20): longitud máxima 20 caracteres.
    # - Valores: 'alta', 'media', 'baja'.
    priority = Column(
        String(20),
        nullable=True,
        comment="Prioridad asignada por la IA: alta, media, baja.",
    )

    # --------------------------------------------------------------------------
    # CAMPOS DE CONTENIDO (texto legible para el analista humano)
    # --------------------------------------------------------------------------
    # explanation: explicación detallada del análisis.
    # - Text: tipo de dato para texto largo (sin límite de longitud).
    # - nullable=True: puede estar vacío si la IA no generó explicación.
    explanation = Column(
        Text,
        nullable=True,
        comment="Explicación detallada del análisis realizado por la IA.",
    )

    # recommendation: acción sugerida para resolver el caso.
    # - Text: texto largo para recomendaciones accionables.
    recommendation = Column(
        Text,
        nullable=True,
        comment="Acción recomendada por la IA para resolver el caso.",
    )

    # summary: resumen ejecutivo del análisis.
    # - Text: texto largo pero conciso (1-2 oraciones).
    summary = Column(
        Text,
        nullable=True,
        comment="Resumen ejecutivo del análisis (máx 2-3 oraciones).",
    )

    # --------------------------------------------------------------------------
    # CAMPOS DE AUDITORÍA Y TRAZABILIDAD DEL MODELO
    # --------------------------------------------------------------------------
    # raw_gemini_response: respuesta cruda del modelo en formato JSON.
    # - JSON: tipo de dato nativo de PostgreSQL para almacenar JSON.
    # - nullable=True: puede estar vacío si la llamada a Gemini falló.
    # - Propósito: auditoría forense (permitir re-análisis sin consumir tokens).
    raw_gemini_response = Column(
        JSON,
        nullable=True,
        comment="Respuesta cruda del modelo Gemini en formato JSON (auditoría).",
    )

    # model_used: identificador del modelo utilizado.
    # - String(50): longitud máxima 50 caracteres.
    # - Ejemplos: 'gemini-1.5-flash', 'gemini-1.5-pro'.
    model_used = Column(
        String(50),
        nullable=True,
        comment="Identificador del modelo utilizado (ej: gemini-1.5-flash).",
    )

    # tokens_used: cantidad de tokens consumidos en la petición.
    # - Integer: número entero.
    # - Propósito: control de costos (cada modelo tiene precio por token).
    tokens_used = Column(
        Integer,
        nullable=True,
        comment="Cantidad de tokens consumidos en esta petición (control de costos).",
    )

    # analyzed_at: marca de tiempo del análisis.
    # - DateTime(timezone=False): fecha y hora sin zona horaria (UTC por convención).
    # - default=datetime.utcnow: valor por defecto = hora actual UTC.
    # - nullable=False: todo análisis DEBE tener una marca de tiempo.
    analyzed_at = Column(
        DateTime(timezone=False),
        nullable=False,
        default=datetime.utcnow,
        comment="Marca de tiempo UTC en que se realizó el análisis.",
    )

    # --------------------------------------------------------------------------
    # RELACIONES ORM — DESACTIVADAS TEMPORALMENTE
    # --------------------------------------------------------------------------
    # ⚠️ DECISIÓN DE DISEÑO (fix deploy Render):
    #   La relación bidireccional hacia ReconciliationResult fue eliminada
    #   porque la clase `ReconciliationResult` NO está definida aún en el
    #   proyecto (el módulo `app.models.reconciliation` es pendiente).
    #   SQLAlchemy resuelve los nombres de clases al configurar los mappers
    #   (Base.metadata.create_all / primera query) y fallaba con:
    #     "expression 'ReconciliationResult' failed to locate a name"
    #   Esto degradaba el startup ([startup] Advertencia: no se pudo verificar
    #   PostgreSQL) sin aportar beneficio funcional: ningún endpoint ni
    #   servicio consume hoy `analysis.reconciliation_result`.
    #
    #   La integridad referencial NO se pierde: la FK + índice + CASCADE
    #   están declarados en la columna reconciliation_result_id.
    #
    # --------------------------------------------------------------------------
    # TODO (BE conciliación): reactivar al implementar app/models/reconciliation.py
    # --------------------------------------------------------------------------
    # Cuando exista la clase ReconciliationResult (con su relación inversa
    # `ai_analyses = relationship("AIAnalysis", back_populates="reconciliation_result")`),
    # descomentar este bloque:
    #
    # reconciliation_result = relationship(
    #     "ReconciliationResult",
    #     back_populates="ai_analyses",
    #     lazy="joined",  # JOIN en la misma consulta para evitar N+1
    # )
    #
    # Y registrar el import del módulo en app/models/__init__.py:
    #   from app.models.reconciliation import ReconciliationResult, ...
    # --------------------------------------------------------------------------

    # --------------------------------------------------------------------------
    # MÉTODO DE REPRESENTACIÓN (para debugging y logs)
    # --------------------------------------------------------------------------
    def __repr__(self) -> str:
        """
        Representación en string del objeto para debugging.

        Se muestra en logs, consola de Python y herramientas de desarrollo
        cuando se imprime un objeto AIAnalysis.

        Ejemplo de salida:
            <AIAnalysis(id=42, result_id=15, type='discrepancy', priority='alta')>
        """
        return (
            f"<AIAnalysis(id={self.id}, "
            f"result_id={self.reconciliation_result_id}, "
            f"type='{self.analysis_type}', "
            f"priority='{self.priority}')>"
        )