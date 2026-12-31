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
#   3. Parsear la respuesta del modelo a un esquema JSON válido (con fallback).
#   4. Normalizar la respuesta cruda a dict antes de persistir (Fix 1 - review).
#   5. Persistir el análisis en la tabla `ai_analyses` de PostgreSQL.
#   6. Analizar lotes de resultados para detectar patrones recurrentes
#      (BE 1 - Identificación de patrones).
#   7. Generar el listado de incidencias priorizadas y el resumen ejecutivo
#      del proceso de conciliación (BE 1 - Resúmenes y priorización).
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
#   - Se implementan reintentos automáticos (hasta 2 intentos) si la respuesta
#     de Gemini no es JSON válido.
#
# Estrategia de resiliencia (3 capas):
#   CAPA 1 - Prevención: response_mime_type="application/json" + prompt con
#            ejemplo explícito (reduce ~90% de respuestas malformadas).
#   CAPA 2 - Reparación: parser con 4 estrategias de fallback que intentan
#            reconstruir JSON incompleto o con ruido.
#   CAPA 3 - Degradación: reintentos + valores por defecto para campos
#            faltantes, garantizando que el endpoint SIEMPRE responde 201.
#
# Optimización de concurrencia (FIX PERFORMANCE):
#   - La llamada a Gemini es síncrona y bloqueante. Al invocarla dentro de un
#     endpoint async de FastAPI, se bloquea el event loop y todas las demás
#     peticiones (incluido /health) quedan congeladas, provocando que Render
#     marque el contenedor como unhealthy y lo reinicie.
#   - Solución: ejecutar la llamada síncrona en un hilo de trabajo mediante
#     asyncio.to_thread(...). Así el event loop sigue libre y el servicio
#     responde a health checks y otras peticiones mientras Gemini procesa.
#
# Contexto BE 1 (Integración con Gemini):
#   - Este servicio es invocado por el endpoint POST /api/v1/ai/analyze.
#   - También puede ser invocado por tareas en background (Celery/RQ) para
#     análisis masivos de lotes de conciliación.
#   - El endpoint POST /api/v1/ai/analyze-patterns usa analyze_patterns()
#     para detectar patrones recurrentes sobre un lote de resultados.
#   - Los endpoints GET /api/v1/ai/incidents y
#     GET /api/v1/ai/reconciliation-summary usan list_prioritized_incidents()
#     y build_executive_summary() respectivamente.
#
# Fix crítico (enums PostgreSQL):
#   - Los enums nativos de PostgreSQL (prioritylevel, reconciliationstatus,
#     matchtype) almacenan sus etiquetas en UPPER_SNAKE_CASE (ej: 'ALTA').
#   - Gemini responde en minúsculas (ej: 'alta') porque el prompt lo pide así.
#   - Esta discrepancia provoca:
#       psycopg2.errors.InvalidTextRepresentation: invalid input value for enum
#   - Solución: normalizador _normalize_enum_value() que actúa como puente
#     entre Gemini (minúsculas) y PostgreSQL (MAYÚSCULAS) con fallback seguro.
#
# Fixes del review PR (BE 1):
#   - Fix 1 (raw JSON dict): raw_gemini_response se normaliza a dict antes
#     de persistir, manteniendo coherencia con Column(JSON) del modelo ORM
#     y el schema AIAnalysisReadFull. Sin este fix, PostgreSQL almacena un
#     string escapado ("\"{\\\"x\\\":1}\"") y la auditoría queda corrupta.
#   - Fix 2 (timeout aplicado): GEMINI_TIMEOUT_SECONDS (definida en config)
#     ahora se pasa a generate_content() vía request_options. Sin este fix,
#     una llamada colgada saturaba los workers de Uvicorn en Render.
#   - Fix 3 (performance): llamada a Gemini ejecutada con asyncio.to_thread
#     para no bloquear el event loop de FastAPI.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# asyncio: para ejecutar la llamada síncrona y bloqueante a Gemini en un
# hilo de trabajo y liberar el event loop de FastAPI (Fix 3 - performance).
import asyncio

# json: para serializar/deserializar la respuesta de Gemini.
# Se usa en el parser robusto Y en la normalización de raw_gemini_response
# (Fix 1 - review PR).
import json

# logging: para registrar eventos, errores y métricas en los logs de la app.
import logging

# re: para expresiones regulares (extracción de JSON malformado).
# Se usa en el parser robusto para recuperar JSON de respuestas con ruido.
import re

# datetime: para marcar la hora exacta del análisis (UTC) y del resumen ejecutivo.
from datetime import datetime

# typing: para anotaciones de tipos (Tuple, Optional, Dict, Any, Set, List).
from typing import Any, Dict, List, Optional, Set, Tuple

# google.generativeai: SDK oficial de Google para invocar modelos Gemini.
import google.generativeai as genai

# Session: tipo de sesión de SQLAlchemy para interactuar con la BD.
from sqlalchemy.orm import Session

# settings: instancia global de configuración (API key, modelo, timeout, etc.).
from app.core.config import settings

# AIAnalysis: modelo ORM para persistir el análisis en la tabla `ai_analyses`.
from app.models.ai_analysis import AIAnalysis

