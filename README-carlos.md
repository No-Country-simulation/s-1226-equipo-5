# 🤖 AI Financial Agent — Backend

API REST para la **conciliación financiera asistida por IA**: carga de extractos y operaciones, cruce automático entre fuentes, análisis con IA y trazabilidad completa mediante auditoría.

Proyecto del equipo **S1226_EQUIPO_5** — No Country.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API%20REST-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Base%20de%20datos-4169E1?logo=postgresql&logoColor=white)
![Alembic](https://img.shields.io/badge/Alembic-Migraciones-6BA81E)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

---

## 📑 Tabla de contenidos

1. [Descripción general](#-descripción-general)
2. [Stack tecnológico](#-stack-tecnológico)
3. [Estructura del proyecto](#-estructura-del-proyecto)
4. [Requisitos previos](#-requisitos-previos)
5. [Inicio rápido](#-inicio-rápido)
6. [Variables de entorno](#-variables-de-entorno)
7. [Comandos útiles de Docker](#-comandos-útiles-de-docker)
8. [Base de datos](#-base-de-datos)
9. [Verificación del despliegue](#-verificación-del-despliegue)
10. [Flujo de trabajo en equipo](#-flujo-de-trabajo-en-equipo)
11. [Solución de problemas](#-solución-de-problemas)
12. [Recomendaciones para producción](#-recomendaciones-para-producción)

---

## 📌 Descripción general

El backend expone una API construida con **FastAPI** que permite:

- Cargar archivos financieros (por ejemplo, un extracto bancario y las operaciones registradas en el sistema).
- Normalizar los registros y **conciliarlos** entre dos fuentes (fuente A vs. fuente B).
- Guardar el resultado de cada conciliación por lotes, con su detalle.
- Generar **análisis con IA** sobre los resultados de la conciliación.
- Registrar una **bitácora de auditoría** de las acciones realizadas por los usuarios.

Todo el entorno (API + PostgreSQL) se levanta con un solo comando mediante **Docker Compose**, y el esquema de base de datos se crea automáticamente con **Alembic**.

---

## 🧰 Stack tecnológico

| Componente        | Tecnología                          |
| ----------------- | ----------------------------------- |
| Lenguaje          | Python 3.11                         |
| Framework web     | FastAPI                             |
| Base de datos     | PostgreSQL                          |
| Migraciones       | Alembic                             |
| Contenedores      | Docker y Docker Compose             |
| Documentación API | Swagger UI (generada por FastAPI)   |

---

## 🗂️ Estructura del proyecto

```text
S1226_EQUIPO_5_AI_Financial_Agent/
├── .env                          # Variables de entorno (NO se sube al repositorio)
├── .gitattributes
├── .gitignore
├── docker-compose.yml            # Orquestación de los servicios: api + db
├── generador_dataset.py          # Script para generar datos de prueba
├── extracto_bancario.csv         # Dataset de ejemplo: extracto bancario
├── operaciones_sistema.csv       # Dataset de ejemplo: operaciones del sistema
└── backend/
    ├── .dockerignore
    ├── .env.example              # Plantilla de variables de entorno
    ├── Dockerfile                # Imagen de la API
    ├── alembic.ini               # Configuración de Alembic
    ├── requirements.txt          # Dependencias de Python
    ├── start.sh                  # Script de arranque del contenedor
    ├── test_db.py                # Prueba de conexión a la base de datos
    ├── alembic/
    │   ├── env.py
    │   ├── script.py.mako
    │   └── versions/
    │       └── 11d462ed5fe1_initial_schema_v1.py   # Migración inicial
    ├── app/
    │   ├── main.py               # Punto de entrada de FastAPI
    │   ├── api/
    │   │   └── conciliacion.py   # Endpoints de conciliación
    │   ├── core/
    │   │   ├── config.py         # Configuración y variables de entorno
    │   │   └── database.py       # Conexión y sesión de base de datos
    │   ├── models/               # Modelos de datos (ORM)
    │   │   ├── ai_analysis.py
    │   │   ├── audit.py
    │   │   ├── conciliacion.py
    │   │   ├── reconciliation.py
    │   │   ├── upload.py
    │   │   └── user.py
    │   ├── services/
    │   │   └── conciliador.py    # Lógica de negocio de la conciliación
    │   └── utils/
    │       └── normalizador.py   # Normalización de datos de entrada
    └── tests/
```

### Responsabilidad de cada capa

| Capa        | Carpeta         | Responsabilidad                                         |
| ----------- | --------------- | ------------------------------------------------------- |
| API         | `app/api`       | Endpoints HTTP y validación de las peticiones           |
| Núcleo      | `app/core`      | Configuración global y conexión a la base de datos      |
| Modelos     | `app/models`    | Definición de las tablas y sus relaciones               |
| Servicios   | `app/services`  | Lógica de negocio (algoritmo de conciliación)           |
| Utilidades  | `app/utils`     | Funciones auxiliares (normalización de datos)           |
| Migraciones | `alembic`       | Versionado del esquema de la base de datos              |

---

## ✅ Requisitos previos

Antes de empezar, asegúrate de tener:

- **Windows 10 (versión 2004 o superior) o Windows 11**
- **WSL 2** habilitado
- **Virtualización activada en la BIOS** (VT-x o AMD-V)
- **Docker Desktop** instalado y en ejecución
- **Git**

<details>
<summary><b>🔧 Cómo instalar y verificar Docker Desktop en Windows</b></summary>

1. **Verificar WSL 2.** Abre PowerShell como administrador y ejecuta:

   ```powershell
   wsl --version
   ```

2. **Descargar Docker Desktop** desde <https://www.docker.com/products/docker-desktop/> (opción *Download for Windows - AMD64*).

3. **Instalar.** Ejecuta `Docker Desktop Installer.exe`, marca la opción **"Use WSL 2 instead of Hyper-V"** (recomendado), haz clic en *Install* y reinicia el equipo cuando lo solicite.

4. **Verificar la instalación:**

   ```powershell
   docker --version
   docker-compose --version
   ```

5. **Iniciar Docker Desktop** desde el menú de inicio y esperar a que el ícono de la ballena en la barra de tareas esté **en verde** (la primera vez tarda entre 1 y 2 minutos).

> ⚠️ Docker Desktop debe estar en ejecución para poder usar los comandos `docker` y `docker-compose`.

</details>

---

## 🚀 Inicio rápido

### 1. Clonar el repositorio

```powershell
git clone https://github.com/No-Country-simulation/s-1226-equipo-5.git
cd s-1226-equipo-5
```

### 2. Configurar las variables de entorno

Copia la plantilla y ajusta las credenciales (ver [Variables de entorno](#-variables-de-entorno)):

```powershell
copy backend\.env.example .env
```

> El archivo `.env` debe quedar en la **raíz del proyecto**, junto a `docker-compose.yml`.

### 3. Construir y levantar los servicios

Desde la raíz del proyecto:

```powershell
docker-compose up --build -d
```

Con este único comando se obtiene automáticamente:

- ✅ La base de datos **PostgreSQL** creada con las credenciales del `.env`.
- ✅ Las **10 tablas** del esquema creadas por Alembic, sin intervención manual.
- ✅ Las librerías de Python instaladas en la imagen.
- ✅ El backend **FastAPI** corriendo en el puerto **8000**.

> La primera construcción tarda entre 2 y 5 minutos (descarga Python 3.11, PostgreSQL e instala las dependencias). Las siguientes veces es mucho más rápida gracias al caché de Docker.

### 4. Probar la API

| Recurso                | URL                                |
| ---------------------- | ---------------------------------- |
| Documentación (Swagger) | <http://localhost:8000/docs>      |
| Health check           | <http://localhost:8000/health>     |
| Raíz de la API         | <http://localhost:8000/>           |

---

## 🔐 Variables de entorno

El archivo `.env` **nunca** debe subirse al repositorio (ya está incluido en `.gitignore`). Solo se versiona `backend/.env.example`, sin credenciales reales.

```env
# ── Conexión local (ejecución fuera de Docker) ──
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=<tu_contraseña>
DB_NAME=ai_financial_agent

# ── Credenciales del contenedor de PostgreSQL ──
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<tu_contraseña>
POSTGRES_DB=ai_financial_agent

# ── Conexión dentro de Docker ──
DATABASE_URL=postgresql://postgres:<tu_contraseña>@db:5432/ai_financial_agent

# ── Seguridad ──
SECRET_KEY=<clave_secreta_larga_y_aleatoria>
```

| Variable                                   | Descripción                                                       |
| ------------------------------------------ | ----------------------------------------------------------------- |
| `DB_*`                                     | Datos de conexión cuando la API se ejecuta **fuera** de Docker    |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Credenciales con las que se crea la base de datos en el contenedor |
| `DATABASE_URL`                             | URL de conexión que usa la API dentro de Docker                   |
| `SECRET_KEY`                               | Clave para firmar tokens; **cámbiala en producción**              |

> 💡 **Importante:** dentro de Docker la URL de conexión usa `@db:5432` (el **nombre del servicio**), **no** `@localhost:5432`. Usa la misma contraseña en `DB_PASSWORD`, `POSTGRES_PASSWORD` y `DATABASE_URL`.

---

## 🐳 Comandos útiles de Docker

Ejecuta todos los comandos desde la raíz del proyecto.

| Acción                                  | Comando                                   |
| --------------------------------------- | ----------------------------------------- |
| Construir las imágenes                  | `docker-compose build`                    |
| Levantar en primer plano                | `docker-compose up`                       |
| Levantar en segundo plano               | `docker-compose up -d`                    |
| Construir y levantar (recomendado)      | `docker-compose up --build -d`            |
| Ver el estado de los contenedores       | `docker-compose ps`                       |
| Ver todos los logs en tiempo real       | `docker-compose logs -f`                  |
| Ver solo los logs de la API             | `docker-compose logs -f api`              |
| Ver solo los logs de la base de datos   | `docker-compose logs -f db`               |
| Detener los servicios                   | `docker-compose down`                     |

### 🔄 Reiniciar desde cero

Útil para probar que la base de datos y las tablas se crean correctamente en una instalación limpia. **Elimina todos los datos del contenedor.**

```powershell
# 1. Eliminar contenedores y volúmenes anteriores
docker-compose down -v

# 2. Reconstruir la imagen sin caché
docker-compose build --no-cache

# 3. Levantar los servicios
docker-compose up -d

# 4. Validar los logs de la API
docker-compose logs -f api
```

---

## 🗄️ Base de datos

El esquema se crea mediante la migración inicial de Alembic (`11d462ed5fe1_initial_schema_v1.py`) y contiene **10 tablas** en el esquema `public`:

| Tabla                    | Descripción                                                      |
| ------------------------ | ---------------------------------------------------------------- |
| `users`                  | Usuarios del sistema                                             |
| `file_uploads`           | Archivos cargados por los usuarios                               |
| `financial_records`      | Registros financieros extraídos de cada archivo                  |
| `reconciliation_batches` | Lotes de conciliación                                            |
| `reconciliation_results` | Resultado del cruce entre un registro de la fuente A y de la B   |
| `reconciliation_details` | Detalle de los registros asociados a cada resultado              |
| `ai_analyses`            | Análisis generados por IA sobre los resultados                   |
| `audit_logs`             | Bitácora de auditoría de acciones de los usuarios                |
| `exchange_rates`         | Tasas de cambio                                                  |
| `alembic_version`        | Control interno de la versión de migración aplicada              |

### Relaciones (llaves foráneas)

| Tabla origen             | Columna                | Tabla referenciada       | Columna |
| ------------------------ | ---------------------- | ------------------------ | ------- |
| `file_uploads`           | `uploaded_by`          | `users`                  | `id`    |
| `financial_records`      | `upload_id`            | `file_uploads`           | `id`    |
| `reconciliation_results` | `batch_id`             | `reconciliation_batches` | `id`    |
| `reconciliation_results` | `source_a_record_id`   | `financial_records`      | `id`    |
| `reconciliation_results` | `source_b_record_id`   | `financial_records`      | `id`    |
| `ai_analyses`            | `reconciliation_result_id` | `reconciliation_results` | `id` |
| `audit_logs`             | `reconciliation_result_id` | `reconciliation_results` | `id` |
| `audit_logs`             | `user_id`              | `users`                  | `id`    |
| `reconciliation_details` | `financial_record_id`  | `financial_records`      | `id`    |
| `reconciliation_details` | `result_id`            | `reconciliation_results` | `id`    |

### Diagrama de relaciones

```mermaid
erDiagram
    users ||--o{ file_uploads : "uploaded_by"
    users ||--o{ audit_logs : "user_id"
    file_uploads ||--o{ financial_records : "upload_id"
    reconciliation_batches ||--o{ reconciliation_results : "batch_id"
    financial_records ||--o{ reconciliation_results : "source_a / source_b"
    financial_records ||--o{ reconciliation_details : "financial_record_id"
    reconciliation_results ||--o{ reconciliation_details : "result_id"
    reconciliation_results ||--o{ ai_analyses : "reconciliation_result_id"
    reconciliation_results ||--o{ audit_logs : "reconciliation_result_id"
```

---

## 🔎 Verificación del despliegue

Comprueba que todo quedó creado correctamente:

**1. Estado de los contenedores**

```powershell
docker-compose ps
```

**2. Tablas creadas en la base de datos**

```powershell
docker exec -it ai_financial_db psql -U postgres -d ai_financial_agent -c "\dt"
```

Debes ver las 10 tablas listadas en la sección anterior.

**3. Llaves foráneas** (opcional)

```powershell
docker exec -it ai_financial_db psql -U postgres -d ai_financial_agent -c "\d+ reconciliation_results"
```

**4. API en funcionamiento:** abre <http://localhost:8000/docs> en el navegador.

---

## 🌿 Flujo de trabajo en equipo

El repositorio utiliza el siguiente esquema de ramas:

| Rama                          | Propósito                                                        |
| ----------------------------- | ---------------------------------------------------------------- |
| `main`                        | Código estable                                                   |
| `development`                 | Integración de las funcionalidades en desarrollo                 |
| `feature/backend-base-setup`  | Rama base del backend; de ella parten las demás ramas `feature/*` |
| `feature/<nombre>`            | Desarrollo de cada funcionalidad                                 |

**Buenas prácticas**

- Nunca subas el archivo `.env` ni credenciales reales. Comparte solo `backend/.env.example`.
- Crea una rama `feature/<nombre>` por cada tarea y abre un *Pull Request* hacia la rama de integración.
- Si cambias los modelos, genera una nueva migración de Alembic y súbela junto con el código.

---

## 🛠️ Solución de problemas

| Problema | Solución |
| -------- | -------- |
| `docker` no responde o falla la conexión | Verifica que **Docker Desktop** esté abierto y con el ícono de la ballena en verde. |
| El puerto **5432** ya está en uso (PostgreSQL instalado localmente) | En `docker-compose.yml` cambia el mapeo a `"5433:5432"` y conéctate desde pgAdmin a `localhost:5433`. |
| La API no conecta a la base de datos | Revisa que `DATABASE_URL` use `@db:5432` y no `@localhost`, y que las contraseñas coincidan en todo el `.env`. |
| Las tablas no aparecen | Ejecuta [Reiniciar desde cero](#-reiniciar-desde-cero) y revisa `docker-compose logs -f api`. |
| Cambié el `.env` y no se refleja | Reinicia con `docker-compose down` y luego `docker-compose up -d`. |

---

## 🏭 Recomendaciones para producción

- Elimina la opción `--reload` de `backend/start.sh`.
- Quita el volumen `./backend:/app` de `docker-compose.yml`.
- Usa una `SECRET_KEY` larga y aleatoria, y contraseñas robustas distintas a las de desarrollo.
- No expongas el puerto de PostgreSQL al exterior si no es necesario.

---

## 👥 Equipo

Proyecto desarrollado por el equipo **S1226_EQUIPO_5** como parte de la simulación laboral de **No Country**.
