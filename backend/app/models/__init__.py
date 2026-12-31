# =============================================================================
# backend/app/models/__init__.py
# Registro Centralizado de Modelos (Barrel File / Facade Pattern)
# =============================================================================
# Propósito:
#   Actuar como punto de entrada unificado (facade) para todos los modelos ORM
#   y objetos de valor del sistema. Centraliza las importaciones que consumen
#   los routers, servicios, repositorios y el entorno de Alembic.
#
# Beneficios arquitectónicos:
#   1. Simplifica los imports en capas superiores (from app.models import User).
#   2. Garantiza el registro de todos los modelos en Base.metadata antes de que
#      Alembic o SQLAlchemy ejecuten migraciones o creación de tablas.
#   3. Previene importaciones circulares al concentrar las dependencias.
#   4. Expone explícitamente `Base` para que `alembic/env.py` pueda acceder al
#      metadata central sin duplicar instancias de `declarative_base()`.
#
# Nota crítica:
#   Si un modelo NO se importa aquí, `Base.metadata.create_all()` NO lo creará
#   en la base de datos al iniciar la aplicación.
#
# ORDEN DE IMPORTACIÓN (CRÍTICO PARA RESOLVER FOREIGN KEYS):
#   SQLAlchemy resuelve las ForeignKey declaradas como string (ej:
#   ForeignKey("reconciliation_results.id")) consultando Base.metadata.
#   Si el modelo referenciado NO ha sido importado aún, su tabla no está
#   registrada en el metadata y SQLAlchemy lanza:
#     "NoReferencedTableError: could not find table 'reconciliation_results'"
#
#   Orden correcto:
#   1. Base (infraestructura ORM)
#   2. Modelos de dominio sin dependencias entre sí (User, UploadFile, etc.)
#   3. Modelos de conciliación (reconciliation_results, reconciliation_batches)
#   4. Modelos que referencian a los anteriores (AIAnalysis → reconciliation_results)
#
# Contexto RBAC (RF-03):
#   - `RoleType` es la fuente única de verdad para los roles del sistema.
#   - Se almacena en PostgreSQL como VARCHAR con valores legibles:
#     * "Administrador financiero"
#     * "Analista de operaciones"
#   - El módulo `app.core.roles` reexporta `RoleType` y expone constantes
#     (ROLE_ADMIN, ROLE_ANALYST) para usar en guards y routers.
#   - Nunca definir un Enum paralelo; siempre usar este para evitar
#     divergencia con la base de datos.
#
# Contexto BE 1 (Integración con Gemini):
#   - `AIAnalysis` se registra aquí para que SQLAlchemy incluya la tabla
#     `ai_analyses` en Base.metadata.
#   - Esto permite que `Base.metadata.create_all()` la cree automáticamente
#     si no existe (mecanismo de respaldo del lifespan).
#   - También permite que Alembic detecte cambios futuros en el modelo.
#   - CRÍTICO: AIAnalysis tiene ForeignKey a reconciliation_results.id,
#     por lo que los modelos de conciliación deben importarse PRIMERO.
#
# Contexto BE 2 (Conciliación Financiera):
#   - Los modelos de conciliación (ReconciliationBatch, ReconciliationResult,
#     ReconciliationDetail) se registran aquí para resolver las ForeignKey
#     de AIAnalysis.reconciliation_result_id.
#   - Sin estos imports, SQLAlchemy lanza:
#     "could not find table 'reconciliation_results'"
# =============================================================================

# -----------------------------------------------------------------------------
# Importación de Entidades (Modelos ORM) y Objetos de Valor (Enumeraciones)
# -----------------------------------------------------------------------------

# Módulo de Usuarios y Control de Acceso (RBAC - RF-03):
# - User: Entidad principal para autenticación, autorización y perfilado.
# - RoleType: Enumeración de roles oficiales del sistema (fuente única de verdad).
#   Valores almacenados en BD: "Administrador financiero", "Analista de operaciones".
#   Usado por `app.core.roles` para guards y por `user_service` para asignación.
from app.models.user import User, RoleType

