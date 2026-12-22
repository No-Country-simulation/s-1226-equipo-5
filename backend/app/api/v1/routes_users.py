# backend/app/api/v1/routes_users.py
"""
Router de gestión de usuarios (API v1).

Expone los endpoints administrativos del CRUD de usuarios:
- GET    /api/v1/users/                    → listar usuarios
- POST   /api/v1/users/                    → crear usuario
- PATCH  /api/v1/users/{user_id}           → actualizar datos
- PATCH  /api/v1/users/{user_id}/deactivate → desactivar cuenta (soft-disable)

Responsabilidades de esta capa (Controlador/Rutas):
- Recibir y despachar peticiones HTTP.
- Definir los esquemas de respuesta (`response_model`) para garantizar
  la serialización correcta y ocultar datos sensibles (ej. password_hash).
- Validar payloads de entrada mediante esquemas Pydantic.
- Aplicar autorización basada en rol con `require_role`.
- Inyectar dependencias (Sesión de BD) y delegar la lógica de negocio 
  a la capa de servicios (`user_service`).
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

# Configuración de base de datos y dependencias de seguridad.
from app.core.database import get_db
from app.core.deps import require_role

# Esquemas Pydantic para validación de entrada (DTOs) y salida (Respuestas).
from app.schemas.user import UserCreate, UserUpdate, UserRead

# Capa de servicios que encapsula la lógica de negocio.
from app.services import user_service

# ---------------------------------------------------------------------------
# Definición del Router.
# - `prefix`: Antepone '/api/v1/users' a todas las rutas de este módulo.
# - `tags`: Agrupa visualmente estos endpoints en la documentación Swagger UI.
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/api/v1/users", tags=["users"])

# ---------------------------------------------------------------------------
# Dependencia de Autorización.
# Valida el token JWT y exige que el rol del usuario sea 
# "Administrador financiero". Si falla, retorna 401 o 403 automáticamente.
# ---------------------------------------------------------------------------
admin_only = require_role("Administrador financiero")


@router.get(
    "/", 
    response_model=list[UserRead], 
    dependencies=[Depends(admin_only)],
    summary="Listar usuarios"
)
def list_users(db: Session = Depends(get_db)):
    """
    Recupera la lista completa de usuarios registrados en el sistema.
    
    Nota de seguridad: Gracias a `response_model=list[UserRead]`, FastAPI 
    serializa los objetos ORM y omite automáticamente el campo `password_hash`.
    """
    return user_service.list_users(db)


@router.post(
    "/", 
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED, 
    dependencies=[Depends(admin_only)],
    summary="Crear nuevo usuario"
)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    """
    Crea un nuevo usuario en el sistema.
    
    El servicio se encarga de hashear la contraseña y validar la unicidad 
    del correo electrónico antes de persistir el registro.
    """
    return user_service.create_user(db, body)


@router.patch(
    "/{user_id}", 
    response_model=UserRead,
    dependencies=[Depends(admin_only)],
    summary="Actualizar usuario parcialmente"
)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db)):
    """
    Actualiza parcialmente los datos de un usuario existente (Patrón PATCH).
    
    Solo se aplican los campos que vienen explícitamente en el payload JSON,
    ignorando aquellos que sean nulos o no enviados.
    """
    return user_service.update_user(db, user_id, body)


@router.patch(
    "/{user_id}/deactivate", 
    response_model=UserRead, # <-- CLAVE: Define el contrato de salida para evitar el ResponseValidationError
    dependencies=[Depends(admin_only)],
    summary="Desactivar usuario (Soft-Disable)"
)
def deactivate_user(user_id: int, db: Session = Depends(get_db)):
    """
    Desactiva lógicamente una cuenta de usuario (Soft-Disable).
    
    En lugar de eliminar el registro (DELETE), se marca `is_active = False`.
    Esto preserva la integridad referencial, la trazabilidad y la auditoría.
    Los middlewares de autenticación rechazarán futuros logins de este usuario.
    """
    return user_service.deactivate_user(db, user_id)