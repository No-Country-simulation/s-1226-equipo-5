# =============================================================================
# backend/app/services/ai_service.py
# Servicio de integración con Google Gemini para análisis de conciliación
# =============================================================================
# Propósito:
#   Centralizar toda la lógica de comunicación con la API de Gemini.
#   Los routers y controladores NO deben conocer detalles de la API de Gemini;
#   solo invocan funciones de este servicio y reciben tuplas (resultado, error).
#
# Responsabilidades:
#   1. Construir el prompt estructurado a partir de los datos de conciliación.
#   2. Invocar la API de Gemini con manejo robusto de errores y timeouts.
#   3. Parsear la respuesta del modelo a un esquema JSON válido.
#   4. Persistir el análisis en la tabla `ai_analyses` de PostgreSQL.
#
# Convención de retorno:
#   Las funciones públicas devuelven una tupla (resultado, error):
#   - Éxito: (objeto_resultado, None)
#   - Fallo: (None, "mensaje de error descriptivo")
#   Esto permite que los routers traduzcan errores de negocio a códigos HTTP
#   apropiados (ej: 503 Service Unavailable) sin romper el flujo de la app.
#
# Manejo de fallos:
#   - Si Gemini no responde, devuelve error o timeout, NO se rompe el flujo
#     de conciliación. Se retorna (None, error) y el caller decide si
#     continuar sin IA o fallar la operación.
#   - Los errores de red, autenticación y quota se capturan explícitamente.
#
# Contexto BE 1 (Integración con Gemini):
#   - Este servicio es invocado por el endpoint POST /api/v1/ai/analyze.
#   - También puede ser invocado por tareas en background (Celery/RQ) para
#     análisis masivos de lotes de conciliación.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# json: para serializar/deserializar la respuesta de Gemini.
import json

# logging: para registrar eventos, errores y métricas en los logs de la app.
import logging

# datetime: para marcar la hora exacta del análisis (UTC).
from datetime import datetime

# typing: para anotaciones de tipos (Tuple, Optional, Dict, Any).
from typing import Any, Dict, Optional, Tuple

# google.generativeai: SDK oficial de Google para invocar modelos Gemini.
import google.generativeai as genai

# Session: tipo de sesión de SQLAlchemy para interactuar con la BD.
from sqlalchemy.orm import Session

# settings: instancia global de configuración (API key, modelo, etc.).
from app.core.config import settings

# AIAnalysis: modelo ORM para persistir el análisis en la tabla `ai_analyses`.
from app.models.ai_analysis import AIAnalysis

# Logger del módulo: permite rastrear llamadas a Gemini en los logs.
# Se usa el nombre del módulo para identificar fácilmente el origen.
logger = logging.getLogger(__name__)


# =============================================================================
# SECCIÓN 1: Inicialización del cliente de Gemini
# =============================================================================
def _configure_gemini_client() -> None:
    """
    Configura la API key de Gemini en el SDK oficial.

    Notas de seguridad y diseño:
    - La API key NUNCA se hardcodea; viene de settings (variables de entorno).
    - En desarrollo, si no hay key, se lanza un warning y el servicio
      devolverá errores controlados en cada llamada.
    - En producción (Render), la key se inyecta desde el panel Environment.
    - Esta función se ejecuta UNA sola vez al importar el módulo.
    """
    if not settings.GEMINI_API_KEY:
        logger.warning(
            "[AI SERVICE] GEMINI_API_KEY no configurada. "
            "El servicio de IA devolverá errores controlados en cada llamada."
        )
        return
    # Configurar el SDK con la API key.
    genai.configure(api_key=settings.GEMINI_API_KEY)
    logger.info("[AI SERVICE] Cliente de Gemini configurado correctamente.")


# Ejecutar configuración al importar el módulo.
_configure_gemini_client()


