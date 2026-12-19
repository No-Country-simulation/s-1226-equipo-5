# backend/app/schemas/auth.py
"""
Esquemas Pydantic para el módulo de autenticación.

Estos modelos definen el contrato de entrada/salida de los endpoints de:
- Login.
- Registro de usuarios.
- Recuperación de contraseña (solicitud y restablecimiento).

Ventajas de usar Pydantic aquí:
- Validación automática de tipos y restricciones (email válido, longitud
  mínima de contraseña, campos obligatorios).
- Documentación automática en OpenAPI/Swagger.
- Rechazo temprano de payloads mal formados con HTTP 422 antes de llegar
  a la lógica de negocio.
"""

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """
    Payload de entrada para el endpoint de login.

    Campos:
        email: correo del usuario; validado como EmailStr.
        password: contraseña en texto plano; se exige longitud mínima de 6
                  caracteres para descartar entradas triviales antes de
                  intentar verificar el hash en el backend.
    """
    email: EmailStr
    password: str = Field(min_length=6)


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
    """
    access_token: str
    token_type: str = "bearer"
    user: dict  # {id, email, role, is_active}


class RegisterRequest(BaseModel):
    """
    Payload de entrada para el registro de un nuevo usuario.

    Campos:
        email: correo único del nuevo usuario; validado como EmailStr.
        password: contraseña en texto plano; longitud mínima de 6 caracteres.
                  El backend se encargará de hashearla antes de persistirla.
        full_name: nombre completo del usuario; no puede estar vacío
                   (min_length=1) para evitar registros sin identificación.
    """
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    """
    Payload de entrada para solicitar la recuperación de contraseña.

    Campos:
        email: correo del usuario que desea restablecer su contraseña.
               El backend buscará la cuenta y, si existe, enviará un enlace
               o token temporal de restablecimiento.
    """
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """
    Payload de entrada para completar el restablecimiento de contraseña.

    Campos:
        token: token temporal enviado al correo del usuario; se valida en el
               backend antes de permitir el cambio.
        new_password: nueva contraseña en texto plano; longitud mínima de 6
                      caracteres. El backend aplicará el hashing seguro antes
                      de actualizar el registro.
    """
    token: str
    new_password: str = Field(min_length=6)