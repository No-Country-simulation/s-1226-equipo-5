# =============================================================================
# backend/app/api/v1/routes_ai.py
# Endpoints REST para el módulo de análisis de IA (Gemini)
# =============================================================================
# Propósito:
#   Exponer endpoints HTTP para invocar el análisis de IA sobre resultados
#   de conciliación, consultar análisis previos, detectar patrones
#   recurrentes en lotes y generar el resumen ejecutivo / priorización
#   de incidencias. Sigue el patrón del proyecto: routers delgados que
#   delegan toda la lógica de negocio a los servicios.
#
# Seguridad:
#   - Todos los endpoints requieren autenticación (JWT válido y no revocado).
#   - El análisis de IA está disponible para ambos roles (admin y analista).
#
# Convención de retorno (Patrón del proyecto):
#   - Los servicios devuelven tuplas (resultado, error).
#   - Los routers traducen errores de negocio a códigos HTTP apropiados
#     (ej: 404 Not Found, 503 Service Unavailable).
#
# Contexto BE 1 (Integración con Gemini):
#   - POST /api/v1/ai/analyze: Invoca a Gemini para analizar un caso.
#   - GET /api/v1/ai/analysis/{id}: Consulta un análisis previo por su ID.
#   - POST /api/v1/ai/analyze-patterns: Detecta patrones recurrentes
#     sobre un lote de resultados de conciliación (BE 1 - Patrones).
#   - GET /api/v1/ai/incidents: Listado paginado de incidencias priorizadas
#     por prioridad + monto en riesgo + urgencia (BE 1 - Priorización).
#   - GET /api/v1/ai/reconciliation-summary: Resumen ejecutivo del proceso
#     de conciliación (BE 1 - Resúmenes).
#
# Fixes del review PR (BE 1):
#   - Fix 3 (validación FK 404): se pre-valida la existencia de
#     reconciliation_result_id ANTES de invocar a Gemini. Así:
#       * No se gastan tokens en IDs inexistentes.
#       * Se devuelve 404 (semántica correcta: recurso no encontrado)
#         en lugar de 500 por violación de FK al persistir.
#       * Se protege el flujo de conciliación de errores no manejados.
#
# Fix performance (concurrencia):
#   - Los endpoints que invocan a Gemini se declaran como `async def` y usan
#     `await` sobre funciones del servicio que internamente ejecutan la
#     llamada bloqueante con `asyncio.to_thread`. Así el event loop de
#     FastAPI no se congela y otras peticiones (incluido /health) siguen
#     respondiendo mientras Gemini procesa.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias externas y del proyecto
# =============================================================================
# FastAPI: componentes para definir rutas, inyección de dependencias y errores.
from fastapi import APIRouter, Depends, HTTPException, status

# Session: tipo de sesión de SQLAlchemy para interactuar con la BD.
from sqlalchemy.orm import Session

# Dependencias del core:
# - get_db: inyecta la sesión de BD y la cierra al terminar la petición.
# - get_current_user: valida el JWT, verifica que no esté revocado y retorna
#   el usuario autenticado.
from app.core.database import get_db
from app.core.deps import get_current_user

# Configuración global (para verificar el feature flag de IA).
from app.core.config import settings

# Modelos y esquemas:
# - User: tipo de dato para el usuario autenticado.
# - AIAnalysisRead, AIAnalysisRequest: contratos para el análisis individual.
# - PatternAnalysisRequest, PatternAnalysisResponse: contratos para el
#   análisis de patrones recurrentes en lote (BE 1 - Patrones).
# - ExecutiveSummaryResponse, IncidentListResponse: contratos para el
#   resumen ejecutivo y el listado de incidencias priorizadas
#   (BE 1 - Resúmenes y priorización).
# - ReconciliationResult: modelo ORM del BE 2 (disponible tras el merge de
#   development). Se usa para pre-validar la FK antes de gastar tokens de IA.
#   Fix 3 (review PR): un id inexistente debe devolver 404, no 500.
from app.models.user import User
from app.models.reconciliation import ReconciliationResult
from app.schemas.ai_analysis import (
    AIAnalysisRead,
    AIAnalysisRequest,
    PatternAnalysisRequest,
    PatternAnalysisResponse,
    ExecutiveSummaryResponse,
    IncidentListResponse,
)

# Servicio de IA: contiene la lógica de negocio (prompt, llamada a Gemini,
# persistencia, análisis de patrones en lote, priorización y resumen ejecutivo).
from app.services import ai_service

