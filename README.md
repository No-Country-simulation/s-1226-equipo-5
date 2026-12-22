# 🔐 RF-01 y RF-02: Inicio y Cierre de Sesión

Backend **AI Financial Agent**, desarrollado con **Python + FastAPI** y **PostgreSQL**.

Los usuarios inician sesión, reciben un token JWT firmado y, al cerrar sesión, ese token queda revocado en una lista negra (*blacklist*).

## 📑 Contenido

1. [Requisitos funcionales](#-1-requisitos-funcionales)
2. [Stack tecnológico](#-2-stack-tecnológico)
3. [Estructura del proyecto](#-3-estructura-del-proyecto)
4. [Flujos de autenticación](#-4-flujos-de-autenticación)
5. [Endpoints](#-5-endpoints)
6. [Base de datos](#-6-base-de-datos)
7. [Seguridad](#-7-seguridad)
8. [Pruebas de aceptación](#-8-pruebas-de-aceptación)
9. [Despliegue en producción](#-9-despliegue-en-producción)
10. [Métricas de rendimiento](#-10-métricas-de-rendimiento)
11. [Documentación y enlaces](#-11-documentación-y-enlaces)

---

## 🎯 1. Requisitos funcionales

### RF-01: Inicio de sesión

- [x] Recibe correo y contraseña.
- [x] Valida el formato del correo, que el usuario exista, que la contraseña coincida y que la cuenta esté activa.
- [x] Devuelve el token JWT con los datos básicos del usuario y su rol.
- [x] Nunca expone `password_hash`.
- [x] Usa mensajes genéricos cuando falla.

> 💡 **En palabras simples:** es la puerta de entrada. Si tus datos son correctos, recibes un "carnet digital" (el token). Si fallan, el sistema no dice cuál dato está mal.

### RF-02: Cierre de sesión

- [x] El usuario autenticado puede cerrar su sesión.
- [x] El token queda revocado en PostgreSQL.
- [x] Un token revocado recibe `401` en los endpoints protegidos.
- [x] Los registros expirados se limpian automáticamente.

> 💡 **En palabras simples:** al salir, tu carnet se anota en una lista de "anulados". Aunque alguien lo copie, ya no sirve.

---

## 🧰 2. Stack tecnológico

| Componente | Tecnología | Para qué sirve |
|---|---|---|
| Lenguaje y framework | Python 3.11 + FastAPI 0.104.1 | Construye la API |
| Base de datos | PostgreSQL 18 (Render) | Guarda usuarios y tokens revocados |
| ORM | SQLAlchemy 2.0.23 | Permite usar las tablas como clases de Python |
| Migraciones | Alembic 1.13.0 | Lleva el historial de cambios de la base de datos |
| Autenticación | JWT (python-jose), HS256 | Crea y firma los tokens |
| Contraseñas | bcrypt (passlib) | Convierte la contraseña en un hash |
| Validación | Pydantic v2 | Revisa que los datos tengan el formato correcto |
| Despliegue | Docker + Render (Frankfurt) | Empaqueta y publica la aplicación |

---

## 🏗️ 3. Estructura del proyecto

```text
backend/
└── app/
    ├── api/v1/
    │   └── routes_auth.py      # Endpoints /login y /logout
    ├── core/
    │   ├── config.py           # Configuración (extra="ignore")
    │   ├── deps.py             # get_current_user + revisión de blacklist
    │   ├── database.py         # Engine, SessionLocal, Base
    │   └── security.py         # hash_password, create_access_token (jti)
    ├── models/
    │   ├── __init__.py         # Registra RevokedToken en metadata
    │   ├── user.py             # Modelo User
    │   └── revoked_token.py    # 🆕 Modelo de la blacklist
    ├── schemas/
    │   └── auth.py             # LoginRequest, LoginResponse, LogoutResponse
    └── services/
        └── auth_service.py     # login, revoke_token, is_token_revoked
```

> 💡 **En palabras simples:**
> - `api` recibe las peticiones.
> - `services` contiene la lógica.
> - `models` representa las tablas.
> - `schemas` define qué datos entran y salen.
> - `core` guarda la configuración y la seguridad.

---

## 🔄 4. Flujos de autenticación

### Inicio de sesión

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as API FastAPI
    participant D as PostgreSQL
    C->>A: POST /api/v1/auth/login
    A->>D: Buscar usuario por email
    D-->>A: Datos del usuario
    A->>A: Validar contraseña y estado
    A->>A: Generar JWT con jti
    A-->>C: access_token + usuario
```

### Cierre de sesión y token revocado

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as API FastAPI
    participant D as PostgreSQL
    C->>A: POST /api/v1/auth/logout (Bearer token)
    A->>A: Decodificar token y extraer jti
    A->>D: Insertar jti en revoked_tokens
    A-->>C: 200 Sesión cerrada
    C->>A: GET /api/v1/users/me (mismo token)
    A->>D: ¿El jti está revocado?
    D-->>A: Sí
    A-->>C: 401 Unauthorized
```

> 💡 **En palabras simples:** cada token tiene un número de serie único (`jti`). Al cerrar sesión se guarda ese número, y la API lo revisa en cada petición protegida.

---

## 🔑 5. Endpoints

### `POST /api/v1/auth/login`

**Petición**

```json
{
  "email": "usuario@ejemplo.com",
  "password": "<tu_contraseña>"
}
```

**Respuesta `200 OK`**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "usuario@ejemplo.com",
    "role": "ADMIN_FINANCIERO",
    "is_active": true
  }
}
```

**Respuesta `401 Unauthorized`**

```json
{ "detail": "Credenciales incorrectas" }
```

**Contenido del token (claims)**

| Claim | Ejemplo | Significado |
|---|---|---|
| `sub` | `"1"` | ID del usuario |
| `role` | `"ADMIN_FINANCIERO"` | Rol |
| `iat` | fecha en formato Unix | Cuándo se creó |
| `exp` | fecha en formato Unix | Cuándo vence |
| `jti` | UUID4 | Número de serie del token |

> 💡 **En palabras simples:** el contenido del token se puede leer, pero no modificar sin que la firma falle. Por eso no se guardan secretos dentro.

### `POST /api/v1/auth/logout`

**Encabezado:** `Authorization: Bearer <access_token>`

**Respuesta `200 OK`**

```json
{
  "message": "Sesión cerrada exitosamente.",
  "revoked_at": "2026-12-22T15:30:00Z"
}
```

**Respuesta `401 Unauthorized`**

```json
{ "detail": "Token revocado: la sesión fue cerrada" }
```

---

## 🗄️ 6. Base de datos

### 6.1 Tabla `revoked_tokens`

| Columna | Tipo | Descripción | En palabras simples |
|---|---|---|---|
| `id` | INTEGER (PK, autoincremental) | Identificador único del registro | El número de fila |
| `jti` | VARCHAR(36) UNIQUE | ID único del token revocado | El número de serie anulado |
| `user_id` | INTEGER | Usuario propietario (auditoría) | De quién era |
| `revoked_at` | TIMESTAMP WITH TIME ZONE | Fecha y hora UTC de revocación | Cuándo se cerró la sesión |
| `expires_at` | TIMESTAMP WITH TIME ZONE | Expiración original del token | Desde cuándo se puede borrar |

### 6.2 Índices

| Índice | Uso | En palabras simples |
|---|---|---|
| `ix_revoked_tokens_id` | Clave primaria | Encuentra una fila por su número |
| `ix_revoked_tokens_jti` (UNIQUE) | Validación del token | Busca rápido y evita duplicados |
| `ix_revoked_tokens_user_id` | Consultas por usuario | Lista las revocaciones de una persona |

### 6.3 Migración con Alembic

| Dato | Valor |
|---|---|
| Revision ID | `a1b2c3d4e5f6` |
| Revisa (anterior) | `b0553b0235d8` |
| Fecha | 2026-12-22 |
| Cambio | Crea la tabla `revoked_tokens` (RF-02) |

**Aplicar los cambios a la base de datos**

```bash
# 1. Ver la versión actual
alembic current

# 2. Aplicar las migraciones pendientes
alembic upgrade head

# 3. Verificar la tabla
psql "$DATABASE_URL" -c "\d revoked_tokens"
```

> 💡 **En palabras simples:** una migración es como un "commit" de la base de datos. `upgrade head` la pone al día con la última versión.

---

## 🛡️ 7. Seguridad

| Medida | Detalle | En palabras simples |
|---|---|---|
| Hash de contraseñas | bcrypt con salt único | Nunca se guarda la contraseña real |
| Comparación | Tiempo constante | El tiempo de respuesta no da pistas sobre la contraseña |
| Firma JWT | HS256 | Detecta tokens alterados |
| `SECRET_KEY` | Variable de entorno | La llave no está en el código |
| Expiración | Configurable (30 min por defecto) | El token caduca solo |
| Revocación | `jti` en blacklist | Permite cerrar sesión de verdad |
| Limpieza | En cada logout | La tabla no crece sin control |
| Anti-enumeración | Mensaje genérico | No revela si un correo existe |
| CORS | `localhost:3000`, `5173`, `8080` | Solo esos frontends pueden llamar desde el navegador |

---

## 🧪 8. Pruebas de aceptación

Define las credenciales en tu terminal. **No las escribas en el repositorio.**

```bash
export API=https://s-1226-equipo-5.onrender.com
export TEST_EMAIL="correo_de_prueba"
export TEST_PASSWORD="contraseña_de_prueba"
```

**1. Login correcto** (esperado: `200` con `access_token`)

```bash
curl -X POST "$API/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$TEST_EMAIL\",\"password\":\"$TEST_PASSWORD\"}"
```

**2. Credenciales inválidas** (esperado: `401` con mensaje genérico)

```bash
curl -X POST "$API/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"falso@ejemplo.com","password":"incorrecta"}'
```

**3. Logout** (esperado: `200` con `revoked_at`)

```bash
curl -X POST "$API/api/v1/auth/logout" \
  -H "Authorization: Bearer <TOKEN>"
```

**4. Reutilizar el token revocado** (esperado: `401`)

```bash
curl "$API/api/v1/users/me" \
  -H "Authorization: Bearer <TOKEN_REVOCADO>"
```

**5. Verificar en la base de datos** (esperado: aparece el `jti`)

```bash
psql "$DATABASE_URL" -c "SELECT jti, user_id, revoked_at FROM revoked_tokens;"
```

---

## 🚀 9. Despliegue en producción

| Elemento | Valor |
|---|---|
| Proveedor | Render (Frankfurt) |
| Servicio | `s-1226-equipo-5` (Docker) |
| Base de datos | PostgreSQL 18 administrado |
| URL pública | https://s-1226-equipo-5.onrender.com |
| Puerto | 10000 |

### Variables de entorno

```env
DATABASE_URL=postgresql://<usuario>:<clave>@<host>/ai_financial_agent
SECRET_KEY=<generada con: openssl rand -hex 32>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ADMIN_EMAIL=<correo_del_administrador>
ADMIN_PASSWORD=<contraseña_segura>
ADMIN_FULL_NAME=Administrador Financiero
```

### Proceso de despliegue

1. Haces *push* a la rama `feature/carga-csv-a-db`.
2. Render detecta el cambio y construye la imagen Docker.
3. `start.sh` comprueba la conexión con PostgreSQL.
4. Aplica las migraciones con `alembic upgrade head`.
5. Ejecuta `Base.metadata.create_all()` como respaldo.
6. Crea o actualiza el administrador inicial.
7. Uvicorn arranca y el servicio queda *Live*.

### Log de un despliegue exitoso

```text
[start] DATABASE_URL definida: SÍ
[start] PostgreSQL disponible ✔ (intento 1/20)
INFO  [alembic.runtime.migration] Running upgrade b0553b0235d8 -> a1b2c3d4e5f6,
      add revoked_tokens table for logout (RF-02)
[startup] Tablas verificadas/creadas automáticamente.
[seed] Usuario admin existente actualizado.
INFO:     Uvicorn running on http://0.0.0.0:10000
==> Your service is live 🎉
```

---

## 📊 10. Métricas de rendimiento

| Operación | Tiempo promedio |
|---|---|
| Login (validación + emisión de JWT) | ~50 ms |
| Logout (inserción en blacklist) | ~20 ms |
| Verificación de token (endpoint protegido) | ~15 ms |
| Búsqueda en blacklist (índice UNIQUE en `jti`) | O(log n) |

> 💡 **En palabras simples:** `ms` son milésimas de segundo. `O(log n)` significa que la búsqueda sigue siendo rápida aunque la tabla crezca mucho.

---

## 📚 11. Documentación y enlaces

| Recurso | Enlace |
|---|---|
| Swagger | https://s-1226-equipo-5.onrender.com/docs |
| ReDoc | https://s-1226-equipo-5.onrender.com/redoc |
| OpenAPI JSON | https://s-1226-equipo-5.onrender.com/openapi.json |
| Health check | https://s-1226-equipo-5.onrender.com/health |
| Repositorio | https://github.com/No-Country-simulation/s-1226-equipo-5 |

El *health check* debe responder:

```json
{ "status": "ok", "database": "connected" }
```
