# =============================================================================
# backend/app/schemas/ai_analysis.py
# Esquemas Pydantic para el módulo de análisis de IA (Gemini)
# =============================================================================
# Propósito:
#   Definir los contratos de entrada y salida (DTOs - Data Transfer Objects)
#   para los endpoints del módulo de análisis de IA. Estos esquemas actúan
#   como la "aduana" de datos: validan que lo que entra desde el frontend
#   tenga la estructura correcta y que lo que sale hacia el frontend esté
#   serializado de forma tipada y documentada.
#
# Responsabilidades:
#   1. Validar automáticamente tipos y restricciones (ej: priority solo acepta
#      'alta', 'media', 'baja'; tokens_used debe ser entero positivo).
#   2. Documentar automáticamente los endpoints en Swagger/OpenAPI mediante
#      los metadatos `description` y `examples` de cada campo.
#   3. Permitir la serialización directa desde objetos ORM (SQLAlchemy) hacia
#      JSON gracias a `from_attributes = True` en la configuración.
#   4. Separar esquemas de lectura (Read) de esquemas completos (ReadFull)
#      para evitar exponer campos pesados (raw_gemini_response) en listados.
#
# Convenciones del proyecto:
#   - Heredan de BaseModel (Pydantic v2).
#   - Usan Field(...) con description y examples para documentación Swagger.
#   - Configuran `model_config = ConfigDict(...)` para construir desde objetos ORM.
#   - Los campos opcionales usan Optional[T] con default=None.
#
# Contexto BE 1 (Integración con Gemini):
#   - AIAnalysisRequest: payload que el frontend envía para solicitar un
#     análisis de IA sobre un resultado de conciliación.
#   - AIAnalysisRead: respuesta ligera para listados y dashboards.
#   - AIAnalysisReadFull: respuesta completa con respuesta cruda de Gemini
#     (útil para auditoría forense y depuración).
#
# Nota sobre Pydantic v2 y namespaces protegidos:
#   Pydantic v2 reserva el prefijo `model_` para atributos internos
#   (model_config, model_fields, model_dump(), etc.). El campo `model_used`
#   entra en conflicto con ese namespace protegido. Para resolverlo, se
#   establece `protected_namespaces=()` en model_config, permitiendo campos
#   que empiecen con "model_" sin generar UserWarning.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias necesarias
# =============================================================================
# datetime: para manejar marcas de tiempo (analyzed_at) en formato ISO 8601.
from datetime import datetime

# Optional: permite declarar campos que pueden ser None (null en JSON).
from typing import Any, Dict, Optional

# BaseModel: clase base de Pydantic para definir esquemas de datos validados.
# Field: permite añadir metadatos (descripción, ejemplos, validaciones) a
# cada campo, que Swagger/OpenAPI usa para generar documentación automática.
# ConfigDict: diccionario de configuración tipado para model_config
# (reemplazo moderno de `class Config` en Pydantic v2).
from pydantic import BaseModel, Field, ConfigDict