# =============================================================================
# CONFIGURACIÓN DEL ROUTER
# =============================================================================
# prefix: se antepone a todas las rutas de este router (/api/v1/ai).
# tags: agrupa los endpoints en la documentación OpenAPI/Swagger bajo "ai".
router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


# =============================================================================
# ENDPOINT 1: Solicitar análisis de IA (caso individual)
# =============================================================================
@router.post(
    "/analyze",
    response_model=AIAnalysisRead,
    status_code=status.HTTP_201_CREATED,
    summary="Analizar resultado de conciliación con IA",
    description=(
        "Invoca a Google Gemini para analizar un resultado de conciliación "
        "y persiste el análisis en la base de datos. Retorna la explicación, "
        "recomendación y prioridad asignada por la IA."
    ),
    responses={
        201: {"description": "Análisis creado exitosamente."},
        400: {"description": "Datos de entrada inválidos o incompletos."},
        401: {"description": "No autenticado o token inválido/revocado."},
        403: {"description": "Usuario sin permisos suficientes."},
        404: {"description": "Resultado de conciliación no encontrado."},
        503: {"description": "Servicio de IA no disponible (error de Gemini o deshabilitado)."},
    },
)
async def analyze_reconciliation(   # <-- async para no bloquear el event loop
    body: AIAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Endpoint para solicitar un análisis de IA sobre un resultado de conciliación.

    Flujo:
    1. Verifica que el servicio de IA esté habilitado (feature flag).
    2. Pre-valida la existencia del reconciliation_result_id (Fix 3 - review).
    3. Invoca ai_service.analyze_reconciliation (async) con los datos recibidos.
    4. Si el servicio retorna un error, lanza HTTP 503.
    5. Si tiene éxito, retorna el análisis persistido (HTTP 201).

    Notas de seguridad y diseño:
    - Solo usuarios autenticados pueden invocar este endpoint.
    - El análisis se persiste con trazabilidad completa en la tabla `ai_analyses`.
    - El consumo de tokens se registra para control de costos.
    - Fix 3 (review PR): la pre-validación de FK evita gastar tokens en IDs
      inexistentes y devuelve 404 en lugar de 500 por violación de FK.
    - Fix performance: al ser `async def` y usar `await`, el endpoint no
      bloquea el event loop mientras Gemini responde.
    """
    # 1) Verificar que el servicio de IA esté habilitado globalmente.
    # Esto permite desactivar la IA en entornos de prueba o si se excede la cuota.
    if not settings.AI_ANALYSIS_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de análisis de IA está temporalmente deshabilitado.",
        )

    # --------------------------------------------------------------------------
    # FIX 3 (review PR): Pre-validación de integridad referencial.
    # --------------------------------------------------------------------------
    # Antes de invocar a Gemini (que consume tokens y tiempo) verificamos que
    # el resultado de conciliación exista. Así:
    #   - No gastamos API calls en un id inexistente.
    #   - Devolvemos 404 controlado (semántica correcta: recurso no encontrado)
    #     en lugar de un 500 por violación de FK al persistir.
    #   - Protegemos el flujo de conciliación de errores no manejados.
    #
    # La consulta usa .first() sobre la PK (índice clusterizado) → O(1) en BD.
    # No se carga el objeto completo, solo se verifica existencia (eficiente).
    # --------------------------------------------------------------------------
    exists = (
        db.query(ReconciliationResult.id)
        .filter(ReconciliationResult.id == body.reconciliation_result_id)
        .first()
    )
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"El resultado de conciliación con id="
                f"{body.reconciliation_result_id} no existe. "
                "Cree o ejecute la conciliación antes de solicitar análisis de IA."
            ),
        )

    # 2) Invocar el servicio de IA (async, patrón de tupla: resultado, error).
    #    El servicio ejecuta la llamada bloqueante a Gemini con asyncio.to_thread,
    #    por lo que el event loop de FastAPI permanece libre.
    analysis, error = await ai_service.analyze_reconciliation(
        db=db,
        reconciliation_result_id=body.reconciliation_result_id,
        reconciliation_data=body.reconciliation_data,
    )

    # 3) Traducir error de negocio a HTTP 503 (Service Unavailable).
    if error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Error al analizar con IA: {error}",
        )

    # 4) Retornar el análisis persistido.
    # FastAPI + Pydantic lo serializan automáticamente a JSON usando AIAnalysisRead.
    return analysis


# =============================================================================
# ENDPOINT 2: Consultar análisis específico por ID
# =============================================================================
@router.get(
    "/analysis/{analysis_id}",
    response_model=AIAnalysisRead,
    status_code=status.HTTP_200_OK,
    summary="Consultar análisis de IA por ID",
    description=(
        "Retorna los detalles de un análisis de IA específico previamente "
        "persistido en la base de datos."
    ),
    responses={
        200: {"description": "Análisis encontrado."},
        401: {"description": "No autenticado o token inválido/revocado."},
        404: {"description": "Análisis no encontrado."},
    },
)
def get_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Endpoint para consultar un análisis de IA específico por su ID.

    Útil para que el frontend muestre el detalle de un análisis ya
    realizado en el dashboard de excepciones o vista de conciliación.

    Nota de concurrencia:
    - Este endpoint es síncrono (`def`), lo cual es correcto porque solo hace
      una consulta rápida a PostgreSQL (no hay llamadas de red lentas).
      FastAPI lo ejecuta en un threadpool, así que no bloquea el event loop.
    """
    # Importación local para evitar imports circulares si el modelo crece.
    # (Aunque en este caso no es estrictamente necesario, es buena práctica).
    from app.models.ai_analysis import AIAnalysis

    # 1) Consultar la BD por la clave primaria.
    analysis = db.query(AIAnalysis).filter(AIAnalysis.id == analysis_id).first()

    # 2) Si no existe, lanzar HTTP 404 (Not Found).
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Análisis de IA con id={analysis_id} no encontrado.",
        )

    # 3) Retornar el análisis. Pydantic lo serializa a AIAnalysisRead.
    return analysis


