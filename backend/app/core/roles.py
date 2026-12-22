# =============================================================================
# backend/app/core/roles.py
# Catálogo oficial de roles del sistema (RF-03 — RBAC)
# =============================================================================
# Propósito:
#   Punto único de verdad para los roles oficiales del proyecto. Reexporta el
#   Enum `RoleType` definido en `app.models.user` (evita duplicar la fuente de
#   verdad) y expone constantes/alias legibles para usar en guards y routers.
#
# Requisitos cubiertos (RF-03):
#   - Reconocer y aplicar los dos perfiles oficiales:
#     * Administrador financiero
#     * Analista de operaciones
#   - Principio de menor privilegio: por defecto se asigna el rol de menor
#     jerarquía al crear usuarios.
#
# ⚠️ IMPORTANTE (integridad de datos):
#   Los VALORES del Enum son strings legibles ("Administrador financiero"),
#   que son exactamente lo que se almacena en la columna `role` de la tabla
#   `users`. Cualquier comparación de autorización DEBE usar estos valores (o
#   los miembros del Enum), nunca identificadores tipo "ADMIN_FINANCIERO".
# =============================================================================

# Reutilizamos el Enum ya persistido en el modelo User (fuente única de verdad).
# No definimos un Enum paralelo para evitar divergencia con la BD.
from app.models.user import RoleType

# -----------------------------------------------------------------------------
# Alias legibles para guards y routers (mejoran legibilidad y autocompletado).
# Son los MIEMBROS del Enum; al heredar de `str`, comparan igual que sus .value.
# -----------------------------------------------------------------------------
ROLE_ADMIN: RoleType = RoleType.ADMIN_FINANCIERO        # "Administrador financiero"
ROLE_ANALYST: RoleType = RoleType.ANALISTA_OPERACIONES  # "Analista de operaciones"

# Rol por defecto al crear nuevos usuarios (principio de menor privilegio, RF-03).
DEFAULT_ROLE: RoleType = RoleType.ANALISTA_OPERACIONES

# -----------------------------------------------------------------------------
# Conjuntos de autorización por dominio (facilitan reuso en BE1/BE2/BE3).
# -----------------------------------------------------------------------------
# Rutas administrativas de gestión de usuarios (RF-04) → solo admin.
USER_MANAGEMENT_ROLES: tuple[RoleType, ...] = (ROLE_ADMIN,)

# Operaciones sensibles (aprobar conciliaciones) → solo admin.
RECONCILIATION_APPROVAL_ROLES: tuple[RoleType, ...] = (ROLE_ADMIN,)

# Carga de archivos / consultas → ambos roles.
OPERATIONAL_ROLES: tuple[RoleType, ...] = (ROLE_ADMIN, ROLE_ANALYST)

# -----------------------------------------------------------------------------
# Jerarquía de privilegios (0 = menor). Útil para checks "igual o superior".
# -----------------------------------------------------------------------------
ROLE_HIERARCHY: dict[RoleType, int] = {
    RoleType.ANALISTA_OPERACIONES: 0,
    RoleType.ADMIN_FINANCIERO: 1,
}


def has_minimum_privilege(role: RoleType, minimum: RoleType) -> bool:
    """
    Evalúa si `role` alcanza el nivel de privilegio de `minimum`.

    Args:
        role: Rol del usuario a evaluar.
        minimum: Rol mínimo requerido.

    Returns:
        True si el nivel de `role` >= nivel de `minimum`.
    """
    return ROLE_HIERARCHY.get(role, -1) >= ROLE_HIERARCHY.get(minimum, 0)


def normalize_role(role) -> str:
    """
    Convierte un rol (Enum o string) a su valor canónico en string.

    Necesario para comparar de forma segura el rol almacenado en BD
    contra los roles permitidos de un guard, sin importar si uno es
    Enum y el otro es str.

    Args:
        role: Instancia de RoleType o string.

    Returns:
        El valor string del rol (ej: "Administrador financiero").
    """
    return role.value if hasattr(role, "value") else str(role)