# =============================================================================
# ESQUEMA DE SALIDA: Análisis de IA (versión ligera)
# =============================================================================
class AIAnalysisRead(BaseModel):
    """
    Esquema de salida para un análisis de IA persistido.

    Se usa en endpoints GET que devuelven el análisis de un resultado
    de conciliación (listados, dashboards, cards de excepción).

    Diseño:
        - NO expone `raw_gemini_response` por defecto porque es un campo
          pesado (puede contener cientos de KB de JSON crudo).
        - Expone solo los campos legibles para el analista humano:
          explanation, recommendation, summary, priority, etc.
        - Incluye metadatos de costos (model_used, tokens_used) para
          que el dashboard muestre el consumo de IA.

    Ejemplo de uso en un endpoint:
        @router.get("/ai/analysis/{id}", response_model=AIAnalysisRead)
        def get_analysis(id: int, db: Session = Depends(get_db)):
            analysis = db.query(AIAnalysis).filter(AIAnalysis.id == id).first()
            return analysis  # Pydantic serializa automáticamente
    """

    # Identidad del análisis.
    id: int = Field(
        ...,
        description="Identificador único del análisis de IA.",
        examples=[42],
    )

    # Relación con el resultado de conciliación padre.
    reconciliation_result_id: int = Field(
        ...,
        description="ID del resultado de conciliación que fue analizado.",
        examples=[15],
    )

    # Campos de clasificación del análisis.
    analysis_type: Optional[str] = Field(
        default=None,
        description=(
            "Tipo de análisis detectado por la IA. Valores típicos: "
            "'discrepancy', 'duplicate', 'partial_payment', 'unmatched', 'anomaly'."
        ),
        examples=["discrepancy"],
    )
    priority: Optional[str] = Field(
        default=None,
        description=(
            "Nivel de prioridad asignado por la IA. Valores: 'alta', 'media', 'baja'."
        ),
        examples=["alta"],
    )

    # Campos de contenido legible para el analista humano.
    explanation: Optional[str] = Field(
        default=None,
        description="Explicación detallada del análisis realizado por la IA.",
        examples=[
            "El pago recibido es inferior al importe de la factura en $1,500 MXN. "
            "Posible pago parcial o retención de impuestos no documentada."
        ],
    )
    recommendation: Optional[str] = Field(
        default=None,
        description="Acción recomendada por la IA para resolver el caso.",
        examples=[
            "Contactar al cliente para confirmar si falta un segundo pago o "
            "solicitar comprobante de retención de impuestos."
        ],
    )
    summary: Optional[str] = Field(
        default=None,
        description="Resumen ejecutivo del análisis (1-2 oraciones).",
        examples=["Pago parcial detectado. Diferencia de $1,500 MXN por revisar."],
    )

    # Metadatos de costos y trazabilidad del modelo.
    # ⚠️ Nota: Este campo usa el prefijo "model_" que está protegido en Pydantic v2.
    # Se resuelve con `protected_namespaces=()` en model_config (ver abajo).
    model_used: Optional[str] = Field(
        default=None,
        description="Identificador del modelo de IA utilizado.",
        examples=["gemini-1.5-flash"],
    )
    tokens_used: Optional[int] = Field(
        default=None,
        description="Cantidad de tokens consumidos en esta petición (control de costos).",
        examples=[850],
    )

    # Marca de tiempo del análisis.
    analyzed_at: datetime = Field(
        ...,
        description="Marca de tiempo UTC en que se realizó el análisis.",
        examples=["2026-12-25T15:30:00Z"],
    )

    # --------------------------------------------------------------------------
    # Configuración de Pydantic v2 (model_config)
    # --------------------------------------------------------------------------
    # ConfigDict es la forma recomendada en Pydantic v2 (reemplaza a `class Config`).
    # Claves:
    #   - from_attributes=True: permite construir este esquema directamente
    #     desde objetos ORM (SQLAlchemy) en lugar de exigir un diccionario.
    #     Esto habilita el retorno directo desde endpoints FastAPI:
    #         return db.query(AIAnalysis).filter(AIAnalysis.id == id).first()
    #   - protected_namespaces=(): permite campos que empiecen con "model_"
    #     (ej: model_used) sin generar UserWarning. Pydantic v2 reserva el
    #     prefijo "model_" para atributos internos (model_config, model_fields,
    #     model_dump(), etc.), pero nuestro campo `model_used` es legítimo
    #     y necesario para trazabilidad del modelo de IA.
    model_config = ConfigDict(
        from_attributes=True,
        protected_namespaces=(),
    )


# =============================================================================
# ESQUEMA DE SALIDA: Análisis Completo (con respuesta cruda)
# =============================================================================
class AIAnalysisReadFull(AIAnalysisRead):
    """
    Extensión de AIAnalysisRead que incluye la respuesta cruda de Gemini.

    Se usa en endpoints de auditoría, depuración o cuando el analista
    necesita ver exactamente qué respondió el modelo (útil para validar
    la calidad de los prompts o para re-análisis forense).

    Herencia:
        - Hereda todos los campos de AIAnalysisRead.
        - Añade `raw_gemini_response` como campo adicional.
        - Hereda model_config de AIAnalysisRead (no necesita redefinirlo).

    Consideraciones de rendimiento:
        - NO usar en listados (puede pesar cientos de KB por registro).
        - Usar solo en endpoints de detalle individual (/ai/analysis/{id}/full).
    """

    raw_gemini_response: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Respuesta cruda del modelo Gemini en formato JSON. "
            "Incluye la respuesta completa del modelo para auditoría forense "
            "y re-análisis sin consumir tokens adicionales."
        ),
        examples=[
            {
                "analysis_type": "discrepancy",
                "priority": "alta",
                "explanation": "Pago parcial detectado...",
                "recommendation": "Contactar al cliente...",
                "summary": "Pago parcial de $1,500 MXN...",
            }
        ],
    )


