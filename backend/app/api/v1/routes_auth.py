# backend/app/api/v1/routes_auth.py
"""
Router de autenticación (API v1).

Expone los endpoints HTTP del flujo de identidad:
- POST /api/v1/auth/login
- POST /api/v1/auth/register
- POST /api/v1/auth/forgot-password
- POST /api/v1/auth/reset-password

Responsabilidades de esta capa:
- Validar el payload de entrada mediante esquemas Pydantic.
- Inyectar la sesión de base de datos con `Depends(get_db)`.
- Delegar la lógica de negocio a `auth_service`.
- Traducir errores de negocio a respuestas HTTP coherentes.

No contiene lógica de negocio ni acceso directo al ORM.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)
from app.services import auth_service

# ---------------------------------------------------------------------------
# Router agrupado por dominio "auth".
# - `prefix`: se antepone a todas las rutas del router.
# - `tags`: agrupa los endpoints en la documentación OpenAPI/Swagger.
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """
    Autentica a un usuario y devuelve un JWT de acceso.

    Flujo:
        1. Valida el payload (`email`, `password`) con `LoginRequest`.
        2. Delega la verificación a `auth_service.login`.
        3. Si las credenciales fallan o la cuenta está desactivada → 401.
        4. Si es exitoso, devuelve `LoginResponse` con `access_token`,
           `token_type` y los datos públicos del usuario.

    Códigos HTTP:
        200: Login exitoso.
        401: Credenciales inválidas o cuenta desactivada.
    """
    # Llamada al servicio: devuelve (resultado, error).
    result, err = auth_service.login(db, body.email, body.password)

    # Traducción del error de negocio a respuesta HTTP 401.
    if err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=err,
        )

    return result


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    """
    Registra un nuevo usuario en el sistema.

    Flujo:
        1. Valida el payload (`email`, `password`, `full_name`) con
           `RegisterRequest`.
        2. Delega la creación a `auth_service.register`.
        3. Si el correo ya existe → 409 Conflict.
        4. Si se crea correctamente, devuelve solo datos mínimos de
           identificación (no se expone el hash ni campos internos).

    Códigos HTTP:
        201: Usuario creado correctamente.
        409: El correo ya está registrado.
    """
    # Llamada al servicio: devuelve (usuario, error).
    user, err = auth_service.register(
        db, body.email, body.password, body.full_name
    )

    # Conflicto de unicidad del correo.
    if err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=err,
        )

    # Respuesta mínima con los identificadores recién creados.
    return {"id": user.id, "email": user.email}


@router.post("/forgot-password")
def forgot(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """
    Inicia el flujo de recuperación de contraseña.

    Flujo:
        1. Valida el payload (`email`) con `ForgotPasswordRequest`.
        2. Delega a `auth_service.forgot_password`, que genera el token,
           lo persiste hasheado y dispara el envío del correo.
        3. Devuelve siempre un mensaje genérico, exista o no el correo,
           para evitar la enumeración de usuarios.

    Códigos HTTP:
        200: Solicitud procesada (respuesta genérica anti-enumeración).
    """
    auth_service.forgot_password(db, body.email)

    # Mensaje neutro: no confirma si el correo está registrado.
    return {"message": "Si el correo existe, recibirás un enlace"}


@router.post("/reset-password")
def reset(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    """
    Restablece la contraseña usando un token temporal válido.

    Flujo:
        1. Valida el payload (`token`, `new_password`) con
           `ResetPasswordRequest`.
        2. Delega a `auth_service.reset_password`, que verifica que el
           token exista, no haya sido usado y no esté expirado.
        3. Si el token es inválido o expiró → 400 Bad Request.
        4. Si es válido, actualiza el hash de la contraseña y consume el token.

    Códigos HTTP:
        200: Contraseña actualizada correctamente.
        400: Token inválido o expirado.
    """
    ok, err = auth_service.reset_password(
        db, body.token, body.new_password
    )

    # Token inválido, expirado o ya utilizado.
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err,
        )

    return {"message": "Contraseña actualizada"}