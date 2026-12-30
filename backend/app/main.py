# =============================================================================
# backend/app/main.py
# Punto de entrada de la aplicación FastAPI (AI Financial Agent)
# =============================================================================
# Propósito:
#   Instanciar la aplicación web principal, configurar middleware CORS,
#   gestionar el ciclo de vida (lifespan) para inicialización/cierre de BD,
#   y registrar los routers versionados de la API v1.
#
# Módulos registrados:
#   - auth: Autenticación, login, logout, recuperación de contraseña.
#   - users: CRUD de usuarios con control de acceso por roles (RBAC).
#   - uploads: Carga y procesamiento de archivos financieros (Excel/CSV).
#   - ai: Análisis inteligente de conciliación con Google Gemini (BE 1).
# =============================================================================

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

# `engine` verifica la conexión; `Base` contiene el metadata de los modelos;
# `SessionLocal` se usa para abrir una sesión temporal en tareas de startup
# (por ejemplo, el seed del administrador).
from app.core.database import Base, SessionLocal, engine

# Importación del paquete de modelos: garantiza que todos los modelos
# (User, PasswordResetToken, UploadFile, FinancialRecord, AIAnalysis, etc.)
# queden registrados en Base.metadata antes de ejecutar create_all().
import app.models  # noqa: F401

# Servicio de usuarios: contiene la lógica CRUD y el seed del admin.
from app.services.user_service import seed_admin_user

# Routers de la API v1 (cada uno ya define su propio prefix y tags).
# - auth_router: Endpoints de autenticación (login, logout, registro).
# - users_router: Endpoints de gestión de usuarios (CRUD, RBAC).
# - ai_router: Endpoints de análisis de IA con Gemini (BE 1).
from app.api.v1.routes_auth import router as auth_router
from app.api.v1.routes_users import router as users_router
from app.api.v1.routes_ai import router as ai_router


# =============================================================================
# SECCIÓN 1: Ciclo de vida de la aplicación (Lifespan)
# =============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestiona los recursos de la aplicación durante su ciclo de vida.

    Startup:
        - Crea automáticamente las tablas definidas en los modelos SQLAlchemy
          que aún no existan en la base de datos (incluye ai_analyses).
        - Ejecuta el seed del usuario Administrador financiero inicial
          (`seed_admin_user`), creándolo/actualizándolo a partir de las
          variables ADMIN_* del `.env`.
        - Verifica la conectividad con PostgreSQL ejecutando un `SELECT 1`.
          Si falla, se registra el error sin detener el arranque para no
          impedir el diagnóstico vía `/health`.
    Shutdown:
        - Libera el pool de conexiones de SQLAlchemy con `engine.dispose()`
          para cerrar limpiamente las conexiones a la base de datos.
    """
    # --- Startup ---
    try:
        # 1) Crea automáticamente todas las tablas definidas en los modelos
        #    si aún no existen (incluye users, password_reset_tokens,
        #    ai_analyses, etc.).
        #    Nota: create_all NO altera columnas existentes ni borra datos;
        #    solo crea tablas faltantes. Para cambios de columnas se usa Alembic.
        Base.metadata.create_all(bind=engine)
        print("[startup] Tablas verificadas/creadas automáticamente.")

        # 2) Seed del administrador financiero inicial.
        #    Se abre una sesión dedicada, se ejecuta el seed y se cierra
        #    siempre en `finally` para no dejar conexiones colgadas.
        db = SessionLocal()
        try:
            seed_admin_user(db)
        finally:
            db.close()

        # 3) Verificación de conectividad con PostgreSQL.
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("[startup] Conexión a PostgreSQL verificada correctamente.")
    except Exception as exc:
        # No se aborta el arranque: /health reportará estado "degraded".
        print(f"[startup] Advertencia: no se pudo verificar PostgreSQL: {exc}")

    # Cede el control a la aplicación mientras está en ejecución.
    yield

    # --- Shutdown ---
    engine.dispose()
    print("[shutdown] Pool de conexiones de SQLAlchemy liberado.")


# =============================================================================
# SECCIÓN 2: Instancia única de la aplicación FastAPI
# =============================================================================
# `debug=True` habilita:
#   - Tracebacks detallados en las respuestas HTTP 500 (útil en desarrollo).
#   - Recarga automática de módulos (cuando se usa junto con --reload).
# ⚠️ IMPORTANTE: En producción DEBE cambiarse a `debug=False` por seguridad.
app = FastAPI(
    title="AI Financial Agent API",
    description="API para conciliación inteligente de pagos",
    version="1.0.0",
    lifespan=lifespan,
    debug=True,
)


# =============================================================================
# SECCIÓN 3: Middleware de CORS (puente con el frontend)
# =============================================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # Next.js dev
        "http://localhost:5173",   # Vite / React dev
        "http://localhost:8080",   # Alternativa común
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# SECCIÓN 4: Registro de routers de la API v1
# =============================================================================
# Cada router ya incluye su prefijo (`/api/v1/auth`, `/api/v1/users`,
# `/api/v1/ai`) y tags. No se pasa `prefix` aquí para evitar rutas duplicadas.
#
# Orden de registro:
#   1. auth: Endpoints públicos de autenticación (login, registro).
#   2. users: Endpoints protegidos de gestión de usuarios (RBAC).
#   3. ai: Endpoints protegidos de análisis de IA con Gemini (BE 1).
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(ai_router)  # 🆕 Módulo de Análisis de IA (BE 1)


# =============================================================================
# SECCIÓN 5: Endpoints base de diagnóstico
# =============================================================================

@app.get("/")
def read_root():
    """Endpoint raíz para verificar que la API está en ejecución."""
    return {"message": "AI Financial Agent API is running"}


@app.get("/health")
def health_check():
    """
    Health check con validación de base de datos.

    Ejecuta un `SELECT 1` contra PostgreSQL para confirmar que el engine,
    el pool de conexiones y las credenciales del `.env` funcionan de punta
    a punta.

    Respuestas:
        200 con status "ok" y database "connected" si todo funciona.
        200 con status "degraded" y database "error" si falla la BD
        (útil para diagnóstico sin tumbar el servicio).
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "degraded", "database": "error", "detail": str(e)}