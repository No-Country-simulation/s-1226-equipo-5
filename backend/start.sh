#!/bin/sh
# ==============================================================================
# AI Financial Agent - Script de Arranque del Contenedor Backend
# ==============================================================================
# Propósito:
#   Orquestar el ciclo de vida de arranque del contenedor `ai_financial_api`
#   antes de exponer el servicio HTTP. Se ejecuta como Entrypoint/CMD del
#   contenedor definido en el Dockerfile.
#
# Responsabilidades:
#   1. Instalar dependencias Python declaradas en `requirements.txt` (si no se
#      hicieron en build-time o para asegurar consistencia en despliegue).
#   2. Esperar activamente a que PostgreSQL acepte conexiones:
#        - En Render / producción: usa `DATABASE_URL` + `psycopg2` (Python).
#        - En Docker Compose local: usa el hostname del servicio `db` + `pg_isready`.
#   3. Ejecutar las migraciones de esquema con Alembic (`alembic upgrade head`).
#   4. Lanzar el servidor ASGI (Uvicorn) en primer plano como proceso PID 1.
#
# Modo de uso:
#   - Invocado automáticamente por Docker al iniciar el contenedor.
#   - También puede ejecutarse manualmente dentro del contenedor:
#       docker exec -it ai_financial_api /app/start.sh
# ==============================================================================

# ------------------------------------------------------------------------------
# Configuración estricta del shell
# ------------------------------------------------------------------------------
# `set -e` (errexit): detiene la ejecución inmediatamente si cualquier comando
# devuelve un código de salida distinto de 0. Evita que el contenedor continúe
# arrancando en un estado inconsistente (ej: si pip o Alembic fallan, no se debe
# iniciar Uvicorn).
set -e

# ------------------------------------------------------------------------------
# FASE 1: Instalación de dependencias Python
# ------------------------------------------------------------------------------
# Propósito:
#   Asegurar que todas las dependencias declaradas en `requirements.txt`
#   estén instaladas antes de ejecutar migraciones o levantar el servidor.
#   - `--no-cache-dir`: evita almacenar caché de pip en la imagen/contenedor,
#     reduciendo el tamaño y evitando capas innecesarias.
#   - `-r requirements.txt`: instala el árbol completo de dependencias.
#
# Nota:
#   En un Dockerfile optimizado para producción este paso se ejecuta en
#   build-time (RUN pip install ...). Mantenerlo aquí es útil en desarrollo
#   con volúmenes montados (`./backend:/app`) donde requirements puede cambiar.
echo "=== [1/4] Instalando dependencias ==="
pip install --no-cache-dir -r requirements.txt

# ------------------------------------------------------------------------------
# FASE 2: Espera activa a PostgreSQL
# ------------------------------------------------------------------------------
# Propósito:
#   Evitar el error clásico de "connection refused" cuando el contenedor de
#   la API arranca antes de que PostgreSQL esté listo para aceptar conexiones.
#
# Estrategia híbrida (Docker local vs. Render):
#   - Si `DATABASE_URL` está definida (Render / producción), se utiliza un
#     chequeo en Python con `psycopg2`. Esto es clave porque la imagen base
#     `python:3.11-slim` NO incluye el cliente `psql` de PostgreSQL.
#   - Si `DATABASE_URL` no está definida (Docker Compose local), se mantiene
#     el chequeo clásico con `pg_isready` usando el hostname del servicio `db`.
echo "=== [2/4] Esperando a que PostgreSQL esté disponible ==="

python -c '
import os, time, psycopg2

url = os.environ.get("DATABASE_URL")

if url:
    while True:
        try:
            conn = psycopg2.connect(url)
            conn.close()
            print("PostgreSQL está listo.")
            break
        except Exception as e:
            print(f"PostgreSQL no está listo aún. Reintentando en 2 segundos... ({e})")
            time.sleep(2)
else:
    # Fallback para entorno local con Docker Compose (sin DATABASE_URL inyectada)
    import subprocess
    while subprocess.call(
        ["pg_isready", "-h", "db", "-p", "5432", "-U", os.environ.get("POSTGRES_USER", "postgres")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) != 0:
        print("PostgreSQL no está listo aún. Reintentando en 2 segundos...")
        time.sleep(2)
    print("PostgreSQL está listo.")
'

# ------------------------------------------------------------------------------
# FASE 3: Ejecución de migraciones de base de datos
# ------------------------------------------------------------------------------
# Propósito:
#   Aplicar todas las migraciones pendientes de Alembic contra la base de datos.
#   Esto garantiza que el esquema (tablas, índices, constraints) esté actualizado
#   antes de que la API empiece a recibir tráfico.
#
# Comportamiento:
#   - `upgrade head` lleva el esquema a la última revisión disponible.
#   - Alembic registra cada migración aplicada en la tabla `alembic_version`.
#   - Si alguna migración falla, `set -e` detiene el script y el contenedor
#     se reinicia, permitiendo diagnosticar el error en los logs.
echo "PostgreSQL está listo. === [3/4] Ejecutando migraciones de Alembic ==="
alembic upgrade head

# ------------------------------------------------------------------------------
# FASE 4: Inicio del servidor ASGI (Uvicorn)
# ------------------------------------------------------------------------------
# Propósito:
#   Lanzar FastAPI en primer plano para que el contenedor permanezca activo.
#
# Parámetros:
#   - app.main:app        : ruta al objeto FastAPI (app/main.py -> app).
#   - --host 0.0.0.0      : escucha en todas las interfaces de red del contenedor.
#   - --port ${PORT:-8000}: Render inyecta dinámicamente la variable PORT.
#                           Si no existe (ej. local), usa 8000 como fallback.
#   - `--reload`          : eliminado en producción para evitar recargas costosas
#                           y problemas de señales en entornos serverless/contenedores.
#
# Uso de `exec`:
#   Reemplaza el proceso del shell por Uvicorn (PID 1) para recibir
#   correctamente señales de Docker/Render (SIGTERM, SIGINT) y permitir
#   un apagado limpio (graceful shutdown).
echo "=== [4/4] Iniciando FastAPI con Uvicorn ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"