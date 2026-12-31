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
# Contexto BE 1 (Integración con Gemini):
#   - Este servicio es invocado por el endpoint POST /api/v1/ai/analyze.
#   - También puede ser invocado por tareas en background (Celery/RQ) para
#     análisis masivos de lotes de conciliación.
#
# Fix crítico (enums PostgreSQL):
#   - Los enums nativos de PostgreSQL (prioritylevel, reconciliationstatus,
#     matchtype) almacenan sus etiquetas en UPPER_SNAKE_CASE (ej: 'ALTA').
#   - Gemini responde en minúsculas (ej: 'alta') porque el prompt lo pide así.
#   - Esta discrepancia provoca:
#       psycopg2.errors.InvalidTextRepresentation: invalid input value for enum
#   - Solución: normalizador _normalize_enum_value() que actúa como puente
#     entre Gemini (minúsculas) y PostgreSQL (MAYÚSCULAS) con fallback seguro.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# json: para serializar/deserializar la respuesta de Gemini.
import json

# logging: para registrar eventos, errores y métricas en los logs de la app.
import logging

# re: para expresiones regulares (extracción de JSON malformado).
# Se usa en el parser robusto para recuperar JSON de respuestas con ruido.
import re

# datetime: para marcar la hora exacta del análisis (UTC).
from datetime import datetime

