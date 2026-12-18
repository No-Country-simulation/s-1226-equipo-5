# ==============================================================================
# backend/alembic/env.py
# Entorno de ejecución de migraciones de Alembic
# ==============================================================================
# Propósito:
#   Punto de entrada que Alembic ejecuta al invocar `alembic upgrade head`.
#   Configura la conexión a PostgreSQL y carga el metadata de SQLAlchemy para
#   que las migraciones puedan compararse contra el esquema actual.
# ==============================================================================

import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# Agregar el directorio raíz (/app) al sys.path para poder importar app.*
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importar la Base y los modelos para registrar el metadata
from app.models import Base  # noqa: F401
import app.models  # noqa: F401  # Asegura que todos los modelos se registren

# Configuración de Alembic desde alembic.ini
config = context.config

# Configurar logging si existe la sección en alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata de los modelos para autogenerate
target_metadata = Base.metadata


def get_url():
    """Obtiene la URL de conexión desde variables de entorno."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL no está definida en el entorno")
    return url


def run_migrations_offline() -> None:
    """Ejecuta migraciones en modo 'offline' (sin conexión real a BD)."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Ejecuta migraciones en modo 'online' (con conexión real a BD)."""
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()