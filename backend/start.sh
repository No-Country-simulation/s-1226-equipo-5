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
#      hicieron en build-time o para asegurar consistencia en dev).
#   2. Esperar activamente a que PostgreSQL (`db:5432`) acepte conexiones.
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
#   la API arranca ligeramente antes de que PostgreSQL esté listo para aceptar
#   conexiones TCP. Aunque `docker-compose.yml` usa `depends_on` con
#   `condition: service_healthy`, esta espera es una red de seguridad
#   (defensa en profundidad) para entornos fuera de Compose o healthchecks
#   con tiempos de gracia ajustados.
#
# Variables utilizadas:
#   - POSTGRES_USER: usuario de BD (inyectado por docker-compose desde .env).
#     Si no existe, se usa "postgres" como fallback seguro.
#   - Host `db`: nombre del servicio en la red interna de Docker (resolución
#     DNS por nombre de servicio, NO localhost).
#   - Puerto 5432: puerto estándar de PostgreSQL dentro de la red del contenedor.
echo "=== [2/4] Esperando a que PostgreSQL esté disponible en db:5432 ==="

until pg_isready -h db -p 5432 -U "${POSTGRES_USER:-postgres}" > /dev/null 2>&1; do
  echo "PostgreSQL no está listo aún. Reintentando en 2 segundos..."
  sleep 2
done

# ------------------------------------------------------------------------------
# FASE 3: Ejecución de migraciones de base de datos
# ------------------------------------------------------------------------------
# Propósito:
#   Aplicar todas las migraciones pendientes de Alembic contra la base de datos
#   del contenedor. Esto garantiza que el esquema (tablas, índices, constraints)
#   esté actualizado antes de que la API empiece a recibir tráfico.
#
# Comportamiento:
#   - `upgrade head` lleva el esquema a la última revisión disponible.
#   - Alembic registra cada migración aplicada en la tabla `alembic_version`.
#   - Si alguna migración falla, `set -e` detiene el script y el contenedor
#     se reinicia (según `restart: unless-stopped` en docker-compose.yml),
#     permitiendo diagnosticar el error en los logs.
#
# Nota:
#   El archivo `alembic.ini` y la carpeta `alembic/` deben estar disponibles
#   en el WORKDIR (/app) del contenedor (copiados por el Dockerfile).
echo "PostgreSQL está listo. === [3/4] Ejecutando migraciones de Alembic ==="
alembic upgrade head

# ------------------------------------------------------------------------------
# FASE 4: Inicio del servidor ASGI (Uvicorn)
# ------------------------------------------------------------------------------
# Propósito:
#   Lanzar FastAPI en primer plano para que el contenedor permanezca activo.
#
# Parámetros:
#   - app.main:app      : ruta al objeto FastAPI (módulo app/main.py → variable app).
#   - --host 0.0.0.0    : escucha en todas las interfaces de red del contenedor.
#                         ⚠️ CRÍTICO: con 127.0.0.1 el puerto no sería accesible
#                         desde el host a través del mapeo de puertos de Docker.
#   - --port 8000       : puerto interno del contenedor (mapeado a 8000 en el host).
#   - --reload          : recarga automática en caliente cuando detecta cambios
#                         en el código. Útil en desarrollo porque el volumen
#                         `./backend:/app` refleja cambios locales en tiempo real.
#                         ⚠️ En producción, eliminar `--reload` por rendimiento
#                         y seguridad.
#
# Uso de `exec`:
#   Reemplaza el proceso actual del shell por Uvicorn, convirtiéndolo en PID 1
#   del contenedor. Esto es fundamental para:
#     - Recibir correctamente señales de Docker (SIGTERM, SIGINT) en `docker stop`.
#     - Permitir un apagado limpio (graceful shutdown) de Uvicorn.
#     - Evitar procesos zombie y problemas de propagación de señales.
echo "=== [4/4] Iniciando FastAPI con Uvicorn ==="
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload