"""
Módulo de configuración y gestión de la base de datos.

Este módulo inicializa el motor de base de datos (Engine), la fábrica de sesiones 
(SessionLocal) y la clase base para los modelos ORM utilizando SQLAlchemy. 
También proporciona una función de dependencia (get_db) para gestionar el ciclo 
de vida de las conexiones de manera segura y eficiente, previniendo fugas de memoria.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Importamos la configuración centralizada para obtener la URL de conexión
from app.core.config import get_settings

# Obtenemos la instancia única de configuración (gracias a @lru_cache)
settings = get_settings()

# Creación del motor de base de datos (Engine).
# El Engine es el punto de partida de cualquier aplicación SQLAlchemy, ya que 
# gestiona el pool de conexiones y el dialecto de la base de datos.
# echo=False: Desactiva el registro (logging) de las consultas SQL en la consola. 
# Se recomienda mantenerlo en False para entornos de producción para optimizar 
# el rendimiento y evitar la exposición de datos sensibles en los logs.
engine = create_engine(settings.DATABASE_URL, echo=False)

# Fábrica de sesiones configurada con parámetros de seguridad y control explícito.
# autocommit=False: Obliga a que las transacciones se confirmen (commit) explícitamente, 
# evitando modificaciones accidentales en la base de datos.
# autoflush=False: Evita que SQLAlchemy envíe cambios pendientes a la base de datos 
# automáticamente antes de cada consulta, dando al desarrollador control total sobre cuándo persistir los datos.
# bind=engine: Vincula esta fábrica de sesiones al motor de base de datos creado anteriormente.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Clase base para la definición de modelos ORM (Mapeo Objeto-Relacional).
# Todos los modelos de la aplicación (ej. User, Transaction) heredarán de esta clase,
# lo que les permite mapear atributos de Python a tablas de la base de datos.
Base = declarative_base()


def get_db():
    """
    Función de dependencia para la inyección de sesiones de base de datos.
    
    Diseñada para ser utilizada como dependencia en frameworks como FastAPI 
    (ej. `Depends(get_db)`). Crea una nueva sesión para cada solicitud HTTP 
    y garantiza su cierre adecuado al finalizar, independientemente de si 
    la solicitud fue exitosa o lanzó una excepción.
    
    Yields:
        Session: Una instancia de sesión de SQLAlchemy activa y lista para usar.
    """
    # Se instancia una nueva sesión local para la solicitud actual
    db = SessionLocal()
    try:
        # Se cede el control al endpoint o función que solicitó la dependencia
        yield db
    finally:
        # El bloque finally garantiza que la sesión se cierre siempre, 
        # devolviendo la conexión al pool de conexiones del Engine y 
        # previniendo fugas de recursos (connection leaks) en la aplicación.
        db.close()