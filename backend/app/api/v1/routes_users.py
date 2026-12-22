# =============================================================================
# backend/app/api/v1/routes_users.py
# =============================================================================
"""
Router de gestión de usuarios (API v1) — Control de acceso por roles (RBAC).

Propósito:
    Exponer los endpoints administrativos del CRUD de usuarios con
    autorización basada en roles (RBAC). Todas las rutas administrativas
    están restringidas al rol "Administrador financiero" (RF-03), mientras
    que el endpoint de perfil propio (/me) está disponible para cualquier
    usuario autenticado y activo.

Endpoints expuestos:
    GET    /api/v1/users/me                   → perfil propio (cualquier rol)
    GET    /api/v1/users/                     → listar usuarios (Admin financiero)
    POST   /api/v1/users/                     → crear usuario (Admin financiero)
    PATCH  /api/v1/users/{user_id}            → actualizar datos (Admin financiero)
    PATCH  /api/v1/users/{user_id}/deactivate → desactivar cuenta (Admin financiero)

Responsabilidades de esta capa (Controlador / Rutas):
    - Recibir y despachar peticiones HTTP.
    - Definir los esquemas de respuesta (response_model) para garantizar
      la serialización correcta y ocultar datos sensibles (password_hash).
    - Aplicar autorización basada en rol mediante `require_role` (RBAC).
    - Inyectar la sesión de BD con `Depends(get_db)`.
    - Delegar la lógica de negocio a `user_service` y devolver su resultado.

Nota sobre el orden de rutas:
    El endpoint `/me` se declara ANTES que `/{user_id}` para evitar que
    FastAPI interprete el literal "me" como un user_id entero y devuelva
    422 Unprocessable Entity.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

# ---------------------------------------------------------------------------
# Infraestructura: base de datos y seguridad/RBAC.
# ---------------------------------------------------------------------------
from app.core.database import get_db
from app.core.deps import require_role, get_current_user

# Modelo ORM necesario para tipar la dependencia get_current_user en /me.
from app.models.user import User

# Esquemas Pydantic: entrada (DTOs) y salida (response_model).
# UserRead es CRÍTICO: filtra password_hash de las respuestas (seguridad).
from app.schemas.user import UserCreate, UserUpdate, UserRead

# Capa de servicios: encapsula la lógica de negocio.
from app.services import user_service

# ---------------------------------------------------------------------------
# Router agrupado por dominio "users".
# - prefix: se antepone a todas las rutas del router.
# - tags: agrupa los endpoints en la documentación OpenAPI/Swagger.
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/api/v1/users", tags=["users"])

# ---------------------------------------------------------------------------
# Dependencia de autorización reutilizable (RBAC).
# - Autentica al usuario (vía get_current_user) y exige que su rol sea
#   exactamente "Administrador financiero".
# - Si no está autenticado → 401; si el rol no coincide → 403.
# - Se inyecta con dependencies=[Depends(admin_only)] a nivel de endpoint,
#   sin necesidad de recibir el usuario en la firma de la función.
# ---------------------------------------------------------------------------
admin_only = require_role("Administrador financiero")


# =============================================================================
# GET /api/v1/users/me — Perfil del usuario actual (cualquier rol autenticado)
# =============================================================================
# IMPORTANTE: este endpoint DEBE declararse antes de /{user_id} para que
# FastAPI no interprete "me" como un user_id y devuelva 422.
# =============================================================================
@router.get(
    "/me",
    response_model=UserRead,
    status_code=status.HTTP_200_OK,
    summary="Obtener perfil del usuario actual (cualquier rol autenticado)",
    description=(
        "Retorna los datos del usuario autenticado. Disponible para "
        "**cualquier rol** autenticado y activo (RF-03).\n\n"
        "Útil para que el frontend muestre el perfil del usuario logueado "
        "sin necesidad de conocer su ID."
    ),
    responses={
        200: {
            "description": "Datos del usuario autenticado.",
            "content": {
                "application/json": {
                    "example": {
                        "id": 1,
                        "email": "usuario@ejemplo.com",
                        "full_name": "Usuario Autenticado",
                        "role": "ANALISTA_OPERACIONES",
                        "is_active": True,
                    }
                }
            },
        },
        401: {"description": "No autenticado o token inválido/revocado."},
    },
)
def get_me(current_user: User = Depends(get_current_user)) -> UserRead:
    """
    Retorna los datos del usuario autenticado.

    Args:
        current_user: Usuario autenticado (inyectado por `get_current_user`).

    Returns:
        Instancia `UserRead` del usuario actual (sin password_hash).

    Raises:
        HTTPException 401: Si no está autenticado o el token es inválido/revocado.

    Nota de seguridad:
        - No requiere rol específico, solo autenticación válida.
        - El usuario debe estar activo (is_active=True).
        - No expone password_hash ni campos sensibles (garantizado por UserRead).
    """
    return current_user


# =============================================================================
# GET /api/v1/users/ — Listar usuarios (solo Administrador financiero)
# =============================================================================
@router.get(
    "/",
    response_model=list[UserRead],
    dependencies=[Depends(admin_only)],
    summary="Listar usuarios (solo Administrador financiero)",
)
def list_users(db: Session = Depends(get_db)) -> list[UserRead]:
    """
    Lista todos los usuarios registrados en el sistema.

    Restringido a administradores financieros (RF-03). La respuesta se
    serializa con UserRead, excluyendo password_hash automáticamente.

    Returns:
        list[UserRead]: Colección de usuarios (sin campos sensibles).

    Raises:
        HTTPException 401/403: No autenticado o sin permisos suficientes.
    """
    return user_service.list_users(db)


# =============================================================================
# POST /api/v1/users/ — Crear usuario (solo Administrador financiero)
# =============================================================================
@router.post(
    "/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(admin_only)],
    summary="Crear nuevo usuario (solo Administrador financiero)",
)
def create_user(
    body: UserCreate, db: Session = Depends(get_db)
) -> UserRead:
    """
    Crea un nuevo usuario desde el panel administrativo.

    Args:
        body: Payload validado por `UserCreate` (email, password, full_name
              y rol opcional; por defecto "Analista de operaciones").
        db: Sesión de SQLAlchemy inyectada.

    Returns:
        UserRead: Usuario creado (sin password_hash).

    Raises:
        HTTPException 401/403: No autenticado o sin permisos suficientes.
        HTTPException 409: El correo ya está registrado (unicidad).

    Nota:
        El servicio se encarga del hashing de contraseña (bcrypt) y de
        validar la unicidad del correo antes de persistir.
    """
    return user_service.create_user(db, body)


# =============================================================================
# PATCH /api/v1/users/{user_id} — Actualizar usuario (solo Administrador financiero)
# =============================================================================
@router.patch(
    "/{user_id}",
    response_model=UserRead,
    dependencies=[Depends(admin_only)],
    summary="Actualizar usuario parcialmente (solo Administrador financiero)",
)
def update_user(
    user_id: int, body: UserUpdate, db: Session = Depends(get_db)
) -> UserRead:
    """
    Actualiza parcialmente los datos de un usuario existente (patrón PATCH).

    Args:
        user_id: Identificador del usuario a modificar (path param).
        body: Payload parcial validado por `UserUpdate`; solo los campos
              presentes y no nulos se aplican (full_name, role).
        db: Sesión de SQLAlchemy inyectada.

    Returns:
        UserRead: Usuario actualizado (sin password_hash).

    Raises:
        HTTPException 401/403: No autenticado o sin permisos suficientes.
        HTTPException 404: Usuario no encontrado.
    """
    return user_service.update_user(db, user_id, body)


# =============================================================================
# PATCH /api/v1/users/{user_id}/deactivate — Desactivar cuenta (solo Admin financiero)
# =============================================================================
@router.patch(
    "/{user_id}/deactivate",
    response_model=UserRead,
    dependencies=[Depends(admin_only)],
    summary="Desactivar usuario (Soft-Disable) (solo Administrador financiero)",
)
def deactivate_user(
    user_id: int, db: Session = Depends(get_db)
) -> UserRead:
    """
    Desactiva lógicamente una cuenta de usuario (soft-disable).

    En lugar de eliminar el registro (DELETE), se marca `is_active = False`
    para preservar la trazabilidad, la integridad referencial y la auditoría.
    Los usuarios desactivados son rechazados por `get_current_user` en
    peticiones posteriores.

    Args:
        user_id: Identificador del usuario a desactivar (path param).
        db: Sesión de SQLAlchemy inyectada.

    Returns:
        UserRead: Usuario con `is_active=False` (sin password_hash).

    Raises:
        HTTPException 401/403: No autenticado o sin permisos suficientes.
        HTTPException 404: Usuario no encontrado.

    Nota de auditoría:
        El registro se conserva en la BD para mantener el historial de
        acciones y permitir reactivación futura por un administrador.
    """
    return user_service.deactivate_user(db, user_id)