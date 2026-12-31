# =============================================================================
# backend/app/api/v1/routes_ai.py
# Endpoints REST para el módulo de análisis de IA (Gemini)
# =============================================================================
# Propósito:
#   Exponer endpoints HTTP para invocar el análisis de IA sobre resultados
#   de conciliación y consultar análisis previos. Sigue el patrón del proyecto:
#   routers delgados que delegan toda la lógica de negocio a los servicios.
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
#   - El endpoint POST /analyze se declara como `async def` y usa `await`
#     sobre `ai_service.analyze_reconciliation(...)`, que internamente ejecuta
#     la llamada bloqueante a Gemini con `asyncio.to_thread`. Así el event
#     loop de FastAPI no se congela y otras peticiones (incluido /health)
#     siguen respondiendo mientras Gemini procesa.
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
# - AIAnalysisRead, AIAnalysisRequest: contratos de entrada/salida (Pydantic).
# - ReconciliationResult: modelo ORM del BE 2 (disponible tras el merge de
#   development). Se usa para pre-validar la FK antes de gastar tokens de IA.
#   Fix 3 (review PR): un id inexistente debe devolver 404, no 500.
from app.models.user import User
from app.models.reconciliation import ReconciliationResult
from app.schemas.ai_analysis import AIAnalysisRead, AIAnalysisRequest

# Servicio de IA: contiene la lógica de negocio (prompt, llamada a Gemini, persistencia).
from app.services import ai_service

# =============================================================================
# CONFIGURACIÓN DEL ROUTER
# =============================================================================
# prefix: se antepone a todas las rutas de este router (/api/v1/ai).
# tags: agrupa los endpoints en la documentación OpenAPI/Swagger bajo "ai".
router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


# =============================================================================
# ENDPOINT 1: Solicitar análisis de IA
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