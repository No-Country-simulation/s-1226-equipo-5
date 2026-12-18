# backend/app/api/v1/routes_users.py
"""
Router de gestión de usuarios (API v1).

Expone los endpoints administrativos del CRUD de usuarios:
- GET    /api/v1/users/                    → listar usuarios
- POST   /api/v1/users/                    → crear usuario
- PATCH  /api/v1/users/{user_id}           → actualizar datos
- PATCH  /api/v1/users/{user_id}/deactivate → desactivar cuenta (soft-disable)

Responsabilidades de esta capa:
- Validar payloads mediante esquemas Pydantic (`UserCreate`, `UserUpdate`).
- Aplicar autorización basada en rol con `require_role`.
- Inyectar la sesión de BD con `Depends(get_db)`.
- Delegar la lógica de negocio a `user_service` y devolver su resultado.

Todas las rutas de este router están restringidas exclusivamente al rol
"Administrador financiero" mediante la dependencia `admin_only`.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.schemas.user import UserCreate, UserUpdate
from app.services import user_service

# ---------------------------------------------------------------------------
# Router agrupado por dominio "users".
# - `prefix`: se antepone a todas las rutas del router.
# - `tags`: agrupa los endpoints en la documentación OpenAPI/Swagger.
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/api/v1/users", tags=["users"])

# ---------------------------------------------------------------------------
# Dependencia de autorización reutilizable.
# - Autentica al usuario (vía `get_current_user`) y exige que su rol sea
#   exactamente "Administrador financiero".
# - Si no está autenticado → 401; si el rol no coincide → 403.
# - Se inyecta con `dependencies=[Depends(admin_only)]` a nivel de endpoint,
#   sin necesidad de recibir el usuario en la firma de la función.
# ---------------------------------------------------------------------------
admin_only = require_role("Administrador financiero")


@router.get("/", dependencies=[Depends(admin_only)])
def list_users(db: Session = Depends(get_db)):
    """
    Lista todos los usuarios registrados.

    Restringido a administradores financieros.
    Delega la consulta a `user_service.list_users` y devuelve la colección
    serializable de usuarios (sin campos sensibles como el hash de password).

    Códigos HTTP:
        200: Listado devuelto correctamente.
        401/403: No autenticado o sin permisos suficientes.
    """
    return user_service.list_users(db)


@router.post("/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(admin_only)])
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    """
    Crea un nuevo usuario desde el panel administrativo.

    Parámetros:
        body: payload validado por `UserCreate` (email, password, full_name
              y rol opcional; por defecto "Analista de operaciones").
        db: sesión de SQLAlchemy inyectada.

    Delega en `user_service.create_user`, que se encarga del hashing de la
    contraseña y de validar unicidad del correo.

    Códigos HTTP:
        201: Usuario creado correctamente.
        401/403: No autenticado o sin permisos suficientes.
        409: El correo ya está registrado (según lo maneje el servicio).
    """
    return user_service.create_user(db, body)


@router.patch("/{user_id}", dependencies=[Depends(admin_only)])
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db)):
    """
    Actualiza parcialmente los datos de un usuario existente.

    Parámetros:
        user_id: identificador del usuario a modificar (path param).
        body: payload parcial validado por `UserUpdate`; solo los campos
              presentes y no nulos se aplican (patrón PATCH).
        db: sesión de SQLAlchemy inyectada.

    Delega en `user_service.update_user`, que localiza el usuario y aplica
    los cambios permitidos (full_name, role).

    Códigos HTTP:
        200: Usuario actualizado correctamente.
        401/403: No autenticado o sin permisos suficientes.
        404: Usuario no encontrado (según lo maneje el servicio).
    """
    return user_service.update_user(db, user_id, body)


@router.patch("/{user_id}/deactivate", dependencies=[Depends(admin_only)])
def deactivate(user_id: int, db: Session = Depends(get_db)):
    """
    Desactiva una cuenta de usuario (soft-disable).

    En lugar de eliminar el registro, se marca `is_active = False` para
    preservar la trazabilidad y auditoría. Los usuarios desactivados son
    rechazados por `get_current_user` en peticiones posteriores.

    Parámetros:
        user_id: identificador del usuario a desactivar (path param).
        db: sesión de SQLAlchemy inyectada.

    Delega en `user_service.deactivate_user`.

    Códigos HTTP:
        200: Cuenta desactivada correctamente.
        401/403: No autenticado o sin permisos suficientes.
        404: Usuario no encontrado (según lo maneje el servicio).
    """
    return user_service.deactivate_user(db, user_id)