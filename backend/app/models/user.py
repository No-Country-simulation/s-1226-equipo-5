# =============================================================================
# backend/app/models/user.py
# Modelo de dominio: Representación de la entidad Usuario en la capa de persistencia
# Implementa el patrón Active Record mediante SQLAlchemy ORM
# =============================================================================

# Módulo estándar para definición de enumeraciones tipadas
import enum

# Módulo estándar para manejo de fechas y horas con precisión
from datetime import datetime

# Componentes del ORM de SQLAlchemy para definición de columnas y tipos de datos
from sqlalchemy import Column, Integer, String, Boolean, Enum, DateTime

# Decorador para establecer relaciones bidireccionales entre modelos
from sqlalchemy.orm import relationship

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# Enumeración de roles del sistema
# Hereda de str para garantizar serialización compatible con JSON
# y de enum.Enum para restringir valores a un conjunto finito y tipado
# =============================================================================
class RoleType(str, enum.Enum):
    """
    Catálogo de roles disponibles en el sistema financiero.
    
    Principio de menor privilegio: por defecto se asigna el rol de menor
    jerarquía (ANALISTA_OPERACIONES) al crear un nuevo usuario.
    """
    ADMIN_FINANCIERO = "administrador_financiero"          # Acceso total al sistema
    ANALISTA_OPERACIONES = "analista_operaciones"          # Acceso operativo limitado


# =============================================================================
# Modelo de entidad User
# Mapeo Objeto-Relacional (ORM) de la tabla 'users' en PostgreSQL
# =============================================================================
class User(Base):
    """
    Representa un usuario del sistema AI Financial Agent.
    
    Responsabilidades:
    - Almacenar credenciales de autenticación (password hasheado, NUNCA en texto plano)
    - Gestionar el control de acceso basado en roles (RBAC)
    - Mantener trazabilidad de creación y última actualización
    - Establecer relaciones con entidades dependientes (uploads, auditoría)
    """
    
    # Nombre explícito de la tabla en la base de datos (convención snake_case)
    __tablename__ = "users"

    # -------------------------------------------------------------------------
    # Columnas de identidad y autenticación
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    # Indexado para optimizar búsquedas por ID en relaciones foráneas
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Correo electrónico del usuario - Identificador de negocio
    # Restricciones: único (evita duplicados), no nulo, indexado para login rápido
    # Longitud 150 caracteres cubre el estándar RFC 5321
    email = Column(String(150), unique=True, nullable=False, index=True)
    
    # Contraseña hasheada (bcrypt/argon2) - NUNCA almacenar en texto plano
    # Longitud 255 permite soportar múltiples algoritmos de hashing
    hashed_password = Column(String(255), nullable=False)
    
    # Nombre completo del usuario para propósitos de presentación y auditoría
    full_name = Column(String(200), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de control de acceso y estado
    # -------------------------------------------------------------------------
    
    # Rol del usuario dentro del sistema - Determina permisos y alcance de acciones
    # Valor por defecto: ANALISTA_OPERACIONES (principio de menor privilegio)
    role = Column(
        Enum(RoleType), 
        nullable=False, 
        default=RoleType.ANALISTA_OPERACIONES
    )
    
    # Flag de activación - Permite deshabilitar usuarios sin eliminarlos (soft-disable)
    # Útil para auditoría y cumplimiento normativo
    is_active = Column(Boolean, default=True, nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de auditoría temporal (timestamps)
    # -------------------------------------------------------------------------
    
    # Fecha y hora de creación del registro - Inmutable una vez establecido
    # ⚠️ Nota: datetime.utcnow está deprecado en Python 3.12+
    # Recomendación: usar datetime.now(timezone.utc) o server_default=func.now()
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Fecha y hora de la última modificación - Se actualiza automáticamente
    # onupdate dispara la asignación en cada operación UPDATE sobre el registro
    updated_at = Column(
        DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow
    )

    # -------------------------------------------------------------------------
    # Relaciones ORM (navegación entre entidades)
    # -------------------------------------------------------------------------
    
    # Relación uno-a-muchos con FileUpload
    # back_populates establece la relación bidireccional explícita
    # Permite navegar: user.uploads -> lista de archivos del usuario
    uploads = relationship("FileUpload", back_populates="user")
    
    # Relación uno-a-muchos con AuditLog
    # Centraliza el historial de acciones realizadas por el usuario
    audits = relationship("AuditLog", back_populates="user")

    # -------------------------------------------------------------------------
    # Métodos auxiliares recomendados (extensión sugerida)
    # -------------------------------------------------------------------------
    # def set_password(self, password: str) -> None:
    #     """Hashea y almacena la contraseña usando bcrypt/argon2"""
    #     self.hashed_password = pwd_context.hash(password)
    #
    # def verify_password(self, password: str) -> bool:
    #     """Verifica una contraseña contra el hash almacenado"""
    #     return pwd_context.verify(password, self.hashed_password)
    #
    # def has_role(self, role: RoleType) -> bool:
    #     """Verifica si el usuario posee un rol específico"""
    #     return self.role == role