# =============================================================================
# ENDPOINT 3: Detectar patrones recurrentes en lote (BE 1 - Patrones)
# =============================================================================
@router.post(
    "/analyze-patterns",
    response_model=PatternAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Detectar patrones recurrentes en un lote de conciliaciones",
    description=(
        "Analiza un lote de resultados de conciliación con Google Gemini "
        "para detectar patrones recurrentes (retrasos frecuentes, comisiones "
        "constantes, errores repetitivos en referencias, etc.) y devuelve "
        "hallazgos agrupados con recomendaciones."
    ),
    responses={
        201: {"description": "Patrones analizados exitosamente."},
        400: {"description": "Lote inválido o vacío."},
        401: {"description": "No autenticado o token inválido/revocado."},
        403: {"description": "Usuario sin permisos suficientes."},
        404: {"description": "Ninguno de los IDs de conciliación existe."},
        503: {"description": "Servicio de IA no disponible o cuota agotada."},
    },
)
async def analyze_patterns_endpoint(
    body: PatternAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Endpoint para análisis de patrones recurrentes sobre un lote de resultados.

    Flujo:
    1. Verifica que el feature flag AI_ANALYSIS_ENABLED esté activo.
    2. Valida que el lote no esté vacío (Pydantic ya exige min_length=1).
    3. Pre-valida que al menos un ID del lote exista en BD (404 si ninguno),
       evitando gastar tokens en un lote completamente inexistente.
    4. Invoca ai_service.analyze_patterns (async, no bloquea el event loop).
    5. Traduce errores de negocio a HTTP 503.
    6. Devuelve PatternAnalysisResponse (201 Created).

    Notas de seguridad y diseño:
    - Requiere autenticación JWT válida (get_current_user).
    - El lote se acota en el schema (máx. 100 IDs) para controlar tokens.
    - No modifica el resultado determinístico del motor de conciliación:
      solo lee los resultados y devuelve hallazgos agregados.
    - Fix performance: al ser `async def` y usar `await`, no bloquea el
      event loop mientras Gemini procesa el lote.
    """
    # 1) Verificar feature flag global de IA.
    if not settings.AI_ANALYSIS_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de análisis de IA está temporalmente deshabilitado.",
        )

    # 2) Validación defensiva del lote (Pydantic ya exige min_length=1,
    #    pero se mantiene por claridad y para devolver 400 explícito).
    if not body.reconciliation_result_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe proporcionar al menos un reconciliation_result_id.",
        )

    # 3) Pre-validación de existencia de al menos un ID del lote.
    #    Evita invocar a Gemini (y gastar tokens/tiempo) si ningún ID existe.
    existing_count = (
        db.query(ReconciliationResult.id)
        .filter(ReconciliationResult.id.in_(body.reconciliation_result_ids))
        .count()
    )
    if existing_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Ninguno de los reconciliation_result_id proporcionados existe. "
                "Ejecute la conciliación antes de solicitar análisis de patrones."
            ),
        )

    # 4) Invocar el servicio de análisis de patrones (async, tupla resultado/error).
    result, error = await ai_service.analyze_patterns(
        db=db,
        reconciliation_result_ids=body.reconciliation_result_ids,
    )

    # 5) Traducir error de negocio a HTTP 503 (Service Unavailable).
    if error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Error al analizar patrones con IA: {error}",
        )

    # 6) Retornar la respuesta agregada de patrones.
    #    FastAPI + Pydantic la serializan usando PatternAnalysisResponse.
    return result


# =============================================================================
# ENDPOINT 4: Listado de incidencias priorizadas (BE 1 - Priorización)
# =============================================================================
@router.get(
    "/incidents",
    response_model=IncidentListResponse,
    status_code=status.HTTP_200_OK,
    summary="Listar incidencias priorizadas",
    description=(
        "Devuelve las incidencias de conciliación analizadas por IA, "
        "ordenadas por prioridad (CRITICA > ALTA > MEDIA > BAJA), monto en "
        "riesgo y fecha de análisis. Soporta paginación y filtro opcional "
        "por prioridad."
    ),
    responses={
        200: {"description": "Listado paginado de incidencias priorizadas."},
        400: {"description": "Parámetros de paginación inválidos."},
        401: {"description": "No autenticado o token inválido/revocado."},
        503: {"description": "Error al consultar las incidencias."},
    },
)
def list_incidents(
    page: int = 1,
    page_size: int = 20,
    priority: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Lista incidencias priorizadas para revisión del equipo de operaciones.

    Query params:
        - page: página (1-indexed, default 1).
        - page_size: elementos por página (default 20, máx 100).
        - priority: filtro opcional (ALTA|MEDIA|BAJA|CRITICA).

    La lógica de ordenamiento y agregación vive en
    ai_service.list_prioritized_incidents.

    Nota de concurrencia:
    - Este endpoint es síncrono (`def`) porque solo consulta BD y ordena en
      memoria; no llama a Gemini. FastAPI lo ejecuta en threadpool.
    """
    # Validaciones básicas de paginación.
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parámetros de paginación inválidos (page>=1, 1<=page_size<=100).",
        )

    result, error = ai_service.list_prioritized_incidents(
        db=db,
        page=page,
        page_size=page_size,
        priority=priority,
    )
    if error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Error al listar incidencias: {error}",
        )

    return result


