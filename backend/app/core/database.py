# backend/app/core/database.py
"""
Módulo de configuración y gestión de la base de datos.

Este módulo inicializa:
- El motor de base de datos (Engine) usando la URL efectiva de Settings.
- La fábrica de sesiones (SessionLocal) con control explícito de transacciones.
- La clase base declarativa (Base) para los modelos ORM.
- La dependencia `get_db()` para inyectar sesiones por petición en FastAPI.

Responsabilidades:
    1. Crear el Engine (pool de conexiones) a partir de settings.DATABASE_URL.
    2. Exponer `SessionLocal` (usado por servicios, seeds y tareas de arranque).
    3. Exponer `Base` (metadata de todos los modelos para create_all/Alembic).
    4. Proveer `get_db()` como dependencia con cierre garantizado de sesión.
"""

# Componentes de SQLAlchemy:
# - create_engine: construye el Engine (pool + dialecto).
# - sessionmaker: fábrica de sesiones ORM.
# - declarative_base: clase base para los modelos.
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Configuración centralizada (lee .env y expone DATABASE_URL).
from app.core.config import get_settings

# Instancia única de configuración (singleton vía @lru_cache).
settings = get_settings()

# =============================================================================
# 1) ENGINE: punto de entrada de SQLAlchemy y gestor del pool de conexiones
# =============================================================================
# - `settings.DATABASE_URL`: en Docker apunta a `@db:5432`; en local a `localhost`.
# - `echo=False`: no imprime cada consulta SQL en consola (mejor rendimiento
#   y evita exponer datos sensibles en logs de producción).
engine = create_engine(settings.DATABASE_URL, echo=False)

# =============================================================================
# 2) SESSIONLOCAL: fábrica de sesiones ORM
# =============================================================================
# - `autocommit=False`: obliga a hacer `commit()` explícito (evita cambios
#   accidentales).
# - `autoflush=False`: control total sobre cuándo se envían los cambios
#   pendientes a la BD antes de una consulta.
# - `bind=engine`: vincula las sesiones al Engine creado arriba.
#
# Se usa tanto en `get_db()` (por petición HTTP) como en tareas de arranque
# (por ejemplo, `seed_admin_user(db)` en el lifespan de main.py).
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# =============================================================================
# 3) BASE: clase base declarativa para todos los modelos ORM
# =============================================================================
# Todos los modelos (User, PasswordResetToken, etc.) heredan de `Base`.
# `Base.metadata` registra todas las tablas y es usada por:
#   - Base.metadata.create_all(bind=engine) en el startup (creación automática).
#   - Alembic para autogenerar migraciones.
Base = declarative_base()


def get_db():
    """
    Dependencia de FastAPI para inyectar una sesión de base de datos por petición.

    Flujo:
        - Crea una nueva sesión con SessionLocal().
        - La cede (`yield`) al endpoint/servicio que la solicita.
        - En `finally`, cierra la sesión SIEMPRE (éxito o excepción),
          devolviendo la conexión al pool y evitando fugas.

    Uso típico en routers:
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    # Nueva sesión para la petición actual.
    db = SessionLocal()
    try:
        # Entrega la sesión al consumidor de la dependencia.
        yield db
    finally:
        # Cierre garantizado para liberar la conexión al pool.
        db.close()