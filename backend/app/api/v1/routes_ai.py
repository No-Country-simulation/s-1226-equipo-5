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
from app.models.user import User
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
        503: {"description": "Servicio de IA no disponible (error de Gemini o deshabilitado)."},
    },
)
def analyze_reconciliation(
    body: AIAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Endpoint para solicitar un análisis de IA sobre un resultado de conciliación.

    Flujo:
    1. Verifica que el servicio de IA esté habilitado (feature flag).
    2. Invoca ai_service.analyze_reconciliation con los datos recibidos.
    3. Si el servicio retorna un error, lanza HTTP 503.
    4. Si tiene éxito, retorna el análisis persistido (HTTP 201).

    Notas de seguridad y diseño:
    - Solo usuarios autenticados pueden invocar este endpoint.
    - El análisis se persiste con trazabilidad completa en la tabla `ai_analyses`.
    - El consumo de tokens se registra para control de costos.
    """
    # 1) Verificar que el servicio de IA esté habilitado globalmente.
    # Esto permite desactivar la IA en entornos de prueba o si se excede la cuota.
    if not settings.AI_ANALYSIS_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de análisis de IA está temporalmente deshabilitado.",
        )

    # 2) Invocar el servicio de IA (patrón de tupla: resultado, error).
    analysis, error = ai_service.analyze_reconciliation(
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