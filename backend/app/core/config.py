"""
Módulo de configuración centralizada de la aplicación.

Este módulo gestiona las variables de entorno y la configuración global 
del backend utilizando Pydantic Settings. Garantiza la validación estricta 
de tipos y proporciona un acceso eficiente y seguro a los parámetros de 
configuración, especialmente las credenciales de conexión a la base de datos.

Responsabilidades:
    1. Cargar variables de entorno desde el archivo .env en la raíz del proyecto
    2. Validar tipos y valores de configuración (DB_HOST, DB_PORT, etc.)
    3. Construir la URL de conexión a PostgreSQL (DATABASE_URL)
    4. Proveer una instancia singleton de Settings via @lru_cache

Alineación con el documento AI_Financial_Agent_mary.pdf:
    - Stack sugerido: Backend Python, FastAPI + PostgreSQL + SQLAlchemy
    - Principio 12-factor app: configuración en variables de entorno, nunca hardcodeada
    - El .env debe estar en .gitignore; compartir solo .env.example con placeholders
"""

# =============================================================================
# IMPORTS: dependencias externas y estándar
# =============================================================================
# pydantic_settings: framework de validación de configuración basado en Pydantic
# Hereda de BaseSettings para cargar automáticamente variables de entorno
from pydantic_settings import BaseSettings

# lru_cache: decorador del módulo functools para implementar patrón Singleton
# Cachea el resultado de la función get_settings() para evitar relecturas del .env
from functools import lru_cache

# python-dotenv: carga variables de entorno desde un archivo .env específico
# Necesario porque Pydantic Settings busca .env en el cwd, no en la raíz del proyecto
from dotenv import load_dotenv

# pathlib: manipulación de rutas de sistema de forma cross-platform
# Usado para construir la ruta absoluta al .env desde la ubicación de este archivo
from pathlib import Path

# os: acceso a variables de entorno del sistema operativo
# Usado como fallback si el .env no existe o no tiene alguna variable
import os


# =============================================================================
# SECCIÓN 1: Carga explícita del .env desde la raíz del proyecto
# =============================================================================
# Problema resuelto:
#   Pydantic Settings con `env_file = ".env"` busca el archivo en el directorio
#   de trabajo actual (backend/), pero nuestro .env está en la raíz del proyecto
#   (S1226_EQUIPO_5_AI_Financial_Agent/.env).
#
# Solución:
#   Usar load_dotenv() con la ruta absoluta calculada desde __file__:
#   - __file__ = backend/app/core/config.py
#   - parents[3] = S1226_EQUIPO_5_AI_Financial_Agent/ (raíz del proyecto)
#   - override=True: las variables del .env ganan sobre las del sistema
#
# Esto asegura que las variables DB_USER, DB_PASSWORD, etc. estén en os.environ
# ANTES de que Pydantic las lea, evitando el UnicodeDecodeError por contraseñas
# corruptas de variables del sistema Windows.
load_dotenv(
    Path(__file__).resolve().parents[3] / ".env",
    override=True,
)


