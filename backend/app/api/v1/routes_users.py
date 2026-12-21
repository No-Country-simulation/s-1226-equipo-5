# =============================================================================
# backend/app/api/v1/routes_users.py
# Router de gestión de usuarios (API v1) — Control de acceso por roles (RF-03)
# =============================================================================
# Propósito:
#   Exponer los endpoints administrativos del CRUD de usuarios con
#   autorización basada en roles (RBAC). Todas las rutas administrativas
#   están restringidas al rol "Administrador financiero", mientras que
#   el endpoint de perfil propio (/me) está disponible para cualquier
#   usuario autenticado y activo.
#
# Responsabilidades de esta capa:
#   1. Validar payloads mediante esquemas Pydantic (UserCreate, UserUpdate).
#   2. Aplicar autorización basada en rol con guards reutilizables
#      (admin_only, get_current_user) importados de la fachada de dependencias.
#   3. Inyectar la sesión de BD con Depends(get_db).
#   4. Delegar la lógica de negocio a user_service y devolver su resultado.
#   5. Documentar contratos de acceso en Swagger/OpenAPI (401, 403, 404, 409).
#
# Arquitectura de seguridad (RF-03):
#   - Rutas administrativas: requieren rol "Administrador financiero".
#   - Endpoint /me: requiere autenticación válida (cualquier rol activo).
#   - Principio de menor privilegio: por defecto se deniega el acceso.
#   - No se expone información sensible (password_hash, detalles internos).
#
# Endpoints expuestos:
#   - GET    /api/v1/users/                    → Listar usuarios (admin)
#   - POST   /api/v1/users/                    → Crear usuario (admin)
#   - PATCH  /api/v1/users/{user_id}           → Actualizar usuario (admin)
#   - PATCH  /api/v1/users/{user_id}/deactivate → Desactivar usuario (admin)
#   - GET    /api/v1/users/me                  → Perfil propio (cualquier rol)
# =============================================================================

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

# Fachada de dependencias de autenticación y autorización (RF-03).
# Importamos guards predefinidos en lugar de definirlos localmente (DRY).
from app.api.v1.dependencies import admin_only, get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services import user_service

# =============================================================================
# Router agrupado por dominio "users"
# =============================================================================
# - `prefix`: se antepone a todas las rutas del router (`/api/v1/users`).
# - `tags`: agrupa los endpoints en la documentación OpenAPI/Swagger bajo
#   la categoría "users" para facilitar la navegación en la UI interactiva.
# =============================================================================
router = APIRouter(prefix="/api/v1/users", tags=["users"])


# =============================================================================
# GET /api/v1/users/ — Listar usuarios (solo Administrador financiero)
# =============================================================================

@router.get(
    "/",
    response_model=list[UserRead],
    status_code=status.HTTP_200_OK,
    summary="Listar usuarios (solo Administrador financiero)",
    description=(
        "Retorna la lista completa de usuarios registrados en el sistema. "
        "Restringido al rol **Administrador financiero** (RF-03).\n\n"
        "No expone `password_hash` ni campos sensibles. Útil para paneles "
        "administrativos y gestión de usuarios."
    ),
    responses={
        200: {
            "description": "Lista de usuarios devuelta correctamente.",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": 1,
                            "email": "admin@ejemplo.com",
                            "full_name": "Administrador Financiero",
                            "role": "ADMIN_FINANCIERO",
                            "is_active": True,
                        }
                    ]
                }
            },
        },
        401: {"description": "No autenticado o token inválido/revocado."},
        403: {"description": "Rol insuficiente (no es Administrador financiero)."},
    },
    dependencies=[Depends(admin_only)],
)
def list_users(db: Session = Depends(get_db)):
    """
    Lista todos los usuarios registrados.

    Args:
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Lista de instancias `UserRead` (sin password_hash).

    Raises:
        HTTPException 401: Si no está autenticado o el token es inválido.
        HTTPException 403: Si el rol no es ADMIN_FINANCIERO.

    Nota de seguridad:
        - La autorización se aplica vía `admin_only` (guard predefinido).
        - El servicio `user_service.list_users` no expone campos sensibles.
    """
    return user_service.list_users(db)


# =============================================================================
# POST /api/v1/users/ — Crear usuario (solo Administrador financiero)
# =============================================================================

@router.post(
    "/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear usuario (solo Administrador financiero)",
    description=(
        "Crea un nuevo usuario en el sistema. Restringido al rol "
        "**Administrador financiero** (RF-03).\n\n"
        "La contraseña se hashea con bcrypt antes de persistirla. "
        "El rol por defecto es `ANALISTA_OPERACIONES` (principio de menor "
        "privilegio) si no se especifica en el payload."
    ),
    responses={
        201: {
            "description": "Usuario creado correctamente.",
            "content": {
                "application/json": {
                    "example": {
                        "id": 5,
                        "email": "nuevo@ejemplo.com",
                        "full_name": "Nuevo Usuario",
                        "role": "ANALISTA_OPERACIONES",
                        "is_active": True,
                    }
                }
            },
        },
        401: {"description": "No autenticado."},
        403: {"description": "Rol insuficiente."},
        409: {"description": "El correo ya está registrado."},
        422: {"description": "Payload inválido (validación Pydantic)."},
    },
    dependencies=[Depends(admin_only)],
)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    """
    Crea un nuevo usuario desde el panel administrativo.

    Args:
        body: Payload validado por `UserCreate` (email, password, full_name, role).
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Instancia `UserRead` del usuario recién creado.

    Raises:
        HTTPException 401: Si no está autenticado.
        HTTPException 403: Si el rol no es ADMIN_FINANCIERO.
        HTTPException 409: Si el correo ya existe (unicidad).
        HTTPException 422: Si el payload no pasa la validación de Pydantic.

    Nota de seguridad:
        - La contraseña NUNCA se almacena en texto plano (hash bcrypt).
        - El rol por defecto es `ANALISTA_OPERACIONES` (menor privilegio).
        - El servicio `user_service.create_user` valida unicidad del email.
    """
    return user_service.create_user(db, body)