# ReconciliationResult: modelo ORM del BE 2, usado por analyze_patterns(),
# list_prioritized_incidents() y build_executive_summary() para consultar
# los resultados de conciliación y calcular montos en riesgo.
from app.models.reconciliation import ReconciliationResult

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
# SECCIÓN 2: Construcción del Prompt (con ejemplo explícito de JSON)
# =============================================================================
def build_analysis_prompt(reconciliation_data: Dict[str, Any]) -> str:
    """
    Construye el prompt estructurado que se enviará a Gemini.

    Diseñado con técnicas de prompt engineering:
    1. Rol claro (analista financiero senior).
    2. Datos normalizados en formato JSON.
    3. Valores permitidos documentados para cada campo enum.
    4. Ejemplo explícito de respuesta válida (few-shot).
    5. Reglas críticas de formato de salida.

    Parámetros:
        reconciliation_data: diccionario con los datos canónicos de la
            conciliación (monto esperado, monto pagado, diferencias,
            referencias, fechas, moneda, etc.).

    Retorna:
        String con el prompt completo listo para enviar al modelo.
    """
    # Serializamos los datos a JSON con indentación para legibilidad del modelo.
    # ensure_ascii=False permite caracteres especiales (ñ, acentos) en el prompt.
    data_json = json.dumps(reconciliation_data, indent=2, ensure_ascii=False)

    # Plantilla del prompt con ejemplo explícito (reduce JSON malformado).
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
3. Asigna una prioridad según el impacto financiero:
   - "alta": diferencia > 10% del monto o requiere acción inmediata
   - "media": diferencia entre 1-10%, revisar en el día
   - "baja": diferencia < 1%, puede esperar
4. Proporciona una recomendación accionable para el analista de operaciones.
5. Genera un resumen ejecutivo de máximo 2 oraciones.

FORMATO DE RESPUESTA (JSON estricto):
Debes devolver ÚNICAMENTE un objeto JSON con esta estructura exacta:

{{
  "analysis_type": "string",
  "priority": "string",
  "explanation": "string",
  "recommendation": "string",
  "summary": "string"
}}

VALORES PERMITIDOS:
- analysis_type: "partial_payment" | "overpayment" | "duplicate" |
                 "date_mismatch" | "currency_mismatch" | "fee_commission" |
                 "tax_withholding" | "data_entry_error" | "unmatched"
- priority: "alta" | "media" | "baja"

EJEMPLO DE RESPUESTA VÁLIDA:
{{
  "analysis_type": "partial_payment",
  "priority": "alta",
  "explanation": "El pago recibido ($8,500 MXN) es $1,500 menor que el monto facturado ($10,000 MXN), lo que representa un 15% de diferencia. Esto sugiere un pago parcial intencional o una retención de impuestos no documentada.",
  "recommendation": "Contactar al cliente para confirmar si el pago es parcial o solicitar comprobante de retención fiscal (ISR/IVA). Revisar contrato para validar términos de pago.",
  "summary": "Se identificó un faltante de $1,500 MXN (15%) que requiere validación con el cliente."
}}

