"""
Punto de entrada de la aplicación FastAPI (AI Financial Agent).

Este módulo instancia la aplicación web, define la metadata para la
documentación automática (Swagger/OpenAPI) y expone los endpoints base
de diagnóstico. Es el ASGI application que levanta Uvicorn.

Alineación con AI_Financial_Agent_mary.pdf:
    - Stack sugerido: Backend Python, FastAPI (Swagger/OpenAPI).
    - Objetivo de impacto: Validación Técnica → el /health confirma que
      la API y la base PostgreSQL responden.
    - Frontend React/Next.js aparte → se habilita CORS para el origen local.

Ejecución (desde backend/):
    uvicorn app.main:app --reload
"""

# =============================================================================
# IMPORTS
# =============================================================================
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.core.database import engine


# =============================================================================
# SECCIÓN 1: Instancia de la aplicación FastAPI
# =============================================================================
app = FastAPI(
    title="AI Financial Agent API",
    description="API para conciliación inteligente de pagos",
    version="1.0.0",
)


# =============================================================================
# SECCIÓN 2: Middleware de CORS (puente con el frontend del PDF)
# =============================================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # Next.js dev
        "http://localhost:5173",   # Vite / React dev
        "http://localhost:8080",   # Alternativa común
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# SECCIÓN 3: Endpoints base de diagnóstico
# =============================================================================
@app.get("/")
def root():
    """
    Endpoint raíz de bienvenida.

    Devuelve metadatos mínimos de la API y la ruta a la documentación
    interactiva. Útil para confirmar que el servicio está en línea.
    """
    return {
        "message": "AI Financial Agent API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    """
    Health check con validación de base de datos (Validación Técnica del PDF).

    Ejecuta un SELECT 1 contra PostgreSQL para confirmar que el engine,
    el pool de conexiones y las credenciales del .env de la raíz funcionan
    de punta a punta.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "degraded", "database": "error", "detail": str(e)}