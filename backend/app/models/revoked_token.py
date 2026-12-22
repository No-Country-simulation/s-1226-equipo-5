# =============================================================================
# backend/app/models/revoked_token.py
# Modelo ORM para la tabla de tokens revocados (blacklist de JWT)
# =============================================================================
# Propósito:
#   Registrar tokens JWT que han sido invalidados antes de su expiración
#   natural (por ejemplo, tras un logout). Esto permite implementar un
#   cierre de sesión real (RF-02) en un esquema stateless de JWT.
#
# Estrategia:
#   - Cada token JWT lleva un claim `jti` (JWT ID) único generado con `uuid4`.
#   - Al hacer logout, se inserta el `jti` + `expires_at` en esta tabla.
#   - En cada petición protegida, `get_current_user` verifica que el `jti`
#     no esté en la tabla antes de autorizar el acceso.
#   - Los registros expirados se limpian automáticamente durante el logout
#     para evitar crecimiento infinito de la tabla.
#
# Relación con RF-02:
#   Permite invalidar sesiones activas de forma controlada, cumpliendo el
#   requisito de "finalizar sesión activa" y "revocar token según estrategia".
# =============================================================================

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.sql import func

# Base declarativa compartida (unifica el metadata de SQLAlchemy).
from app.core.database import Base


class RevokedToken(Base):
    """
    Representa un token JWT que ha sido revocado antes de su expiración.

    Atributos:
        id: Identificador autoincremental (PK).
        jti: JWT ID único del token revocado (índice único para búsqueda rápida).
        user_id: ID del usuario al que pertenecía el token (auditoría).
        revoked_at: Marca de tiempo UTC cuando se revocó el token.
        expires_at: Fecha de expiración original del token (para limpieza).

    Índices:
        - `jti`: UNIQUE, para búsqueda O(1) al validar tokens.
        - `expires_at`: Para limpiar registros expirados eficientemente.
    """

    __tablename__ = "revoked_tokens"

    # Identificador primario autoincremental.
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # JWT ID: identificador único del token (generado con uuid4 al crear el JWT).
    # Se indexa como UNIQUE para garantizar búsqueda rápida y evitar duplicados.
    jti = Column(String(36), unique=True, index=True, nullable=False)

    # ID del usuario propietario del token (referencia lógica, no FK estricta
    # para evitar dependencias circulares; se valida en la capa de servicio).
    user_id = Column(Integer, index=True, nullable=False)

    # Marca de tiempo UTC cuando se ejecutó la revocación (logout).
    revoked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Fecha de expiración original del token (usada para limpieza de registros viejos).
    expires_at = Column(DateTime(timezone=True), nullable=False)

    def __repr__(self) -> str:
        """Representación legible para logs y depuración."""
        return f"<RevokedToken(jti='{self.jti}', user_id={self.user_id})>"