# =============================================================================
# SECCIÓN 2: Construcción del Prompt
# =============================================================================
def build_analysis_prompt(reconciliation_data: Dict[str, Any]) -> str:
    """
    Construye el prompt estructurado que se enviará a Gemini.

    El prompt está diseñado siguiendo técnicas de prompt engineering:
    1. Dar contexto claro del rol de Gemini (analista financiero senior).
    2. Proveer los datos normalizados de la conciliación en formato JSON.
    3. Exigir una respuesta en formato JSON estricto para parseo automático.
    4. Solicitar explicación, recomendación, prioridad y tipo de análisis.

    Parámetros:
        reconciliation_data: diccionario con los datos canónicos de la
            conciliación (monto esperado, monto pagado, diferencias,
            referencias, fechas, moneda, etc.).

    Retorna:
        String con el prompt completo listo para enviar al modelo.

    Ejemplo de uso:
        prompt = build_analysis_prompt({
            "invoice_amount": 10000.00,
            "payment_amount": 8500.00,
            "currency": "MXN",
            "difference": -1500.00,
        })
    """
    # Serializamos los datos a JSON con indentación para legibilidad del modelo.
    # ensure_ascii=False permite caracteres especiales (ñ, acentos) en el prompt.
    data_json = json.dumps(reconciliation_data, indent=2, ensure_ascii=False)

    # Plantilla del prompt.
    # Usamos f-string para inyectar los datos serializados.
    prompt = f"""
Eres un analista financiero senior especializado en conciliación de pagos
para una fintech B2B que opera en LATAM (mercado principal: México).

Tu tarea es analizar la siguiente discrepancia de conciliación y devolver
un análisis estructurado en formato JSON.

DATOS DE LA CONCILIACIÓN:
{data_json}

INSTRUCCIONES:
1. Analiza las diferencias entre lo esperado (factura/operación) y lo
   recibido (pago bancario).
2. Identifica la causa más probable de la discrepancia (ej: pago parcial,
   duplicado, diferencia por tipo de cambio, comisión bancaria, error
   de digitación, retención de impuestos, etc.).
3. Asigna una prioridad: 'alta' (requiere acción inmediata), 'media'
   (revisar en el día), o 'baja' (puede esperar).
4. Proporciona una recomendación accionable para el analista de operaciones.
5. Genera un resumen ejecutivo de máximo 2 oraciones.

FORMATO DE RESPUESTA (JSON estricto, sin texto adicional):
{{
    "analysis_type": "discrepancy|anomaly|duplicate|partial_payment|unmatched",
    "priority": "alta|media|baja",
    "explanation": "Explicación detallada de la causa probable...",
    "recommendation": "Acción sugerida para el analista...",
    "summary": "Resumen ejecutivo en 1-2 oraciones."
}}

IMPORTANTE:
- Responde ÚNICAMENTE con el JSON, sin markdown, sin comentarios.
- Si los datos son insuficientes, usa analysis_type="unmatched" y
  priority="media" con una explicación clara.
- Sé conservador: si no estás seguro, recomienda revisión humana.
"""
    return prompt.strip()


