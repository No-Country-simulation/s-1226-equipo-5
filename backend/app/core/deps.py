# =============================================================================
# backend/app/core/deps.py
# Dependencias reutilizables de FastAPI para autenticación y autorización (RBAC)
# =============================================================================
# Propósito:
#   Proveer dependencias inyectables vía `Depends(...)` que validan:
#   1. Autenticación: token JWT válido, no revocado, usuario activo (RF-01/RF-02).
#   2. Autorización: rol del usuario coincide con los permitidos (RF-03).
#
# Responsabilidades:
#   - `get_current_user`: extrae y valida el JWT, verifica blacklist de
#     tokens revocados (RF-02), carga el usuario desde PostgreSQL y
#     valida que esté activo.
#   - `require_role`: fábrica de dependencias que restringe el acceso a
#     usuarios cuyo rol esté dentro de los permitidos. Consulta el rol
#     VIGENTE en PostgreSQL (no solo el claim del token) para detectar
#     cambios inmediatos de rol o desactivaciones.
#
# Arquitectura de seguridad (RF-01, RF-02, RF-03):
#   - 401 Unauthorized: token inválido/expirado/revocado, o usuario inactivo.
#   - 403 Forbidden: usuario autenticado pero sin el rol requerido.
#   - Principio de menor privilegio: por defecto se deniega el acceso.
#   - No se expone información sensible (password_hash, detalles internos).
#
# Flujo de validación en `get_current_user`:
#   1. Extraer token del header `Authorization: Bearer <token>`.
#   2. Decodificar JWT y validar firma + expiración.
#   3. Verificar que el `jti` NO esté en la blacklist de revocación.
#   4. Cargar usuario desde PostgreSQL por el claim `sub`.
#   5. Verificar que la cuenta esté activa (`is_active=True`).
#   6. Retornar instancia `User` para el endpoint.
#
# Flujo de validación en `require_role`:
#   1. Invocar `get_current_user` (autenticación).
#   2. Consultar el rol VIGENTE en PostgreSQL (no el claim del token).
#   3. Normalizar roles (Enum o str) y comparar contra los permitidos.
#   4. Retornar 403 si no coincide.
# =============================================================================

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.services.auth_service import is_token_revoked
# Importación de la función de normalización de roles (RF-03).
# Permite comparar roles independientemente de si son Enum o string.
from app.core.roles import normalize_role