# =============================================================================
# ENDPOINT 5: Resumen ejecutivo del proceso de conciliación (BE 1 - Resúmenes)
# =============================================================================
@router.get(
    "/reconciliation-summary",
    response_model=ExecutiveSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Resumen ejecutivo del proceso de conciliación",
    description=(
        "Genera un resumen ejecutivo del proceso de conciliación: totales, "
        "desglose por prioridad, monto total en riesgo, top de incidencias "
        "priorizadas y texto de resumen (IA con fallback determinístico)."
    ),
    responses={
        200: {"description": "Resumen ejecutivo generado."},
        400: {"description": "Parámetro top_n inválido."},
        401: {"description": "No autenticado o token inválido/revocado."},
        503: {"description": "Error generando el resumen."},
    },
)
async def get_reconciliation_summary(
    top_n: int = 5,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Genera el resumen ejecutivo del proceso de conciliación.

    Query params:
        - top_n: cantidad de incidencias destacadas en el top (default 5, rango 1-50).

    El resumen incluye:
        - total de incidencias analizadas,
        - desglose por prioridad (alta/media/baja/critica),
        - monto total en riesgo,
        - top N incidencias ordenadas por prioridad + monto + fecha,
        - texto de resumen ejecutivo (Gemini o fallback determinístico).

    Nota de concurrencia:
    - Es `async def` porque puede invocar a Gemini (vía ai_service) para
      generar el texto del resumen. La llamada bloqueante se ejecuta con
      asyncio.to_thread dentro del servicio, liberando el event loop.
    - Si Gemini falla o la cuota está agotada, el servicio devuelve un texto
      determinístico de fallback y el endpoint responde igualmente 200.
    """
    if top_n < 1 or top_n > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="top_n debe estar entre 1 y 50.",
        )

    result, error = await ai_service.build_executive_summary(
        db=db,
        top_n=top_n,
    )
    if error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Error al generar resumen ejecutivo: {error}",
        )

    return result