# =============================================================================
# backend/app/core/config.py
# Configuración centralizada de la aplicación (Pydantic Settings v2)
# =============================================================================
# Propósito:
#   Módulo único de configuración que gestiona las variables de entorno y
#   expone una instancia global `settings` tipada y validada. Centraliza el
#   acceso a credenciales de base de datos, parámetros JWT, configuración
#   SMTP, datos del administrador inicial e integración con IA, evitando 
#   lecturas dispersas de os.environ a lo largo del código.
#
# Responsabilidades:
#   1. Cargar variables de entorno desde el archivo .env en la raíz del proyecto.
#   2. Validar tipos y valores de configuración (DB_*, SECRET_KEY, SMTP_*, ADMIN_*, GEMINI_*).
#   3. Priorizar DATABASE_URL del .env (Docker/Render) o construirla dinámicamente (local).
#   4. Proveer una instancia singleton de Settings vía @lru_cache.
#   5. Exponer la instancia global `settings` para importación directa.
#
# Patrón de diseño:
#   - Singleton: @lru_cache() sobre get_settings() garantiza una única
#     instancia por proceso, evitando releer/validar el .env en cada import.
#   - Fachada de configuración: los módulos consumen `settings.X` en lugar
#     de leer os.environ directamente, centralizando la fuente de verdad.
#
# ⚠️ Nota crítica sobre `extra="ignore"`:
#   Pydantic Settings v2 usa `extra="forbid"` POR DEFECTO, lo que provoca
#   ValidationError si el .env contiene variables no declaradas como campos
#   (ej: POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, DATABASE_URL, que
#   pertenecen a docker-compose o al hosting, no a la app). Se establece 
#   `extra="ignore"` para descartar esas variables sin romper la carga de 
#   las declaradas. La propiedad DATABASE_URL (@property) sigue leyendo de 
#   os.getenv, por lo que la URL de conexión continúa funcionando correctamente.
# =============================================================================

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# BaseSettings: clase base de Pydantic Settings que carga y valida variables
# de entorno y archivos .env automáticamente.
# SettingsConfigDict: diccionario de configuración tipado para model_config
# (reemplazo moderno de `class Config` en Pydantic v2).
from pydantic_settings import BaseSettings, SettingsConfigDict

# lru_cache: decorador para implementar el patrón Singleton en get_settings(),
# evitando releer el .env en cada importación o petición.
from functools import lru_cache

# load_dotenv: carga variables desde un archivo .env específico hacia os.environ,
# permitiendo controlar la ruta exacta (raíz del proyecto) y el override.
from dotenv import load_dotenv

# Path: manipulación de rutas cross-platform para localizar el .env de forma
# absoluta desde la ubicación de este archivo.
from pathlib import Path

# os: acceso a variables de entorno del sistema operativo (fallback para DATABASE_URL).
import os


# =============================================================================
# SECCIÓN 1: Carga explícita del .env desde la raíz del proyecto
# =============================================================================
# Se calcula la ruta absoluta desde __file__ para que funcione igual dentro
# de Docker (/app/app/core/config.py -> /app/.env) y en local.
# - parents[3] sube 3 niveles: core -> app -> backend -> raíz del proyecto.
# - override=True asegura que las variables del .env prevalecen sobre el sistema.
#
# Esta carga explícita es necesaria porque Pydantic Settings solo lee el .env
# indicado en model_config, pero `load_dotenv` garantiza que las variables
# estén disponibles en os.environ ANTES de instanciar Settings (crítico para
# la propiedad DATABASE_URL que usa os.getenv).
load_dotenv(
    Path(__file__).resolve().parents[3] / ".env",
    override=True,
)


