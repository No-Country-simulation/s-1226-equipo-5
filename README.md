# 🤖 AI Financial Agent — BE 1: Integración con Google Gemini

Módulo backend que usa inteligencia artificial para analizar los casos de conciliación que las reglas automáticas no pueden resolver.

> 💡 **En palabras sencillas:** una empresa compara sus facturas con los pagos del banco. Cuando algo no cuadra, se le pide a Gemini que explique qué pasó, qué tan urgente es y qué hacer.

## 📑 Índice

1. [El problema](#1-el-problema)
2. [Alcance](#2-alcance)
3. [Tecnologías](#3-tecnologías)
4. [Arquitectura y flujo](#4-arquitectura-y-flujo)
5. [Estructura de archivos](#5-estructura-de-archivos)
6. [Instalación](#6-instalación)
7. [Variables de entorno](#7-variables-de-entorno)
8. [Modelo de datos](#8-modelo-de-datos)
9. [Capas del módulo](#9-capas-del-módulo)
10. [API REST](#10-api-rest)
11. [Convenciones técnicas](#11-convenciones-técnicas)
12. [Despliegue en Render](#12-despliegue-en-render)
13. [Pruebas](#13-pruebas)
14. [Seguridad y costos](#14-seguridad-y-costos)
15. [Estado y pendientes](#15-estado-y-pendientes)

---

## 1. El problema

Los datos llegan dispersos: un Excel con facturas y un extracto bancario con pagos, con diferencias de fechas, montos, referencias y monedas.

| Factura | Pago | Monto | Resultado |
|---|---|---|---|
| FACT-0059 | PAG-00079 | 122,818.64 MXN vs. 122,818.64 MXN | ✅ Conciliado |
| FACT-0068 | PAG-00088 | 245,236.93 MXN vs. 245,236.93 COP | ❌ Diferencia de moneda |

| Solo con reglas | Con IA |
|---|---|
| Detecta coincidencias exactas | Interpreta casos ambiguos |
| Todo se revisa a mano | Prioriza los casos críticos |
| No explica el porqué | Da una explicación legible |

💡 **Explicación:** en el segundo ejemplo el número es igual, pero no es la misma plata. La IA ayuda a detectar y explicar ese tipo de casos.

## 2. Alcance

**Incluido**

- Modelo ORM, esquemas Pydantic, servicio de IA y router REST.
- Persistencia de cada análisis en PostgreSQL.
- Endpoints protegidos con JWT.
- Interruptor para apagar la IA sin cambiar código.

**Fuera del alcance**

- Motor de conciliación automático (BE 2).
- Análisis en segundo plano (Celery/RQ): el endpoint es síncrono.

💡 **Explicación:** BE 1 conecta la IA. Decidir automáticamente qué casos enviarle corresponde a otra tarea.

## 3. Tecnologías

| Componente | Versión | Para qué sirve |
|---|---|---|
| Python | 3.11 | Lenguaje base |
| FastAPI | 0.104.1 | Crear la API |
| SQLAlchemy | 2.0.23 | Hablar con la base de datos usando objetos |
| Pydantic | 2.5.0 | Validar datos |
| PostgreSQL | 18 | Guardar la información |
| Alembic | 1.13.0 | Migraciones de la base de datos |
| google-generativeai | 0.8.3 | SDK de Gemini (ver [pendientes](#15-estado-y-pendientes)) |
| Docker | — | Empaquetar la aplicación |
| Render | Frankfurt | Alojar la aplicación |

## 4. Arquitectura y flujo

```mermaid
flowchart TD
    A[Usuario sube facturas y extractos] --> B[Motor de conciliación por reglas]
    B -->|Coincidencia exacta| C[Conciliado sin IA]
    B -->|Caso ambiguo| D[ai_service.py]
    D --> E[Construye el prompt]
    E --> F[Llama a Gemini]
    F --> G[Guarda en ai_analyses]
    G --> H[El analista ve explicación, prioridad y recomendación]
```

💡 **Explicación:** primero actúan las reglas. La IA solo entra cuando hay dudas, y así se gastan menos tokens. En BE 1 el análisis se solicita llamando al endpoint.

## 5. Estructura de archivos

```text
backend/
├── app/
│   ├── api/v1/routes_ai.py     # Nuevo: endpoints de IA
│   ├── core/config.py          # Variables GEMINI_*
│   ├── models/
│   │   ├── __init__.py         # Registra AIAnalysis
│   │   └── ai_analysis.py      # Nuevo: modelo ORM
│   ├── schemas/ai_analysis.py  # Nuevo: validación
│   ├── services/ai_service.py  # Nuevo: lógica con Gemini
│   └── main.py                 # Registra el router
├── .env.example
└── requirements.txt
```

💡 **Explicación:** cada carpeta tiene una sola responsabilidad, así es más fácil encontrar y corregir errores.

## 6. Instalación

```powershell
cd backend
pip install -r requirements.txt
# Crea el archivo .env con las variables de la sección 7
uvicorn app.main:app --reload
```

Verificación rápida de importaciones:

```powershell
python -c "from app.schemas.ai_analysis import AIAnalysisRead, AIAnalysisRequest; print('Esquemas OK')"
python -c "from app.services.ai_service import analyze_reconciliation; print('Servicio OK')"
```

💡 **Explicación:** se instalan las librerías, se configuran las claves y se enciende el servidor.

## 7. Variables de entorno

| Variable | Tipo | Valor | Descripción |
|---|---|---|---|
| `GEMINI_API_KEY` | Secreto | `<tu_api_key>` | Clave de Google AI Studio |
| `GEMINI_MODEL_NAME` | Texto | `gemini-3.8-flash` | Modelo a utilizar |
| `GEMINI_TIMEOUT_SECONDS` | Entero | `30` | Tiempo máximo de espera |
| `AI_ANALYSIS_ENABLED` | Booleano | `true` | Enciende o apaga la IA |

> ⚠️ Nunca subas la clave real a GitHub ni la incluyas en documentos o capturas.

💡 **Explicación:** son ajustes que viven fuera del código. Puedes cambiarlos sin reprogramar.

## 8. Modelo de datos

Tabla `ai_analyses`:

| Campo | Tipo | Significado |
|---|---|---|
| `id` | Integer (PK) | Identificador del análisis |
| `reconciliation_result_id` | Integer (FK) | Caso de conciliación analizado |
| `analysis_type` | String(50) | `discrepancy`, `duplicate`, `partial_payment`, `unmatched`, etc. |
| `priority` | String(20) | `alta`, `media` o `baja` |
| `explanation` | Text | Qué pasó |
| `recommendation` | Text | Qué hacer |
| `summary` | Text | Resumen corto |
| `raw_gemini_response` | JSON | Respuesta original de la IA |
| `model_used` | String(50) | Modelo utilizado |
| `tokens_used` | Integer | Consumo |
| `analyzed_at` | DateTime (UTC) | Fecha del análisis |

Si se borra un resultado de conciliación, también se borran sus análisis (`ondelete="CASCADE"`).

💡 **Explicación:** es el historial de todo lo que la IA ha dicho sobre cada caso.

## 9. Capas del módulo

### 9.1 Modelo ORM (`models/ai_analysis.py`)

Convierte la tabla `ai_analyses` en la clase `AIAnalysis`.

💡 **Analogía:** un formulario en blanco que define qué datos se guardan.

### 9.2 Esquemas (`schemas/ai_analysis.py`)

| Esquema | Uso |
|---|---|
| `AIAnalysisRequest` | Datos que envía el cliente |
| `AIAnalysisRead` | Respuesta ligera |
| `AIAnalysisReadFull` | Incluye la respuesta cruda de Gemini |
| `AIAnalysisListResponse` | Listado paginado |

💡 **Analogía:** un portero que revisa que los datos vengan completos y con el tipo correcto.

### 9.3 Servicio (`services/ai_service.py`)

| Función | Qué hace |
|---|---|
| `build_analysis_prompt()` | Redacta la pregunta para Gemini |
| `call_gemini()` | La envía y lee la respuesta |
| `save_ai_analysis()` | Guarda el resultado |
| `analyze_reconciliation()` | Coordina los tres pasos |

💡 **Analogía:** un intérprete entre tu aplicación y Gemini.

### 9.4 Router (`api/v1/routes_ai.py`)

Recibe las peticiones, valida el token y convierte los errores en códigos HTTP.

💡 **Analogía:** la ventanilla de atención.

## 10. API REST

Ambos endpoints requieren `Authorization: Bearer <token>`.

| Método | Ruta | Función |
|---|---|---|
| `POST` | `/api/v1/ai/analyze` | Solicitar un análisis |
| `GET` | `/api/v1/ai/analysis/{analysis_id}` | Consultar un análisis guardado |

**Petición**

```json
{
  "reconciliation_result_id": 1,
  "reconciliation_data": {
    "invoice_amount": 245236.93,
    "payment_amount": 245236.93,
    "invoice_currency": "MXN",
    "payment_currency": "COP",
    "difference": 0.00,
    "invoice_ref": "FACT-0068",
    "payment_ref": "PAG-00088"
  }
}
```

**Respuesta de ejemplo (201 Created)**

```json
{
  "id": 1,
  "reconciliation_result_id": 1,
  "analysis_type": "anomaly",
  "priority": "alta",
  "explanation": "Los importes coinciden numéricamente pero las monedas difieren...",
  "recommendation": "Verificar tipo de cambio aplicado...",
  "summary": "Discrepancia de divisa: mismo importe nominal en monedas distintas.",
  "model_used": "gemini-3.8-flash",
  "tokens_used": 850,
  "analyzed_at": "2026-12-31T18:45:00"
}
```

| Código | Significado |
|---|---|
| 200 | Consulta exitosa |
| 201 | Análisis creado |
| 400 | Datos de entrada inválidos |
| 401 | Token ausente, inválido o revocado |
| 422 | El cuerpo no cumple el esquema |
| 503 | IA desactivada o error de Gemini |

💡 **Explicación:** con `POST` pides un análisis nuevo y con `GET` consultas uno ya hecho, sin gastar tokens.

## 11. Convenciones técnicas

**Retorno en tuplas.** Los servicios devuelven `(resultado, None)` si todo salió bien, o `(None, "mensaje")` si falló.

**Manejo de fallos.** Los errores de red, autenticación, cuota o timeout se capturan sin romper la conciliación.

**Prompt.**

- Rol: analista financiero senior especializado en conciliación.
- Contexto: fintech B2B en LATAM, mercado principal México.
- Salida obligatoria en JSON.
- Temperatura baja (`0.2`).

💡 **Explicación:** instrucciones claras y temperatura baja dan respuestas más consistentes.

## 12. Despliegue en Render

| Recurso | Valor |
|---|---|
| Servicio | `s-1226-equipo-5` (Docker, Frankfurt) |
| Base de datos | `ai-financial-db` (PostgreSQL 18) |
| URL | https://s-1226-equipo-5.onrender.com |
| Swagger | https://s-1226-equipo-5.onrender.com/docs |

1. En el servicio, abre **Environment**, agrega las cuatro variables y marca la clave como secreta.
2. Guarda con **Save only** si el código aún no está listo.
3. En **Settings → Branch**, selecciona `BE-1-Configurar-integracion-con-Gemini` para probarla (o usa **Manual Deploy** del commit).
4. Revisa las pestañas **Events** y **Logs**.
5. Tras aprobar el PR, regresa Render a la rama original (`main` o `development`).

Mensajes esperados en los logs:

```text
[startup] Conexión a PostgreSQL verificada correctamente.
[AI SERVICE] Cliente de Gemini configurado correctamente.
Application startup complete.
```

💡 **Explicación:** Render toma el código de GitHub, lo construye y lo publica en internet. En el plan gratuito, la primera petición puede tardar entre 50 y 60 segundos.

## 13. Pruebas

| # | Prueba | Cómo | Resultado esperado |
|---|---|---|---|
| 1 | Salud | `GET /health` | `{"status":"ok","database":"connected"}` |
| 2 | Swagger | Abrir `/docs` | Aparecen los endpoints de IA |
| 3 | Login | `POST /api/v1/auth/login` | Token JWT |
| 4 | Análisis | `POST /api/v1/ai/analyze` | HTTP 201 |
| 5 | Base de datos | Consulta SQL | Registro guardado |

```sql
SELECT id, reconciliation_result_id, analysis_type, priority, model_used, tokens_used
FROM ai_analyses
ORDER BY id DESC
LIMIT 5;
```

💡 **Explicación:** se prueba de afuera hacia adentro: servidor, documentación, acceso, IA y datos.

## 14. Seguridad y costos

- La API key se lee desde variables de entorno, nunca desde el código.
- El archivo `.env` debe estar en `.gitignore`.
- Los endpoints están protegidos con JWT.
- `tokens_used` y `model_used` permiten controlar el gasto.
- `AI_ANALYSIS_ENABLED=false` apaga la IA.
- `GEMINI_TIMEOUT_SECONDS` limita las esperas.

## 15. Estado y pendientes

El código de BE 1 figura como completado. La verificación en producción quedó en curso según las notas.

- [ ] Confirmar el despliegue en Render sin advertencias.
- [ ] Ejecutar las pruebas de extremo a extremo.
- [ ] Cambiar el valor por defecto del modelo en `config.py` y `.env.example` si aún dice `gemini-1.5-flash` (modelo ya retirado).
- [ ] Migrar de `google-generativeai` (sin soporte) al SDK `google-genai`.
- [ ] Desarrollar el motor de conciliación (BE 2).
