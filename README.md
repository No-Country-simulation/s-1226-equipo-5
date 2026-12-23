# 🔐 RF-03: Control de Acceso por Roles (RBAC)

La [guía del frontend](frontend/README.md) cubre la instalación, las pantallas, los contratos de API y las pruebas de aceptación de la aplicación web.

Backend **AI Financial Agent** · Python + FastAPI · PostgreSQL

## 📑 Contenido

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

## 1. Descripción

Implementación del requisito funcional **RF-03 (control de acceso basado en roles)**. El sistema distingue dos perfiles oficiales, **Administrador financiero** y **Analista de operaciones**, y aplica el principio de menor privilegio.

> 💡 **En palabras simples:** es como el carné de un edificio. Todos los empleados entran, pero solo algunos abren la oficina de administración.

---

## 2. Requisitos cubiertos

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

## 3. Stack tecnológico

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

## 4. Estructura de módulos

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

## 5. Flujo de autorización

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

## 6. Guards y dependencias

El módulo `api/v1/dependencies.py` expone guards reutilizables:

| Guard | Rol requerido | Uso típico |
|---|---|---|
| `admin_only` | `ADMIN_FINANCIERO` | Rutas administrativas (CRUD de usuarios) |
| `analyst_only` | `ANALISTA_OPERACIONES` | Rutas operativas específicas |
| `any_authenticated_user` | Ambos roles | Perfil propio, consultas generales |

### Ejemplo de uso en routers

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

## 7. Endpoints protegidos

| Endpoint | Método | Rol requerido | ¿Qué hace? |
|---|---|---|---|
| `/api/v1/users/` | GET | `ADMIN_FINANCIERO` | Lista todos los usuarios |
| `/api/v1/users/` | POST | `ADMIN_FINANCIERO` | Crea un usuario |
| `/api/v1/users/{user_id}` | PATCH | `ADMIN_FINANCIERO` | Actualiza un usuario |
| `/api/v1/users/{user_id}/deactivate` | PATCH | `ADMIN_FINANCIERO` | Desactiva un usuario sin borrarlo |
| `/api/v1/users/me` | GET | Cualquier rol autenticado | Muestra el perfil propio |

### Matriz de permisos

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

## 8. Códigos HTTP

| Código | Significado | Cuándo se retorna |
|---|---|---|
| **200 OK** | Acceso autorizado | Usuario autenticado con rol permitido |
| **201 Created** | Recurso creado | POST exitoso con rol autorizado |
| **401 Unauthorized** | No autenticado | Token ausente, inválido, expirado o revocado |
| **403 Forbidden** | Rol insuficiente | Autenticado, pero sin el rol requerido |
| **404 Not Found** | No existe | Usuario no encontrado (operaciones de admin) |
| **422 Unprocessable Entity** | Datos inválidos | Rol no válido en `UserCreate` / `UserUpdate` |

---

## 9. Seguridad implementada

### 9.1 Revalidación del rol en PostgreSQL
`require_role` consulta el rol vigente en cada petición protegida, no solo el dato guardado en el token. Los cambios de rol y las desactivaciones aplican de inmediato.

> 💡 El portero no confía solo en tu carné: revisa la lista actualizada.

### 9.2 Validación de roles en schemas
`UserCreate` y `UserUpdate` aceptan únicamente los valores oficiales de `RoleType`. Cualquier otro se rechaza con 422.

> 💡 El formulario solo admite las opciones que existen.

### 9.3 Normalización de roles
`normalize_role` compara roles sin importar si llegan como Enum o como texto.

> 💡 Traduce todo al mismo formato antes de comparar.

### 9.4 Principio de menor privilegio
- Rol por defecto: `ANALISTA_OPERACIONES`.
- Las rutas administrativas exigen `ADMIN_FINANCIERO`.
- Las respuestas no exponen `password_hash`.
- Los mensajes de error son genéricos y no revelan si un usuario existe.

> 💡 Cada persona recibe solo los permisos que necesita.

---

## 10. Pruebas de aceptación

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

### Escenario 1: el admin accede a rutas restringidas → `200`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/" \
  -H "Authorization: Bearer $TOKEN"
```

### Escenario 2: el analista no accede a rutas de admin → `403`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/" \
  -H "Authorization: Bearer $ANALYST_TOKEN"
```

### Escenario 3: un usuario desactivado no puede iniciar sesión → `401`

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

### Escenario 4: un rol inventado se rechaza → `422`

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

### Escenario 5: cualquier usuario autenticado consulta `/me` → `200`

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$BASE_URL/users/me" \
  -H "Authorization: Bearer $ANALYST_TOKEN"
```

---

## 11. Despliegue y base de datos

### Infraestructura

| Elemento | Valor |
|---|---|
| Proveedor | Render (Frankfurt, Alemania) |
| Servicio | `s-1226-equipo-5` (Docker) |
| Base de datos | PostgreSQL 18 administrada |
| URL pública | https://s-1226-equipo-5.onrender.com |
| Swagger | https://s-1226-equipo-5.onrender.com/docs |

### Variables de entorno (se configuran en Render)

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

### Proceso de despliegue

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