# =============================================================================
# SECCIÓN 2: Clase Settings - validación y construcción de configuración
# =============================================================================
class Settings(BaseSettings):
    """
    Configuración global de la aplicación basada en Pydantic BaseSettings.

    Lee variables desde el entorno y/o el archivo `.env` de la raíz,
    validando tipos y exponiendo valores por defecto para desarrollo local.
    Las credenciales sensibles (SECRET_KEY, DB_PASSWORD, SMTP_PASSWORD,
    ADMIN_PASSWORD, GEMINI_API_KEY) NUNCA deben hardcodearse en el repositorio; 
    se inyectan vía `.env` o variables de entorno del contenedor/servidor.

    Campos declarados:
        Solo las variables listadas abajo son "conocidas" por Pydantic.
        Cualquier otra variable del .env (POSTGRES_USER, POSTGRES_DB, etc.)
        se IGNORA gracias a `extra="ignore"` en model_config.
    """

    # --------------------------------------------------------------------------
    # Parámetros de conexión a PostgreSQL (modo local / fallback)
    # --------------------------------------------------------------------------
    # Host de la base de datos. En Docker se sobrescribe con "db" desde .env;
    # en local usa "localhost" por defecto.
    DB_HOST: str = "localhost"

    # Puerto TCP de PostgreSQL. 5432 es el estándar.
    DB_PORT: int = 5432

    # Usuario de autenticación de PostgreSQL.
    DB_USER: str = "postgres"

    # Contraseña del usuario. Vacía por defecto; se define en .env.
    DB_PASSWORD: str = ""

    # Nombre de la base de datos del proyecto.
    DB_NAME: str = "ai_financial_agent"

    # --------------------------------------------------------------------------
    # Parámetros de seguridad / JWT
    # --------------------------------------------------------------------------
    # Clave secreta para firmar/validar tokens JWT. ⚠️ Debe sobrescribirse en .env.
    # En producción se inyecta desde el panel Environment de Render.
    SECRET_KEY: str = "changeme-super-secret-key"

    # Algoritmo de firma JWT (HS256 = HMAC-SHA256).
    ALGORITHM: str = "HS256"

    # Tiempo de vida del access token en minutos.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # --------------------------------------------------------------------------
    # Configuración de correo SMTP (recuperación de contraseña)
    # --------------------------------------------------------------------------
    # Host del servidor SMTP (Gmail por defecto; sobrescribible en .env).
    SMTP_HOST: str = "smtp.gmail.com"

    # Puerto SMTP. 587 usa STARTTLS; 465 usaría SSL directo.
    SMTP_PORT: int = 587

    # Usuario/correo autenticado en SMTP. ⚠️ Definir en .env, no en código.
    SMTP_USER: str = ""

    # Contraseña de aplicación SMTP (16 dígitos en Gmail).
    # ⚠️ Definir en .env; nunca hardcodear.
    SMTP_PASSWORD: str = ""

    # Remitente opcional. Si está vacío, se usa SMTP_USER como remitente.
    SMTP_FROM: str = ""

    # --------------------------------------------------------------------------
    # Configuración del usuario administrador inicial (Seed / Bootstrap)
    # --------------------------------------------------------------------------
    # Datos para crear automáticamente el usuario "Administrador financiero"
    # al arrancar la aplicación si aún no existe.
    # ⚠️ Definir estos valores en el `.env` (nunca hardcodear en el repositorio).
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    ADMIN_FULL_NAME: str = "Administrador Financiero"

    # --------------------------------------------------------------------------
    # Configuración de Google Gemini (BE 1 - Integración con IA)
    # --------------------------------------------------------------------------
    # Clave de API para autenticar con los servicios de Google AI.
    # ⚠️ CRÍTICO: NUNCA hardcodear. Inyectar desde .env o variables de entorno del servidor (Render).
    # Si está vacía, el servicio de IA devolverá errores controlados sin romper el flujo de conciliación.
    GEMINI_API_KEY: str = ""

    # Nombre del modelo de Gemini a utilizar para el análisis financiero.
    # 'gemini-1.5-flash' es recomendado por su equilibrio entre velocidad, precisión y costo.
    # Alternativa: 'gemini-1.5-pro' para análisis de mayor complejidad.
    GEMINI_MODEL_NAME: str = "gemini-2.0-flash"

    # Tiempo máximo de espera (timeout) en segundos para las peticiones a la API de Gemini.
    # Previene que el backend se bloquee indefinidamente si la API de Google responde lentamente.
    GEMINI_TIMEOUT_SECONDS: int = 30

    # Interruptor global (feature flag) para habilitar o deshabilitar el análisis de IA.
    # Útil para desactivar temporalmente la IA en entornos de prueba, mantenimiento o si se excede la cuota de la API.
    AI_ANALYSIS_ENABLED: bool = True

    # --------------------------------------------------------------------------
    # Configuración interna de Pydantic Settings (model_config)
    # --------------------------------------------------------------------------
    # SettingsConfigDict es la forma recomendada en Pydantic v2 (reemplaza a
    # `class Config`). Claves:
    #   - env_file: ruta absoluta al .env de la raíz del proyecto.
    #   - env_file_encoding: UTF-8 para manejar caracteres especiales en
    #     contraseñas (ej: símbolos como $, *, etc.).
    #   - extra="ignore": ⚠️ CRÍTICO. Pydantic v2 usa "forbid" por defecto,
    #     lo que lanza ValidationError si el .env tiene variables no declaradas
    #     como campos (POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB,
    #     DATABASE_URL). Estas pertenecen a docker-compose, no a la app.
    #     Con "ignore" se descartan silenciosamente sin romper la carga de
    #     las variables declaradas. La propiedad DATABASE_URL (@property)
    #     sigue leyendo de os.getenv, por lo que la conexión no se ve afectada.
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # =============================================================================
    # Propiedades computadas (no son campos de Pydantic, se calculan en runtime)
    # =============================================================================

    @property
    def SMTP_FROM_EFFECTIVE(self) -> str:
        """
        Remitente efectivo para los correos salientes.

        Prioriza `SMTP_FROM` si está configurado; si no, usa `SMTP_USER`.
        Esto permite autenticar con una cuenta y enviar con otra dirección
        verificada en proveedores transaccionales.
        """
        return self.SMTP_FROM or self.SMTP_USER

    @property
    def DATABASE_URL(self) -> str:
        """
        Devuelve la URL de conexión efectiva a PostgreSQL.

        Prioridad:
            1. Variable de entorno `DATABASE_URL` (definida en .env / Render).
               En Docker apunta a `@db:5432` (nombre del servicio).
               En Render apunta a la Internal URL (`@dpg-xxxx-a/...`).
            2. Si no existe, se construye dinámicamente desde DB_*.
               En local apunta a `@localhost:5432`.

        Nota:
            Aunque `extra="ignore"` hace que Pydantic NO trate DATABASE_URL
            como campo, esta propiedad la lee directamente de os.getenv
            (cargado por load_dotenv en la SECCIÓN 1). Por tanto, la URL
            de conexión sigue siendo accesible vía `settings.DATABASE_URL`.
        """
        # 1) Intentar leer directamente del entorno (.env cargado por load_dotenv)
        env_url = os.getenv("DATABASE_URL")
        if env_url:
            return env_url

        # 2) Fallback: construir DSN con las variables DB_*
        return (
            f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )


# =============================================================================
# SECCIÓN 3: Singleton de configuración via @lru_cache
# =============================================================================
@lru_cache()
def get_settings() -> Settings:
    """
    Fábrica singleton de Settings.

    Cachea la lectura/validación del .env durante toda la vida del proceso
    para evitar I/O repetitivo. Al usar @lru_cache sin argumentos, la primera
    llamada construye la instancia y las siguientes retornan la misma,
    garantizando que la configuración no cambie en runtime.
    """
    return Settings()


# =============================================================================
# SECCIÓN 4: Instancia global de configuración
# =============================================================================
# Punto de acceso único para toda la aplicación.
# Permite: from app.core.config import settings
#
# Se instancia al importar el módulo (lazy por @lru_cache en la primera llamada).
# En producción (Render), las variables se inyectan desde el panel Environment
# y NO existe archivo .env, por lo que load_dotenv simplemente no encuentra
# el archivo y Pydantic lee directamente de os.environ.
settings = get_settings()