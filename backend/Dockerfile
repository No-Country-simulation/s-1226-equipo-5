# ==============================================================================
# AI Financial Agent - Backend Dockerfile
# ==============================================================================
# Imagen base oficial de Python 3.11 en su variante "slim" (Debian mínimo).
# Se elige 3.11-slim por ser la versión estable alineada con requirements.txt
# y por reducir el tamaño de la imagen final (~150 MB vs ~1 GB de la imagen full).
FROM python:3.11-slim

# ==============================================================================
# CONFIGURACIÓN DEL ENTORNO DE EJECUCIÓN
# ==============================================================================
# PYTHONDONTWRITEBYTECODE=1: evita la generación de archivos .pyc dentro del
#   contenedor, manteniendo la imagen limpia y reduciendo escritura en disco.
# PYTHONUNBUFFERED=1: fuerza a stdout/stderr a no usar buffer, garantizando
#   que los logs de FastAPI/Uvicorn se muestren en tiempo real en `docker logs`.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Directorio de trabajo dentro del contenedor. Todas las rutas relativas
# (requirements.txt, alembic.ini, app/, start.sh, etc.) se resolverán desde aquí.
WORKDIR /app

# ==============================================================================
# DEPENDENCIAS DEL SISTEMA
# ==============================================================================
# gcc y libpq-dev son necesarios en tiempo de compilación para psycopg2
# (driver de PostgreSQL).
# postgresql-client provee `pg_isready`, utilizado por start.sh para verificar
# que la base de datos acepta conexiones antes de ejecutar migraciones.
# Se limpia la caché de apt para no inflar la imagen.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# ==============================================================================
# DEPENDENCIAS DE PYTHON (CAPA CACHEABLE)
# ==============================================================================
# Se copia primero solo requirements.txt para aprovechar el cache de Docker:
# mientras no cambien las dependencias, esta capa no se reconstruye.
COPY requirements.txt .

# Se actualiza pip y se instalan las dependencias en modo "no-cache" para
# evitar dejar archivos temporales en la imagen final.
# NOTA: Al instalarse aquí en build-time, el start.sh no necesita ejecutar
# `pip install` en cada arranque (mejor tiempo de inicio y reproducibilidad).
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ==============================================================================
# CÓDIGO FUENTE DE LA APLICACIÓN
# ==============================================================================
# Se copia el resto del código (app/, alembic/, alembic.ini, etc.).
# Esta capa cambia con frecuencia, por eso va al final para no invalidar
# las capas anteriores (dependencias) en cada cambio de código.
COPY . .

# ==============================================================================
# SCRIPT DE ARRANQUE
# ==============================================================================
# Se copia el script de arranque externo (backend/start.sh) al contenedor.
# Ventajas frente a crearlo con un heredoc dentro del Dockerfile:
#   1. Evita problemas de saltos de línea CRLF (Windows) vs LF (Linux).
#   2. Permite editar el script y versionarlo como archivo independiente.
#   3. Facilita pruebas locales del script fuera de Docker.
#
# `chmod +x` otorga permisos de ejecución al script dentro del contenedor.
# Nota: aunque `COPY . .` ya copió start.sh, este COPY explícito + chmod
# garantiza los permisos correctos de ejecución independientemente del sistema
# de archivos del host.
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

# ==============================================================================
# PUERTO Y COMANDO DE INICIO
# ==============================================================================
# Exponer el puerto 8000 (documentación / convención de FastAPI).
# Nota: EXPOSE es informativo; el mapeo real se define en docker-compose.yml.
EXPOSE 8000

# El contenedor ejecutará el script de arranque robusto.
# El script se encarga de:
#   1. Esperar a que PostgreSQL esté listo (pg_isready).
#   2. Ejecutar migraciones de Alembic (alembic upgrade head).
#   3. Iniciar Uvicorn con FastAPI en 0.0.0.0:8000 usando `exec`.
CMD ["/app/start.sh"]