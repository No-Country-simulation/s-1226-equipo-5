# AI Financial Agent

Documentación del backend, en dos partes:

- [Parte 1: RF-03, control de acceso por roles](#-rf-03-control-de-acceso-por-roles-rbac)
- [Parte 2: BE-1, integración con Google Gemini](#-ai-financial-agent--be-1-integración-con-google-gemini)

---

## 🔐 RF-03: Control de Acceso por Roles (RBAC)

La [guía del frontend](frontend/README.md) cubre la instalación, las pantallas, los contratos de API y las pruebas de aceptación de la aplicación web.

Backend **AI Financial Agent** · Python + FastAPI · PostgreSQL

### 📑 Contenido

1. [Descripción](#1-descripción)
2. [Requisitos cubiertos](#2-requisitos-cubiertos)
3. [Stack tecnológico](#3-stack-tecnológico)
4. [Estructura de módulos](#4-estructura-de-módulos)
5. [Flujo de autorización](#5-flujo-de-autorización)
6. [Guards y dependencias](#6-guards-y-dependencias)
7. [Endpoints protegidos](#7-endpoints-protegidos)
8. [Códigos HTTP](#8-códigos-http)
9. [Seguridad implementada](#9-seguridad-implementada)
10. [Pruebas de aceptación](#10-pruebas-de-aceptación)
11. [Despliegue y base de datos](#11-despliegue-y-base-de-datos)

---

### 1. Descripción

Implementación del requisito funcional **RF-03 (control de acceso basado en roles)**. El sistema distingue dos perfiles oficiales, **Administrador financiero** y **Analista de operaciones**, y aplica el principio de menor privilegio.

> 💡 **En palabras simples:** es como el carné de un edificio. Todos los empleados entran, pero solo algunos abren la oficina de administración.

---

### 2. Requisitos cubiertos

| ✅ | Requisito | En palabras simples |
|---|---|---|
| ✅ | Definir los dos perfiles oficiales | Solo existen dos tipos de usuario |
| ✅ | Permitir o restringir rutas según el rol | Cada quien entra solo donde le corresponde |
| ✅ | Proteger la gestión de usuarios (con RF-04) | Solo el administrador maneja cuentas |
| ✅ | Dependencias reutilizables | El "candado" se escribe una vez y se usa en muchas rutas |
| ✅ | HTTP 401 sin autenticación válida | "No sé quién eres" |
| ✅ | HTTP 403 sin permiso | "Sé quién eres, pero no puedes pasar" |
| ✅ | No filtrar información en errores | Los errores no dan pistas a un atacante |
| ✅ | Revalidar el rol en PostgreSQL | Un cambio de rol aplica de inmediato |
| ✅ | Validar roles contra el catálogo oficial | Un rol inventado se rechaza (422) |
| ✅ | Documentar el acceso en Swagger/OpenAPI | Cualquiera puede ver qué rol pide cada ruta |

---

### 3. Stack tecnológico

| Componente | Tecnología | ¿Para qué sirve? |
|---|---|---|
| Lenguaje y framework | Python 3.11 + FastAPI 0.104.1 | Construye la API |
| Base de datos | PostgreSQL 18 (Render) | Guarda los usuarios y sus roles |
| ORM | SQLAlchemy 2.0.23 | Permite usar las tablas como clases de Python |
| Migraciones | Alembic 1.13.0 | Lleva el historial de cambios de las tablas |
| Autenticación | JWT (python-jose, HS256) | Entrega un "pase" temporal al iniciar sesión |
| Contraseñas | bcrypt (passlib) | Guarda las contraseñas cifradas en un solo sentido (hash) |
| Validación | Pydantic v2 (`field_validator`) | Revisa que los datos recibidos sean correctos |
| Despliegue | Docker + Render (Frankfurt) | Publica la aplicación en internet |

---

### 4. Estructura de módulos

```text
backend/
└── app/
    ├── api/v1/
    │   ├── dependencies.py   # 🆕 Fachada de guards (admin_only, analyst_only)
    │   └── routes_users.py   # Modificado: guards en rutas administrativas
    ├── core/
    │   ├── deps.py           # Modificado: require_role revalida el rol en BD
    │   └── roles.py          # 🆕 Catálogo oficial de roles (RoleType)
    ├── models/
    │   ├── __init__.py       # Modificado: documentación RF-03
    │   └── user.py           # Modelo User con Enum RoleType
    └── schemas/
        └── user.py           # Modificado: validación de rol con field_validator
```

> 💡 **En palabras simples:** `core` tiene las reglas, `api` las puertas, `models` las tablas y `schemas` el filtro de los datos que entran y salen.

---

### 5. Flujo de autorización

```mermaid
flowchart TD
    A[Cliente: GET /api/v1/users/ con Bearer token] --> B[1. HTTPBearer extrae el token]
    B --> C[2. Decodificar JWT: firma y expiración]
    C --> D[3. Verificar que el jti no esté revocado - RF-02]
    D --> E[4. Cargar el usuario desde PostgreSQL]
    E --> F[5. Verificar is_active]
    F --> G{6. require_role: ¿rol vigente permitido?}
    G -- Sí --> H[200 OK]
    G -- No --> I[403 Forbidden]
```

> 💡 **En palabras simples:** antes de responder, el sistema pregunta: ¿traes pase?, ¿es auténtico y vigente?, ¿fue anulado?, ¿existes?, ¿estás activo?, ¿tu rol permite entrar?

---

### 6. Guards y dependencias

El módulo `api/v1/dependencies.py` expone guards reutilizables:

| Guard | Rol requerido | Uso típico |
|---|---|---|
| `admin_only` | `ADMIN_FINANCIERO` | Rutas administrativas (CRUD de usuarios) |
| `analyst_only` | `ANALISTA_OPERACIONES` | Rutas operativas específicas |
| `any_authenticated_user` | Ambos roles | Perfil propio, consultas generales |

#### Ejemplo de uso en routers

```python
from app.api.v1.dependencies import admin_only, get_current_user

# Ruta restringida a administradores
@router.get("/admin/stats", dependencies=[Depends(admin_only)])
def admin_stats():
    return {"data": "sensitive"}

# Ruta accesible para cualquier usuario autenticado
@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
```

> 💡 **En palabras simples:** un *guard* es un portero. Se pone en la ruta y decide quién pasa antes de ejecutar la función.

---

### 7. Endpoints protegidos

| Endpoint | Método | Rol requerido | ¿Qué hace? |
|---|---|---|---|
| `/api/v1/users/` | GET | `ADMIN_FINANCIERO` | Lista todos los usuarios |
| `/api/v1/users/` | POST | `ADMIN_FINANCIERO` | Crea un usuario |
| `/api/v1/users/{user_id}` | PATCH | `ADMIN_FINANCIERO` | Actualiza un usuario |
| `/api/v1/users/{user_id}/deactivate` | PATCH | `ADMIN_FINANCIERO` | Desactiva un usuario sin borrarlo |
| `/api/v1/users/me` | GET | Cualquier rol autenticado | Muestra el perfil propio |

#### Matriz de permisos

| Operación | `ADMIN_FINANCIERO` | `ANALISTA_OPERACIONES` | Sin autenticación |
|---|:---:|:---:|:---:|
| Listar usuarios | ✅ | ❌ (403) | ❌ (401) |
| Crear usuario | ✅ | ❌ (403) | ❌ (401) |
| Actualizar usuario | ✅ | ❌ (403) | ❌ (401) |
| Desactivar usuario | ✅ | ❌ (403) | ❌ (401) |
| Ver perfil propio (`/me`) | ✅ | ✅ | ❌ (401) |
| Iniciar sesión (login) | ✅ | ✅ | ✅ (público) |
| Cerrar sesión (logout) | ✅ | ✅ | ❌ (401) |

> 💡 **En palabras simples:** ✅ puede hacerlo. **403** significa "sé quién eres, pero no tienes permiso" y **401** "primero identifícate".

---

### 8. Códigos HTTP

| Código | Significado | Cuándo se retorna |
|---|---|---|
| **200 OK** | Acceso autorizado | Usuario autenticado con rol permitido |
| **201 Created** | Recurso creado | POST exitoso con rol autorizado |
| **401 Unauthorized** | No autenticado | Token ausente, inválido, expirado o revocado |
| **403 Forbidden** | Rol insuficiente | Autenticado, pero sin el rol requerido |
| **404 Not Found** | No existe | Usuario no encontrado (operaciones de admin) |
| **422 Unprocessable Entity** | Datos inválidos | Rol no válido en `UserCreate` / `UserUpdate` |

---

### 9. Seguridad implementada

#### 9.1 Revalidación del rol en PostgreSQL
`require_role` consulta el rol vigente en cada petición protegida, no solo el dato guardado en el token. Los cambios de rol y las desactivaciones aplican de inmediato.

> 💡 El portero no confía solo en tu carné: revisa la lista actualizada.

#### 9.2 Validación de roles en schemas
`UserCreate` y `UserUpdate` aceptan únicamente los valores oficiales de `RoleType`. Cualquier otro se rechaza con 422.

> 💡 El formulario solo admite las opciones que existen.

#### 9.3 Normalización de roles
`normalize_role` compara roles sin importar si llegan como Enum o como texto.

> 💡 Traduce todo al mismo formato antes de comparar.

#### 9.4 Principio de menor privilegio
- Rol por defecto: `ANALISTA_OPERACIONES`.
- Las rutas administrativas exigen `ADMIN_FINANCIERO`.
- Las respuestas no exponen `password_hash`.
- Los mensajes de error son genéricos y no revelan si un usuario existe.

> 💡 Cada persona recibe solo los permisos que necesita.

---

### 10. Pruebas de aceptación

Define primero tus credenciales en la terminal. **No las escribas en el repositorio.**

```bash
BASE_URL="https://s-1226-equipo-5.onrender.com/api/v1"
read -p  "Correo admin: "        ADMIN_EMAIL
read -sp "Contraseña admin: "    ADMIN_PASSWORD; echo
read -p  "Correo analista: "     ANALYST_EMAIL
read -sp "Contraseña analista: " ANALYST_PASSWORD; echo

login() {
  curl -s -X POST "$BASE_URL/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])"
}

TOKEN=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD")
ANALYST_TOKEN=$(login "$ANALYST_EMAIL" "$ANALYST_PASSWORD")
```

#### Escenario 1: el admin accede a rutas restringidas → `200`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/" \
  -H "Authorization: Bearer $TOKEN"
```

#### Escenario 2: el analista no accede a rutas de admin → `403`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/" \
  -H "Authorization: Bearer $ANALYST_TOKEN"
```

#### Escenario 3: un usuario desactivado no puede iniciar sesión → `401`

Usa un usuario de prueba y cambia `3` por su ID.

```bash
curl -s -X PATCH "$BASE_URL/users/3/deactivate" \
  -H "Authorization: Bearer $TOKEN"

read -p  "Correo desactivado: " OFF_EMAIL
read -sp "Contraseña: "         OFF_PASSWORD; echo

curl -s -o /dev/null -w "%{http_code}\n" -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$OFF_EMAIL\",\"password\":\"$OFF_PASSWORD\"}"
```

#### Escenario 4: un rol inventado se rechaza → `422`

```bash
curl -s -X POST "$BASE_URL/users/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"nuevo@ejemplo.com","password":"<contraseña_de_prueba>","full_name":"Nuevo","role":"superadmin"}'
```

Respuesta esperada:

```json
{
  "detail": [
    {
      "type": "value_error",
      "loc": ["body", "role"],
      "msg": "Rol no válido: 'superadmin'. Use: Administrador financiero, Analista de operaciones"
    }
  ]
}
```

#### Escenario 5: cualquier usuario autenticado consulta `/me` → `200`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/me" \
  -H "Authorization: Bearer $ANALYST_TOKEN"
```

---

### 11. Despliegue y base de datos

#### Infraestructura

| Elemento | Valor |
|---|---|
| Proveedor | Render (Frankfurt, Alemania) |
| Servicio | `s-1226-equipo-5` (Docker) |
| Base de datos | PostgreSQL 18 administrada |
| URL pública | https://s-1226-equipo-5.onrender.com |
| Swagger | https://s-1226-equipo-5.onrender.com/docs |

#### Variables de entorno (se configuran en Render)

```env
DATABASE_URL=postgresql://<usuario>:<contraseña>@<host>/ai_financial_agent
SECRET_KEY=<generada_con_openssl_rand_hex_32>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ADMIN_EMAIL=<correo_admin>
ADMIN_PASSWORD=<contraseña_segura>
ADMIN_FULL_NAME=Administrador Financiero
```

> 💡 **En palabras simples:** son los datos secretos de la aplicación. Viven en el servidor, nunca en GitHub.

#### Proceso de despliegue

| Paso | Qué ocurre | En palabras simples |
|---|---|---|
| 1 | Push a `feature/carga-csv-a-db` | Subes tus cambios |
| 2 | Render construye la imagen Docker | Empaqueta la aplicación |
| 3 | `start.sh` verifica PostgreSQL | Comprueba que la base responde |
| 4 | `alembic upgrade head` | Actualiza las tablas |
| 5 | `Base.metadata.create_all()` | Crea tablas faltantes (respaldo) |
| 6 | Seed del administrador inicial | Crea el primer admin |
| 7 | Uvicorn inicia en el puerto 10000 | Enciende la API |
| 8 | Servicio en estado *Live* | Ya está disponible |

---

## 🤖 AI Financial Agent — BE 1: Integración con Google Gemini

Módulo backend que usa inteligencia artificial para analizar los casos de conciliación que las reglas automáticas no pueden resolver.

> 💡 **En palabras sencillas:** una empresa compara sus facturas con los pagos del banco. Cuando algo no cuadra, se le pide a Gemini que explique qué pasó, qué tan urgente es y qué hacer.

### 📑 Índice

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

### 1. El problema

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

### 2. Alcance

**Incluido**

- Modelo ORM, esquemas Pydantic, servicio de IA y router REST.
- Persistencia de cada análisis en PostgreSQL.
- Endpoints protegidos con JWT.
- Interruptor para apagar la IA sin cambiar código.

**Fuera del alcance**

- Motor de conciliación automático (BE 2).
- Análisis en segundo plano (Celery/RQ): el endpoint es síncrono.

💡 **Explicación:** BE 1 conecta la IA. Decidir automáticamente qué casos enviarle corresponde a otra tarea.

### 3. Tecnologías

| Componente | Versión | Para qué sirve |
|---|---|---|
| Python | 3.11 | Lenguaje base |
| FastAPI | 0.104.1 | Crear la API |
| SQLAlchemy | 2.0.23 | Hablar con la base de datos usando objetos |
| Pydantic | 2.5.0 | Validar datos |
| PostgreSQL | 18 | Guardar la información |
| Alembic | 1.13.0 | Migraciones de la base de datos |
| google-generativeai | 0.8.5 | SDK de Gemini (ver [pendientes](#15-estado-y-pendientes)) |
| Docker | — | Empaquetar la aplicación |
| Render | Frankfurt | Alojar la aplicación |

### 4. Arquitectura y flujo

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

### 5. Estructura de archivos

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

### 6. Instalación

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

### 7. Variables de entorno

| Variable | Tipo | Valor | Descripción |
|---|---|---|---|
| `GEMINI_API_KEY` | Secreto | `<tu_api_key>` | Clave de Google AI Studio |
| `GEMINI_MODEL_NAME` | Texto | `gemini-3.8-flash` | Modelo a utilizar |
| `GEMINI_TIMEOUT_SECONDS` | Entero | `30` | Tiempo máximo de espera |
| `AI_ANALYSIS_ENABLED` | Booleano | `true` | Enciende o apaga la IA |

> ⚠️ Nunca subas la clave real a GitHub ni la incluyas en documentos o capturas.

💡 **Explicación:** son ajustes que viven fuera del código. Puedes cambiarlos sin reprogramar.

### 8. Modelo de datos

Tabla `ai_analyses`:

| Campo | Tipo | Significado |
|---|---|---|
| `id` | Integer (PK) | Identificador del análisis |
| `reconciliation_result_id` | Integer (FK) | Caso de conciliación analizado |
| `analysis_type` | String(50) | `PARTIAL_PAYMENT`, `OVERPAYMENT`, `DUPLICATE`, `CURRENCY_MISMATCH`, `UNMATCHED`, entre otros |
| `priority` | Enum | `BAJA`, `MEDIA`, `ALTA` o `CRITICA` |
| `explanation` | Text | Qué pasó |
| `recommendation` | Text | Qué hacer |
| `summary` | Text | Resumen corto |
| `raw_gemini_response` | JSON | Respuesta original de la IA |
| `model_used` | String(50) | Modelo utilizado |
| `tokens_used` | Integer | Consumo |
| `analyzed_at` | DateTime (UTC) | Fecha del análisis |

Si se borra un resultado de conciliación, también se borran sus análisis (`ondelete="CASCADE"`).

💡 **Explicación:** es el historial de todo lo que la IA ha dicho sobre cada caso.

### 9. Capas del módulo

#### 9.1 Modelo ORM (`models/ai_analysis.py`)

Convierte la tabla `ai_analyses` en la clase `AIAnalysis`.

💡 **Analogía:** un formulario en blanco que define qué datos se guardan.

#### 9.2 Esquemas (`schemas/ai_analysis.py`)

| Esquema | Uso |
|---|---|
| `AIAnalysisRequest` | Datos que envía el cliente |
| `AIAnalysisRead` | Respuesta ligera |
| `AIAnalysisReadFull` | Incluye la respuesta cruda de Gemini |
| `AIAnalysisListResponse` | Listado paginado |

💡 **Analogía:** un portero que revisa que los datos vengan completos y con el tipo correcto.

#### 9.3 Servicio (`services/ai_service.py`)

| Función | Qué hace |
|---|---|
| `build_analysis_prompt()` | Redacta la pregunta para Gemini |
| `call_gemini()` | La envía y lee la respuesta |
| `save_ai_analysis()` | Guarda el resultado |
| `analyze_reconciliation()` | Coordina los tres pasos |

💡 **Analogía:** un intérprete entre tu aplicación y Gemini.

#### 9.4 Router (`api/v1/routes_ai.py`)

Recibe las peticiones, valida el token y convierte los errores en códigos HTTP.

💡 **Analogía:** la ventanilla de atención.

### 10. API REST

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
  "analysis_type": "CURRENCY_MISMATCH",
  "priority": "ALTA",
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
| 401 | Token ausente, inválido o revocado |
| 404 | Análisis no encontrado |
| 422 | El cuerpo no cumple el esquema |
| 503 | IA desactivada o error de Gemini |

💡 **Explicación:** con `POST` pides un análisis nuevo y con `GET` consultas uno ya hecho, sin gastar tokens.

### 11. Convenciones técnicas

**Retorno en tuplas.** Los servicios devuelven `(resultado, None)` si todo salió bien, o `(None, "mensaje")` si falló.

**Manejo de fallos.** Los errores de red, autenticación, cuota o timeout se capturan sin romper la conciliación.

**Prompt.**

- Rol: analista financiero senior especializado en conciliación.
- Contexto: fintech B2B en LATAM, mercado principal México.
- Salida obligatoria en JSON.
- Temperatura baja (`0.2`).

💡 **Explicación:** instrucciones claras y temperatura baja dan respuestas más consistentes.

### 12. Despliegue en Render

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

### 13. Pruebas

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

### 14. Seguridad y costos

- La API key se lee desde variables de entorno, nunca desde el código.
- El archivo `.env` debe estar en `.gitignore`.
- Los endpoints están protegidos con JWT.
- `tokens_used` y `model_used` permiten controlar el gasto.
- `AI_ANALYSIS_ENABLED=false` apaga la IA.
- `GEMINI_TIMEOUT_SECONDS` limita las esperas.

### 15. Estado y pendientes

El código de BE 1 figura como completado. La verificación en producción quedó en curso según las notas.

- [ ] Confirmar el despliegue en Render sin advertencias.
- [ ] Ejecutar las pruebas de extremo a extremo.
- [ ] Cambiar `gemini-2.0-flash` (modelo retirado) por `gemini-3.8-flash` en `config.py` y `.env.example`.
- [ ] Migrar de `google-generativeai` (sin soporte) al SDK `google-genai`.
- [ ] Desarrollar el motor de conciliación (BE 2).
