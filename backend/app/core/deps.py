# backend/app/core/deps.py
"""
Dependencias reutilizables de FastAPI para autenticación y autorización.

Este módulo define:
- `get_current_user`: extrae y valida el JWT del header Authorization,
  verifica que no esté revocado (RF-02), carga el usuario desde la base
  de datos y verifica que esté activo.
- `require_role`: fábrica de dependencias que restringe el acceso a
  usuarios cuyo rol esté dentro de los permitidos.

Se inyectan vía `Depends(...)` en los endpoints protegidos.

Arquitectura de seguridad:
    - Autenticación: validación de firma JWT, expiración y revocación.
    - Autorización: verificación de roles mediante `require_role`.
    - Blacklist (RF-02): tokens revocados por logout son rechazados
      inmediatamente, incluso si no han expirado naturalmente.

Flujo de validación en `get_current_user`:
    1. Extraer token del header `Authorization: Bearer <token>`.
    2. Decodificar JWT y validar firma + expiración.
    3. Verificar que el `jti` del token NO esté en la blacklist de revocación.
    4. Cargar usuario desde la base de datos por el claim `sub`.
    5. Verificar que la cuenta esté activa (`is_active=True`).
    6. Retornar instancia `User` para el endpoint.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.services.auth_service import is_token_revoked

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


def require_role(*roles: str):
    """
    Fábrica de dependencias para restringir endpoints a ciertos roles.

    Uso típico en un endpoint:
        @router.get(
            "/admin",
            dependencies=[Depends(require_role("ADMIN_FINANCIERO"))]
        )
        def panel_admin():
            ...

    O inyectando el usuario resultante:
        @router.get("/admin")
        def panel(user: User = Depends(require_role("ADMIN_FINANCIERO"))):
            ...

    Comportamiento:
        - Primero autentica al usuario con `get_current_user` (401 si falla).
        - Luego comprueba que `user.role` esté dentro de `roles` permitidos.
        - Si no coincide → 403 "Permisos insuficientes".

    Args:
        *roles: Uno o más roles permitidos (strings). Ejemplos:
                "ADMIN_FINANCIERO", "ANALISTA_OPERACIONES".

    Returns:
        Función `checker` que actúa como dependencia de FastAPI.

    Nota de diseño:
        - Al ser una fábrica, cada endpoint recibe un `checker` cerrado con
          su propio conjunto de roles sin duplicar lógica.
        - La verificación de autenticación (401) ocurre antes que la de
          autorización (403), siguiendo el principio de "fail fast".
        - Los roles deben coincidir exactamente con los valores del Enum
          `RoleType` o con los strings almacenados en la BD.

    Ejemplo de uso con múltiples roles:
        @router.get("/reports")
        def reports(user: User = Depends(require_role("ADMIN_FINANCIERO", "ANALISTA_OPERACIONES"))):
            ...
    """

    def checker(user: User = Depends(get_current_user)):
        """
        Dependencia interna que verifica el rol del usuario autenticado.

        Args:
            user: Usuario autenticado (inyectado por `get_current_user`).

        Returns:
            La misma instancia `User` si el rol está permitido.

        Raises:
            HTTPException 403: Si el rol del usuario no está en la lista
                               de roles permitidos.
        """
        # Verificación de autorización basada en rol.
        # Se compara `user.role` (string o Enum) contra los roles permitidos.
        # Si es Enum, se convierte a string para la comparación.
        user_role = user.role.value if hasattr(user.role, "value") else str(user.role)

        if user_role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permisos insuficientes",
            )

        return user

    return checker