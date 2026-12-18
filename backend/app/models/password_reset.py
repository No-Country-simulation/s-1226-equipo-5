# =============================================================================
# backend/app/models/password_reset_token.py
# Modelo de dominio: Token temporal para restablecimiento de contraseña
# Implementa el patrón Active Record mediante SQLAlchemy ORM
# =============================================================================

# Componentes del ORM de SQLAlchemy para definición de columnas y tipos de datos
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean

# Importación de `func` para usar funciones nativas de SQL como NOW()
# Permite que la base de datos genere timestamps automáticamente en el INSERT
from sqlalchemy.sql import func

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# Modelo de entidad PasswordResetToken
# Mapeo Objeto-Relacional (ORM) de la tabla 'password_reset_tokens'
# =============================================================================
class PasswordResetToken(Base):
    """
    Representa un token temporal de un solo uso para el flujo de recuperación
    de contraseña (Forgot Password / Reset Password).

    Responsabilidades:
    - Asociar un token emitido a un usuario específico.
    - Almacenar únicamente el hash del token (NUNCA el token en texto plano),
      siguiendo el mismo principio de seguridad que las contraseñas.
    - Controlar la vigencia mediante `expires_at` para mitigar ventanas de
      exposición prolongadas.
    - Marcar el token como usado (`used=True`) para garantizar un solo uso
      y evitar reutilización (replay attacks).
    - Mantener trazabilidad de creación con `created_at`.
    """

    # Nombre explícito de la tabla en la base de datos (convención snake_case)
    __tablename__ = "password_reset_tokens"

    # -------------------------------------------------------------------------
    # Columnas de identidad y relación
    # -------------------------------------------------------------------------

    # Identificador único autoincremental - Clave primaria del registro de token
    id = Column(Integer, primary_key=True)

    # Clave foránea que referencia al usuario propietario del token
    # Restricción: no nulo (todo token debe pertenecer a un usuario válido)
    # Nota: no se define cascade aquí; la política de borrado depende de la
    # configuración de la tabla `users` y de las reglas de negocio.
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de seguridad del token
    # -------------------------------------------------------------------------

    # Hash del token enviado al usuario (p. ej. SHA-256) - NUNCA en texto plano
    # Restricción: único para garantizar que no existan colisiones/duplicados
    # y permitir búsquedas rápidas por hash al validar el restablecimiento.
    token_hash = Column(String, unique=True, nullable=False)

    # Fecha y hora de expiración del token en UTC con zona horaria
    # Restricción: no nulo (todo token debe tener un tiempo de vida definido)
    # El backend debe rechazar cualquier token cuya fecha sea anterior a now().
    expires_at = Column(DateTime(timezone=True), nullable=False)

    # -------------------------------------------------------------------------
    # Columnas de estado y auditoría
    # -------------------------------------------------------------------------

    # Flag de consumo del token - Garantiza un solo uso (single-use)
    # Valor por defecto: False (recién emitido está disponible para usarse)
    # Se marca como True al completar el restablecimiento de contraseña.
    used = Column(Boolean, default=False)

    # Fecha y hora de creación del registro - Generada automáticamente por la BD
    # server_default=func.now() asigna el timestamp en el INSERT a nivel SQL.
    # timezone=True almacena con zona horaria (recomendado en PostgreSQL).
    created_at = Column(DateTime(timezone=True), server_default=func.now())