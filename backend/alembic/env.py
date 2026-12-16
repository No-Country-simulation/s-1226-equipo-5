# =============================================================================
# backend/alembic/env.py
# Archivo de configuración de entorno para Alembic (motor de migraciones)
# =============================================================================
# Propósito:
# Este script es ejecutado por Alembic cada vez que se invoca un comando
# (revision, upgrade, downgrade, current, history). Su responsabilidad es:
#   1. Configurar el logging desde alembic.ini
#   2. Cargar credenciales desde el archivo .env (12-factor app)
#   3. Priorizar DATABASE_URL (inyectada por Docker) sobre variables DB_* locales
#   4. Construir la URL de conexión con encoding seguro de caracteres especiales
#   5. Vincular el metadata de SQLAlchemy con los modelos del proyecto
#   6. Ejecutar las migraciones en modo online (BD real) u offline (SQL puro)
#
# Fix crítico aplicado:
# - En Docker, el host de la BD es el servicio `db`, no `localhost`. Se prioriza
#   la variable DATABASE_URL inyectada por docker-compose. Si no existe (ejecución
#   local), se construye la URL con DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME.
# - La contraseña puede contener caracteres especiales ('$', '*'), que al
#   codificarse con quote_plus() generan '%24' y '%2A'. configparser interpreta
#   '%' como interpolación; se escapa '%' como '%%' antes de inyectar la URL.
# =============================================================================

# Módulo estándar de logging de Python
# Permite configurar los loggers desde la sección [loggers] de alembic.ini
# Controla la verbosidad de los mensajes durante las migraciones
from logging.config import fileConfig

# Módulo estándar para acceso a variables de entorno (os.environ)
# Se usa para leer DATABASE_URL o DB_* según el entorno de ejecución
import os

# Módulo estándar para manipulación de rutas de sistema
# Necesario para agregar backend/ al sys.path y permitir imports de app.*
import sys
from pathlib import Path

# Función quote_plus() de urllib para codificar caracteres reservados en URLs
# ⚠️ CRÍTICO: '$' → '%24', '*' → '%2A', '@' → '%40', '/' → '%2F'
# Sin esto, SQLAlchemy no puede parsear URLs con caracteres especiales
from urllib.parse import quote_plus

# Componentes del ORM de SQLAlchemy para crear el motor de base de datos
# engine_from_config: fábrica de Engine a partir de un diccionario de config
# pool.NullPool: sin pooling de conexiones (ideal para scripts de migración)
from sqlalchemy import engine_from_config, pool

# Módulo principal de Alembic para gestionar el contexto de migración
# context: objeto que expone la API para ejecutar operaciones DDL/DML
from alembic import context

# =============================================================================
# SECCIÓN 1: Ajuste del sys.path para imports del proyecto
# =============================================================================
# Alembic ejecuta env.py desde la carpeta backend/alembic/, lo que impide
# importar módulos del proyecto (app.core, app.models) por ruta relativa.
#
# Solución: Insertar la ruta absoluta de backend/ al inicio de sys.path
# Path(__file__).resolve().parents[1] = backend/ (un nivel arriba de alembic/)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# =============================================================================
# SECCIÓN 2: Carga de variables de entorno desde .env
# =============================================================================
# python-dotenv permite leer un archivo .env y exponer sus variables en
# os.environ. Esto sigue el principio de "12-factor app": la configuración
# se mantiene fuera del código, separando credenciales del repositorio.
#
# ⚠️ IMPORTANTE: override=False (por defecto). En Docker, las variables
# inyectadas por docker-compose (DATABASE_URL, POSTGRES_USER, etc.) ya están
# en os.environ y NO deben ser sobrescritas por el .env local (que apunta a
# localhost). Solo se cargan las que aún no existan.
from dotenv import load_dotenv
load_dotenv(str(Path(__file__).resolve().parents[2] / ".env"), override=False)

