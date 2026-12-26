#!/bin/sh
# ==============================================================================
# AI Financial Agent - Script de Arranque del Contenedor Backend
# ==============================================================================
# Propósito:
#   Orquestar el ciclo de vida de arranque del contenedor `ai_financial_api`
#   antes de exponer el servicio HTTP. Se ejecuta como CMD del contenedor
#   definido en el Dockerfile.
#
# Responsabilidades:
#   1. Instalar dependencias Python declaradas en `requirements.txt` (si no se
#      hicieron en build-time o para asegurar consistencia en despliegue).
#   2. Verificar conectividad con PostgreSQL usando `DATABASE_URL` + `psycopg2`.
#      - En Render / producción: `DATABASE_URL` se inyecta como variable de
#        entorno (Internal Database URL de la BD gestionada).
#      - En Docker Compose local: se define en `.env` apuntando al host `db`.
#      - Si la variable no está definida, el script falla rápido (fail-fast)
#        con un mensaje diagnóstico en lugar de entrar en un loop infinito.
#   3. Ejecutar las migraciones de esquema con Alembic (`alembic upgrade head`).
#      Si Alembic falla, el `lifespan` de FastAPI crea las tablas faltantes
#      mediante `Base.metadata.create_all()` como mecanismo de respaldo.
#   4. Lanzar el servidor ASGI (Uvicorn) en primer plano como proceso PID 1.
#
# Modo de uso:
#   - Invocado automáticamente por Docker/Render al iniciar el contenedor.
#   - También puede ejecutarse manualmente dentro del contenedor:
#       docker exec -it ai_financial_api /app/start.sh
#
# Notas de diseño:
#   - Se evita el uso de `pg_isready` (cliente psql) porque la imagen base
#     `python:3.11-slim` no lo incluye y añadirlo incrementa el tamaño de la
#     imagen sin beneficio real.
#   - El bucle de espera tiene un límite de 20 reintentos y NO aborta el
#     arranque si falla: el endpoint `/health` reportará `degraded` y permitirá
#     diagnosticar el problema sin perder el ciclo de vida del contenedor.
# ==============================================================================

# ------------------------------------------------------------------------------
# Configuración estricta del shell
# ------------------------------------------------------------------------------
# `set -e` (errexit): detiene la ejecución inmediatamente si cualquier comando
# devuelve un código de salida distinto de 0. Evita que el contenedor continúe
# arrancando en un estado inconsistente (ej: si pip o Alembic fallan, no se
# debe iniciar Uvicorn).
set -e

# ------------------------------------------------------------------------------
# FASE 1: Instalación de dependencias Python
# ------------------------------------------------------------------------------
# Propósito:
#   Asegurar que todas las dependencias declaradas en `requirements.txt`
#   estén instaladas antes de ejecutar migraciones o levantar el servidor.
#
# Parámetros:
#   - `--no-cache-dir`: evita almacenar caché de pip en la imagen/contenedor,
#     reduciendo el tamaño y evitando capas innecesarias.
#   - `-r requirements.txt`: instala el árbol completo de dependencias.
#
# Nota:
#   En un Dockerfile optimizado para producción este paso se ejecuta en
#   build-time (RUN pip install ...). Mantenerlo aquí es útil en desarrollo
#   con volúmenes montados (`./backend:/app`) donde requirements puede cambiar.
echo "=== [1/3] Instalando dependencias Python ==="
pip install --no-cache-dir -r requirements.txt

# ------------------------------------------------------------------------------
# FASE 2: Verificación de conectividad con PostgreSQL
# ------------------------------------------------------------------------------
# Propósito:
#   Confirmar que la base de datos es alcanzable antes de ejecutar migraciones
#   o iniciar la API. Esta fase utiliza `psycopg2` (driver Python) en lugar de
#   `pg_isready` para evitar dependencias del cliente psql en la imagen.
#
# Estrategia:
#   1. Diagnóstico: se imprime si `DATABASE_URL` está definida o vacía.
#   2. Si `DATABASE_URL` no está definida → fallo rápido (fail-fast) con
#      instrucciones claras. Nunca entra en un loop infinito.
#   3. Si está definida → hasta 20 reintentos con timeout de 5 s cada uno.
#      - Éxito: continúa a la fase 3.
#      - Fallo tras 20 intentos: se registra una advertencia y se continúa.
#        El `lifespan` de FastAPI y el endpoint `/health` permitirán detectar
#        el problema sin tumbar el contenedor.
#
# Variables de entorno requeridas:
#   - DATABASE_URL: URL completa de PostgreSQL (usuario, contraseña, host,
#     puerto y nombre de BD). En Render se inyecta desde el panel Environment
#     usando la Internal Database URL de la BD gestionada.
echo "=== [2/3] Verificando conectividad con PostgreSQL ==="
echo "[start] DATABASE_URL definida: ${DATABASE_URL:+SÍ}${DATABASE_URL:-NO (vacía)}"

