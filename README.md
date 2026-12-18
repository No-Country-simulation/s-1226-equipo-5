# AI Financial Agent — Backend

Backend del proyecto **AI Financial Agent** (S1226_EQUIPO_5), construido con **Python + FastAPI** y **PostgreSQL**, ejecutado con **Docker Compose**.

AI Financial Agent gestiona información financiera sensible (facturación, cuentas por cobrar, movimientos bancarios, conciliaciones y revisiones humanas). Por eso el primer módulo implementado es el de **Autenticación y Gestión de Usuarios**, que protege el resto del sistema.

---

## Tabla de contenido

1. [Stack tecnológico](#1-stack-tecnológico)
2. [Estructura del proyecto](#2-estructura-del-proyecto)
3. [Módulo de autenticación y gestión de usuarios](#3-módulo-de-autenticación-y-gestión-de-usuarios)
4. [Cómo se desarrolló el módulo (paso a paso)](#4-cómo-se-desarrolló-el-módulo-paso-a-paso)
5. [Estructura de la base de datos](#5-estructura-de-la-base-de-datos)
6. [Endpoints de la API](#6-endpoints-de-la-api)
7. [Seguridad](#7-seguridad)
8. [Ejecución con Docker](#8-ejecución-con-docker)
9. [Pruebas del módulo](#9-pruebas-del-módulo)
10. [Criterios de aceptación](#10-criterios-de-aceptación)
11. [Fuera de alcance](#11-fuera-de-alcance)

---

## 1. Stack tecnológico

| Capa | Tecnología | Para qué se usa |
| --- | --- | --- |
| API | FastAPI | Framework web, validación y documentación automática (Swagger / OpenAPI) |
| Base de datos | PostgreSQL | Persistencia de usuarios, roles y tokens de recuperación |
| Migraciones | Alembic | Versionado del esquema de la base de datos |
| Hash de contraseñas | `passlib[bcrypt]` | Nunca se guardan contraseñas en texto plano |
| Tokens de sesión | `python-jose[cryptography]` | Emisión y verificación de JWT |
| Validación | `pydantic[email]` | Esquemas de entrada/salida y validación de formato de correo |
| Formularios | `python-multipart` | Soporte para formularios en FastAPI |
| Contenedores | Docker + Docker Compose | Entorno reproducible (servicios `api` y `db`) |
| Frontend | Next.js | Interfaz (fuera del alcance de este módulo) |

---

## 2. Estructura del proyecto

```text
S1226_EQUIPO_5_AI_Financial_Agent/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── b0553b0235d8_baseline.py
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── routes_auth.py
│   │   │   │   ├── routes_uploads.py
│   │   │   │   └── routes_users.py
│   │   │   └── __init__.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── deps.py
│   │   │   └── security.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── password_reset.py
│   │   │   ├── upload.py
│   │   │   └── user.py
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   ├── upload.py
│   │   │   └── user.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py
│   │   │   ├── email_service.py
│   │   │   ├── upload_validation_service.py
│   │   │   ├── user_service.py
│   │   │   └── xlsx_import_service.py
│   │   ├── utils/
│   │   │   └── __init__.py
│   │   ├── .env
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   └── __init__.py
│   ├── .env.example
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── requirements.txt
│   └── start.sh
├── public/
│   ├── clara-avatar.webp
│   ├── login-invoices.webp
│   ├── login-payments.webp
│   └── login-reconciliation.webp
├── .env
├── .env.example
├── .gitignore
├── README.md
├── ai_analysis.py
├── audit.py
├── docker-compose.yml
├── eslint.config.mjs
├── next.config.ts
├── package-lock.json
├── package.json
├── reconciliation.py
└── tsconfig.json
```

### Qué hace cada carpeta del backend

| Ruta | Responsabilidad |
| --- | --- |
| `backend/alembic/` | Migraciones de base de datos. `versions/` guarda cada cambio del esquema; `env.py` conecta Alembic con los modelos. |
| `backend/app/main.py` | Punto de entrada de FastAPI: crea la app y registra los routers (`include_router`). |
| `backend/app/api/v1/` | **Capa de rutas (HTTP)**. Recibe la petición, valida con Pydantic, aplica permisos y delega a un servicio. No contiene lógica de negocio. |
| `backend/app/core/` | **Núcleo transversal**: configuración (`config.py`), conexión a BD (`database.py`), seguridad (`security.py`) y dependencias reutilizables (`deps.py`). |
| `backend/app/models/` | **Modelos SQLAlchemy**: las tablas de la base de datos. |
| `backend/app/schemas/` | **Esquemas Pydantic**: contratos de entrada y salida de la API. |
| `backend/app/services/` | **Lógica de negocio**: login, registro, recuperación de contraseña, CRUD de usuarios, envío de correo. |
| `backend/start.sh` | Script de arranque del contenedor: instala dependencias, espera a PostgreSQL, migra e inicia Uvicorn. |

> Esta separación en capas (**rutas → servicios → modelos**) mantiene el código ordenado: las rutas solo reciben y responden, los servicios deciden qué hacer y los modelos saben cómo guardar.

---

## 3. Módulo de autenticación y gestión de usuarios

### 3.1 Objetivo

Implementar en FastAPI, con persistencia en PostgreSQL, el módulo que cubre los requisitos **RF-01 a RF-04** más dos flujos ampliados: **registro de usuario** y **restauración de contraseña por correo/enlace**. Todo queda documentado en Swagger / OpenAPI.

### 3.2 Requisitos cubiertos

| Código | Requisito | Origen | Cómo se resuelve |
| --- | --- | --- | --- |
| RF-01 | Inicio de sesión con correo y contraseña | Oficial | `POST /api/v1/auth/login` valida credenciales y que la cuenta esté activa; devuelve un JWT |
| RF-02 | Cierre de sesión | Oficial | `POST /api/v1/auth/logout` para el usuario autenticado |
| RF-03 | Control de acceso por roles (Administrador financiero y Analista de operaciones) | Oficial | Dependencias `get_current_user` y `require_role(...)` |
| RF-04 | Gestión de usuarios por el administrador (consultar, registrar, editar, desactivar) | Oficial | Rutas `/api/v1/users` restringidas al Administrador financiero |
| — | Registro de usuario | Ampliación | `POST /api/v1/auth/register` |
| — | Restauración de contraseña por correo/enlace | Ampliación | `POST /api/v1/auth/forgot-password` y `POST /api/v1/auth/reset-password` |

### 3.3 Roles

| Rol | Permisos |
| --- | --- |
| **Administrador financiero** | Acceso a rutas administrativas; consulta, registra, edita y desactiva usuarios. |
| **Analista de operaciones** | Rol por defecto en el registro; recibe `403` en las rutas de administración. |

---

## 4. Cómo se desarrolló el módulo (paso a paso)

### Paso 1 — Dependencias (`backend/requirements.txt`)

Se añadieron:

```text
passlib[bcrypt]
python-jose[cryptography]
python-multipart
pydantic[email]
```

- `passlib[bcrypt]`: hash seguro de contraseñas.
- `python-jose`: emisión y verificación de JWT.
- `pydantic[email]`: validación del formato de correo electrónico.

### Paso 2 — Lista de archivos creados o modificados

| Archivo | Acción | Propósito |
| --- | --- | --- |
| `backend/requirements.txt` | Modificar | Añadir dependencias de autenticación |
| `backend/app/core/security.py` | Crear | Hash de contraseñas, emisión y verificación de JWT |
| `backend/app/core/deps.py` | Crear | `get_current_user` y `require_role` |
| `backend/app/schemas/auth.py` | Crear | Esquemas de Login / Register / Forgot / Reset |
| `backend/app/schemas/user.py` | Crear | Esquemas de creación, edición y lectura de usuarios |
| `backend/app/services/auth_service.py` | Crear | Lógica de login, logout, registro y recuperación |
| `backend/app/services/email_service.py` | Crear | Envío de correos (modo log en desarrollo) |
| `backend/app/services/user_service.py` | Crear | CRUD de usuarios |
| `backend/app/api/v1/routes_auth.py` | Crear | Rutas de autenticación |
| `backend/app/api/v1/routes_users.py` | Crear | Rutas de gestión de usuarios |
| `backend/app/models/user.py` | Verificar / ampliar | Campos `is_active`, `role`, `password_hash` |
| `backend/app/models/password_reset.py` | Crear | Tabla de tokens de recuperación |
| `backend/app/main.py` | Modificar | Registrar routers y `lifespan` |
| `backend/start.sh` | Modificar | Instalación automática + migración + arranque |

### Paso 3 — Núcleo de seguridad (`core/security.py`)

Concentra toda la criptografía en un solo lugar:

- **Hash de contraseñas** con bcrypt (`passlib`) y verificación al hacer login.
- **Emisión de JWT** con estos datos en el payload:
  - `sub`: identificador del usuario (ID o correo).
  - `role`: rol del usuario.
  - `exp`: expiración a los **30 minutos**, valor que coincide con `ACCESS_TOKEN_EXPIRE_MINUTES` del `docker-compose.yml`.
- **Verificación de JWT**: decodifica y valida firma y vigencia.
- `SECRET_KEY` y `ALGORITHM` **no están en el código**: provienen de variables de entorno.

### Paso 4 — Dependencias de autorización (`core/deps.py`)

Son piezas reutilizables para que cualquier módulo del backend proteja sus rutas:

| Uso | Efecto |
| --- | --- |
| `Depends(get_current_user)` | Exige un token válido y un usuario activo (cualquier ruta protegida). |
| `Depends(require_role("Administrador financiero"))` | Solo el administrador. |
| `Depends(require_role("Administrador financiero", "Analista de operaciones"))` | Ambos roles. |

Códigos resultantes: `401` si el token es inválido, está vencido o la cuenta está inactiva; `403` si el rol no tiene permiso.

### Paso 5 — Esquemas Pydantic (`schemas/`)

Definen qué entra y qué sale de la API:

- `schemas/auth.py`: `LoginRequest`, `LoginResponse` (`access_token`, `token_type` y datos públicos del usuario), `RegisterRequest` (`email`, `password`, `full_name`), `ForgotPasswordRequest` (`email`) y `ResetPasswordRequest` (`token`, `new_password`).
- `schemas/user.py`: `UserCreate`, `UserUpdate` y `UserRead`.

`UserRead` **no incluye `password_hash`**, de modo que la contraseña nunca viaja en una respuesta.

### Paso 6 — Modelos de datos (`models/`)

- **`User`**: se verificó y amplió con `role`, `is_active` y `password_hash`.
- **`PasswordResetToken`**: nueva tabla para los tokens temporales de recuperación (ver [sección 5](#5-estructura-de-la-base-de-datos)).

### Paso 7 — Servicio de correo (`services/email_service.py`)

En **desarrollo** no se envía un correo real: el enlace de recuperación se **imprime en el log** del contenedor. Así `forgot-password` responde `200` exista o no el correo, lo que cumple el requisito de **evitar la enumeración de cuentas**.

### Paso 8 — Lógica de negocio (`services/auth_service.py`)

| Función | Qué hace |
| --- | --- |
| `login` | Valida credenciales, verifica que la cuenta esté activa y emite el JWT. |
| `register` | Crea el usuario con contraseña hasheada y rol por defecto; devuelve `409` si el correo ya existe. |
| `forgot_password` | Genera un token temporal, guarda **solo su hash** y dispara el correo. **Siempre responde éxito.** |
| `reset_password` | Valida el token (vigente y sin usar), actualiza el hash de la contraseña y marca el token como usado. |

### Paso 9 — Rutas (`api/v1/routes_auth.py` y `routes_users.py`)

Las rutas son delgadas. Cada una:

1. Valida el payload con los esquemas Pydantic (`UserCreate`, `UserUpdate`, etc.).
2. Aplica autorización por rol con `require_role`.
3. Inyecta la sesión de base de datos con `Depends(get_db)`.
4. Delega la lógica a `auth_service` / `user_service` y devuelve su resultado.

### Paso 10 — Registro de routers (`main.py`)

Se registran los routers de autenticación y usuarios para que aparezcan en Swagger (`/docs`).

### Paso 11 — Arranque automático (`backend/start.sh`)

Se integró la instalación de dependencias con la espera a PostgreSQL y las migraciones, en cuatro fases:

| Fase | Acción |
| --- | --- |
| 1 | `pip install --no-cache-dir -r requirements.txt` |
| 2 | Espera activa a PostgreSQL con `pg_isready` (defensa en profundidad antes de migrar) |
| 3 | `alembic upgrade head` |
| 4 | `exec uvicorn ...` (con `--reload` solo en desarrollo). `exec` hace que Uvicorn sea el PID 1 y reciba correctamente las señales del contenedor. |

Resultado: cada `docker compose up` instala dependencias, aplica migraciones e inicia el servicio sin pasos manuales.

---

## 5. Estructura de la base de datos

Base de datos: `ai_financial_agent` (PostgreSQL). Tablas del módulo de autenticación:

### 5.1 Tabla `users`

| Columna | Descripción |
| --- | --- |
| `id` | Identificador único del usuario (clave primaria) |
| `email` | Correo electrónico, **único** |
| `full_name` | Nombre completo |
| `password_hash` | Hash bcrypt de la contraseña (nunca texto plano) |
| `role` | `Administrador financiero` o `Analista de operaciones` |
| `is_active` | `true` si puede iniciar sesión; `false` si está desactivado |
| `created_at` | Fecha de creación |

> Desactivar un usuario (`is_active = false`) conserva su historial: no se elimina el registro.

### 5.2 Tabla `password_reset_tokens`

Modelo de dominio del token temporal de restablecimiento de contraseña.

| Columna | Descripción |
| --- | --- |
| `id` | Identificador del registro |
| `user_id` | Usuario al que se emitió el token (clave foránea a `users`) |
| `token_hash` | **Hash SHA-256** del token (el token en texto plano nunca se almacena) |
| `expires_at` | Fecha/hora de expiración en **UTC con zona horaria**; no nulo |
| `used` | Marca de un solo uso (`True` cuando ya se consumió) |
| `created_at` | Trazabilidad: cuándo se creó |

Reglas de diseño:

1. Cada token se asocia a un usuario específico.
2. Solo se guarda el **hash** del token, el mismo principio que con las contraseñas.
3. `expires_at` limita la ventana de exposición; es obligatorio, todo token tiene un tiempo de vida definido.
4. `used = True` garantiza **un solo uso** y evita ataques de repetición (*replay*).
5. El backend rechaza cualquier token cuya fecha de expiración sea anterior a `now()`.
6. `created_at` mantiene la trazabilidad.

### 5.3 Relación entre tablas

```text
┌──────────────────┐        1        N  ┌────────────────────────┐
│      users       │───────────────────▶│  password_reset_tokens │
│------------------│                    │------------------------│
│ id (PK)          │                    │ id (PK)                │
│ email (UNIQUE)   │                    │ user_id (FK → users.id)│
│ full_name        │                    │ token_hash (SHA-256)   │
│ password_hash    │                    │ expires_at (UTC, NN)   │
│ role             │                    │ used                   │
│ is_active        │                    │ created_at             │
│ created_at       │                    └────────────────────────┘
└──────────────────┘
```

> Los nombres exactos de columnas, tipos y restricciones están definidos en `models/user.py` y `models/password_reset.py`. Si ajustas los modelos, genera una nueva migración (ver [sección 8](#8-ejecución-con-docker)).

### 5.4 Cómo se relaciona con el resto del proyecto

- `models/upload.py`, `schemas/upload.py` y `routes_uploads.py` pertenecen al módulo de **carga de archivos** y están fuera de este documento.
- La migración inicial es `alembic/versions/b0553b0235d8_baseline.py`; los cambios de autenticación se agregan con `alembic revision --autogenerate -m "auth tables"`.

---

## 6. Endpoints de la API

Prefijo base: `/api/v1`. Documentación interactiva: <http://localhost:8000/docs>.

### Autenticación

| Método | Ruta | Descripción | Respuestas |
| --- | --- | --- | --- |
| `POST` | `/auth/login` | Recibe `email` y `password`; devuelve `access_token`, `token_type` y los datos públicos del usuario | `200`, `401` |
| `POST` | `/auth/logout` | Finaliza la sesión del usuario autenticado | `200`, `401` |
| `POST` | `/auth/register` | Registra un usuario (correo único, contraseña hasheada, rol por defecto). Devuelve solo datos mínimos de identificación | `201`, `409`, `422` |
| `POST` | `/auth/forgot-password` | Recibe `email`; genera el token y dispara el enlace. **Siempre devuelve un mensaje genérico** (anti-enumeración) | `200` |
| `POST` | `/auth/reset-password` | Recibe `token` y `new_password`; valida vigencia y un solo uso, actualiza la contraseña | `200`, `400/401` |

### Gestión de usuarios (solo Administrador financiero)

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/users` | Lista usuarios |
| `POST` | `/users` | Registra un usuario asignando rol y contraseña inicial |
| `PATCH` | `/users/{user_id}` | Edita datos del usuario y su rol |
| `PATCH` | `/users/{user_id}/deactivate` | Desactiva un usuario sin borrar su historial |

### Ejemplos de payload

**Registro**

```json
{
  "email": "usuario@ejemplo.com",
  "password": "TuContraseñaSegura123*",
  "full_name": "Nombre Apellido"
}
```

**Login**

```json
{
  "email": "usuario@ejemplo.com",
  "password": "TuContraseñaSegura123*"
}
```

Respuesta (`200`):

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": {
    "id": 4,
    "email": "usuario@ejemplo.com",
    "role": "Analista de operaciones",
    "is_active": true
  }
}
```

**Recuperar contraseña**

```json
{ "email": "usuario@ejemplo.com" }
```

Respuesta (`200`, siempre igual exista o no el correo):

```json
{ "message": "Si el correo existe, recibirás un enlace" }
```

**Restablecer contraseña**

```json
{
  "token": "<token-recibido-en-el-enlace>",
  "new_password": "NuevaContraseña456*"
}
```

Respuesta (`200`):

```json
{ "message": "Contraseña actualizada" }
```

### Códigos HTTP usados

| Código | Cuándo |
| --- | --- |
| `200` | Operación exitosa |
| `201` | Recurso creado (registro) |
| `400` | Datos inválidos |
| `401` | Credenciales incorrectas, cuenta desactivada, token inválido o vencido |
| `403` | El rol no tiene permiso para la ruta |
| `404` | El usuario no existe |
| `409` | Correo duplicado |
| `422` | Error de validación de esquema |

---

## 7. Seguridad

| Medida | Detalle |
| --- | --- |
| Contraseñas | Hash bcrypt con `passlib`; nunca se guardan ni se devuelven en texto plano. |
| JWT | Expira en 30 min; `SECRET_KEY` y `ALGORITHM` viven en variables de entorno. |
| Autorización por rol | `require_role(...)` en cada ruta administrativa. |
| Cuenta activa | Cada endpoint protegido verifica `is_active == True`. |
| Respuestas | `UserRead` no expone `password_hash` ni tokens sensibles. |
| Recuperación de contraseña | Token de un solo uso, válido por **1 hora**; en BD solo se guarda su hash SHA-256. |
| Anti-enumeración | `forgot-password` responde igual exista o no el correo. |
| Secretos | `.env` está ignorado por Git; se versiona solo `.env.example`. |

---

## 8. Ejecución con Docker

### Requisitos

- Docker y Docker Compose.
- Copiar `.env.example` a `.env` (en la raíz y en `backend/`) y completar `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` y las credenciales de la base de datos.

### Primera ejecución

```bash
# 1. Generar la migración de las tablas de autenticación
docker compose exec api alembic revision --autogenerate -m "auth tables"
docker compose exec api alembic upgrade head

# 2. Levantar los servicios (instala dependencias, migra e inicia la API)
docker compose up --build -d
```

> Si es la primera vez y el contenedor aún no existe, ejecuta primero `docker compose up --build -d` y después los comandos de migración.

### Ejecuciones siguientes

```bash
docker compose up --build -d
```

### Verificar que está listo

```bash
docker compose ps
docker compose logs -f api
```

Cuando el log muestre `Uvicorn running on http://0.0.0.0:8000`, el servicio está listo. Abre <http://localhost:8000/docs> y deberías ver Swagger UI.

---

## 9. Pruebas del módulo

Todas las pruebas se pueden hacer desde Swagger (`http://localhost:8000/docs`).

### 9.1 Registro

1. Abre `POST /api/v1/auth/register` → **Try it out**.
2. Envía el JSON de registro (ver ejemplos).
3. Esperado: `201` con `id` y `email` únicamente.

### 9.2 Login y autorización en Swagger

1. Ejecuta `POST /api/v1/auth/login` y copia el `access_token`.
2. Pulsa **Authorize** (esquema `HTTPBearer`), pega el token y confirma: Swagger mostrará **Authorized**.
3. Ahora puedes probar las rutas protegidas.

### 9.3 Recuperación de contraseña

1. `POST /api/v1/auth/forgot-password` con el correo.
2. En el entorno de desarrollo, el enlace con el token aparece en el log: `docker compose logs -f api`.
3. `POST /api/v1/auth/reset-password` con `token` y `new_password`.
4. Esperado: `200` y mensaje `Contraseña actualizada`. Reutilizar el mismo token debe fallar.

### 9.4 Consultas en la base de datos

Ver usuarios en formato expandido:

```bash
docker compose exec db psql -U postgres -d ai_financial_agent -c "\x" -c "SELECT * FROM users;"
```

Ver usuarios en tabla alineada:

```bash
docker compose exec db psql -U postgres -d ai_financial_agent \
  -c "\pset format aligned" -c "\pset border 2" \
  -c "SELECT id, email, role, is_active, created_at FROM users;"
```

Validar los tokens de recuperación (estado, creación y expiración):

```bash
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT t.id, u.email, t.used, to_char(t.created_at, 'YYYY-MM-DD HH24:MI:SS') AS creado, to_char(t.expires_at, 'YYYY-MM-DD HH24:MI:SS') AS expira FROM password_reset_tokens t JOIN users u ON u.id = t.user_id ORDER BY t.created_at DESC;"
```

---

## 10. Criterios de aceptación

| Criterio | Cómo verificarlo |
| --- | --- |
| Login exitoso devuelve token | `POST /api/v1/auth/login` devuelve `access_token` |
| Cuenta desactivada devuelve `401` | Poner `is_active = false` y repetir el login |
| Analista accede a ruta admin → `403` | Usar un token de analista en `GET /api/v1/users/` |
| Admin puede hacer CRUD de usuarios | Token de admin en `GET/POST/PATCH /api/v1/users/` |
| Correo duplicado devuelve `409` | Registrar dos veces el mismo correo |
| La contraseña no se devuelve | Revisar que `UserRead` no tenga `password_hash` |
| Swagger visible | Visitar <http://localhost:8000/docs> |
| Cierre de sesión (RF-02) | `POST /api/v1/auth/logout` con un usuario autenticado |
| Token de recuperación de un solo uso | Reutilizar el token tras restablecer y verificar el rechazo |
| Contraseñas hasheadas en PostgreSQL | Revisar `password_hash` en la tabla `users` |

---

## 11. Fuera de alcance

Este módulo **no** incluye:

- Carga de archivos CSV/Excel, normalización y motor de conciliación.
- Agente de IA (Gemini), revisión humana, dashboard o reportes.
- Diseño visual en Next.js (corresponde al equipo de frontend).

Los archivos `ai_analysis.py`, `audit.py`, `reconciliation.py` y `routes_uploads.py` pertenecen a esos otros módulos.

---

## Equipo

Proyecto **S1226_EQUIPO_5 — AI Financial Agent** (No Country).
