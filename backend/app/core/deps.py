# backend/app/core/deps.py
"""
Dependencias reutilizables de FastAPI para autenticación y autorización.

Este módulo define:
- `get_current_user`: extrae y valida el JWT del header Authorization,
  carga el usuario desde la base de datos y verifica que esté activo.
- `require_role`: fábrica de dependencias que restringe el acceso a
  usuarios cuyo rol esté dentro de los permitidos.

Se inyectan vía `Depends(...)` en los endpoints protegidos.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User

# ---------------------------------------------------------------------------
# Esquema de seguridad HTTP Bearer.
# - Lee automáticamente el header `Authorization: Bearer <token>`.
# - Se registra en OpenAPI para que Swagger muestre el botón "Authorize".
# - Si el header falta o está mal formado, FastAPI responde 403 antes de
#   llegar al endpoint.
# ---------------------------------------------------------------------------
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    Resuelve el usuario autenticado a partir del token JWT de la petición.

    Flujo:
        1. `HTTPBearer` extrae el token del header `Authorization`.
        2. Se decodifica y valida con `decode_token` (firma y expiración).
        3. Si el token es inválido o expiró → 401.
        4. Se busca el usuario por `id` (claim "sub") en la base de datos.
        5. Si no existe o está inactivo → 401.

    Devuelve la instancia `User` para que los endpoints y otras dependencias
    (como `require_role`) puedan usarla directamente.

    Nota: el claim "sub" se castea a `int` porque el modelo usa ID numérico;
    si el token trae un "sub" no convertible, la petición fallará con error
    de validación, lo cual es aceptable al ser un token previamente firmado.
    """
    # 1) Decodificación y validación del JWT.
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado"
        )

    # 2) Recuperación del usuario dueño del token.
    user = db.query(User).filter(User.id == int(payload["sub"])).first()

    # 3) Verificación de existencia y estado activo de la cuenta.
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario inactivo o no encontrado"
        )

    return user


def require_role(*roles: str):
    """
    Fábrica de dependencias para restringir endpoints a ciertos roles.

    Uso típico en un endpoint:
        @router.get(
            "/admin",
            dependencies=[Depends(require_role("admin"))]
        )
        def panel_admin():
            ...

    O inyectando el usuario resultante:
        def panel(user: User = Depends(require_role("admin", "editor"))):
            ...

    Comportamiento:
        - Primero autentica al usuario con `get_current_user` (401 si falla).
        - Luego comprueba que `user.role` esté dentro de `roles` permitidos.
        - Si no coincide → 403 "Permisos insuficientes".

    Al ser una fábrica, cada endpoint recibe un `checker` cerrado con su
    propio conjunto de roles sin duplicar lógica.
    """
    def checker(user: User = Depends(get_current_user)):
        # Verificación de autorización basada en rol.
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permisos insuficientes"
            )
        return user

    return checker