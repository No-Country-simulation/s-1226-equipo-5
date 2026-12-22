# backend/app/services/user_service.py
"""
Módulo de Servicios de Usuario (User Service Layer).

Este módulo encapsula la lógica de negocio relacionada con la gestión
de usuarios, actuando como capa intermedia entre los controladores
(rutas) y el modelo de datos (ORM).

Responsabilidades principales:
- Gestión del ciclo de vida de los usuarios (CRUD).
- Implementación de reglas de negocio (unicidad de email, hashing).
- Soft-delete (desactivación lógica) para auditoría.
- Inicialización de datos maestros (Seed del Administrador Financiero).
"""

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

# Utilidades de seguridad para el cifrado de credenciales.
from app.core.security import hash_password

# Configuración global de la aplicación (variables de entorno).
from app.core.config import settings

# Modelos de base de datos y tipos enumerados.
from app.models.user import User, RoleType

# Esquemas de validación de datos de entrada (DTOs).
from app.schemas.user import UserCreate, UserUpdate


def list_users(db: Session) -> list[User]:
    """
    Recupera la lista completa de usuarios registrados en el sistema.

    Args:
        db (Session): Sesión activa de la base de datos.

    Returns:
        list[User]: Colección de objetos User.
    """
    return db.query(User).all()


def create_user(db: Session, body: UserCreate) -> User:
    """
    Registra un nuevo usuario en el sistema aplicando reglas de negocio.

    Args:
        db (Session): Sesión activa de la base de datos.
        body (UserCreate): Datos de entrada validados por Pydantic.

    Returns:
        User: Instancia del usuario creado con su ID asignado.

    Raises:
        HTTPException: 409 Conflict si el correo electrónico ya existe.
    """
    # 1. Verificación de unicidad del identificador (email).
    existing_user = db.query(User).filter(User.email == body.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo electrónico ya se encuentra registrado.",
        )

    # 2. Construcción de la entidad con cifrado de contraseña.
    # Se asigna el rol por defecto si no se especifica en la petición.
    new_user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=body.role or "Analista de operaciones",
    )

    # 3. Persistencia atómica en la base de datos.
    db.add(new_user)
    db.commit()
    db.refresh(new_user)  # Recarga la instancia para obtener el ID autogenerado.

    return new_user


def update_user(db: Session, user_id: int, body: UserUpdate) -> User:
    """
    Actualiza parcialmente los atributos de un usuario existente (PATCH).

    Args:
        db (Session): Sesión activa de la base de datos.
        user_id (int): Identificador único del usuario a modificar.
        body (UserUpdate): Campos a actualizar (valores nulos se ignoran).

    Returns:
        User: Instancia del usuario actualizado.

    Raises:
        HTTPException: 404 Not Found si el usuario no existe.
    """
    # 1. Búsqueda del registro objetivo.
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El usuario solicitado no existe en el sistema.",
        )

    # 2. Aplicación de actualizaciones parciales (Patrón PATCH).
    # Solo se modifican los campos que vienen explícitamente en el payload.
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.role is not None:
        user.role = body.role

    # 3. Persistencia de los cambios.
    db.commit()
    db.refresh(user)

    return user


def deactivate_user(db: Session, user_id: int) -> User:
    """
    Desactiva lógicamente una cuenta de usuario (Soft-Disable).

    En lugar de eliminar el registro físicamente, se marca como inactivo
    para preservar la integridad referencial, la trazabilidad y la auditoría.
    Los usuarios con `is_active=False` serán rechazados por los middlewares
    de autenticación.

    Args:
        db (Session): Sesión activa de la base de datos.
        user_id (int): Identificador único del usuario a desactivar.

    Returns:
        User: Instancia del usuario con el estado actualizado.

    Raises:
        HTTPException: 404 Not Found si el usuario no existe.
    """
    # 1. Validación de existencia del registro.
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El usuario solicitado no existe en el sistema.",
        )

    # 2. Aplicación del soft-delete.
    user.is_active = False

    # 3. Persistencia y recarga del estado actualizado.
    db.commit()
    db.refresh(user)

    # NOTA: Se retorna el objeto 'user' completo en lugar de un diccionario
    # para cumplir con el esquema de respuesta 'UserRead' definido en el endpoint.
    return user


def seed_admin_user(db: Session) -> None:
    """
    Inicializa o sincroniza el usuario Administrador Financiero (Bootstrap).

    Se ejecuta durante el arranque de la aplicación (lifespan) para garantizar
    la existencia de al menos una cuenta administrativa con privilegios totales.

    Args:
        db (Session): Sesión activa de la base de datos.
    """
    # 1. Extracción de credenciales desde la configuración (.env).
    email = (settings.ADMIN_EMAIL or "").strip().lower()
    password = settings.ADMIN_PASSWORD or ""
    full_name = settings.ADMIN_FULL_NAME or "Administrador Financiero"

    # 2. Validación de configuración. Si faltan credenciales, se aborta el seed.
    if not email or not password:
        print("[seed] ADMIN_EMAIL/ADMIN_PASSWORD no configurados; se omite el seed.")
        return

    # 3. Búsqueda de un usuario existente con el email administrativo.
    existing_user = db.query(User).filter(User.email == email).first()

    # Obtención del valor string del Enum para compatibilidad con la BD.
    admin_role = RoleType.ADMIN_FINANCIERO.name  # "ADMIN_FINANCIERO"

    # 4. Flujo de actualización (Upsert).
    if existing_user:
        existing_user.role = admin_role
        existing_user.is_active = True
        # Sincronización de contraseña para garantizar acceso con las credenciales del .env.
        existing_user.password_hash = hash_password(password)

        db.commit()
        print(f"[seed] Usuario admin existente actualizado (rol y contraseña): {email}")
        return

    # 5. Flujo de creación (Insert).
    new_admin = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role=admin_role,
        is_active=True,
    )
    db.add(new_admin)
    db.commit()
    db.refresh(new_admin)
    print(f"[seed] Usuario administrador creado exitosamente: {email}")