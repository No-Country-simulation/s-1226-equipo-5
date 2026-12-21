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
#   2. Esperar activamente a que PostgreSQL acepte conexiones usando DATABASE_URL
#      (compatible tanto con Docker Compose local como con Render).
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
#   devuelve un código de salida distinto de 0. Esto evita que el contenedor
#   continúe arrancando en un estado inconsistente (ej: si pip o Alembic fallan,
#   no se debe iniciar Uvicorn).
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
echo "=== [1/4] Instalando dependencias ==="
pip install --no-cache-dir -r requirements.txt

# ------------------------------------------------------------------------------
# FASE 2: Espera activa a PostgreSQL
# ------------------------------------------------------------------------------
# Propósito:
#   Evitar el error clásico de "connection refused" cuando el contenedor de
#   la API arranca antes de que PostgreSQL esté listo para aceptar conexiones.
#
# Estrategia híbrida (Local Docker vs. Render):
#   - Si `DATABASE_URL` está definida (Render / producción), se utiliza `psql`
#     directamente contra la URL completa. Esto evita depender de variables
#     separadas (DB_HOST, DB_PORT) o de un host fijo `db` que no existe en Render.
#   - Si `DATABASE_URL` no está definida (Docker Compose local), se mantiene
#     el chequeo clásico usando el hostname del servicio `db` y `POSTGRES_USER`.
echo "=== [2/4] Esperando a que PostgreSQL esté disponible ==="

if [ -n "$DATABASE_URL" ]; then
  # Entorno Render / Producción: validar conectividad usando la URL completa
  until psql "$DATABASE_URL" -c "SELECT 1" >/dev/null 2>&1; do
    echo "PostgreSQL no está listo aún. Reintentando en 2 segundos..."
    sleep 2
  done
else
  # Entorno local Docker Compose: usar hostname del servicio `db`
  until pg_isready -h db -p 5432 -U "${POSTGRES_USER:-postgres}" >/dev/null 2>&1; do
    echo "PostgreSQL no está listo aún. Reintentando en 2 segundos..."
    sleep 2
  done
fi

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
#   - Si alguna migración falla, `set -e` detiene el script.
echo "PostgreSQL está listo. === [3/4] Ejecutando migraciones de Alembic ==="
alembic upgrade head

# ------------------------------------------------------------------------------
# FASE 4: Inicio del servidor ASGI (Uvicorn)
# ------------------------------------------------------------------------------
# Propósito:
#   Lanzar FastAPI en primer plano para que el contenedor permanezca activo.
#
# Parámetros:
#   - app.main:app      : ruta al objeto FastAPI (app/main.py -> app).
#   - --host 0.0.0.0    : escucha en todas las interfaces de red del contenedor.
#   - --port ${PORT:-8000}: Render inyecta dinámicamente la variable PORT.
#                         Si no existe (ej. local), usa 8000 como fallback.
#   - `--reload`        : eliminado en producción para evitar recargas costosas
#                         y problemas de señales en entornos serverless/contenedores.
#
# Uso de `exec`:
#   Reemplaza el proceso del shell por Uvicorn (PID 1) para recibir
#   correctamente señales de Docker/Render (SIGTERM, SIGINT) y permitir
#   un apagado limpio (graceful shutdown).
echo "=== [4/4] Iniciando FastAPI con Uvicorn ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"