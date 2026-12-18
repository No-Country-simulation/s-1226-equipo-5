# =============================================================================
# backend/app/models/user.py
# Modelo de dominio: Entidad Usuario en la capa de persistencia (SQLAlchemy ORM)
# =============================================================================
# Propósito:
#   Mapear la tabla 'users' y gestionar credenciales, control de acceso basado
#   en roles (RBAC) y trazabilidad temporal de los usuarios del sistema.
# =============================================================================

import enum

from sqlalchemy import Boolean, Column, DateTime, Enum, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

# Instancia Base compartida del proyecto (unifica el metadata de SQLAlchemy).
from app.core.database import Base


# =============================================================================
# Enumeración de roles del sistema (RBAC)
# Hereda de str para serialización JSON y de enum.Enum para tipado estricto.
# =============================================================================
class RoleType(str, enum.Enum):
    """
    Catálogo de roles disponibles en el sistema financiero.

    Principio de menor privilegio: por defecto se asigna el rol de menor
    jerarquía (Analista de operaciones) al crear un nuevo usuario.

    Nota: Los valores coinciden exactamente con los textos usados en
    `require_role(...)` y en los servicios de autenticación/usuarios.
    """
    ADMIN_FINANCIERO = "Administrador financiero"          # Acceso total al sistema
    ANALISTA_OPERACIONES = "Analista de operaciones"       # Acceso operativo limitado


# =============================================================================
# Modelo de entidad User
# Mapeo Objeto-Relacional (ORM) de la tabla 'users' en PostgreSQL
# =============================================================================
class User(Base):
    """
    Representa un usuario del sistema AI Financial Agent.

    Responsabilidades:
    - Almacenar credenciales de autenticación (contraseña hasheada, NUNCA en texto plano).
    - Gestionar el control de acceso basado en roles (RBAC).
    - Mantener trazabilidad de creación y última actualización.
    - Establecer relaciones con entidades dependientes (uploads).
    """

    # Nombre explícito de la tabla en la base de datos (convención snake_case)
    __tablename__ = "users"

    # -------------------------------------------------------------------------
    # Columnas de identidad y autenticación
    # -------------------------------------------------------------------------

    # Identificador único autoincremental - Clave primaria indexada.
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Correo electrónico del usuario - Identificador de negocio único e indexado.
    # Longitud 150 caracteres cubre el estándar RFC 5321.
    email = Column(String(150), unique=True, nullable=False, index=True)

    # Contraseña hasheada (bcrypt) - NUNCA almacenar en texto plano.
    # Longitud 255 permite soportar múltiples algoritmos de hashing.
    password_hash = Column(String(255), nullable=False)

    # Nombre completo del usuario para presentación y auditoría.
    full_name = Column(String(200), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de control de acceso y estado
    # -------------------------------------------------------------------------

    # Rol del usuario dentro del sistema - Determina permisos y alcance.
    # `native_enum=False` almacena como VARCHAR para facilitar migraciones y
    # compatibilidad con los strings de los roles.
    role = Column(
        Enum(RoleType, native_enum=False),
        nullable=False,
        default=RoleType.ANALISTA_OPERACIONES,
    )

    # Flag de activación - Permite deshabilitar usuarios sin eliminarlos (soft-disable).
    is_active = Column(Boolean, default=True, nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de auditoría temporal (timestamps)
    # -------------------------------------------------------------------------

    # Fecha y hora de creación del registro - Generada por la BD en el INSERT.
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Fecha y hora de la última modificación - Se actualiza automáticamente en UPDATE.
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=True,
    )

    # -------------------------------------------------------------------------
    # Relaciones ORM (navegación entre entidades)
    # -------------------------------------------------------------------------

    # Relación unidireccional de solo lectura con la entidad de carga (UploadBatch).
    # Se define un `primaryjoin` explícito porque no existe una ForeignKey directa:
    # - User.email (String) coincide con UploadBatch.uploaded_by (String).
    # `foreign(...)` marca la columna del lado hijo en la unión.
    # `viewonly=True` evita que SQLAlchemy intente sincronizar cambios en cascada.
    uploads = relationship(
        "UploadBatch",
        primaryjoin="User.email == foreign(UploadBatch.uploaded_by)",
        viewonly=True,
    )

    # NOTA: La relación con AuditLog está comentada temporalmente porque el
    # modelo AuditLog aún no existe en app/models/. Al implementarlo, descomentar:
    # audits = relationship("AuditLog", back_populates="user")