# backend/app/services/user_service.py
"""
Servicio de gestión de usuarios (CRUD administrativo) y bootstrap inicial.

Expone la lógica de negocio usada por:
- `routes_users.py` (listar, crear, actualizar, desactivar).
- `main.py` / lifespan (seed automático del administrador financiero).

Responsabilidades:
- Listar usuarios.
- Crear usuarios (con hashing de contraseña y rol).
- Actualizar parcialmente datos (full_name, role).
- Desactivar cuentas (soft-disable: is_active = False).
- Crear/actualizar automáticamente el administrador inicial desde variables
  de entorno (.env), sincronizando rol y contraseña.
"""

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

# Seguridad: hashing de contraseñas con bcrypt.
from app.core.security import hash_password

# Configuración centralizada: lee ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_FULL_NAME.
from app.core.config import settings

# Modelos ORM y enumeración de roles.
from app.models.user import User, RoleType

# Esquemas Pydantic para entrada de datos.
from app.schemas.user import UserCreate, UserUpdate


def list_users(db: Session):
    """
    Devuelve la lista completa de usuarios registrados.

    Uso: GET /api/v1/users/ (restringido a administradores).
    """
    return db.query(User).all()


def create_user(db: Session, body: UserCreate):
    """
    Crea un nuevo usuario desde el panel administrativo.

    Flujo:
        1. Valida que el email no exista (unicidad).
        2. Hashea la contraseña con bcrypt antes de guardarla.
        3. Usa el rol recibido o el valor por defecto del esquema
           ("Analista de operaciones").
        4. Persiste y refresca la instancia para devolver el ID generado.

    Códigos HTTP:
        409 Conflict si el correo ya está registrado.
    """
    # 1) Control de unicidad del correo.
    existing = db.query(User).filter(User.email == body.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Correo ya registrado",
        )

    # 2) Construcción del usuario con contraseña hasheada.
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=body.role or "Analista de operaciones",
    )

    # 3) Persistencia atómica.
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, body: UserUpdate):
    """
    Actualiza parcialmente los campos editables del usuario (patrón PATCH).

    Solo aplica los campos presentes y no nulos:
        - full_name
        - role

    Códigos HTTP:
        404 Not Found si el usuario no existe.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    # Aplicar solo los campos enviados en el payload.
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.role is not None:
        user.role = body.role

    db.commit()
    db.refresh(user)
    return user


def deactivate_user(db: Session, user_id: int):
    """
    Desactiva una cuenta sin eliminarla (soft-disable).

    Marca `is_active = False` para preservar trazabilidad y auditoría.
    Los usuarios desactivados serán rechazados por `get_current_user`.

    Códigos HTTP:
        404 Not Found si el usuario no existe.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    user.is_active = False
    db.commit()
    db.refresh(user)
    return {"message": "Usuario desactivado", "id": user.id}


def seed_admin_user(db: Session) -> None:
    """
    Crea o actualiza el usuario Administrador financiero inicial (bootstrap).

    Se ejecuta automáticamente al arrancar la aplicación (lifespan en main.py)
    para garantizar que exista una cuenta administrativa sin intervención
    manual.

    Comportamiento:
        - Lee `ADMIN_EMAIL`, `ADMIN_PASSWORD` y `ADMIN_FULL_NAME` desde settings
          (variables de entorno / .env). Si faltan email o password, se omite.
        - Si el usuario ya existe (por email):
            * Se asegura de que tenga rol ADMIN_FINANCIERO.
            * Se mantiene activo (is_active = True).
            * Se sincroniza su contraseña con `ADMIN_PASSWORD` del .env
              (garantiza que las credenciales configuradas sean las vigentes).
        - Si no existe:
            * Crea el usuario con contraseña hasheada (bcrypt) y rol admin.

    Nota sobre el Enum RoleType:
        En la tabla actual el rol se almacena usando el NOMBRE del miembro del
        Enum (p. ej. "ANALISTA_OPERACIONES", "ADMIN_FINANCIERO"). Por eso se
        usa `RoleType.ADMIN_FINANCIERO.name` en lugar de `.value`.
    """
    # 1) Leer credenciales del admin desde el entorno (.env).
    email = (settings.ADMIN_EMAIL or "").strip().lower()
    password = settings.ADMIN_PASSWORD or ""
    full_name = settings.ADMIN_FULL_NAME or "Administrador Financiero"

    # 2) Si no están configuradas, omitir el seed (no rompe el arranque).
    if not email or not password:
        print("[seed] ADMIN_EMAIL/ADMIN_PASSWORD no configurados; se omite el seed.")
        return

    # 3) Buscar si el usuario admin ya existe.
    existing = db.query(User).filter(User.email == email).first()

    # Nombre del miembro del Enum tal como se guarda en la BD actual.
    admin_role = RoleType.ADMIN_FINANCIERO.name  # -> "ADMIN_FINANCIERO"

    # 4) Si existe: garantizar rol admin, cuenta activa y contraseña del .env.
    if existing:
        existing.role = admin_role
        existing.is_active = True

        # Sincroniza la contraseña con ADMIN_PASSWORD del .env.
        # Así, si el administrador olvidó su clave o cambió el .env,
        # al reiniciar la API las credenciales de admin quedan actualizadas.
        existing.password_hash = hash_password(password)

        db.commit()
        print(
            f"[seed] Usuario admin existente actualizado (rol y contraseña): {email}"
        )
        return

    # 5) Si no existe, crearlo con contraseña hasheada y rol admin.
    admin = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role=admin_role,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    print(f"[seed] Usuario administrador creado: {email}")