# =============================================================================
# PATCH /api/v1/users/{user_id} — Actualizar usuario (solo Administrador)
# =============================================================================

@router.patch(
    "/{user_id}",
    response_model=UserRead,
    status_code=status.HTTP_200_OK,
    summary="Actualizar usuario (solo Administrador financiero)",
    description=(
        "Actualiza parcialmente los campos editables de un usuario "
        "(patrón PATCH). Restringido al rol **Administrador financiero** (RF-03).\n\n"
        "Campos permitidos: `full_name`, `role`. Solo se aplican los campos "
        "presentes y no nulos en el payload."
    ),
    responses={
        200: {
            "description": "Usuario actualizado correctamente.",
            "content": {
                "application/json": {
                    "example": {
                        "id": 3,
                        "email": "usuario@ejemplo.com",
                        "full_name": "Nombre Actualizado",
                        "role": "ADMIN_FINANCIERO",
                        "is_active": True,
                    }
                }
            },
        },
        401: {"description": "No autenticado."},
        403: {"description": "Rol insuficiente."},
        404: {"description": "Usuario no encontrado."},
        422: {"description": "Payload inválido."},
    },
    dependencies=[Depends(admin_only)],
)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db)):
    """
    Actualiza parcialmente los campos editables de un usuario.

    Args:
        user_id: ID del usuario a actualizar (path parameter).
        body: Payload con los campos a modificar (full_name, role).
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Instancia `UserRead` del usuario actualizado.

    Raises:
        HTTPException 401: Si no está autenticado.
        HTTPException 403: Si el rol no es ADMIN_FINANCIERO.
        HTTPException 404: Si el usuario no existe.
        HTTPException 422: Si el payload no pasa la validación de Pydantic.

    Nota de seguridad:
        - Solo se actualizan los campos presentes en el payload (patrón PATCH).
        - El servicio `user_service.update_user` valida la existencia del usuario.
    """
    return user_service.update_user(db, user_id, body)


# =============================================================================
# PATCH /api/v1/users/{user_id}/deactivate — Desactivar usuario (solo Admin)
# =============================================================================

@router.patch(
    "/{user_id}/deactivate",
    response_model=UserRead,
    status_code=status.HTTP_200_OK,
    summary="Desactivar usuario (solo Administrador financiero)",
    description=(
        "Desactiva la cuenta de un usuario (soft-disable: `is_active=False`). "
        "Restringido al rol **Administrador financiero** (RF-03).\n\n"
        "El usuario desactivado no podrá iniciar sesión hasta ser reactivado. "
        "Se preserva la trazabilidad y auditoría (no se elimina el registro)."
    ),
    responses={
        200: {
            "description": "Usuario desactivado correctamente.",
            "content": {
                "application/json": {
                    "example": {
                        "id": 3,
                        "email": "usuario@ejemplo.com",
                        "full_name": "Usuario Desactivado",
                        "role": "ANALISTA_OPERACIONES",
                        "is_active": False,
                    }
                }
            },
        },
        401: {"description": "No autenticado."},
        403: {"description": "Rol insuficiente."},
        404: {"description": "Usuario no encontrado."},
    },
    dependencies=[Depends(admin_only)],
)
def deactivate_user(user_id: int, db: Session = Depends(get_db)):
    """
    Desactiva la cuenta de un usuario (soft-disable).

    Args:
        user_id: ID del usuario a desactivar (path parameter).
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Instancia `UserRead` del usuario desactivado.

    Raises:
        HTTPException 401: Si no está autenticado.
        HTTPException 403: Si el rol no es ADMIN_FINANCIERO.
        HTTPException 404: Si el usuario no existe.

    Nota de seguridad:
        - Se marca `is_active=False` en lugar de eliminar el registro.
        - El usuario desactivado será rechazado por `get_current_user`.
        - Se preserva la trazabilidad para auditoría.
    """
    return user_service.deactivate_user(db, user_id)


# =============================================================================
# GET /api/v1/users/me — Perfil del usuario actual (cualquier rol autenticado)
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
def get_me(current_user: User = Depends(get_current_user)):
    """
    Retorna los datos del usuario autenticado.

    Args:
        current_user: Usuario autenticado (inyectado por `get_current_user`).

    Returns:
        Instancia `UserRead` del usuario actual.

    Raises:
        HTTPException 401: Si no está autenticado o el token es inválido/revocado.

    Nota de seguridad:
        - No requiere rol específico, solo autenticación válida.
        - El usuario debe estar activo (`is_active=True`).
        - No expone `password_hash` ni campos sensibles.
    """
    return current_user