# =============================================================================
# SECCIÓN 3: Importación de Base y modelos (CRÍTICO para --autogenerate)
# =============================================================================
# Alembic necesita conocer la estructura de tus modelos SQLAlchemy para:
#   - Detectar tablas nuevas que deben crearse
#   - Detectar columnas modificadas, renombradas o eliminadas
#   - Generar automáticamente el código de migración (upgrade/downgrade)
#
# Sin esta importación, `alembic revision --autogenerate` generará
# migraciones vacías (con `pass` en upgrade/downgrade).
#
# 'import app.models' carga el barrel file (__init__.py) que registra
# TODOS los modelos en Base.metadata de una sola vez.
from app.core.database import Base
import app.models

# =============================================================================
# SECCIÓN 4: Configuración base de Alembic
# =============================================================================
# Objeto de configuración de Alembic
# Proporciona acceso a los valores del archivo alembic.ini en uso
# Permite leer opciones como sqlalchemy.url, script_location, version_table, etc.
config = context.config

# Configurar el sistema de logging de Python
# Interpreta la sección [loggers] de alembic.ini para establecer los loggers
# Habilita mensajes como: "Detected added table 'users'" durante autogenerate
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# =============================================================================
# SECCIÓN 5: Construcción de la URL de conexión (Docker vs Local)
# =============================================================================
# Estrategia:
#   1. Si existe DATABASE_URL en el entorno (Docker Compose la inyecta
#      apuntando a @db:5432), se usa directamente.
#   2. Si no existe (ejecución local con `uvicorn` o `alembic` directo),
#      se construye con DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME.
#
# ⚠️ En Docker, DB_HOST=localhost NO funciona porque localhost dentro del
# contenedor de la API es el propio contenedor, no el de PostgreSQL. El
# host correcto es el nombre del servicio: `db`.

database_url_env = os.getenv("DATABASE_URL")

if database_url_env:
    # Entorno Docker: usar la URL inyectada por docker-compose.
    # Se asegura el prefijo del driver psycopg2 si viene como "postgresql://".
    if database_url_env.startswith("postgresql://"):
        DATABASE_URL = database_url_env.replace(
            "postgresql://", "postgresql+psycopg2://", 1
        )
    else:
        DATABASE_URL = database_url_env

    db_host = os.getenv("DB_HOST", "db")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "ai_financial_agent")
    db_user = os.getenv("DB_USER", "postgres")
else:
    # Entorno local: construir la URL desde variables individuales.
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "ai_financial_agent")

    # Codificar usuario y contraseña para manejar caracteres especiales.
    user_enc = quote_plus(db_user)
    pass_enc = quote_plus(db_password)

    DATABASE_URL = (
        f"postgresql+psycopg2://{user_enc}:{pass_enc}"
        f"@{db_host}:{db_port}/{db_name}"
    )

# Log de diagnóstico (sin exponer la contraseña real)
# Útil para verificar que el .env o Docker se cargaron correctamente.
print(
    f"[Alembic] Conectando a: "
    f"postgresql+psycopg2://{db_user}:****@{db_host}:{db_port}/{db_name}"
)

# =============================================================================
# SECCIÓN 6: ⚠️ FIX CRÍTICO - Escape de '%' para configparser
# =============================================================================
# Problema:
#   quote_plus() convierte '$' en '%24' y '*' en '%2A' dentro de la URL.
#   El módulo configparser (usado internamente por Alembic) interpreta '%'
#   como el inicio de una interpolación de variables (sintaxis %(var)s).
#   Al encontrar '%24' sin cerrar, lanza:
#     ValueError: invalid interpolation syntax
#
# Solución:
#   Escapar cada '%' como '%%'. En configparser, '%%' se interpreta como
#   un carácter '%' literal. SQLAlchemy luego decodifica la URL correctamente.
escaped_url = DATABASE_URL.replace('%', '%%')
config.set_main_option("sqlalchemy.url", escaped_url)

# =============================================================================
# SECCIÓN 7: Vinculación del metadata (habilita --autogenerate)
# =============================================================================
# Base.metadata contiene la definición de TODAS las tablas mapeadas por
# los modelos SQLAlchemy del proyecto. Al asignarlo a target_metadata,
# Alembic puede comparar el estado esperado (modelos) vs el estado actual (BD).
#
# Sin esta línea, target_metadata sería None y --autogenerate no detectaría nada.
target_metadata = Base.metadata


