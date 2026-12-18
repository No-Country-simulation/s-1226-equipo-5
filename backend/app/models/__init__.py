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
# =============================================================================

# -----------------------------------------------------------------------------
# Importación de Entidades (Modelos ORM) y Objetos de Valor (Enumeraciones)
# -----------------------------------------------------------------------------

# Módulo de Usuarios y Control de Acceso (RBAC):
# - User: Entidad principal para autenticación, autorización y perfilado.
# - RoleType: Enumeración de roles disponibles en el sistema.
from app.models.user import User, RoleType

# Módulo de Seguridad:
# - PasswordResetToken: Tokens temporales de un solo uso para recuperación de
#   contraseña. Registrado aquí para que SQLAlchemy incluya la tabla
#   'password_reset_tokens' en Base.metadata.
from app.models.password_reset import PasswordResetToken

# Módulo de Ingesta de Datos y Transacciones Financieras:
# - Base: Instancia declarativa de SQLAlchemy (declarative_base). Se exporta
#   para que Alembic (alembic/env.py) y otros módulos accedan al metadata
#   centralizado sin crear bases paralelas.
# - UploadFile: Alias de UploadBatch (metadatos del lote/archivo cargado).
# - FinancialRecord: Registro individual de transacción financiera extraída.
from app.models.upload import Base, UploadFile, FinancialRecord

# -----------------------------------------------------------------------------
# Módulos Pendientes de Implementación (comentados intencionalmente)
# -----------------------------------------------------------------------------
# Los siguientes dominios aún NO existen como archivos en app/models/.
# Al crearlos, descomentar sus importaciones para registrarlos en metadata:
#
# from app.models.reconciliation import (
#     ReconciliationBatch, ReconciliationResult, ReconciliationDetail,
#     ReconciliationStatus, MatchType
# )
# from app.models.ai_analysis import AIAnalysis, PriorityLevel
# from app.models.audit import AuditLog, HumanDecision, AuditAction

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

    # --- Dominio: Usuarios y Seguridad ---
    "User", "RoleType", "PasswordResetToken",

    # --- Dominio: Ingesta y Transacciones Financieras ---
    "UploadFile", "FinancialRecord",
]