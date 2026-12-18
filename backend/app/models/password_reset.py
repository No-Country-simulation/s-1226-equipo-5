# =============================================================================
# backend/app/models/password_reset.py
# Modelo de dominio: Token temporal para restablecimiento de contraseña
# =============================================================================
# Propósito:
#   Gestionar tokens de un solo uso para el flujo Forgot Password / Reset Password,
#   almacenando únicamente el hash del token y controlando su vigencia.
# =============================================================================

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

# Instancia Base compartida del proyecto (unifica el metadata de SQLAlchemy).
from app.core.database import Base


# =============================================================================
# Modelo de entidad PasswordResetToken
# Mapeo Objeto-Relacional (ORM) de la tabla 'password_reset_tokens'
# =============================================================================
class PasswordResetToken(Base):
    """
    Representa un token temporal de un solo uso para recuperación de contraseña.

    Responsabilidades:
    - Asociar un token emitido a un usuario específico.
    - Almacenar únicamente el hash del token (NUNCA el token en texto plano).
    - Controlar la vigencia mediante `expires_at`.
    - Marcar el token como usado (`used=True`) para evitar replay attacks.
    - Mantener trazabilidad de creación con `created_at`.
    """

    __tablename__ = "password_reset_tokens"

    # -------------------------------------------------------------------------
    # Columnas de identidad y relación
    # -------------------------------------------------------------------------

    # Identificador único autoincremental - Clave primaria.
    id = Column(Integer, primary_key=True)

    # FK al usuario propietario del token (no nulo).
    # La política de borrado depende de la configuración de la tabla 'users'.
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de seguridad del token
    # -------------------------------------------------------------------------

    # Hash del token enviado al usuario (p. ej. SHA-256) - único y no nulo.
    token_hash = Column(String, unique=True, nullable=False)

    # Fecha y hora de expiración en UTC con zona horaria (no nula).
    expires_at = Column(DateTime(timezone=True), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de estado y auditoría
    # -------------------------------------------------------------------------

    # Flag de consumo del token (single-use). False al emitirse; True al usarse.
    used = Column(Boolean, default=False)

    # Timestamp de creación generado por la base de datos en el INSERT.
    created_at = Column(DateTime(timezone=True), server_default=func.now())