# =============================================================================
# SECCIÓN 8: Función de migraciones en modo OFFLINE
# =============================================================================
def run_migrations_offline() -> None:
    """
    Ejecuta migraciones en modo 'offline' (generación de SQL puro).

    Características:
    - NO requiere conexión activa a la base de datos
    - NO necesita un DBAPI driver instalado
    - Emite el SQL al stdout para revisión manual
    - Ideal para entornos con políticas de seguridad restrictivas

    Uso típico:
        alembic upgrade head --sql > migration.sql
        (luego un DBA revisa y ejecuta manualmente)

    Limitaciones:
    - No puede leer el estado actual de la BD
    - No puede ejecutar queries de validación durante la migración
    """
    # Obtener la URL de conexión desde alembic.ini
    # En modo offline, esta URL se usa solo para inferir el dialecto SQL
    url = config.get_main_option("sqlalchemy.url")

    # Configurar el contexto de migración
    context.configure(
        url=url,                              # URL para inferir el dialecto (PostgreSQL)
        target_metadata=target_metadata,      # Metadata para detectar cambios
        literal_binds=True,                   # ⚠️ Inyecta valores literales en el SQL
                                              # (necesario sin conexión para parametrizar)
        dialect_opts={"paramstyle": "named"}, # Estilo de parámetros para el dialecto
        compare_type=True,                    # Detecta cambios de tipo de datos
                                              # (ej: VARCHAR(100) → VARCHAR(255))
    )

    # Iniciar transacción y ejecutar las migraciones
    # En modo offline, esto EMITE el SQL al stdout en lugar de ejecutarlo
    with context.begin_transaction():
        context.run_migrations()


# =============================================================================
# SECCIÓN 9: Función de migraciones en modo ONLINE
# =============================================================================
def run_migrations_online() -> None:
    """
    Ejecuta migraciones en modo 'online' (conexión directa a la BD).

    Características:
    - Requiere conexión activa a la base de datos
    - Crea un Engine de SQLAlchemy y gestiona la conexión
    - Ejecuta las migraciones directamente contra la BD
    - Puede leer el estado actual de la BD (necesario para --autogenerate)
    - Es el modo por defecto y el más utilizado en desarrollo

    Flujo interno:
        1. Crear Engine desde la configuración
        2. Establecer conexión con la BD
        3. Configurar el contexto de migración
        4. Ejecutar las migraciones dentro de una transacción
    """
    # Crear un Engine de SQLAlchemy desde la configuración de alembic.ini
    # engine_from_config lee las opciones con prefijo "sqlalchemy." del .ini
    #
    # poolclass=pool.NullPool:
    #   - Crea una nueva conexión por operación (sin reutilizar)
    #   - Ideal para migraciones: evita conexiones idle abiertas
    #   - Previene problemas con timeouts de BD
    #   - ⚠️ NO usar en aplicaciones web (usar QueuePool)
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),  # Sección [alembic] del .ini
        prefix="sqlalchemy.",                                # Prefijo de las opciones de BD
        poolclass=pool.NullPool,                             # Sin pooling de conexiones
    )

    # Establecer conexión con la base de datos
    # El bloque 'with' asegura que la conexión se cierre correctamente al finalizar
    # (incluso si ocurre una excepción durante la migración)
    with connectable.connect() as connection:
        # Configurar el contexto de migración con la conexión activa
        context.configure(
            connection=connection,           # Conexión activa a la BD
            target_metadata=target_metadata, # Metadata para detectar cambios
            compare_type=True,               # Detecta cambios de tipo de datos
        )

        # Ejecutar las migraciones dentro de una transacción
        # Si alguna migración falla, se hace rollback automático
        # Alembic registra cada migración aplicada en la tabla 'alembic_version'
        with context.begin_transaction():
            context.run_migrations()


# =============================================================================
# SECCIÓN 10: Punto de entrada - Selección del modo de ejecución
# =============================================================================
# Alembic determina el modo de ejecución según los argumentos del comando:
#   - Modo offline: se activa con la flag --sql (ej: alembic upgrade head --sql)
#   - Modo online: es el comportamiento por defecto
#
# Esta lógica permite que el mismo archivo env.py funcione en ambos escenarios
# sin duplicar código de configuración.
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()