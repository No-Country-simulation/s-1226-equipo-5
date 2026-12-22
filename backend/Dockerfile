# ==============================================================================
# AI Financial Agent - Backend Dockerfile
# ==============================================================================
# Propósito:
#   Construir una imagen Docker ligera, reproducible y lista para desarrollo y
#   producción del backend FastAPI (`ai_financial_api`). El arranque se orquesta
#   mediante el script `/app/start.sh`, que espera a PostgreSQL, ejecuta las
#   migraciones de Alembic y levanta Uvicorn.
#
# Decisiones de diseño:
#   - Imagen base slim de Python 3.11 para reducir superficie y tamaño.
#   - Capas ordenadas de menor a mayor frecuencia de cambio (cache-friendly).
#   - Dependencias de sistema y Python instaladas en build-time, no en runtime.
#   - Normalización de finales de línea (CRLF -> LF) y permisos de ejecución
#     para el script de arranque, garantizando compatibilidad Windows/Linux.
# ==============================================================================

# ------------------------------------------------------------------------------
# Imagen base
# ------------------------------------------------------------------------------
# python:3.11-slim (Debian Bookworm mínimo) es estable, alineada con
# requirements.txt y reduce el tamaño final (~150 MB vs ~1 GB de la full).
FROM python:3.11-slim

# ------------------------------------------------------------------------------
# Variables de entorno de ejecución
# ------------------------------------------------------------------------------
# PYTHONDONTWRITEBYTECODE=1: evita generar archivos .pyc dentro del contenedor,
#   manteniendo la imagen limpia y reduciendo escritura en disco.
# PYTHONUNBUFFERED=1: desactiva el buffering de stdout/stderr para que los logs
#   de FastAPI/Uvicorn aparezcan en tiempo real en `docker logs`.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# ------------------------------------------------------------------------------
# Directorio de trabajo
# ------------------------------------------------------------------------------
# Todas las rutas relativas (requirements.txt, alembic.ini, app/, start.sh)
# se resuelven desde /app.
WORKDIR /app

# ------------------------------------------------------------------------------
# Dependencias del sistema operativo
# ------------------------------------------------------------------------------
# gcc y libpq-dev: necesarios en build-time para compilar psycopg2 (driver de
#   PostgreSQL) si no hay wheel precompilado para la plataforma.
# postgresql-client: provee `pg_isready`, usado por start.sh para esperar a que
#   PostgreSQL acepte conexiones antes de ejecutar migraciones.
# Se limpia la caché de apt para no inflar la imagen.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# ------------------------------------------------------------------------------
# Dependencias de Python (capa cacheable)
# ------------------------------------------------------------------------------
# Se copia primero solo requirements.txt para aprovechar el cache de Docker:
# mientras las dependencias no cambien, esta capa no se reconstruye.
COPY requirements.txt .

# Se actualiza pip e instala dependencias sin caché para evitar temporales.
# Al instalarse en build-time, start.sh no necesita ejecutar `pip install` en
# cada arranque (mejor tiempo de inicio y reproducibilidad).
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ------------------------------------------------------------------------------
# Código fuente de la aplicación
# ------------------------------------------------------------------------------
# Se copia el resto del contexto (app/, alembic/, alembic.ini, etc.).
# Esta capa cambia con frecuencia, por eso va al final para no invalidar las
# capas anteriores (dependencias) ante cada cambio de código.
COPY . .

# ------------------------------------------------------------------------------
# Script de arranque (normalización CRLF -> LF y permisos)
# ------------------------------------------------------------------------------
# Se copia explícitamente backend/start.sh a /app/start.sh para garantizar su
# presencia en la imagen.
#
# Corrección crítica para entornos Windows/Linux:
#   - `sed -i 's/\r$//' /app/start.sh`: elimina retornos de carro (CRLF) si el
#     archivo fue editado en Windows. Sin esto, el kernel de Linux falla con:
#     `exec /app/start.sh: no such file or directory` al interpretar mal el
#     shebang `#!/bin/sh\r`.
#   - `chmod +x /app/start.sh`: otorga permisos de ejecución dentro del
#     contenedor independientemente de los permisos del host.
#   - Verificación explícita de existencia para fallar en build-time (fail-fast)
#     si el script no fue copiado correctamente o fue excluido por .dockerignore.
COPY start.sh /app/start.sh
RUN sed -i 's/\r$//' /app/start.sh \
    && chmod +x /app/start.sh \
    && test -f /app/start.sh

# ------------------------------------------------------------------------------
# Puerto y comando de inicio
# ------------------------------------------------------------------------------
# EXPOSE 8000 es informativo/documental; el mapeo real se define en
# docker-compose.yml o en el proveedor de despliegue (Render, etc.).
EXPOSE 8000

# El contenedor ejecuta start.sh como PID 1.
# Responsabilidades del script:
#   1. Esperar a PostgreSQL (pg_isready).
#   2. Ejecutar migraciones de Alembic (alembic upgrade head).
#   3. Iniciar Uvicorn en 0.0.0.0:8000 mediante `exec` (señales correctas).
CMD ["/app/start.sh"]