# =============================================================================
# Esquema de seguridad HTTP Bearer
# =============================================================================
# - Lee automáticamente el header `Authorization: Bearer <token>`.
# - Se registra en OpenAPI para que Swagger muestre el botón "Authorize".
# - Si el header falta o está mal formado, FastAPI responde 403 antes de
#   llegar al endpoint.
# - Este esquema es reutilizado por todas las dependencias de autenticación.
# =============================================================================
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """
    Resuelve el usuario autenticado a partir del token JWT de la petición.

    Flujo de validación:
        1. `HTTPBearer` extrae el token del header `Authorization`.
        2. Se decodifica y valida con `decode_token` (firma y expiración).
        3. Se extrae el claim `jti` (JWT ID único) del payload.
        4. Se verifica que el `jti` NO esté en la blacklist de revocación
           (RF-02: cierre de sesión). Si está revocado → 401.
        5. Se busca el usuario por `id` (claim "sub") en la base de datos.
        6. Si no existe o está inactivo → 401.

    Args:
        credentials: Credenciales HTTP Bearer extraídas automáticamente del
                     header `Authorization` por el esquema `security`.
        db: Sesión de base de datos inyectada por `get_db`.

    Returns:
        Instancia `User` correspondiente al token válido y no revocado.

    Raises:
        HTTPException 401: Si el token es inválido, expirado, revocado,
                           o el usuario no existe/no está activo.

    Nota de seguridad:
        - El claim "sub" se castea a `int` porque el modelo User usa ID
          numérico. Si el token trae un "sub" no convertible, la petición
          fallará con error de validación (aceptable al ser token firmado).
        - La verificación de revocación es O(1) gracias al índice UNIQUE
          en `jti` de la tabla `revoked_tokens`.
        - Tokens revocados por logout son rechazados inmediatamente,
          incluso si no han expirado naturalmente.

    Ejemplo de uso en endpoint:
        @router.get("/me")
        def get_me(user: User = Depends(get_current_user)):
            return user
    """
    # 1) Decodificación y validación del JWT (firma + expiración).
    #    `decode_token` retorna None si el token es inválido o expirado.
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 2) Extracción del claim `jti` (JWT ID único) para verificar revocación.
    #    Este claim fue generado por `create_access_token` con uuid4.
    jti = payload.get("jti")
    if not jti:
        # Token sin `jti` es malformado (no cumple con el esquema de revocación).
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token malformado: falta claim 'jti'",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3) Verificación de revocación (RF-02: cierre de sesión).
    #    Si el token está en la blacklist de `revoked_tokens`, fue invalidado
    #    por un logout anterior y debe ser rechazado inmediatamente.
    if is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token revocado: la sesión fue cerrada",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 4) Recuperación del usuario dueño del token.
    #    El claim "sub" contiene el ID del usuario como string (estándar JWT).
    #    Se castea a int porque el modelo User usa ID numérico.
    try:
        user_id = int(payload["sub"])
    except (ValueError, KeyError):
        # Si "sub" no es convertible a int o no existe, el token es malformado.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token malformado: claim 'sub' inválido",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()

    # 5) Verificación de existencia y estado activo de la cuenta.
    #    Los usuarios desactivados (soft-disable) no pueden autenticarse
    #    aunque sus credenciales sean correctas y el token sea válido.
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario inactivo o no encontrado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_role(*allowed_roles):
    """
    Fábrica de dependencias que restringe endpoints por rol (RF-03).

    Comportamiento:
        1. Autentica con `get_current_user` → 401 si no hay sesión válida/activa.
        2. Consulta el rol VIGENTE en PostgreSQL (no solo el claim del token),
           para que un cambio de rol o desactivación se refleje de inmediato.
        3. Normaliza roles (Enum o str) y compara contra los permitidos.
        4. Si no coincide → 403 "Permisos insuficientes".

    Acepta tanto miembros del Enum (`RoleType.ADMIN_FINANCIERO`) como strings
    legibles (`"Administrador financiero"`), gracias a `normalize_role`.

    Args:
        *allowed_roles: Roles permitidos (RoleType o str).

    Returns:
        Función `checker` usable como `Depends(...)`.

    Nota de seguridad (RF-03):
        - La verificación de autenticación (401) ocurre antes que la de
          autorización (403), siguiendo el principio de "fail fast".
        - Se consulta el rol en PostgreSQL (no en el token) para detectar
          cambios inmediatos de rol o desactivaciones. Esto evita que un
          usuario mantenga privilegios elevados si su rol fue degradado
          en la BD pero su token aún es válido.
        - Los roles deben coincidir exactamente con los valores del Enum
          `RoleType` o con los strings almacenados en la BD.

    Ejemplo de uso con múltiples roles:
        @router.get("/reports")
        def reports(user: User = Depends(require_role("ADMIN_FINANCIERO", "ANALISTA_OPERACIONES"))):
            ...
    """
    # Normalizamos los roles permitidos a strings canónicos una sola vez.
    # Esto evita repetir la normalización en cada petición.
    allowed = {normalize_role(r) for r in allowed_roles}

    def checker(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        """
        Dependencia interna que verifica el rol del usuario autenticado.

        Args:
            user: Usuario autenticado (inyectado por `get_current_user`).
            db: Sesión de base de datos para consultar el rol vigente.

        Returns:
            La misma instancia `User` si el rol está permitido.

        Raises:
            HTTPException 403: Si el rol del usuario no está en la lista
                               de roles permitidos.
        """
        # Revalidación en BD: rol vigente + estado activo (RF-03).
        # Evita que un token aún válido conserve privilegios ya retirados.
        fresh = db.query(User).filter(User.id == user.id).first()
        if not fresh or not fresh.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Usuario inactivo o no encontrado",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Normalizar el rol a string para comparación.
        # Si es Enum (RoleType), usa `.value`; si ya es str, lo deja tal cual.
        if normalize_role(fresh.role) not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permisos insuficientes",
            )

        return fresh

    return checker