# =============================================================================
# SECCIÓN 2: Clase Settings - validación y construcción de configuración
# =============================================================================
class Settings(BaseSettings):
    """
    Clase de configuración que hereda de BaseSettings de Pydantic.
    
    Automáticamente carga, parsea y valida las variables de entorno desde el 
    archivo '.env' (ubicado en la raíz del proyecto) o del sistema operativo, 
    asignando valores por defecto seguros diseñados para entornos de desarrollo local.
    
    Validación de tipos:
        - DB_PORT: int (rechaza strings no numéricos)
        - DB_HOST, DB_USER, DB_PASSWORD, DB_NAME: str (siempre strings)
    
    Valores por defecto:
        - Diseñados para desarrollo local con PostgreSQL en localhost
        - En producción, sobrescribir via variables de entorno o .env
        - NUNCA hardcodear credenciales reales en el repositorio
    """
    
    # --------------------------------------------------------------------------
    # Parámetros de conexión a la base de datos PostgreSQL
    # --------------------------------------------------------------------------
    # Estos valores se leen en este orden de prioridad:
    #   1. Variables de entorno del sistema (os.environ)
    #   2. Archivo .env en la raíz del proyecto (cargado por load_dotenv arriba)
    #   3. Valores por defecto definidos aquí (desarrollo local)
    
    DB_HOST: str = "localhost"
    """Hostname o IP del servidor PostgreSQL. Default: localhost (desarrollo)"""
    
    DB_PORT: int = 5432
    """Puerto TCP del servidor PostgreSQL. Default: 5432 (estándar)"""
    
    DB_USER: str = "postgres"
    """Usuario de autenticación en PostgreSQL. Default: postgres (superusuario)"""
    
    DB_PASSWORD: str = ""
    """
    Contraseña del usuario PostgreSQL.
    
    ⚠️ CRÍTICO: 
        - NUNCA dejar valores reales en el repositorio
        - El .env debe estar en .gitignore
        - Si la contraseña contiene caracteres especiales ($, @, #, ñ, tildes),
          load_dotenv los maneja correctamente siempre que el .env esté en UTF-8
    """
    
    DB_NAME: str = "ai_financial_agent"
    """Nombre de la base de datos del proyecto AI Financial Agent"""
    
    # --------------------------------------------------------------------------
    # Propiedad computada: construcción dinámica de la URL de conexión
    # --------------------------------------------------------------------------
    @property
    def DATABASE_URL(self) -> str:
        """
        Propiedad computada que construye dinámicamente la URL de conexión 
        a la base de datos (Data Source Name - DSN) en el formato estándar 
        requerido por ORMs como SQLAlchemy o controladores como psycopg2.
        
        Formato:
            postgresql://{user}:{password}@{host}:{port}/{dbname}
        
        Ejemplo:
            postgresql://postgres:L0nd0n2026POSTGRE@localhost:5432/ai_financial_agent
        
        Returns:
            str: La cadena de conexión completa y formateada para PostgreSQL.
        
        Nota de seguridad:
            - La contraseña NO se expone en logs (ver env.py de Alembic)
            - Si usaras asyncpg (async), el prefijo sería 'postgresql+asyncpg://'
        """
        return (
            f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )
    
    # --------------------------------------------------------------------------
    # Clase Config interna: configuración de Pydantic Settings
    # --------------------------------------------------------------------------
    class Config:
        """
        Clase de configuración interna de Pydantic Settings.
        
        Especifica el origen y codificación del archivo de variables de entorno.
        
        Atributos:
            env_file: Ruta absoluta al archivo .env en la raíz del proyecto.
                      Calculada dinámicamente desde la ubicación de este archivo
                      para ser portable entre entornos (desarrollo, CI, producción).
            
            env_file_encoding: Codificación del archivo .env.
                              UTF-8 es el estándar; evita errores de decodificación
                              con caracteres especiales en contraseñas.
        """
        env_file = str(Path(__file__).resolve().parents[3] / ".env")
        env_file_encoding = "utf-8"


# =============================================================================
# SECCIÓN 3: Singleton de configuración via @lru_cache
# =============================================================================
@lru_cache()
def get_settings() -> Settings:
    """
    Función fábrica que devuelve una instancia única (singleton) de la clase Settings.
    
    El decorador @lru_cache() implementa el patrón Singleton a nivel de función, 
    asegurando que la lectura, parseo y validación del archivo '.env' se ejecute 
    una sola vez durante el ciclo de vida de la aplicación. Esto optimiza 
    significativamente el rendimiento y evita sobrecarga de I/O innecesaria 
    en cada solicitud o módulo que requiera acceso a la configuración.
    
    Uso típico:
        from app.core.config import get_settings
        settings = get_settings()
        engine = create_engine(settings.DATABASE_URL)
    
    Cache invalidation:
        - El cache persiste durante toda la vida del proceso Python
        - Para recargar (ej: tests), usar get_settings.cache_clear()
    
    Returns:
        Settings: La instancia en caché de la configuración global de la aplicación.
    """
    return Settings()