# =============================================================================
# SECCIÓN 3: Invocación a la API de Gemini
# =============================================================================
def call_gemini(
    prompt: str,
    model_name: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Invoca la API de Gemini con el prompt proporcionado.

    Parámetros:
        prompt: texto del prompt estructurado (generado por build_analysis_prompt).
        model_name: identificador del modelo (por defecto, el configurado
            en settings.GEMINI_MODEL_NAME). Permite override para pruebas.

    Retorna:
        Tupla (respuesta_dict, error):
        - Éxito: (dict con la respuesta parseada del modelo, None)
        - Fallo: (None, str con el mensaje de error)

    Manejo de errores:
        - API key no configurada → error descriptivo.
        - Timeout de red → error con detalle.
        - Respuesta no parseable como JSON → error con los primeros 200 chars.
        - Cualquier excepción inesperada → error genérico logged.

    Ejemplo de uso:
        response, error = call_gemini(prompt)
        if error:
            logger.error(f"Error: {error}")
    """
    # 1) Validar que la API key esté configurada.
    if not settings.GEMINI_API_KEY:
        return None, "GEMINI_API_KEY no configurada en variables de entorno."

    # 2) Seleccionar el modelo (permite override por llamada para pruebas).
    model_id = model_name or settings.GEMINI_MODEL_NAME

    try:
        # 3) Instanciar el modelo generativo.
        model = genai.GenerativeModel(model_id)

        # 4) Configuración de generación para respuestas JSON limpias.
        # - temperature=0.2: baja temperatura = respuestas más deterministas.
        # - response_mime_type="application/json": fuerza salida JSON.
        generation_config = genai.types.GenerationConfig(
            temperature=0.2,
            top_p=0.9,
            top_k=40,
            max_output_tokens=1024,
            response_mime_type="application/json",
        )

        # 5) Ejecutar la petición.
        # El SDK maneja el timeout internamente (configurable en settings).
        logger.info(f"[AI SERVICE] Invocando modelo {model_id}...")
        response = model.generate_content(
            prompt,
            generation_config=generation_config,
        )

        # 6) Extraer y parsear la respuesta.
        raw_text = response.text.strip()

        # Limpiar posibles wrappers de markdown (```json ... ```)
        # que algunos modelos añaden a pesar de response_mime_type.
        if raw_text.startswith("```"):
            lines = raw_text.split("\n")
            # Eliminar primera y última línea si son fences de markdown.
            raw_text = "\n".join(lines[1:-1]).strip()

        # Parsear el JSON a diccionario Python.
        parsed_response = json.loads(raw_text)

        # 7) Extraer metadatos de uso de tokens (para control de costos).
        usage_metadata = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage_metadata = {
                "prompt_tokens": getattr(
                    response.usage_metadata, "prompt_token_count", 0
                ),
                "completion_tokens": getattr(
                    response.usage_metadata, "candidates_token_count", 0
                ),
                "total_tokens": getattr(
                    response.usage_metadata, "total_token_count", 0
                ),
            }

        # 8) Enriquecer la respuesta con metadatos del modelo.
        # Estos metadatos se usan en save_ai_analysis para persistir
        # model_used, tokens_used y raw_response.
        parsed_response["_metadata"] = {
            "model_used": model_id,
            "total_tokens": usage_metadata.get("total_tokens", 0),
            "raw_response": raw_text,
        }

        logger.info(
            f"[AI SERVICE] Respuesta recibida. "
            f"Tokens: {usage_metadata.get('total_tokens', 'N/A')}"
        )
        return parsed_response, None

    except json.JSONDecodeError as e:
        # La respuesta no es JSON válido (raro con response_mime_type, pero posible).
        logger.error(f"[AI SERVICE] JSON inválido en respuesta: {e}")
        return None, f"Respuesta de Gemini no es JSON válido: {raw_text[:200]}"

    except Exception as e:
        # Captura cualquier otro error (red, auth, quota, timeout, etc.).
        logger.exception(f"[AI SERVICE] Error invocando Gemini: {e}")
        return None, f"Error al invocar Gemini: {str(e)}"


# =============================================================================
# SECCIÓN 4: Persistencia del Análisis
# =============================================================================
def save_ai_analysis(
    db: Session,
    reconciliation_result_id: int,
    gemini_response: Dict[str, Any],
) -> Tuple[Optional[AIAnalysis], Optional[str]]:
    """
    Persiste el análisis de IA en la tabla `ai_analyses` de PostgreSQL.

    Parámetros:
        db: sesión activa de SQLAlchemy (inyectada por el router).
        reconciliation_result_id: ID del resultado de conciliación asociado.
        gemini_response: diccionario con la respuesta parseada de Gemini
            (debe incluir las claves: analysis_type, priority, explanation,
            recommendation, summary, _metadata).

    Retorna:
        Tupla (AIAnalysis, error):
        - Éxito: (instancia persistida, None)
        - Fallo: (None, mensaje de error)

    Notas de diseño:
        - Usa transacción atómica: si falla el commit, hace rollback.
        - El campo `analyzed_at` se establece con datetime.utcnow() para
          garantizar consistencia en zonas horarias.
    """
    try:
        # 1) Extraer metadatos del modelo (inyectados por call_gemini).
        metadata = gemini_response.get("_metadata", {})

        # 2) Construir la instancia del modelo ORM.
        analysis = AIAnalysis(
            reconciliation_result_id=reconciliation_result_id,
            analysis_type=gemini_response.get("analysis_type", "unmatched"),
            priority=gemini_response.get("priority", "media"),
            explanation=gemini_response.get("explanation", ""),
            recommendation=gemini_response.get("recommendation", ""),
            summary=gemini_response.get("summary", ""),
            raw_gemini_response=metadata.get("raw_response"),
            model_used=metadata.get("model_used", settings.GEMINI_MODEL_NAME),
            tokens_used=metadata.get("total_tokens", 0),
            analyzed_at=datetime.utcnow(),
        )

        # 3) Persistencia atómica: add → commit → refresh.
        db.add(analysis)
        db.commit()
        db.refresh(analysis)

        logger.info(
            f"[AI SERVICE] Análisis guardado: id={analysis.id}, "
            f"result_id={reconciliation_result_id}"
        )
        return analysis, None

    except Exception as e:
        # Rollback explícito para no dejar la sesión en estado inconsistente.
        db.rollback()
        logger.exception(f"[AI SERVICE] Error guardando análisis: {e}")
        return None, f"Error al persistir análisis de IA: {str(e)}"


# =============================================================================
# SECCIÓN 5: Orquestador Principal (Fachada)
# =============================================================================
def analyze_reconciliation(
    db: Session,
    reconciliation_result_id: int,
    reconciliation_data: Dict[str, Any],
) -> Tuple[Optional[AIAnalysis], Optional[str]]:
    """
    Orquesta el flujo completo de análisis de IA para un resultado de
    conciliación: construir prompt → invocar Gemini → persistir resultado.

    Esta es la función pública que deben invocar los routers/servicios de negocio.
    Es una fachada que oculta la complejidad de los pasos internos.

    Parámetros:
        db: sesión activa de SQLAlchemy.
        reconciliation_result_id: ID del resultado a analizar.
        reconciliation_data: datos canónicos de la conciliación (dict).

    Retorna:
        Tupla (AIAnalysis, error):
        - Éxito: (instancia persistida con el análisis, None)
        - Fallo: (None, mensaje de error descriptivo)

    Notas de diseño:
        - Si Gemini falla, se retorna el error pero NO se rompe el flujo
          de conciliación (el caller puede decidir continuar sin IA).
        - El prompt se construye dinámicamente según los datos recibidos.
        - La respuesta cruda se persiste para auditoría forense.

    Ejemplo de uso en un router:
        analysis, error = ai_service.analyze_reconciliation(
            db, result_id, reconciliation_data
        )
        if error:
            raise HTTPException(status_code=503, detail=error)
        return analysis
    """
    # 1) Construir el prompt estructurado.
    prompt = build_analysis_prompt(reconciliation_data)

    # 2) Invocar a Gemini.
    gemini_response, error = call_gemini(prompt)
    if error:
        return None, error

    # 3) Persistir el análisis en BD.
    analysis, save_error = save_ai_analysis(
        db, reconciliation_result_id, gemini_response
    )
    if save_error:
        return None, save_error

    # 4) Retornar el análisis persistido.
    return analysis, None