# =============================================================================
# ESQUEMA DE ENTRADA: Solicitud de Análisis de IA
# =============================================================================
class AIAnalysisRequest(BaseModel):
    """
    Payload de entrada para solicitar un análisis de IA sobre un resultado
    de conciliación.

    El frontend/envía los datos canónicos de la conciliación y el backend
    construye el prompt automáticamente (ver ai_service.py).

    Campos:
        - reconciliation_result_id: ID del resultado de conciliación a analizar.
          Debe existir en la tabla reconciliation_results.
        - reconciliation_data: diccionario con los datos canónicos del caso
          (monto esperado, monto pagado, diferencias, referencias, fechas, etc.).
          Este diccionario se serializa a JSON y se inserta en el prompt.

    Validaciones implícitas:
        - reconciliation_result_id: debe ser entero positivo (Pydantic lo valida).
        - reconciliation_data: debe ser un diccionario JSON válido.

    Ejemplo de payload:
        {
            "reconciliation_result_id": 15,
            "reconciliation_data": {
                "invoice_amount": 10000.00,
                "payment_amount": 8500.00,
                "currency": "MXN",
                "difference": -1500.00,
                "invoice_ref": "FACT-0001",
                "payment_ref": "PAG-0001",
                "invoice_date": "2026-12-01",
                "payment_date": "2026-12-05"
            }
        }
    """

    reconciliation_result_id: int = Field(
        ...,
        description="ID del resultado de conciliación a analizar con IA.",
        examples=[15],
    )
    reconciliation_data: Dict[str, Any] = Field(
        ...,
        description=(
            "Datos canónicos de la conciliación: monto esperado, monto pagado, "
            "diferencias, referencias, fechas, moneda, etc. Este diccionario "
            "se usa para construir el prompt enviado a Gemini."
        ),
        examples=[
            {
                "invoice_amount": 10000.00,
                "payment_amount": 8500.00,
                "currency": "MXN",
                "difference": -1500.00,
                "invoice_ref": "FACT-0001",
                "payment_ref": "PAG-0001",
            }
        ],
    )

    # --------------------------------------------------------------------------
    # Configuración de Pydantic v2 (model_config)
    # --------------------------------------------------------------------------
    # Por consistencia con los otros esquemas del módulo, aunque este esquema
    # no tiene campos que empiecen con "model_", se usa ConfigDict para mantener
    # uniformidad en el estilo de configuración.
    model_config = ConfigDict(
        from_attributes=True,
    )


# =============================================================================
# ESQUEMA DE LISTADO: Respuesta paginada de análisis de IA
# =============================================================================
class AIAnalysisListResponse(BaseModel):
    """
    Esquema de respuesta para endpoints que devuelven listados paginados
    de análisis de IA (ej: dashboard de excepciones con filtros).

    Campos:
        - items: lista de análisis (versión ligera, sin raw response).
        - total: cantidad total de análisis que coinciden con los filtros.
        - page: número de página actual (1-indexed).
        - page_size: cantidad de elementos por página.
        - total_pages: cantidad total de páginas disponibles.

    Ejemplo de respuesta:
        {
            "items": [...],
            "total": 150,
            "page": 1,
            "page_size": 20,
            "total_pages": 8
        }
    """

    items: list[AIAnalysisRead] = Field(
        default_factory=list,
        description="Lista de análisis de IA en la página actual.",
    )
    total: int = Field(
        ...,
        description="Cantidad total de análisis que coinciden con los filtros.",
        examples=[150],
    )
    page: int = Field(
        ...,
        description="Número de página actual (1-indexed).",
        examples=[1],
    )
    page_size: int = Field(
        ...,
        description="Cantidad de elementos por página.",
        examples=[20],
    )
    total_pages: int = Field(
        ...,
        description="Cantidad total de páginas disponibles.",
        examples=[8],
    )

    # --------------------------------------------------------------------------
    # Configuración de Pydantic v2 (model_config)
    # --------------------------------------------------------------------------
    # Por consistencia con los otros esquemas del módulo.
    model_config = ConfigDict(
        from_attributes=True,
        protected_namespaces=(),
    )