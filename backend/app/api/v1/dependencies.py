# =============================================================================
# backend/app/api/v1/dependencies.py
# Composición de dependencias de autenticación y autorización (RF-03)
# =============================================================================
# Propósito:
#   Fachada de guards reutilizables para los routers de la API v1. Centraliza
#   instancias ya construidas de `require_role` (admin_only, analyst_only,
#   any_authenticated_user) y dependencias compuestas que devuelven el usuario.
#
# Beneficios:
#   - Los routers importan desde un solo lugar:
#       from app.api.v1.dependencies import admin_only, get_current_user
#   - Evita repetir `require_role(ROLE_ADMIN)` en cada endpoint (DRY).
#   - Documenta el contrato de acceso de cada guard.
# =============================================================================

from fastapi import Depends

# Reexportamos la dependencia base de autenticación (RF-01/RF-02).
from app.core.deps import get_current_user, require_role
# Catálogo oficial de roles (RF-03).
from app.core.roles import ROLE_ADMIN, ROLE_ANALYST
from app.models.user import User

# -----------------------------------------------------------------------------
# Guards predefinidos (instancias listas para `Depends(...)`)
# -----------------------------------------------------------------------------
# Acceso exclusivo a Administrador financiero (rutas administrativas, RF-04).
admin_only = require_role(ROLE_ADMIN)

# Acceso exclusivo a Analista de operaciones.
analyst_only = require_role(ROLE_ANALYST)

# Cualquier usuario autenticado y activo (ambos roles).
any_authenticated_user = require_role(ROLE_ADMIN, ROLE_ANALYST)


# -----------------------------------------------------------------------------
# Dependencias compuestas (autenticación + autorización + retorno del usuario)
# -----------------------------------------------------------------------------
def get_current_admin(user: User = Depends(admin_only)) -> User:
    """
    Retorna el usuario actual SI es Administrador financiero.

    Uso:
        @router.get("/admin/stats")
        def stats(admin: User = Depends(get_current_admin)): ...
    """
    return user


def get_current_analyst(user: User = Depends(analyst_only)) -> User:
    """
    Retorna el usuario actual SI es Analista de operaciones.
    """
    return user


__all__ = [
    "get_current_user",
    "require_role",
    "admin_only",
    "analyst_only",
    "any_authenticated_user",
    "get_current_admin",
    "get_current_analyst",
]