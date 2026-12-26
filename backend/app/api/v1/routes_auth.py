# backend/app/api/v1/routes_auth.py
"""
Router de autenticación (API v1).

Expone los endpoints HTTP del flujo de identidad:
- POST /api/v1/auth/login (RF-01: Inicio de sesión).
- POST /api/v1/auth/register (Registro de usuarios).
- POST /api/v1/auth/forgot-password (Solicitud de recuperación de contraseña).
- POST /api/v1/auth/reset-password (Restablecimiento de contraseña con token).
- POST /api/v1/auth/logout (RF-02: Cierre de sesión con revocación de token JWT).

Responsabilidades de esta capa:
- Validar el payload de entrada mediante esquemas Pydantic.
- Inyectar la sesión de base de datos con `Depends(get_db)`.
- Delegar la lógica de negocio a `auth_service`.
- Traducir errores de negocio a respuestas HTTP coherentes.

No contiene lógica de negocio ni acceso directo al ORM.

Arquitectura de seguridad:
- Login (RF-01): valida credenciales y emite JWT con claim `jti` único.
- Logout (RF-02): revoca el token JWT registrándolo en la blacklist de
  `revoked_tokens`. El token no podrá usarse nuevamente hasta su expiración.
- Recuperación de contraseña: tokens temporales de un solo uso con hash SHA-256.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import decode_access_token
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services import auth_service

# =============================================================================
# Router agrupado por dominio "auth"
# =============================================================================
# - `prefix`: se antepone a todas las rutas del router (`/api/v1/auth`).
# - `tags`: agrupa los endpoints en la documentación OpenAPI/Swagger bajo
#   la categoría "auth" para facilitar la navegación en la UI interactiva.
# =============================================================================
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


# =============================================================================
# RF-01: Inicio de sesión (Login)
# =============================================================================

@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Iniciar sesión",
    description=(
        "Autentica a un usuario mediante email y contraseña, retornando un "
        "token JWT de acceso y datos públicos del usuario.\n\n"
        "El token debe enviarse en el header `Authorization: Bearer <token>` "
        "en peticiones posteriores a endpoints protegidos."
    ),
    responses={
        200: {"description": "Login exitoso. Token JWT y datos del usuario."},
        401: {"description": "Credenciales inválidas o cuenta desactivada."},
    },
)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """
    Autentica a un usuario y devuelve un JWT de acceso.

    Flujo:
        1. Valida el payload (`email`, `password`) con `LoginRequest`.
        2. Delega la verificación a `auth_service.login`.
        3. Si las credenciales fallan o la cuenta está desactivada → 401.
        4. Si es exitoso, devuelve `LoginResponse` con `access_token`,
           `token_type` y los datos públicos del usuario.

    Args:
        body: Payload de entrada con email y contraseña (validado por Pydantic).
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        LoginResponse con token JWT y datos públicos del usuario.

    Raises:
        HTTPException 401: Si las credenciales son inválidas o la cuenta
                           está desactivada.

    Nota de seguridad:
        - El mensaje de error es genérico ("Credenciales incorrectas") para
          evitar enumeración de usuarios (anti-enumeration attack).
        - El token incluye un claim `jti` (JWT ID único) para permitir
          revocación posterior (RF-02: cierre de sesión).
    """
    # Llamada al servicio: devuelve (resultado, error).
    # El servicio valida credenciales, verifica estado activo y emite el JWT.
    result, err = auth_service.login(db, body.email, body.password)

    # Traducción del error de negocio a respuesta HTTP 401.
    if err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=err,
            headers={"WWW-Authenticate": "Bearer"},
        )

    return result


# =============================================================================
# Registro de usuarios
# =============================================================================

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nuevo usuario",
    description=(
        "Crea un nuevo usuario en el sistema con rol por defecto "
        "('Analista de operaciones').\n\n"
        "La contraseña se hashea con bcrypt antes de persistirla."
    ),
    responses={
        201: {"description": "Usuario creado correctamente."},
        409: {"description": "El correo ya está registrado."},
    },
)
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

    Args:
        body: Payload de entrada con email, contraseña y nombre completo.
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Diccionario con `id` y `email` del usuario recién creado.

    Raises:
        HTTPException 409: Si el correo ya está registrado.

    Nota de seguridad:
        - El rol por defecto es "Analista de operaciones" (principio de
          menor privilegio). Un administrador debe escalarlo explícitamente.
        - La contraseña NUNCA se almacena en texto plano (hash bcrypt).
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
    # No se expone el hash de contraseña ni campos internos.
    return {"id": user.id, "email": user.email}


# =============================================================================
# Recuperación de contraseña (Forgot Password)
# =============================================================================

@router.post(
    "/forgot-password",
    status_code=status.HTTP_200_OK,
    summary="Solicitar recuperación de contraseña",
    description=(
        "Inicia el flujo de recuperación de contraseña enviando un token "
        "temporal al correo del usuario.\n\n"
        "Por seguridad, la respuesta es genérica para no revelar si el "
        "correo está registrado (anti-enumeration)."
    ),
    responses={
        200: {"description": "Solicitud procesada (respuesta genérica)."},
    },
)
def forgot(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """
    Inicia el flujo de recuperación de contraseña.

    Flujo:
        1. Valida el payload (`email`) con `ForgotPasswordRequest`.
        2. Delega a `auth_service.forgot_password`, que genera el token,
           lo persiste hasheado y dispara el envío del correo.
        3. Devuelve siempre un mensaje genérico, exista o no el correo,
           para evitar la enumeración de usuarios.

    Args:
        body: Payload de entrada con el email del usuario.
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Mensaje genérico de confirmación.

    Nota de seguridad:
        - El mensaje es neutro: no confirma si el correo está registrado.
        - El token es de un solo uso y expira en 1 hora.
        - Solo se persiste el hash SHA-256 del token (no el token original).
    """
    # El servicio genera el token, lo hashea y envía el correo.
    # Si el email no existe, retorna silenciosamente (anti-enumeration).
    auth_service.forgot_password(db, body.email)

    # Mensaje neutro: no confirma si el correo está registrado.
    # Esta es una práctica de seguridad estándar para evitar que atacantes
    # enumeren usuarios registrados.
    return {"message": "Si el correo existe, recibirás un enlace"}


# =============================================================================
# Restablecimiento de contraseña (Reset Password)
# =============================================================================

@router.post(
    "/reset-password",
    status_code=status.HTTP_200_OK,
    summary="Restablecer contraseña con token",
    description=(
        "Completa el restablecimiento de contraseña usando un token temporal "
        "válido recibido por correo.\n\n"
        "El token es de un solo uso y expira en 1 hora."
    ),
    responses={
        200: {"description": "Contraseña actualizada correctamente."},
        400: {"description": "Token inválido, expirado o ya utilizado."},
    },
)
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

    Args:
        body: Payload de entrada con token temporal y nueva contraseña.
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Mensaje de confirmación de actualización.

    Raises:
        HTTPException 400: Si el token es inválido, expirado o ya fue usado.

    Nota de seguridad:
        - El token es de un solo uso (`used = True` tras consumirse).
        - La nueva contraseña se hashea con bcrypt antes de persistirla.
        - No se invalidan otros tokens activos del usuario (cada token
          tiene su propio `jti` independiente).
    """
    # Llamada al servicio: devuelve (éxito, error).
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


# =============================================================================
# RF-02: Cierre de sesión (Logout con revocación de token JWT)
# =============================================================================

@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Cerrar sesión activa",
    description=(
        "Invalida el token JWT actual, registrándolo en la blacklist de "
        "revocación. El token no podrá usarse para acceder a recursos "
        "protegidos hasta que expire naturalmente.\n\n"
        "Requiere autenticación válida (Bearer token en header)."
    ),
    responses={
        200: {"description": "Sesión cerrada exitosamente."},
        401: {"description": "Token inválido, expirado o ya revocado."},
    },
)
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """
    Cierra la sesión activa del usuario autenticado.

    Este endpoint implementa el cierre de sesión real (RF-02) al:
        1. Extraer el token JWT del header Authorization.
        2. Decodificar el token para obtener el `jti` (JWT ID) y `exp`.
        3. Registrar el `jti` en la tabla `revoked_tokens`.
        4. Retornar confirmación con marca de tiempo UTC.

    Args:
        request: Objeto Request de FastAPI (para acceder al header raw).
        current_user: Usuario autenticado (inyectado por get_current_user).
        db: Sesión de base de datos inyectada por get_db.

    Returns:
        LogoutResponse con mensaje de confirmación y marca de tiempo UTC.

    Raises:
        HTTPException 401: Si el token es inválido, expirado o malformado.
        HTTPException 500: Si falla la persistencia de la revocación.

    Nota de seguridad:
        - El token se revoca inmediatamente y no podrá usarse nuevamente.
        - Otros tokens activos del mismo usuario NO se ven afectados
          (cada token tiene su propio `jti` único).
        - La limpieza de tokens expirados se ejecuta automáticamente
          durante la revocación para mantener la tabla optimizada.

    Ejemplo de uso en cliente:
        ```javascript
        fetch('/api/v1/auth/logout', {
            method: 'POST',
            headers: {
                'Authorization': 'Bearer <token>',
                'Content-Type': 'application/json'
            }
        })
        .then(res => res.json())
        .then(data => {
            console.log(data.message); // "Sesión cerrada exitosamente."
            // Descartar token localmente
            localStorage.removeItem('access_token');
        });
        ```
    """
    # 1. Extraer el token raw del header Authorization.
    #    El formato esperado es: "Authorization: Bearer <token>"
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header Authorization malformado. Debe ser 'Bearer <token>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth_header.split(" ", 1)[1]

    # 2. Decodificar el token para obtener jti y exp.
    #    decode_access_token lanza JWTError si el token es inválido.
    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        exp_timestamp = payload.get("exp")

        if not jti or not exp_timestamp:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token malformado: falta claim 'jti' o 'exp'.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Convertir timestamp Unix a datetime UTC.
        expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Registrar el token en la blacklist de revocación.
    #    revoke_token también limpia tokens expirados automáticamente.
    try:
        revoked_token = auth_service.revoke_token(
            db=db,
            jti=jti,
            user_id=current_user.id,
            expires_at=expires_at,
        )
    except Exception as e:
        # Si falla la persistencia, retornar error 500.
        # Esto no debería ocurrir en condiciones normales.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al revocar token: {str(e)}",
        )

    # 4. Retornar confirmación con marca de tiempo UTC.
    return LogoutResponse(
        message="Sesión cerrada exitosamente.",
        revoked_at=revoked_token.revoked_at,
    )