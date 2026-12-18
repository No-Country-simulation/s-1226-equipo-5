# =============================================================================
# backend/app/models/__init__.py
# Registro Centralizado de Modelos (Barrel File / Facade Pattern)
# =============================================================================
# Propósito:
# Este archivo actúa como un punto de entrada unificado (facade) para todos
# los modelos de dominio y enumeraciones del sistema.
#
# Beneficios arquitectónicos:
# 1. Simplifica los imports en capas superiores (Routers, Services, Alembic).
#    En lugar de: from app.models.user import User
#    Se usa:      from app.models import User
# 2. Garantiza que todos los modelos se registren en el metadata de SQLAlchemy
#    antes de que Alembic o el motor de la base de datos intenten crear las tablas
#    (por ejemplo, mediante Base.metadata.create_all(bind=engine)).
# 3. Previene problemas de importación circular (Circular Imports) al centralizar
#    la carga de dependencias.
# =============================================================================

# -------------------------------------------------------------------------
# Importación de Entidades (Modelos ORM) y Objetos de Valor (Enumeraciones)
# -------------------------------------------------------------------------

# Módulo de Usuarios y Control de Acceso (RBAC)
from app.models.user import User, RoleType

# Módulo de Seguridad: Tokens temporales de recuperación de contraseña
# Se registra aquí para que SQLAlchemy incluya la tabla 'password_reset_tokens'
# en Base.metadata y pueda crearse automáticamente al iniciar la aplicación.
from app.models.password_reset import PasswordResetToken

# Módulo de Ingesta de Datos y Transacciones Financieras
from app.models.upload import (
    FileUpload, FinancialRecord, ExchangeRate,
    FinancialSource, Currency, PaymentStatus, UploadStatus
)

# Módulo de Motor de Conciliación Financiera
from app.models.reconciliation import (
    ReconciliationBatch, ReconciliationResult, ReconciliationDetail,
    ReconciliationStatus, MatchType
)

# Módulo de Inteligencia Artificial y Observabilidad
from app.models.ai_analysis import AIAnalysis, PriorityLevel

# Módulo de Auditoría, Trazabilidad y Flujo Humano (Human-in-the-loop)
from app.models.audit import AuditLog, HumanDecision, AuditAction

# -------------------------------------------------------------------------
# Definición de la API Pública del Módulo
# -------------------------------------------------------------------------

# La variable especial __all__ define explícitamente qué símbolos se exportan
# cuando otro módulo utiliza 'from app.models import *'.
#
# Buenas prácticas aplicadas:
# - Evita la contaminación del espacio de nombres (namespace pollution).
# - Documenta claramente la interfaz pública del paquete 'models'.
# - Facilita el autocompletado y el análisis estático en IDEs como VS Code/IntelliJ.
__all__ = [
    # --- Dominio: Usuarios y Seguridad ---
    "User", "RoleType", "PasswordResetToken",

    # --- Dominio: Ingesta y Transacciones Financieras ---
    "FileUpload", "FinancialRecord", "ExchangeRate",
    "FinancialSource", "Currency", "PaymentStatus", "UploadStatus",

    # --- Dominio: Conciliación Bancaria ---
    "ReconciliationBatch", "ReconciliationResult", "ReconciliationDetail",
    "ReconciliationStatus", "MatchType",

    # --- Dominio: Inteligencia Artificial ---
    "AIAnalysis", "PriorityLevel",

    # --- Dominio: Auditoría y Compliance ---
    "AuditLog", "HumanDecision", "AuditAction",
]