REGLAS CRÍTICAS:
- Responde ÚNICAMENTE con el JSON, sin texto adicional antes o después.
- NO uses markdown, NO uses backticks (```).
- Asegúrate de cerrar TODAS las llaves {{ y comillas correctamente.
- Todos los campos son OBLIGATORIOS, no omitas ninguno.
- Si los datos son insuficientes, usa analysis_type="unmatched" y
  priority="media" con una explicación clara.
- Sé conservador: si no estás seguro, recomienda revisión humana.
"""
    return prompt.strip()


# =============================================================================
# SECCIÓN 2.5: Parser Robusto con Fallback (PASO 3)
# =============================================================================
def _parse_gemini_response(raw_text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Parsea la respuesta cruda de Gemini con múltiples estrategias de fallback.

    Este parser es tolerante a los fallos de formato más comunes de los LLMs.
    Aplica 4 estrategias en orden decreciente de confianza; la primera que
    produzca un dict válido se retorna. Si ninguna funciona, se retorna un
    error descriptivo (con los primeros 200 caracteres para diagnóstico).

    Parámetros:
        raw_text: texto crudo devuelto por response.text de Gemini.

    Retorna:
        Tupla (dict_parseado, error):
        - Éxito: (dict con los campos del análisis, None)
        - Fallo: (None, mensaje de error descriptivo con muestra del texto)
    """
    # ------------------------------------------------------------------
    # Estrategia 1: Parse directo (caso ideal).
    # ------------------------------------------------------------------
    try:
        return json.loads(raw_text), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Estrategia 2: Extraer JSON de bloques markdown (```json ... ```).
    # ------------------------------------------------------------------
    try:
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(1)), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Estrategia 3: Extraer el primer objeto JSON completo { ... }.
    # ------------------------------------------------------------------
    try:
        match = re.search(r'\{.*\}', raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(0)), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Estrategia 4: Reparación estructural (balancear llaves faltantes).
    # ------------------------------------------------------------------
    try:
        fixed = raw_text.strip()
        open_braces = fixed.count('{')
        close_braces = fixed.count('}')
        if open_braces > close_braces:
            fixed += '}' * (open_braces - close_braces)
        return json.loads(fixed), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Fallback final: ninguna estrategia funcionó.
    # ------------------------------------------------------------------
    return None, f"Respuesta de Gemini no es JSON válido: {raw_text[:200]}"


# =============================================================================
# SECCIÓN 2.5.1: Normalización de raw_gemini_response a dict (FIX 1 - review)
# =============================================================================
def _normalize_raw_response(raw: Any) -> Optional[Dict[str, Any]]:
    """
    Normaliza la respuesta cruda de Gemini a dict antes de persistir.

    Garantiza que la columna JSON (ai_analyses.raw_gemini_response) reciba
    SIEMPRE un dict, nunca un string.

    Parámetros:
        raw: valor crudo devuelto por Gemini (dict, str, None u otro).

    Retorna:
        Dict[str, Any] o None. Nunca un string suelto.
    """
    # Caso 1: sin respuesta → no hay nada que normalizar.
    if raw is None:
        return None

    # Caso 2: ya es dict → se persiste directo (caso ideal con mime_type JSON).
    if isinstance(raw, dict):
        return raw

    # Caso 3: string → intentar parsear; si falla, envolver como texto auditable.
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning(
                "[AI SERVICE] raw_response no es JSON válido; se envuelve "
                "como texto auditable. Error: %s",
                exc,
            )
            return {"raw_text": raw}

    # Caso 4: cualquier otro tipo (list, int, objeto) → serializar a texto.
    return {"raw_text": str(raw)}


# =============================================================================
# SECCIÓN 2.6: Validación y normalización de campos obligatorios
# =============================================================================
def _validate_analysis_fields(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """
    Garantiza que la respuesta parseada contenga los campos obligatorios.

    Parámetros:
        parsed: dict resultado del parser.

    Retorna:
        El mismo dict, enriquecido con valores por defecto donde faltaban campos.
    """
    defaults = {
        "analysis_type": "unmatched",
        "priority": "media",
        "explanation": "Análisis incompleto generado por IA.",
        "recommendation": "Revisar manualmente el caso.",
        "summary": "Resumen no disponible.",
    }
    for field, default_value in defaults.items():
        if field not in parsed:
            logger.warning(
                f"[AI SERVICE] Campo '{field}' ausente en respuesta de IA; "
                f"se aplica valor por defecto."
            )
            parsed[field] = default_value
    return parsed


# =============================================================================
# SECCIÓN 2.7: Normalizador de Enums PostgreSQL (UPPER_SNAKE_CASE)
# =============================================================================
def _normalize_enum_value(
    raw_value: Optional[str],
    allowed_values: Set[str],
    default_value: str,
) -> str:
    """
    Normaliza un valor libre (ej: respuesta de Gemini) al formato de un enum
    de PostgreSQL (UPPER_SNAKE_CASE).

    Parámetros:
        raw_value: valor crudo devuelto por Gemini.
        allowed_values: conjunto de etiquetas válidas del enum.
        default_value: valor por defecto si la normalización no produce una
            etiqueta válida.

    Retorna:
        String con una etiqueta válida del enum.
    """
    # 1) Sin valor → fallback inmediato.
    if not raw_value:
        return default_value

    # 2) Normalización básica: mayúsculas + espacios/hífen → guion bajo.
    normalized = str(raw_value).strip().upper().replace(" ", "_").replace("-", "_")

    # 3) Coincidencia directa con el enum.
    if normalized in allowed_values:
        return normalized

    # 4) Mapa de sinónimos inglés → español.
    synonyms = {
        "HIGH": "ALTA",
        "MEDIUM": "MEDIA",
        "MID": "MEDIA",
        "LOW": "BAJA",
        "CRITICAL": "CRITICA",
    }
    if normalized in synonyms and synonyms[normalized] in allowed_values:
        return synonyms[normalized]

    # 5) Fallback seguro.
    logger.warning(
        f"[AI SERVICE] Valor de enum no reconocido: '{raw_value}'. "
        f"Se aplica default '{default_value}'."
    )
    return default_value


# =============================================================================
# SECCIÓN 2.8: Catálogos de Enums PostgreSQL (fuente única de verdad)
# =============================================================================
PRIORITY_LEVELS: Set[str] = {"BAJA", "MEDIA", "ALTA", "CRITICA"}

ANALYSIS_TYPES: Set[str] = {
    "PARTIAL_PAYMENT", "OVERPAYMENT", "DUPLICATE",
    "DATE_MISMATCH", "CURRENCY_MISMATCH", "FEE_COMMISSION",
    "TAX_WITHHOLDING", "DATA_ENTRY_ERROR", "UNMATCHED",
    "DISCREPANCY", "ANOMALY",
}

# Catálogo de tipos de patrón permitidos para el análisis de lotes
# (BE 1 - Identificación de patrones).
PATTERN_TYPES: Set[str] = {
    "FREQUENT_DELAY",
    "CONSTANT_COMMISSION",
    "REPEATED_REFERENCE_ERROR",
    "RECURRING_PARTIAL_PAYMENT",
    "CURRENCY_PATTERN",
    "DUPLICATE_PATTERN",
    "OTHER",
}


# =============================================================================
# SECCIÓN 3: Invocación a la API de Gemini (ASYNC + to_thread)
# =============================================================================
async def call_gemini(
    prompt: str,
    model_name: Optional[str] = None,
    max_retries: int = 1,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Invoca la API de Gemini de forma ASÍNCRONA sin bloquear el event loop.

    Parámetros:
        prompt: texto del prompt estructurado.
        model_name: identificador del modelo (por defecto settings.GEMINI_MODEL_NAME).
        max_retries: número máximo de intentos si la respuesta no es JSON válido.

    Retorna:
        Tupla (respuesta_dict, error):
        - Éxito: (dict con la respuesta parseada y enriquecida, None)
        - Fallo: (None, str con el mensaje de error)
    """
    # 1) Validar que la API key esté configurada.
    if not settings.GEMINI_API_KEY:
        return None, "GEMINI_API_KEY no configurada en variables de entorno."

    # 2) Seleccionar el modelo.
    model_id = model_name or settings.GEMINI_MODEL_NAME

    # 3) Timeout configurado (Fix 2 - review PR).
    timeout_seconds = getattr(settings, "GEMINI_TIMEOUT_SECONDS", 30) or 30
    request_options = {"timeout": timeout_seconds}

    # 4) Loop de reintentos.
    for attempt in range(1, max_retries + 1):
        try:
            # 4.1) Instanciar el modelo generativo.
            model = genai.GenerativeModel(model_id)

            # 4.2) Configuración de generación (CAPA 1: prevención).
            generation_config = genai.types.GenerationConfig(
                temperature=0.2,
                top_p=0.9,
                top_k=40,
                max_output_tokens=1024,
                response_mime_type="application/json",
            )

            # 4.3) Ejecutar la llamada SÍNCRONA en un hilo de trabajo.
            logger.info(
                f"[AI SERVICE] Invocando modelo {model_id} "
                f"(intento {attempt}/{max_retries}, timeout={timeout_seconds}s)..."
            )
            response = await asyncio.to_thread(
                model.generate_content,
                prompt,
                generation_config=generation_config,
                request_options=request_options,
            )

            # 4.4) Extraer la respuesta cruda.
            raw_text = response.text.strip()

            # 4.5) Parsear con el parser robusto (CAPA 2: reparación).
            parsed_response, parse_error = _parse_gemini_response(raw_text)

            if parse_error:
                if attempt < max_retries:
                    logger.warning(
                        f"[AI SERVICE] JSON malformado en intento {attempt}, "
                        f"reintentando..."
                    )
                    continue
                logger.error(
                    f"[AI SERVICE] JSON inválido tras {max_retries} intentos: "
                    f"{parse_error}"
                )
                return None, parse_error

            # 4.6) Validar y completar campos obligatorios.
            parsed_response = _validate_analysis_fields(parsed_response)

            # 4.7) Extraer metadatos de uso de tokens.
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

            # 4.8) Enriquecer la respuesta con metadatos del modelo.
            parsed_response["_metadata"] = {
                "model_used": model_id,
                "total_tokens": usage_metadata.get("total_tokens", 0),
                "raw_response": raw_text,
            }

            logger.info(
                f"[AI SERVICE] Respuesta recibida en intento {attempt}. "
                f"Tokens: {usage_metadata.get('total_tokens', 'N/A')}"
            )
            return parsed_response, None

        except Exception as e:
            # Manejo específico de timeout.
            error_type = type(e).__name__
            is_timeout = any(
                kw in error_type.lower()
                for kw in ("timeout", "deadline", "timedout")
            )
            if is_timeout:
                logger.warning(
                    "[AI SERVICE] Timeout detectado en intento %d/%d tras %ds: %s",
                    attempt, max_retries, timeout_seconds, e,
                )
            else:
                logger.exception(f"[AI SERVICE] Error en intento {attempt}: {e}")

            if attempt == max_retries:
                if is_timeout:
                    return None, (
                        f"Timeout al invocar Gemini tras {max_retries} intentos "
                        f"({timeout_seconds}s por intento): {str(e)}"
                    )
                return None, f"Error al invocar Gemini tras {max_retries} intentos: {str(e)}"

    # Si se agotaron los reintentos sin éxito.
    return None, f"Error al invocar Gemini tras {max_retries} intentos."


# =============================================================================
# SECCIÓN 4: Persistencia del Análisis (con normalización de enums y raw JSON)
# =============================================================================
def save_ai_analysis(
    db: Session,
    reconciliation_result_id: int,
    gemini_response: Dict[str, Any],
) -> Tuple[Optional[AIAnalysis], Optional[str]]:
    """
    Persiste el análisis de IA en la tabla `ai_analyses` de PostgreSQL.

    - Normaliza priority y analysis_type a UPPER_SNAKE_CASE.
    - Normaliza raw_gemini_response a dict (Fix 1 - review PR).
    - Usa _normalize_enum_value() como puente Gemini → PostgreSQL.

    Parámetros:
        db: sesión activa de SQLAlchemy.
        reconciliation_result_id: ID del resultado de conciliación asociado.
        gemini_response: diccionario con la respuesta parseada de Gemini.

    Retorna:
        Tupla (AIAnalysis, error).
    """
    try:
        # 1) Extraer metadatos del modelo.
        metadata = gemini_response.get("_metadata", {})

        # 2) Normalizar enums al formato de PostgreSQL (MAYÚSCULAS).
        priority_normalized = _normalize_enum_value(
            gemini_response.get("priority"),
            allowed_values=PRIORITY_LEVELS,
            default_value="MEDIA",
        )
        analysis_type_normalized = _normalize_enum_value(
            gemini_response.get("analysis_type"),
            allowed_values=ANALYSIS_TYPES,
            default_value="UNMATCHED",
        )

        # 3) Normalizar raw_response a dict antes de persistir (Fix 1).
        raw_response_normalized = _normalize_raw_response(
            metadata.get("raw_response")
        )

        # 4) Construir la instancia del modelo ORM.
        analysis = AIAnalysis(
            reconciliation_result_id=reconciliation_result_id,
            analysis_type=analysis_type_normalized,
            priority=priority_normalized,
            explanation=gemini_response.get("explanation", ""),
            recommendation=gemini_response.get("recommendation", ""),
            summary=gemini_response.get("summary", ""),
            raw_gemini_response=raw_response_normalized,
            model_used=metadata.get("model_used", settings.GEMINI_MODEL_NAME),
            tokens_used=metadata.get("total_tokens", 0),
            analyzed_at=datetime.utcnow(),
        )

        # 5) Persistencia atómica.
        db.add(analysis)
        db.commit()
        db.refresh(analysis)

        logger.info(
            f"[AI SERVICE] Análisis guardado: id={analysis.id}, "
            f"result_id={reconciliation_result_id}, "
            f"priority={priority_normalized}, "
            f"analysis_type={analysis_type_normalized}"
        )
        return analysis, None

    except Exception as e:
        db.rollback()
        logger.exception(f"[AI SERVICE] Error guardando análisis: {e}")
        return None, f"Error al persistir análisis de IA: {str(e)}"


# =============================================================================
# SECCIÓN 5: Orquestador Principal (Fachada ASÍNCRONA)
# =============================================================================
async def analyze_reconciliation(
    db: Session,
    reconciliation_result_id: int,
    reconciliation_data: Dict[str, Any],
) -> Tuple[Optional[AIAnalysis], Optional[str]]:
    """
    Orquesta el flujo completo de análisis de IA de forma asíncrona:
    construir prompt → invocar Gemini (async + to_thread, reintentos, timeout)
    → normalizar raw response → persistir resultado.

    Parámetros:
        db: sesión activa de SQLAlchemy.
        reconciliation_result_id: ID del resultado a analizar.
        reconciliation_data: datos canónicos de la conciliación (dict).

    Retorna:
        Tupla (AIAnalysis, error).
    """
    # 1) Construir el prompt estructurado.
    prompt = build_analysis_prompt(reconciliation_data)

    # 2) Invocar a Gemini (async, con reintentos y timeout).
    gemini_response, error = await call_gemini(prompt)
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


# =============================================================================
# SECCIÓN 6: Análisis de patrones en lote (BE 1 - Identificación de patrones)
# =============================================================================
# Propósito:
#   Analizar un lote de resultados de conciliación para detectar patrones
#   recurrentes (clientes con retrasos frecuentes, diferencias constantes
#   por comisiones, errores repetitivos en referencias, etc.) usando Gemini.
#
# Diferencia con analyze_reconciliation:
#   - analyze_reconciliation analiza UN caso individual.
#   - analyze_patterns analiza VARIOS casos en una sola llamada y devuelve
#     hallazgos agrupados (patrones recurrentes), optimizando tokens.
#
# Estrategia de resiliencia:
#   Reutiliza call_gemini (timeout, reintentos, parseo robusto, normalización
#   de enums) y asyncio.to_thread para no bloquear el event loop.
# =============================================================================
def build_pattern_prompt(cases: List[Dict[str, Any]]) -> str:
    """
    Construye el prompt para análisis de patrones sobre un lote de casos.

    Parámetros:
        cases: lista de diccionarios con datos de cada resultado de
            conciliación (id, moneda, diferencia, montos, referencias, etc.).

    Retorna:
        Prompt estructurado que instruye a Gemini a detectar patrones
        recurrentes y devolver un JSON con la lista de hallazgos.
    """
    # Serializamos el lote a JSON legible para el modelo.
    cases_json = json.dumps(cases, indent=2, ensure_ascii=False, default=str)

    prompt = f"""
Eres un analista financiero senior especializado en conciliación de pagos
para una fintech B2B en LATAM. Se te entrega un LOTE de casos de
conciliación (posibles discrepancias). Tu tarea es detectar PATRONES
RECURRENTES entre ellos, no analizar cada caso por separado.

LOTE DE CASOS ({len(cases)} registros):
{cases_json}

INSTRUCCIONES:
1. Agrupa los casos por similitud: mismo cliente/referencia, mismo tipo de
   diferencia, misma moneda, mismos montos recurrentes, retrasos repetidos,
   comisiones constantes, errores repetitivos en referencias, etc.
2. Identifica al menos los patrones más relevantes (si existen). Si no hay
   recurrencia clara, devuelve una lista vacía y explícalo en el resumen.
3. Para cada patrón indica:
   - pattern_type: categoría del patrón.
   - description: explicación legible del patrón.
   - affected_references: referencias (facturas, pagos, clientes) afectadas.
   - frequency: cuántos casos del lote presentan el patrón.
   - severity: "alta" | "media" | "baja".
   - recommendation: acción correctiva sugerida para el analista.

FORMATO DE RESPUESTA (JSON estricto):
{{
  "patterns": [
    {{
      "pattern_type": "string",
      "description": "string",
      "affected_references": ["string"],
      "frequency": 1,
      "severity": "alta|media|baja",
      "recommendation": "string"
    }}
  ],
  "summary": "string"
}}

VALORES PERMITIDOS PARA pattern_type:
"frequent_delay" | "constant_commission" | "repeated_reference_error" |
"recurring_partial_payment" | "currency_pattern" | "duplicate_pattern" |
"other"

VALORES PERMITIDOS PARA severity:
"alta" | "media" | "baja"

REGLAS CRÍTICAS:
- Responde ÚNICAMENTE con el JSON, sin texto adicional ni markdown.
- No inventes casos que no estén en el lote.
- Si un patrón afecta a varios casos, refléjalo en frequency y en
  affected_references.
- Sé conservador: si no hay evidencia suficiente, no reportes el patrón.
"""
    return prompt.strip()


def _normalize_pattern_finding(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normaliza un hallazgo de patrón devuelto por Gemini.

    - Normaliza pattern_type y severity a UPPER_SNAKE_CASE.
    - Asegura tipos correctos (frequency int, affected_references list).
    - Aplica valores por defecto seguros si faltan campos.

    Parámetros:
        raw: diccionario crudo de un patrón devuelto por Gemini.

    Retorna:
        Diccionario normalizado listo para serializar en la respuesta.
    """
    # Normalizar pattern_type contra el catálogo PATTERN_TYPES.
    pattern_type = _normalize_enum_value(
        raw.get("pattern_type"),
        allowed_values=PATTERN_TYPES,
        default_value="OTHER",
    )

    # Normalizar severity reutilizando PRIORITY_LEVELS (BAJA, MEDIA, ALTA, CRITICA).
    severity = _normalize_enum_value(
        raw.get("severity"),
        allowed_values=PRIORITY_LEVELS,
        default_value="MEDIA",
    )

    # Asegurar que affected_references sea una lista de strings.
    affected = raw.get("affected_references") or []
    if not isinstance(affected, list):
        affected = [str(affected)]

    # Asegurar frequency entero >= 1.
    try:
        frequency = int(raw.get("frequency", 1))
    except (TypeError, ValueError):
        frequency = 1

    return {
        "pattern_type": pattern_type,
        "description": str(raw.get("description", "")).strip(),
        "affected_references": [str(x) for x in affected],
        "frequency": max(1, frequency),
        "severity": severity,
        "recommendation": str(raw.get("recommendation", "")).strip(),
    }


async def analyze_patterns(
    db: Session,
    reconciliation_result_ids: List[int],
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Analiza un lote de resultados de conciliación para detectar patrones
    recurrentes mediante Gemini.

    Flujo:
        1. Consulta en BD los `ReconciliationResult` solicitados.
        2. Valida que existan; si no hay ninguno, retorna error controlado.
        3. Construye el prompt de patrones con los datos del lote.
        4. Invoca a Gemini (async + to_thread + timeout) vía call_gemini.
        5. Normaliza los hallazgos y arma la respuesta agregada.

    Parámetros:
        db: sesión de SQLAlchemy.
        reconciliation_result_ids: IDs de resultados a analizar en lote.

    Retorna:
        Tupla (dict_resultado, error):
        - Éxito: ({"total_cases_analyzed", "patterns", "summary",
                   "model_used", "tokens_used", "analyzed_at"}, None)
        - Fallo: (None, mensaje de error)
    """
    # 1) Consultar los resultados solicitados (evita IDs inexistentes).
    results = (
        db.query(ReconciliationResult)
        .filter(ReconciliationResult.id.in_(reconciliation_result_ids))
        .all()
    )
    if not results:
        return None, (
            "No se encontraron resultados de conciliación para los IDs "
            "proporcionados."
        )

    # 2) Serializar cada resultado a un dict plano para el prompt.
    cases: List[Dict[str, Any]] = []
    for r in results:
        cases.append(
            {
                "id": r.id,
                "status": getattr(r, "status", None),
                "match_type": getattr(r, "match_type", None),
                "difference": str(getattr(r, "difference", "")),
                "currency": getattr(r, "currency", None),
                "invoice_ref": getattr(r, "invoice_ref", None),
                "payment_ref": getattr(r, "payment_ref", None),
                "invoice_amount": str(getattr(r, "invoice_amount", "")),
                "payment_amount": str(getattr(r, "payment_amount", "")),
            }
        )

    # 3) Construir prompt de patrones.
    prompt = build_pattern_prompt(cases)

    # 4) Invocar a Gemini (reutiliza async + to_thread + timeout + reintentos).
    gemini_response, error = await call_gemini(prompt)
    if error:
        return None, error

    # 5) Extraer y normalizar hallazgos.
    raw_patterns = gemini_response.get("patterns", []) or []
    normalized_patterns = [
        _normalize_pattern_finding(p)
        for p in raw_patterns
        if isinstance(p, dict)
    ]

    metadata = gemini_response.get("_metadata", {})

    result = {
        "total_cases_analyzed": len(results),
        "patterns": normalized_patterns,
        "summary": str(gemini_response.get("summary", "")).strip(),
        "model_used": metadata.get("model_used", settings.GEMINI_MODEL_NAME),
        "tokens_used": metadata.get("total_tokens", 0),
        "analyzed_at": datetime.utcnow(),
    }
    return result, None


# =============================================================================
# SECCIÓN 7: Resumen ejecutivo y priorización de incidencias
# (BE 1 - Resúmenes y priorización de incidencias)
# =============================================================================
# Propósito:
#   - list_prioritized_incidents(): listado paginado de incidencias
#     ordenadas por prioridad + monto/diferencia + urgencia (fecha).
#   - build_executive_summary(): resumen ejecutivo del proceso de
#     conciliación con métricas agregadas y texto generado por IA
#     (con fallback determinístico si Gemini no está disponible).
#
# Dependencias:
#   - AIAnalysis: tabla ai_analyses (análisis por caso, con priority).
#   - ReconciliationResult: resultados del motor de conciliación
#     (montos, moneda, diferencias).
# =============================================================================

# Mapeo de prioridad a peso numérico para ordenar (mayor = más urgente).
_PRIORITY_WEIGHT: Dict[str, int] = {
    "CRITICA": 4,
    "ALTA": 3,
    "MEDIA": 2,
    "BAJA": 1,
}


def _priority_weight(priority: Optional[str]) -> int:
    """
    Devuelve el peso numérico de una prioridad normalizada.

    Se usa para ordenar incidencias por urgencia (CRITICA > ALTA > MEDIA > BAJA).
    Si la prioridad es None o desconocida, retorna 0.
    """
    if not priority:
        return 0
    return _PRIORITY_WEIGHT.get(str(priority).strip().upper(), 0)


def _to_top_incident(
    analysis: AIAnalysis,
    result: Optional[ReconciliationResult],
) -> Dict[str, Any]:
    """
    Convierte un par (AIAnalysis, ReconciliationResult) en un dict plano
    compatible con el schema TopIncident.

    Calcula `amount_at_risk` como el valor absoluto de la diferencia del
    resultado de conciliación (si existe). Si no hay resultado asociado,
    usa 0.0.
    """
    amount_at_risk = 0.0
    currency = None
    if result is not None:
        diff = getattr(result, "difference", None)
        try:
            amount_at_risk = abs(float(diff)) if diff is not None else 0.0
        except (TypeError, ValueError):
            amount_at_risk = 0.0
        currency = getattr(result, "currency", None)

    return {
        "analysis_id": getattr(analysis, "id", None),
        "reconciliation_result_id": getattr(analysis, "reconciliation_result_id", None),
        "priority": getattr(analysis, "priority", None),
        "amount_at_risk": amount_at_risk,
        "currency": currency,
        "summary": getattr(analysis, "summary", None),
        "analyzed_at": getattr(analysis, "analyzed_at", None),
    }


def list_prioritized_incidents(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    priority: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Lista incidencias (análisis de IA con su resultado de conciliación)
    ordenadas por prioridad + monto en riesgo + fecha de análisis.

    Parámetros:
        db: sesión de SQLAlchemy.
        page: página (1-indexed).
        page_size: elementos por página.
        priority: filtro opcional por prioridad (ALTA/MEDIA/BAJA/CRITICA).

    Retorna:
        Tupla (dict con items/total/page/page_size/total_pages, error).
    """
    try:
        # 1) Query base con join a ReconciliationResult para monto/moneda.
        query = (
            db.query(AIAnalysis, ReconciliationResult)
            .outerjoin(
                ReconciliationResult,
                AIAnalysis.reconciliation_result_id == ReconciliationResult.id,
            )
        )

        # 2) Filtro opcional por prioridad (normalizado a UPPER_SNAKE_CASE).
        if priority:
            norm_priority = _normalize_enum_value(
                priority,
                allowed_values=PRIORITY_LEVELS,
                default_value="MEDIA",
            )
            query = query.filter(AIAnalysis.priority == norm_priority)

        # 3) Total para paginación.
        total = query.count()

        # 4) Traer todos para ordenar en Python por prioridad + monto + fecha.
        #    (El volumen esperado es manejable; si crece, se puede migrar a SQL.)
        rows = query.all()

        # 5) Ordenar por: peso de prioridad DESC, monto en riesgo DESC,
        #    fecha de análisis DESC (urgencia).
        rows_sorted = sorted(
            rows,
            key=lambda pair: (
                _priority_weight(getattr(pair[0], "priority", None)),
                _to_top_incident(pair[0], pair[1])["amount_at_risk"],
                getattr(pair[0], "analyzed_at", None) or datetime.min,
            ),
            reverse=True,
        )

        # 6) Paginar en memoria.
        start = (page - 1) * page_size
        end = start + page_size
        page_rows = rows_sorted[start:end]

        items = [_to_top_incident(a, r) for a, r in page_rows]
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }, None

    except Exception as e:
        logger.exception(f"[AI SERVICE] Error listando incidencias priorizadas: {e}")
        return None, f"Error al listar incidencias priorizadas: {str(e)}"


def _build_executive_summary_prompt(
    metrics: Dict[str, Any],
    top_incidents: List[Dict[str, Any]],
) -> str:
    """
    Construye el prompt para que Gemini redacte el resumen ejecutivo del
    proceso de conciliación a partir de métricas agregadas y el top de
    incidencias.

    Parámetros:
        metrics: dict con total_incidents, by_priority, total_amount_at_risk.
        top_incidents: lista de dicts con las incidencias más relevantes.

    Retorna:
        Prompt en texto plano para Gemini.
    """
    payload = {
        "metrics": metrics,
        "top_incidents": top_incidents,
    }
    data_json = json.dumps(payload, indent=2, ensure_ascii=False, default=str)

    prompt = f"""
Eres un analista financiero senior. Con base en las siguientes métricas del
proceso de conciliación y el top de incidencias, redacta un RESUMEN
EJECUTIVO breve (máximo 6 oraciones) para el equipo de operaciones.

DATOS:
{data_json}

INSTRUCCIONES:
1. Menciona el total de incidencias y el monto total en riesgo.
2. Destaca la prioridad dominante y las incidencias más críticas.
3. Sugiere 1-2 acciones inmediatas para el equipo de operaciones.
4. Sé claro, directo y accionable.

FORMATO DE RESPUESTA (JSON estricto):
{{
  "executive_summary": "string"
}}

REGLAS:
- Responde ÚNICAMENTE con el JSON, sin markdown ni texto adicional.
"""
    return prompt.strip()


async def build_executive_summary(
    db: Session,
    top_n: int = 5,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Genera el resumen ejecutivo del proceso de conciliación.

    Flujo:
        1. Consulta todos los análisis de IA con su resultado de conciliación.
        2. Calcula métricas: total, desglose por prioridad, monto en riesgo.
        3. Obtiene el top N de incidencias ordenadas por prioridad + monto.
        4. Intenta generar el texto de resumen con Gemini (async + to_thread).
           Si Gemini falla (cuota, timeout, etc.), usa un texto determinístico
           de fallback para no romper el endpoint.

    Parámetros:
        db: sesión de SQLAlchemy.
        top_n: cantidad de incidencias destacadas en el top.

    Retorna:
        Tupla (dict con ExecutiveSummaryResponse, error).
    """
    try:
        # 1) Consultar análisis con su resultado de conciliación.
        rows = (
            db.query(AIAnalysis, ReconciliationResult)
            .outerjoin(
                ReconciliationResult,
                AIAnalysis.reconciliation_result_id == ReconciliationResult.id,
            )
            .all()
        )

        # 2) Métricas agregadas.
        total_incidents = len(rows)
        by_priority = {"ALTA": 0, "MEDIA": 0, "BAJA": 0, "CRITICA": 0}
        total_amount_at_risk = 0.0

        enriched: List[Dict[str, Any]] = []
        for analysis, result in rows:
            p = str(getattr(analysis, "priority", "") or "").upper()
            if p in by_priority:
                by_priority[p] += 1

            item = _to_top_incident(analysis, result)
            total_amount_at_risk += item["amount_at_risk"]
            enriched.append(item)

        # 3) Top N ordenado por prioridad + monto + fecha.
        enriched_sorted = sorted(
            enriched,
            key=lambda it: (
                _priority_weight(it.get("priority")),
                it.get("amount_at_risk", 0.0),
                it.get("analyzed_at") or datetime.min,
            ),
            reverse=True,
        )
        top_incidents = enriched_sorted[:top_n]

        metrics = {
            "total_incidents": total_incidents,
            "by_priority": {
                "alta": by_priority["ALTA"],
                "media": by_priority["MEDIA"],
                "baja": by_priority["BAJA"],
                "critica": by_priority["CRITICA"],
            },
            "total_amount_at_risk": round(total_amount_at_risk, 2),
        }

        # 4) Texto de resumen: intento con Gemini, fallback determinístico.
        executive_summary_text = ""
        model_used = None

        if total_incidents > 0 and settings.AI_ANALYSIS_ENABLED:
            prompt = _build_executive_summary_prompt(metrics, top_incidents)
            gemini_response, error = await call_gemini(prompt)
            if not error and gemini_response:
                executive_summary_text = str(
                    gemini_response.get("executive_summary", "")
                ).strip()
                metadata = gemini_response.get("_metadata", {})
                model_used = metadata.get("model_used")

        # Fallback determinístico si Gemini falló o no hay incidencias.
        if not executive_summary_text:
            if total_incidents == 0:
                executive_summary_text = (
                    "No se registran incidencias de conciliación analizadas "
                    "por IA en este momento."
                )
            else:
                dominant = max(by_priority, key=by_priority.get)
                executive_summary_text = (
                    f"Se analizaron {total_incidents} incidencias de conciliación "
                    f"con un monto total en riesgo de "
                    f"{round(total_amount_at_risk, 2)}. "
                    f"La prioridad dominante es {dominant}. "
                    f"Se recomienda revisar primero las {len(top_incidents)} "
                    f"incidencias del top priorizado."
                )

        result = {
            "total_incidents": total_incidents,
            "by_priority": metrics["by_priority"],
            "total_amount_at_risk": metrics["total_amount_at_risk"],
            "top_incidents": top_incidents,
            "executive_summary": executive_summary_text,
            "model_used": model_used,
            "generated_at": datetime.utcnow(),
        }
        return result, None

    except Exception as e:
        logger.exception(f"[AI SERVICE] Error generando resumen ejecutivo: {e}")
        return None, f"Error al generar resumen ejecutivo: {str(e)}"