"""
Script de inicialización de la base de datos.

Este módulo automatiza el proceso de creación y configuración inicial de la base 
de datos PostgreSQL para el AI Financial Agent. Ejecuta un proceso de tres etapas:
1. Verifica la conectividad con el servidor PostgreSQL
2. Crea la base de datos 'ai_financial_agent' si no existe
3. Aplica las migraciones de Alembic para crear el esquema de tablas

Ejecutar con: python -m app.core.init_db
"""

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys
import os

# Agregar el path del backend al sys.path para permitir la ejecución del script 
# desde cualquier directorio de trabajo, garantizando que los imports relativos 
# funcionen correctamente sin importar dónde se ejecute el comando.
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.core.config import get_settings


def crear_base_datos() -> bool:
    """
    Crea la base de datos 'ai_financial_agent' si no existe previamente.
    
    Esta función se conecta a la base de datos por defecto 'postgres' para verificar 
    la existencia de la BD objetivo y crearla si es necesario. Utiliza el nivel de 
    aislamiento AUTOCOMMIT porque las operaciones CREATE DATABASE no pueden ejecutarse 
    dentro de una transacción en PostgreSQL.
    
    Returns:
        bool: True si la base de datos existe o fue creada exitosamente, False en caso de error.
    """
    settings = get_settings()
    
    try:
        # Conexión a la BD por defecto 'postgres' (requerida para operaciones administrativas)
        conn = psycopg2.connect(
            dbname="postgres",
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            host=settings.DB_HOST,
            port=settings.DB_PORT
        )
        
        # Configurar aislamiento AUTOCOMMIT: Obligatorio para operaciones DDL como CREATE DATABASE,
        # ya que PostgreSQL no permite ejecutar estas sentencias dentro de un bloque transaccional.
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()
        
        # Verificar si la base de datos 'ai_financial_agent' ya existe consultando el catálogo del sistema.
        # Se usa sql.SQL y sql.Identifier para prevenir inyecciones SQL y manejar correctamente 
        # caracteres especiales en identificadores de base de datos.
        cur.execute(
            sql.SQL("SELECT 1 FROM pg_database WHERE datname = %s"),
            [settings.DB_NAME]
        )
        
        if cur.fetchone():
            # La base de datos ya existe, no se requiere acción adicional
            print(f"✅ La base de datos '{settings.DB_NAME}' ya existe.")
        else:
            # Crear la base de datos usando el nombre configurado en settings.DB_NAME
            # sql.Identifier asegura que el nombre sea tratado como un identificador SQL válido
            cur.execute(
                sql.SQL("CREATE DATABASE {}").format(
                    sql.Identifier(settings.DB_NAME)
                )
            )
            print(f"🎉 Base de datos '{settings.DB_NAME}' creada exitosamente.")
        
        # Cerrar cursor y conexión para liberar recursos
        cur.close()
        conn.close()
        return True
        
    except psycopg2.OperationalError as e:
        # Capturar errores de conexión (servidor caído, credenciales incorrectas, etc.)
        print(f"❌ Error conectando a PostgreSQL: {e}")
        print("💡 Verifica que PostgreSQL esté corriendo y las credenciales en .env")
        return False


def crear_tablas_alembic() -> bool:
    """
    Ejecuta las migraciones de Alembic para crear el esquema de tablas en la base de datos.
    
    Esta función invoca el comando 'upgrade head' de Alembic, que aplica todas las 
    migraciones pendientes hasta la versión más reciente (head), creando así todas 
    las tablas necesarias para el funcionamiento del AI Financial Agent.
    
    Returns:
        bool: True si las migraciones se aplicaron exitosamente, False en caso de error.
    """
    try:
        from alembic.config import Config
        from alembic import command
        
        # Cargar la configuración de Alembic desde el archivo alembic.ini
        # La ruta es relativa al directorio backend/ donde se encuentra alembic.ini
        alembic_cfg = Config("backend/alembic.ini")
        
        # Ejecutar el comando upgrade hasta la versión 'head' (última migración)
        # Esto creará todas las tablas definidas en los archivos de migración
        command.upgrade(alembic_cfg, "head")
        print("✅ Migraciones aplicadas correctamente.")
        return True
    except Exception as e:
        # Capturar cualquier error durante la ejecución de migraciones
        # (errores de sintaxis SQL, conflictos de versiones, etc.)
        print(f"❌ Error aplicando migraciones: {e}")
        return False


def verificar_conexion() -> bool:
    """
    Verifica que el servidor PostgreSQL esté accesible a nivel de red.
    
    Esta función realiza una prueba de conectividad básica usando sockets TCP,
    sin intentar autenticación ni operaciones de base de datos. Es útil para 
    detectar problemas de red o firewall antes de intentar conexiones más complejas.
    
    Returns:
        bool: True si PostgreSQL es accesible en el host y puerto configurados, False en caso contrario.
    """
    import socket
    settings = get_settings()
    try:
        # Intentar establecer una conexión TCP al host y puerto de PostgreSQL
        # Timeout de 3 segundos para evitar esperas prolongadas si el servidor no responde
        sock = socket.create_connection(
            (settings.DB_HOST, settings.DB_PORT), timeout=3
        )
        sock.close()
        print(f"✅ PostgreSQL accesible en {settings.DB_HOST}:{settings.DB_PORT}")
        return True
    except Exception:
        # Capturar errores de conexión (timeout, conexión rechazada, host no encontrado, etc.)
        print(f"❌ No se puede conectar a PostgreSQL en {settings.DB_HOST}:{settings.DB_PORT}")
        return False


def inicializar():
    """
    Orquesta el proceso completo de inicialización de la base de datos.
    
    Ejecuta secuencialmente las tres etapas de inicialización:
    1. Verificar conectividad con PostgreSQL
    2. Crear la base de datos 'ai_financial_agent' si no existe
    3. Aplicar migraciones de Alembic para crear el esquema
    
    Si alguna etapa falla, el proceso se detiene y retorna False.
    
    Returns:
        bool: True si todas las etapas se completaron exitosamente, False si alguna falló.
    """
    print("=" * 60)
    print("🚀 Inicializando AI Financial Agent - Base de Datos")
    print("=" * 60)
    
    # Etapa 1: Verificar que PostgreSQL esté accesible
    if not verificar_conexion():
        return False
    
    # Etapa 2: Crear la base de datos si no existe
    if not crear_base_datos():
        return False
    
    # Etapa 3: Aplicar migraciones de Alembic
    if not crear_tablas_alembic():
        return False
    
    # Todas las etapas completadas exitosamente
    print("=" * 60)
    print("✅ Sistema listo para usar!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    # Punto de entrada del script cuando se ejecuta directamente
    # Ejecuta el proceso de inicialización y retorna código de salida apropiado
    # (0 = éxito, 1 = error) para integración con scripts de automatización o CI/CD
    success = inicializar()
    sys.exit(0 if success else 1)