# Módulo de Seguridad:
# - PasswordResetToken: Tokens temporales de un solo uso para recuperación de
#   contraseña. Registrado aquí para que SQLAlchemy incluya la tabla
#   'password_reset_tokens' en Base.metadata.
from app.models.password_reset import PasswordResetToken

# Módulo de Revocación de Tokens (RF-02: Cierre de sesión):
# - RevokedToken: Blacklist de tokens JWT invalidados antes de su expiración.
#   Permite implementar el cierre de sesión real al registrar el `jti` (JWT ID)
#   de cada token revocado. Verificado en `get_current_user` para rechazar
#   tokens invalidados por logout.
from app.models.revoked_token import RevokedToken

# Módulo de Ingesta de Datos y Transacciones Financieras:
# - Base: Instancia declarativa de SQLAlchemy (declarative_base). Se exporta
#   para que Alembic (alembic/env.py) y otros módulos accedan al metadata
#   centralizado sin crear bases paralelas.
# - UploadFile: Alias de UploadBatch (metadatos del lote/archivo cargado).
# - FinancialRecord: Registro individual de transacción financiera extraída.
from app.models.upload import Base, UploadFile, FinancialRecord

# =============================================================================
# CRÍTICO: Modelos de Conciliación Financiera (BE 2) - DEBEN IR ANTES que AIAnalysis
# =============================================================================
# Estos imports son OBLIGATORIOS antes de AIAnalysis porque:
# - AIAnalysis tiene ForeignKey a ReconciliationResult.id
# - SQLAlchemy necesita que reconciliation_results esté en Base.metadata
#   ANTES de construir la FK de AIAnalysis
#
# Si se importan después, SQLAlchemy lanza:
#   "NoReferencedTableError: Foreign key associated with column
#    'ai_analyses.reconciliation_result_id' could not find table
#    'reconciliation_results' with which to generate a foreign key"
# =============================================================================
from app.models.reconciliation import (
    ReconciliationBatch,
    ReconciliationResult,
    ReconciliationDetail,
    ReconciliationStatus,
    MatchType,
)

# =============================================================================
# Módulo de Análisis de IA (BE 1 - Integración con Gemini)
# =============================================================================
# IMPORTANTE: Se importa DESPUÉS de reconciliation para que la FK se resuelva.
# - AIAnalysis: Persiste el análisis generado por Gemini sobre un resultado
#   de conciliación. Incluye explicación, recomendación, prioridad, respuesta
#   cruda del modelo (auditoría), modelo utilizado y tokens consumidos.
# - reconciliation_result_id: ForeignKey a reconciliation_results.id
#   (requiere que ReconciliationResult esté registrado en Base.metadata)
# =============================================================================
from app.models.ai_analysis import AIAnalysis

# -----------------------------------------------------------------------------
# Definición de la API Pública del Módulo
# -----------------------------------------------------------------------------
# __all__ define explícitamente los símbolos exportados con 'from app.models import *'.
# Buenas prácticas:
#   - Evita contaminación del namespace.
#   - Documenta la interfaz pública del paquete.
#   - Facilita autocompletado y análisis estático en IDEs.
__all__ = [
    # --- Infraestructura ORM ---
    "Base",

    # --- Dominio: Usuarios y Seguridad (RF-01, RF-02, RF-03) ---
    "User", "RoleType", "PasswordResetToken",

    # --- Dominio: Revocación de Tokens (RF-02) ---
    "RevokedToken",

    # --- Dominio: Ingesta y Transacciones Financieras ---
    "UploadFile", "FinancialRecord",

    # --- Dominio: Conciliación Financiera (BE 2) ---
    "ReconciliationBatch",
    "ReconciliationResult",
    "ReconciliationDetail",
    "ReconciliationStatus",
    "MatchType",

    # --- Dominio: Análisis de IA (BE 1 - Integración con Gemini) ---
    "AIAnalysis",
]