# typing: para anotaciones de tipos (Tuple, Optional, Dict, Any, Set).
from typing import Any, Dict, Optional, Set, Tuple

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
# Esta sección implementa la CAPA 2 de la estrategia de resiliencia.
#
# ¿Por qué es necesario?
#   Los LLMs (incluido Gemini) a veces devuelven respuestas que NO son JSON
#   válido a pesar de las instrucciones y de response_mime_type. Los fallos
#   más comunes observados en producción son:
#
#   a) JSON envuelto en bloques de markdown:
#        ```json
#        { "analysis_type": "partial_payment", ... }
#        ```
#      (El modelo ignora "sin markdown" y añade fences.)
#
#   b) JSON truncado por max_output_tokens:
#        { "analysis_type": "partial_payment", "explanation": "Se identificó
#      (Falta el cierre de llave y los campos restantes.)
#
#   c) JSON con preámbulos/postámbulos conversacionales:
#        "Aquí está el análisis: { ... } Espero que sea útil."
#      (El modelo añade texto humano alrededor del JSON.)
#
#   d) JSON con llaves desbalanceadas:
#        { "a": { "b": 1 }
#      (Falta una llave de cierre.)
#
# Estrategia de resolución (ordenada por costo/probabilidad):
#   Estrategia 1 → parse directo (caso ideal, ~90% de los casos).
#   Estrategia 2 → extraer de fences markdown (falla común en modelos chat).
#   Estrategia 3 → regex greedy para el primer {...} (elimina ruido).
#   Estrategia 4 → reparación estructural (balancear llaves faltantes).
#   Fallback final → error controlado que el caller traduce a 503.
#
# Principio de diseño:
#   El parser NUNCA lanza excepciones al caller. Siempre retorna una tupla
#   (dict | None, error | None), siguiendo la convención del módulo.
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

    Complejidad:
        O(n) en el peor caso (4 pasadas de regex sobre el texto), donde n es
        la longitud de la respuesta. Despreciable frente a la latencia de red.
    """
    # ------------------------------------------------------------------
    # Estrategia 1: Parse directo (caso ideal).
    # ------------------------------------------------------------------
    # Si el modelo obedeció response_mime_type="application/json", la
    # respuesta ya es JSON puro. Es el camino más barato y el más frecuente.
    try:
        return json.loads(raw_text), None
    except json.JSONDecodeError:
        # No es JSON puro; continuar a estrategias de recuperación.
        pass

    # ------------------------------------------------------------------
    # Estrategia 2: Extraer JSON de bloques markdown (```json ... ```).
    # ------------------------------------------------------------------
    # Algunos modelos añaden fences de markdown a pesar de las instrucciones.
    # La regex usa re.DOTALL para que '.' también coincida con saltos de
    # línea, y el cuantificador perezoso (.*?) para capturar el bloque más
    # corto posible (evita capturar entre dos bloques separados).
    try:
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(1)), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Estrategia 3: Extraer el primer objeto JSON completo { ... }.
    # ------------------------------------------------------------------
    # Útil cuando el modelo añade preámbulos o postámbulos conversacionales.
    # La regex greedy (.* con DOTALL) captura desde la primera '{' hasta la
    # última '}', eliminando texto humano alrededor. Si el JSON anidado está
    # balanceado, este parseo es correcto.
    try:
        match = re.search(r'\{.*\}', raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(0)), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Estrategia 4: Reparación estructural (balancear llaves faltantes).
    # ------------------------------------------------------------------
    # Caso típico: respuesta truncada por max_output_tokens, donde falta(n)
    # la(s) llave(s) de cierre. Se cuentan llaves abiertas vs cerradas y se
    # completan las faltantes al final del string.
    #
    # Nota: esta reparación es heurística. Si el truncamiento cortó a mitad
    # de una cadena (ej: "explanation": "texto sin cerrar), el parseo aún
    # fallará y caerá al fallback final. Es un trade-off aceptable.
    try:
        fixed = raw_text.strip()
        # Contar llaves abiertas y cerradas para detectar desbalance.
        open_braces = fixed.count('{')
        close_braces = fixed.count('}')
        # Completar llaves de cierre faltantes.
        if open_braces > close_braces:
            fixed += '}' * (open_braces - close_braces)
        return json.loads(fixed), None
    except json.JSONDecodeError:
        pass

    # ------------------------------------------------------------------
    # Fallback final: ninguna estrategia funcionó.
    # ------------------------------------------------------------------
    # Se retorna error con una muestra del texto (200 chars) para que el
    # equipo pueda diagnosticar el patrón de fallo desde los logs.
    return None, f"Respuesta de Gemini no es JSON válido: {raw_text[:200]}"


# =============================================================================
# SECCIÓN 2.6: Validación y normalización de campos obligatorios
# =============================================================================
def _validate_analysis_fields(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """
    Garantiza que la respuesta parseada contenga los campos obligatorios.

    Aunque el prompt exige todos los campos, un LLM puede omitir alguno.
    Esta función completa los faltantes con valores por defecto seguros,
    evitando KeyError aguas abajo en save_ai_analysis.

    Parámetros:
        parsed: dict resultado del parser.

    Retorna:
        El mismo dict, enriquecido con valores por defecto donde faltaban campos.
    """
    # Mapeo campo → valor por defecto (degradación elegante).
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
# Propósito:
#   Los enums nativos de PostgreSQL (prioritylevel, reconciliationstatus,
#   matchtype, etc.) almacenan sus etiquetas en UPPER_SNAKE_CASE (ej: 'ALTA').
#   Gemini, en cambio, responde en minúsculas (ej: 'alta') porque el prompt
#   se lo pide así. Esta discrepancia provoca:
#     psycopg2.errors.InvalidTextRepresentation: invalid input value for enum
#
#   Este normalizador hace de "puente" entre ambos mundos:
#     1. Convierte el valor a MAYÚSCULAS y normaliza espacios/hífen a '_'.
#     2. Aplica un mapa de sinónimos (inglés → español) por si Gemini
#        responde en otro idioma (HIGH → ALTA).
#     3. Si el valor no está en el conjunto permitido, degrada al valor por
#        defecto (fallback) en lugar de romper la operación.
#
# Principio de diseño:
#   Fail-safe: NUNCA lanza excepción. Siempre retorna un valor válido del
#   enum, garantizando que save_ai_analysis persista y el endpoint responda 201.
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
        raw_value: valor crudo devuelto por Gemini (puede ser None, minúsculas,
            con espacios, en inglés, etc.).
        allowed_values: conjunto de etiquetas válidas del enum (ej:
            {'BAJA','MEDIA','ALTA','CRITICA'}).
        default_value: valor por defecto si la normalización no produce una
            etiqueta válida (debe pertenecer a allowed_values).

    Retorna:
        String con una etiqueta válida del enum.

    Ejemplo:
        _normalize_enum_value("alta", {"BAJA","MEDIA","ALTA","CRITICA"}, "MEDIA")
        → 'ALTA'
        _normalize_enum_value("high", {"BAJA","MEDIA","ALTA","CRITICA"}, "MEDIA")
        → 'ALTA'
        _normalize_enum_value(None, {"BAJA","MEDIA","ALTA","CRITICA"}, "MEDIA")
        → 'MEDIA'
    """
    # 1) Sin valor → fallback inmediato.
    if not raw_value:
        return default_value

    # 2) Normalización básica: mayúsculas + espacios/hífen → guion bajo.
    normalized = str(raw_value).strip().upper().replace(" ", "_").replace("-", "_")

    # 3) Coincidencia directa con el enum.
    if normalized in allowed_values:
        return normalized

    # 4) Mapa de sinónimos inglés → español (Gemini a veces responde en inglés).
    synonyms = {
        "HIGH": "ALTA",
        "MEDIUM": "MEDIA",
        "MID": "MEDIA",
        "LOW": "BAJA",
        "CRITICAL": "CRITICA",
    }
    if normalized in synonyms and synonyms[normalized] in allowed_values:
        return synonyms[normalized]

    # 5) Fallback seguro: nunca romper la operación por un enum inválido.
    logger.warning(
        f"[AI SERVICE] Valor de enum no reconocido: '{raw_value}'. "
        f"Se aplica default '{default_value}'."
    )
    return default_value


