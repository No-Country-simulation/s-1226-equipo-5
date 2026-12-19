"""
Módulo de configuración centralizada de la aplicación.

Este módulo gestiona las variables de entorno y la configuración global
del backend utilizando Pydantic Settings. Garantiza la validación estricta
de tipos y proporciona un acceso eficiente y seguro a los parámetros de
configuración, incluyendo credenciales de base de datos, parámetros JWT,
configuración de correo SMTP y credenciales del administrador inicial.

Responsabilidades:
    1. Cargar variables de entorno desde el archivo .env en la raíz del proyecto.
    2. Validar tipos y valores de configuración (DB_*, SECRET_KEY, SMTP_*, ADMIN_*).
    3. Priorizar DATABASE_URL del .env (Docker) o construirla dinámicamente (local).
    4. Proveer una instancia singleton de Settings vía @lru_cache.
    5. Exponer la instancia global `settings` para importación directa.
"""

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# BaseSettings: clase base de Pydantic Settings que carga y valida variables
# de entorno y archivos .env automáticamente.
from pydantic_settings import BaseSettings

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
    ADMIN_PASSWORD) NUNCA deben hardcodearse en el repositorio; se inyectan
    vía `.env` o variables de entorno del contenedor/servidor.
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

    @property
    def SMTP_FROM_EFFECTIVE(self) -> str:
        """
        Remitente efectivo para los correos salientes.

        Prioriza `SMTP_FROM` si está configurado; si no, usa `SMTP_USER`.
        Esto permite autenticar con una cuenta y enviar con otra dirección
        verificada en proveedores transaccionales.
        """
        return self.SMTP_FROM or self.SMTP_USER

    # --------------------------------------------------------------------------
    # Propiedad computada: URL efectiva de conexión a PostgreSQL
    # --------------------------------------------------------------------------
    @property
    def DATABASE_URL(self) -> str:
        """
        Devuelve la URL de conexión efectiva a PostgreSQL.

        Prioridad:
            1. Variable de entorno `DATABASE_URL` (definida en .env).
               En Docker apunta a `@db:5432` (nombre del servicio).
            2. Si no existe, se construye dinámicamente desde DB_*.
               En local apunta a `@localhost:5432`.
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

    # --------------------------------------------------------------------------
    # Configuración interna de Pydantic Settings
    # --------------------------------------------------------------------------
    class Config:
        # Ruta absoluta al archivo .env en la raíz del proyecto.
        env_file = str(Path(__file__).resolve().parents[3] / ".env")

        # Codificación UTF-8 para manejar caracteres especiales en contraseñas.
        env_file_encoding = "utf-8"


# =============================================================================
# SECCIÓN 3: Singleton de configuración via @lru_cache
# =============================================================================
@lru_cache()
def get_settings() -> Settings:
    """
    Fábrica singleton de Settings. Cachea la lectura/validación del .env
    durante toda la vida del proceso para evitar I/O repetitivo.
    """
    return Settings()


# =============================================================================
# SECCIÓN 4: Instancia global de configuración
# =============================================================================
# Permite: from app.core.config import settings
settings = get_settings()