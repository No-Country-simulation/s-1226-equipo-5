# backend/app/schemas/auth.py
"""
Esquemas Pydantic para el módulo de autenticación.

Estos modelos definen el contrato de entrada/salida de los endpoints de:
- Login (RF-01: Inicio de sesión).
- Registro de usuarios.
- Recuperación de contraseña (solicitud y restablecimiento).
- Logout (RF-02: Cierre de sesión con revocación de token JWT).

Ventajas de usar Pydantic aquí:
- Validación automática de tipos y restricciones (email válido, longitud
  mínima de contraseña, campos obligatorios).
- Documentación automática en OpenAPI/Swagger.
- Rechazo temprano de payloads mal formados con HTTP 422 antes de llegar
  a la lógica de negocio.
- Serialización tipada de respuestas para consumidores (frontend, Insomnia).
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# =============================================================================
# RF-01: Inicio de sesión (Login)
# =============================================================================

class LoginRequest(BaseModel):
    """
    Payload de entrada para el endpoint de login.

    Campos:
        email: correo del usuario; validado como EmailStr.
        password: contraseña en texto plano; se exige longitud mínima de 6
                  caracteres para descartar entradas triviales antes de
                  intentar verificar el hash en el backend.

    Validaciones automáticas:
        - Email con formato RFC 5322 (vía EmailStr).
        - Longitud mínima de contraseña (vía Field).
        - Campos obligatorios (ambos son requeridos por defecto).

    Ejemplo de uso en Swagger:
        {
            "email": "usuario@ejemplo.com",
            "password": "Secret123"
        }
    """
    email: EmailStr = Field(
        ...,
        description="Correo electrónico del usuario.",
        examples=["usuario@ejemplo.com"],
    )
    password: str = Field(
        ...,
        min_length=6,
        description="Contraseña en texto plano (mínimo 6 caracteres).",
        examples=["Secret123"],
    )


class LoginResponse(BaseModel):
    """
    Payload de salida tras un login exitoso.

    Campos:
        access_token: JWT firmado que el cliente debe enviar en el header
                      `Authorization: Bearer <token>` en peticiones posteriores.
        token_type: tipo de token según el estándar OAuth2; por defecto "bearer".
        user: datos públicos del usuario autenticado. Se tipa como `dict`
              porque suele serializarse desde el modelo ORM con un subconjunto
              de campos: `{id, email, role, is_active}`. No incluye información
              sensible como el hash de la contraseña.

    Nota de seguridad:
        - El token contiene el claim `jti` (JWT ID único) para permitir
          revocación posterior (RF-02).
        - El claim `sub` es el ID del usuario (como string, estándar JWT).
        - El claim `role` permite autorización basada en roles (RBAC).
    """
    access_token: str = Field(
        ...,
        description="JWT firmado para autenticar peticiones posteriores.",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
    token_type: str = Field(
        default="bearer",
        description="Tipo de token según OAuth2.",
        examples=["bearer"],
    )
    user: dict = Field(
        ...,
        description="Datos públicos del usuario autenticado: {id, email, role, is_active}.",
        examples=[{
            "id": 1,
            "email": "usuario@ejemplo.com",
            "role": "ADMIN_FINANCIERO",
            "is_active": True,
        }],
    )


# =============================================================================
# Registro de usuarios
# =============================================================================

class RegisterRequest(BaseModel):
    """
    Payload de entrada para el registro de un nuevo usuario.

    Campos:
        email: correo único del nuevo usuario; validado como EmailStr.
        password: contraseña en texto plano; longitud mínima de 6 caracteres.
                  El backend se encargará de hashearla antes de persistirla.
        full_name: nombre completo del usuario; no puede estar vacío
                   (min_length=1) para evitar registros sin identificación.

    Validaciones automáticas:
        - Email único (validado en capa de servicio, no aquí).
        - Contraseña hasheada con bcrypt antes de persistir.
        - Rol por defecto: "Analista de operaciones" (asignado en servicio).
    """
    email: EmailStr = Field(
        ...,
        description="Correo electrónico único del nuevo usuario.",
        examples=["nuevo@ejemplo.com"],
    )
    password: str = Field(
        ...,
        min_length=6,
        description="Contraseña en texto plano (mínimo 6 caracteres).",
        examples=["Secret123"],
    )
    full_name: str = Field(
        ...,
        min_length=1,
        description="Nombre completo del usuario.",
        examples=["Juan Pérez"],
    )


# =============================================================================
# Recuperación de contraseña
# =============================================================================

class ForgotPasswordRequest(BaseModel):
    """
    Payload de entrada para solicitar la recuperación de contraseña.

    Campos:
        email: correo del usuario que desea restablecer su contraseña.
               El backend buscará la cuenta y, si existe, enviará un enlace
               o token temporal de restablecimiento.

    Nota de seguridad:
        - Por buenas prácticas, la respuesta es 200 tanto si el email existe
          como si no, para no filtrar información sobre cuentas registradas.
    """
    email: EmailStr = Field(
        ...,
        description="Correo del usuario que solicita recuperar su contraseña.",
        examples=["usuario@ejemplo.com"],
    )


class ResetPasswordRequest(BaseModel):
    """
    Payload de entrada para completar el restablecimiento de contraseña.

    Campos:
        token: token temporal enviado al correo del usuario; se valida en el
               backend antes de permitir el cambio (hash + expiración + uso único).
        new_password: nueva contraseña en texto plano; longitud mínima de 6
                      caracteres. El backend aplicará el hashing seguro antes
                      de actualizar el registro.

    Validaciones automáticas:
        - Token no vacío (requerido).
        - Nueva contraseña con longitud mínima de 6 caracteres.
    """
    token: str = Field(
        ...,
        description="Token temporal de restablecimiento recibido por correo.",
        examples=["a1b2c3d4e5f6..."],
    )
    new_password: str = Field(
        ...,
        min_length=6,
        description="Nueva contraseña en texto plano (mínimo 6 caracteres).",
        examples=["NewSecret456"],
    )


# =============================================================================
# RF-02: Cierre de sesión (Logout con revocación de token JWT)
# =============================================================================

class LogoutResponse(BaseModel):
    """
    Payload de salida tras un cierre de sesión exitoso.

    Campos:
        message: mensaje de confirmación legible para el cliente.
        revoked_at: marca de tiempo UTC cuando se revocó el token.

    Uso:
        - Respuesta del endpoint `POST /api/v1/auth/logout`.
        - El cliente debe descartar el token localmente tras recibir 200.
        - El token queda registrado en la tabla `revoked_tokens` y será
          rechazado por `get_current_user` en peticiones posteriores.

    Ejemplo de respuesta:
        {
            "message": "Sesión cerrada exitosamente.",
            "revoked_at": "2026-12-22T15:30:00Z"
        }
    """
    message: str = Field(
        ...,
        description="Mensaje de confirmación del cierre de sesión.",
        examples=["Sesión cerrada exitosamente."],
    )
    revoked_at: datetime = Field(
        ...,
        description="Marca de tiempo UTC cuando se revocó el token.",
        examples=["2026-12-22T15:30:00Z"],
    )

    class Config:
        """Configuración de serialización para OpenAPI/Swagger."""
        json_schema_extra = {
            "example": {
                "message": "Sesión cerrada exitosamente.",
                "revoked_at": "2026-12-22T15:30:00Z",
            }
        }


class TokenRevocationStatus(BaseModel):
    """
    Estado de revocación de un token JWT (uso interno / auditoría).

    Campos:
        jti: JWT ID único del token consultado.
        is_revoked: indica si el token está en la blacklist de revocación.
        revoked_at: fecha de revocación (solo presente si is_revoked=True).

    Uso:
        - Respuesta de endpoints de diagnóstico/auditoría.
        - Permite verificar si un token específico fue revocado antes
          de su expiración natural.
        - No se expone en el flujo normal de login/logout.

    Ejemplo de respuesta:
        {
            "jti": "550e8400-e29b-41d4-a716-446655440000",
            "is_revoked": true,
            "revoked_at": "2026-12-22T15:30:00Z"
        }
    """
    jti: str = Field(
        ...,
        description="JWT ID único del token consultado.",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    is_revoked: bool = Field(
        ...,
        description="Indica si el token está en la blacklist de revocación.",
        examples=[True],
    )
    revoked_at: Optional[datetime] = Field(
        default=None,
        description="Fecha de revocación (solo si is_revoked=True).",
        examples=["2026-12-22T15:30:00Z"],
    )

    class Config:
        """Configuración de serialización para OpenAPI/Swagger."""
        json_schema_extra = {
            "example": {
                "jti": "550e8400-e29b-41d4-a716-446655440000",
                "is_revoked": True,
                "revoked_at": "2026-12-22T15:30:00Z",
            }
        }