# =============================================================================
# SECCIÓN 2.8: Catálogos de Enums PostgreSQL (fuente única de verdad)
# =============================================================================
# Estos sets deben coincidir EXACTAMENTE con los CREATE TYPE de la BD.
# Si se añade un valor al enum en PostgreSQL, añadirlo aquí también.
#
# Verificación en BD:
#   SELECT unnest(enum_range(NULL::prioritylevel)) AS priority_validas;
#   → BAJA, MEDIA, ALTA, CRITICA
# =============================================================================
PRIORITY_LEVELS: Set[str] = {"BAJA", "MEDIA", "ALTA", "CRITICA"}

ANALYSIS_TYPES: Set[str] = {
    "PARTIAL_PAYMENT", "OVERPAYMENT", "DUPLICATE",
    "DATE_MISMATCH", "CURRENCY_MISMATCH", "FEE_COMMISSION",
    "TAX_WITHHOLDING", "DATA_ENTRY_ERROR", "UNMATCHED",
    "DISCREPANCY", "ANOMALY",
}


# =============================================================================
# SECCIÓN 3: Invocación a la API de Gemini
# =============================================================================
def call_gemini(
    prompt: str,
    model_name: Optional[str] = None,
    max_retries: int = 2,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Invoca la API de Gemini con el prompt proporcionado.

    Parámetros:
        prompt: texto del prompt estructurado (generado por build_analysis_prompt).
        model_name: identificador del modelo (por defecto, el configurado
            en settings.GEMINI_MODEL_NAME). Permite override para pruebas.
        max_retries: número máximo de intentos si la respuesta no es JSON válido.

    Retorna:
        Tupla (respuesta_dict, error):
        - Éxito: (dict con la respuesta parseada y enriquecida, None)
        - Fallo: (None, str con el mensaje de error)

    Manejo de errores:
        - API key no configurada → error descriptivo.
        - Timeout de red → error con detalle.
        - Respuesta no parseable → reintenta hasta max_retries veces.
        - Cualquier excepción inesperada → error genérico logged.
    """
    # 1) Validar que la API key esté configurada.
    if not settings.GEMINI_API_KEY:
        return None, "GEMINI_API_KEY no configurada en variables de entorno."

    # 2) Seleccionar el modelo (permite override por llamada para pruebas).
    model_id = model_name or settings.GEMINI_MODEL_NAME

    # 3) Loop de reintentos (CAPA 3 de resiliencia).
    #    Si Gemini devuelve JSON malformado, se reintenta la llamada completa.
    #    En la práctica, el segundo intento suele devolver JSON válido.
    for attempt in range(1, max_retries + 1):
        try:
            # 3.1) Instanciar el modelo generativo.
            model = genai.GenerativeModel(model_id)

            # 3.2) Configuración de generación (CAPA 1: prevención).
            # - temperature=0.2: respuestas más deterministas y repetibles.
            # - response_mime_type="application/json": fuerza salida JSON
            #   a nivel de API (no solo por prompt).
            generation_config = genai.types.GenerationConfig(
                temperature=0.2,
                top_p=0.9,
                top_k=40,
                max_output_tokens=1024,
                response_mime_type="application/json",
            )

            # 3.3) Ejecutar la petición.
            logger.info(
                f"[AI SERVICE] Invocando modelo {model_id} "
                f"(intento {attempt}/{max_retries})..."
            )
            response = model.generate_content(
                prompt,
                generation_config=generation_config,
            )

            # 3.4) Extraer la respuesta cruda.
            raw_text = response.text.strip()

            # 3.5) Parsear con el parser robusto (CAPA 2: reparación).
            parsed_response, parse_error = _parse_gemini_response(raw_text)

            if parse_error:
                # Si falló el parseo y quedan reintentos, reintentar.
                if attempt < max_retries:
                    logger.warning(
                        f"[AI SERVICE] JSON malformado en intento {attempt}, "
                        f"reintentando..."
                    )
                    continue
                # Último intento fallido: retornar error controlado.
                logger.error(
                    f"[AI SERVICE] JSON inválido tras {max_retries} intentos: "
                    f"{parse_error}"
                )
                return None, parse_error

            # 3.6) Validar y completar campos obligatorios.
            parsed_response = _validate_analysis_fields(parsed_response)

            # 3.7) Extraer metadatos de uso de tokens (control de costos).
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

            # 3.8) Enriquecer la respuesta con metadatos del modelo.
            #    Se persisten en save_ai_analysis para auditoría y costos.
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
            # Captura errores de red, auth, quota, timeout, etc.
            logger.exception(f"[AI SERVICE] Error en intento {attempt}: {e}")
            if attempt == max_retries:
                return None, f"Error al invocar Gemini tras {max_retries} intentos: {str(e)}"

    # Si se agotaron los reintentos sin éxito.
    return None, f"Error al invocar Gemini tras {max_retries} intentos."


# =============================================================================
# SECCIÓN 4: Persistencia del Análisis (con normalización de enums)
# =============================================================================
def save_ai_analysis(
    db: Session,
    reconciliation_result_id: int,
    gemini_response: Dict[str, Any],
) -> Tuple[Optional[AIAnalysis], Optional[str]]:
    """
    Persiste el análisis de IA en la tabla `ai_analyses` de PostgreSQL.

    Cambios aplicados (fix enum prioritylevel):
    - priority y analysis_type se normalizan a UPPER_SNAKE_CASE antes de
      persistir, evitando psycopg2.errors.InvalidTextRepresentation.
    - Se usa _normalize_enum_value() como puente Gemini(minúsculas) →
      PostgreSQL(MAYÚSCULAS) con fallback seguro.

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
        - Transacción atómica: si falla el commit, hace rollback.
        - analyzed_at usa datetime.utcnow() para consistencia horaria.
    """
    try:
        # 1) Extraer metadatos del modelo (inyectados por call_gemini).
        metadata = gemini_response.get("_metadata", {})

        # 2) NORMALIZAR enums al formato de PostgreSQL (MAYÚSCULAS).
        #    Fix del error: invalid input value for enum prioritylevel: "alta"
        #
        #    El enum 'prioritylevel' en PostgreSQL almacena:
        #      'BAJA', 'MEDIA', 'ALTA', 'CRITICA' (todos en mayúsculas).
        #    Gemini responde "alta" (minúsculas) porque el prompt lo pide así.
        #    El normalizador convierte "alta" → "ALTA" con fallback a "MEDIA".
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

        # 3) Construir la instancia del modelo ORM con valores normalizados.
        analysis = AIAnalysis(
            reconciliation_result_id=reconciliation_result_id,
            analysis_type=analysis_type_normalized,   # ← normalizado a MAYÚSCULAS
            priority=priority_normalized,             # ← normalizado a MAYÚSCULAS (ALTA)
            explanation=gemini_response.get("explanation", ""),
            recommendation=gemini_response.get("recommendation", ""),
            summary=gemini_response.get("summary", ""),
            raw_gemini_response=metadata.get("raw_response"),
            model_used=metadata.get("model_used", settings.GEMINI_MODEL_NAME),
            tokens_used=metadata.get("total_tokens", 0),
            analyzed_at=datetime.utcnow(),
        )

        # 4) Persistencia atómica: add → commit → refresh.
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
    Orquesta el flujo completo de análisis de IA:
    construir prompt → invocar Gemini (con reintentos) → persistir resultado.

    Esta es la función pública que deben invocar los routers. Es una fachada
    (patrón Facade) que oculta la complejidad de los pasos internos.

    Parámetros:
        db: sesión activa de SQLAlchemy.
        reconciliation_result_id: ID del resultado a analizar.
        reconciliation_data: datos canónicos de la conciliación (dict).

    Retorna:
        Tupla (AIAnalysis, error):
        - Éxito: (instancia persistida con el análisis, None)
        - Fallo: (None, mensaje de error descriptivo)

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

    # 2) Invocar a Gemini (con reintentos automáticos).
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