python3 - <<'PY'
import os, sys, time

# Obtener y sanitizar la URL de conexión.
url = os.environ.get("DATABASE_URL", "").strip()

# Fail-fast: si la variable no está definida, abortar con mensaje diagnóstico.
if not url:
    print("[start] ERROR FATAL: DATABASE_URL no está definida en el contenedor.")
    print("[start] Causa probable: la variable no fue inyectada por el proveedor.")
    print("[start] Acción: ve a Render > s-1226-equipo-5 > Environment y agrega")
    print("[start]         DATABASE_URL con la Internal Database URL de tu BD.")
    sys.exit(1)

# Aviso si se detecta una External URL (más lenta, requiere sslmode=require).
if "render.com" in url:
    print("[start] AVISO: se detectó una External URL de Render.")
    print("[start]        La Internal URL es más rápida y no requiere sslmode=require.")

# Importar psycopg2 (driver PostgreSQL). Si no está disponible, omitir el
# chequeo previo: el `lifespan` de FastAPI validará la conexión al arrancar.
try:
    import psycopg2
except ImportError:
    print("[start] psycopg2 no disponible; se omite el chequeo previo.")
    print("[start] La API validará la conexión al iniciar (ver /health).")
    sys.exit(0)

# Bucle de reintentos con límite (20 intentos x 2 s = 40 s máximo de espera).
# Se usa connect_timeout=5 para no bloquear indefinidamente en cada intento.
MAX_RETRIES = 20
RETRY_DELAY = 2  # segundos

for attempt in range(1, MAX_RETRIES + 1):
    try:
        conn = psycopg2.connect(url, connect_timeout=5)
        conn.close()
        print(f"[start] PostgreSQL disponible ✔ (intento {attempt}/{MAX_RETRIES})")
        break
    except psycopg2.OperationalError as exc:
        # Error de conectividad (host no resuelve, puerto cerrado, credenciales
        # incorrectas, timeout). Se registra y se reintenta.
        print(f"[start] Reintento {attempt}/{MAX_RETRIES}... (OperationalError: {exc})")
        if attempt == MAX_RETRIES:
            print("[start] ADVERTENCIA: se agotaron los reintentos.")
            print("[start]             La API iniciará igualmente; revisa /health.")
        time.sleep(RETRY_DELAY)
    except Exception as exc:
        # Cualquier otro error (ej: formato de URL inválido) → no reintentar,
        # es un error de configuración que no se resolverá solo.
        print(f"[start] ERROR no recuperable: {type(exc).__name__}: {exc}")
        print("[start] Revisa el formato de DATABASE_URL en Environment.")
        sys.exit(1)
PY

# ------------------------------------------------------------------------------
# FASE 3: Migraciones de esquema con Alembic
# ------------------------------------------------------------------------------
# Propósito:
#   Aplicar todas las migraciones pendientes contra la base de datos para
#   garantizar que el esquema (tablas, índices, constraints) esté actualizado
#   antes de que la API reciba tráfico.
#
# Comportamiento:
#   - `upgrade head` lleva el esquema a la última revisión registrada en
#     `alembic_version`.
#   - Si alguna migración falla, se registra el error pero NO se aborta el
#     arranque: el `lifespan` de FastAPI ejecuta `Base.metadata.create_all()`
#     como mecanismo de respaldo, creando las tablas faltantes sin alterar
#     columnas existentes ni borrar datos.
echo "=== [3/3] Ejecutando migraciones de Alembic ==="
alembic upgrade head \
    || echo "[start] Alembic falló; create_all del lifespan creará las tablas faltantes."

# ------------------------------------------------------------------------------
# FASE 4: Inicio del servidor ASGI (Uvicorn)
# ------------------------------------------------------------------------------
# Propósito:
#   Lanzar FastAPI en primer plano para que el contenedor permanezca activo
#   y atienda peticiones HTTP.
#
# Parámetros:
#   - app.main:app        : ruta al objeto FastAPI (app/main.py -> app).
#   - --host 0.0.0.0      : escucha en todas las interfaces de red del contenedor.
#   - --port ${PORT:-8000}: Render inyecta dinámicamente la variable PORT.
#                           Si no existe (ej: local), usa 8000 como fallback.
#   - `--reload`          : eliminado en producción para evitar recargas costosas
#                           y problemas de señales en entornos serverless/contenedores.
#
# Uso de `exec`:
#   Reemplaza el proceso del shell por Uvicorn (PID 1) para recibir
#   correctamente señales de Docker/Render (SIGTERM, SIGINT) y permitir
#   un apagado limpio (graceful shutdown).
echo "=== [4/4] Iniciando FastAPI con Uvicorn ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"