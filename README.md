# AI Financial Agent — S1226_EQUIPO_5

La interfaz de Next.js vive en [`frontend/`](frontend/README.md) y la API FastAPI en `backend/`.

```bash
cd frontend
npm install
npm run dev
```
Backend (API REST) para un agente financiero que **carga extractos bancarios y operaciones del sistema**, los guarda en **PostgreSQL** y permite **conciliarlos y auditarlos**.

---

## 📑 Tabla de contenido

1. [Tecnologías](#-tecnologías)
2. [Estructura del proyecto](#-estructura-del-proyecto)
3. [Explicación de cada carpeta y archivo](#-explicación-de-cada-carpeta-y-archivo)
4. [Guía: cargar los CSV a la base de datos](#-guía-cargar-los-csv-a-la-base-de-datos)
5. [Validación de la carga (evidencias)](#-validación-de-la-carga-evidencias)
6. [Problemas frecuentes](#-problemas-frecuentes)

---

## 🛠 Tecnologías

| Tecnología | Para qué se usa |
|---|---|
| **Python + FastAPI** | API REST del backend (`app/main.py`) |
| **PostgreSQL** | Base de datos principal |
| **Alembic** | Migraciones (control de versiones de las tablas) |
| **Docker / Docker Compose** | Levantar backend y base de datos con un solo comando |
| **Next.js (TypeScript)** | Aplicación web en `frontend/` |
| **Git** | Control de versiones y trabajo por ramas |

---

## 📂 Estructura del proyecto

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
│   ├── extracto_bancario.csv
│   ├── load_csv.py
│   ├── operaciones_sistema.csv
│   ├── requirements.txt
│   └── start.sh
├── frontend/
│   ├── public/
│   ├── src/
│   ├── .env.example
│   ├── eslint.config.mjs
│   ├── next.config.ts
│   ├── package-lock.json
│   ├── package.json
│   └── tsconfig.json
├── .env
├── .gitignore
├── FinancialRecord
├── README.md
├── ai_analysis.py
├── audit.py
├── docker-compose.yml
├── extracto_bancario.csv
├── load_csv.py
├── operaciones_sistema.csv
└── reconciliation.py
```

---

## 🧭 Explicación de cada carpeta y archivo

### 🗄️ `backend/alembic/` — Migraciones de la base de datos
> **Idea simple:** es como un "historial de cambios" de las tablas. Si alguien cambia una tabla, Alembic guarda ese cambio para que todo el equipo tenga la misma base de datos.

| Archivo | ¿Qué hace? |
|---|---|
| `versions/b0553b0235d8_baseline.py` | Primera migración: crea las tablas iniciales. |
| `env.py` | Conecta Alembic con la base de datos del proyecto. |
| `script.py.mako` | Plantilla que Alembic usa para generar nuevas migraciones. |

### 🚪 `backend/app/api/v1/` — Rutas (endpoints) de la API
> **Idea simple:** son las "puertas de entrada" del backend. El frontend llama a estas rutas para pedir o enviar información.

| Archivo | ¿Qué hace? |
|---|---|
| `routes_auth.py` | Registro, inicio de sesión y recuperación de contraseña. |
| `routes_uploads.py` | Subida de archivos (CSV/XLSX) con datos financieros. |
| `routes_users.py` | Gestión de usuarios. |

### ⚙️ `backend/app/core/` — Configuración central
> **Idea simple:** son las "piezas base" que usa toda la aplicación.

| Archivo | ¿Qué hace? |
|---|---|
| `config.py` | Lee las variables de entorno (`.env`): claves, URL de la BD, etc. |
| `database.py` | Crea la conexión con PostgreSQL. |
| `deps.py` | Dependencias reutilizables (por ejemplo, obtener la sesión de BD o el usuario actual). |
| `security.py` | Contraseñas cifradas (hash) y tokens de seguridad (JWT). |

### 🧱 `backend/app/models/` — Modelos (tablas)
> **Idea simple:** cada archivo representa **una tabla** de la base de datos.

| Archivo | ¿Qué hace? |
|---|---|
| `user.py` | Tabla de usuarios. |
| `password_reset.py` | Tabla de tokens para restablecer contraseña. |
| `upload.py` | Tablas de cargas de archivos (`upload_batches` / `file_uploads`) y registros financieros (`financial_records`). |

### 📋 `backend/app/schemas/` — Esquemas de validación
> **Idea simple:** definen **qué datos entran y salen** de la API y verifican que tengan el formato correcto (por ejemplo, que un correo sea realmente un correo).

| Archivo | ¿Qué hace? |
|---|---|
| `auth.py` | Datos de login, registro y tokens. |
| `user.py` | Datos de usuario. |
| `upload.py` | Datos de las cargas de archivos. |

### 🧠 `backend/app/services/` — Lógica de negocio
> **Idea simple:** aquí está "el cerebro". Las rutas reciben la petición y los servicios hacen el trabajo real.

| Archivo | ¿Qué hace? |
|---|---|
| `auth_service.py` | Lógica de autenticación. |
| `user_service.py` | Crear, buscar y actualizar usuarios. |
| `email_service.py` | Envío de correos (por ejemplo, recuperar contraseña). |
| `upload_validation_service.py` | Revisa que el archivo subido tenga columnas y datos válidos. |
| `xlsx_import_service.py` | Lee archivos Excel/CSV y guarda sus filas en la base de datos. |

### 🧰 Otras carpetas y archivos del backend

| Elemento | ¿Qué hace? |
|---|---|
| `app/main.py` | **Punto de entrada.** Arranca FastAPI y registra las rutas. Al iniciar crea las tablas automáticamente. |
| `app/utils/` | Funciones de ayuda reutilizables. |
| `app/.env` | Variables de entorno privadas (**no se sube a Git**). |
| `tests/` | Pruebas automáticas del backend. |
| `.env.example` | Ejemplo de variables de entorno (sin datos secretos). |
| `Dockerfile` | Receta para construir la imagen Docker del backend. |
| `alembic.ini` | Configuración general de Alembic. |
| `requirements.txt` | Lista de librerías de Python que se instalan. |
| `start.sh` | Script que arranca el backend dentro del contenedor. |
| `extracto_bancario.csv` | **Fuente A:** movimientos del banco. |
| `operaciones_sistema.csv` | **Fuente B:** operaciones registradas en el sistema. |
| `load_csv.py` | Script que carga los dos CSV directamente a PostgreSQL. |

### 🌐 Raíz del proyecto

| Elemento | ¿Qué hace? |
|---|---|
| `public/` | Imágenes del frontend (avatar de Clara y fondos de login). |
| `.env` / `.env.example` | Variables de entorno globales (el `.env` real no se sube a Git). |
| `.gitignore` | Archivos que Git debe ignorar (secretos, volcados, etc.). |
| `docker-compose.yml` | Levanta todos los servicios (`db`, `backend`) juntos. |
| `ai_analysis.py` | Análisis con IA de los datos financieros. |
| `audit.py` | Auditoría de los registros. |
| `reconciliation.py` | **Conciliación:** compara el extracto bancario con las operaciones del sistema. |
| `FinancialRecord` | Archivo auxiliar con la definición/estructura del registro financiero. |
| `extracto_bancario.csv`, `operaciones_sistema.csv`, `load_csv.py` | Copias de los CSV y del script de carga en la raíz. |
| `package.json` / `package-lock.json` | Dependencias del frontend (Node.js). |
| `next.config.ts`, `tsconfig.json`, `eslint.config.mjs` | Configuración de Next.js, TypeScript y ESLint. |

---

## 🚀 Guía: cargar los CSV a la base de datos

> Todos los comandos son para **PowerShell** en la raíz del proyecto.

### Paso 1 — Guardar el cambio de `.gitignore`

Para no dejar cambios pendientes antes de cambiar de rama, confírmalo en `feature/generador-dataset`:

```powershell
git add .gitignore
git commit -m "chore: ignorar project_dump_*.txt"
```

### Paso 2 — Cambiar a la rama de backend y crear la nueva rama

```powershell
git checkout feature/backend-BE-1-Inicializar-módulo-de-autenticación
git checkout -b feature/carga-csv-a-db
```

> ℹ️ Al hacer checkout, los CSV desaparecerán de tu carpeta local. Es normal: siguen seguros en `feature/generador-dataset`.

### Paso 3 — Recuperar el stash de backend (si aún lo tienes)

Antes guardaste con `git stash push -u` los archivos `.gitignore`, `ai_analysis.py`, `audit.py`, `extract_project.py` y `reconciliation.py`. Para recuperarlos en la nueva rama:

```powershell
git stash list
git stash pop
```

> Si `git stash list` no muestra nada, ya no hay stash pendiente. No pasa nada, sigue adelante.

### Paso 4 — Traer SOLO los dos CSV a la rama nueva

Sin hacer merge completo, para evitar conflictos:

```powershell
git checkout feature/generador-dataset -- extracto_bancario.csv operaciones_sistema.csv
```

Verifica que aparezcan los dos archivos:

```powershell
Get-ChildItem *.csv
```

Luego haz commit:

```powershell
git add extracto_bancario.csv operaciones_sistema.csv
git commit -m "feat: agregar CSV del dataset para carga a PostgreSQL"
```

### Paso 5 — Confirmar Docker y las tablas en PostgreSQL

```powershell
docker compose ps
```

Deben aparecer `db` y `backend` corriendo. Si no:

```powershell
docker compose up -d db backend
```

Verifica que las tablas existen:

```powershell
docker compose exec db psql -U postgres -d ai_financial_agent -c "\dt"
```

Deben verse `upload_batches` y `financial_records` (además de `users` y `password_reset_tokens`). Si faltan, arranca el backend para que `create_all` las cree:

```powershell
docker compose up -d backend
docker compose logs backend --tail 50
```

Busca el mensaje: `[startup] Tablas verificadas/creadas automáticamente`.

### Paso 6 — Revisar los encabezados de los CSV

```powershell
Get-Content extracto_bancario.csv -TotalCount 2
Get-Content operaciones_sistema.csv -TotalCount 2
```

### Paso 7 — Script de carga directa

Crea el archivo `load_csv.py` en la raíz del proyecto. Se ajusta según los encabezados que veas en el paso anterior.

> 📝 El contenido de este script no venía en el documento original; pégalo aquí si quieres dejarlo documentado.

### Paso 8 — Copiar los archivos al contenedor y ejecutar

```powershell
docker compose cp operaciones_sistema.csv api:/app/operaciones_sistema.csv
docker compose cp extracto_bancario.csv api:/app/extracto_bancario.csv
docker compose cp load_csv.py api:/app/load_csv.py
docker compose exec api python /app/load_csv.py
```

### Paso 9 — Verificar en la base de datos

```powershell
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT count(*) FROM upload_batches;"
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT source_type, count(*) FROM financial_records GROUP BY source_type;"
```

---

## ✅ Validación de la carga (evidencias)

### 1. Conteo de la carga en la base de datos *(lo más importante)*

Ejecuta estos comandos y copia la salida (o guárdala en un `.txt`):

```powershell
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT id, file_name, financial_source, status, total_rows, processed_rows, error_rows FROM file_uploads ORDER BY id;"

docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT financial_source, COUNT(*) FROM financial_records GROUP BY financial_source;"
```

| Columna | Significado |
|---|---|
| `file_name` | Nombre del archivo cargado |
| `financial_source` | Origen de los datos (`FUENTE_A` o `FUENTE_B`) |
| `status` | Estado de la carga |
| `total_rows` | Filas totales del archivo |
| `processed_rows` | Filas guardadas correctamente |
| `error_rows` | Filas con error |

### 2. Muestra de los datos cargados *(opcional)*

**Fuente A — Extracto bancario:**

```powershell
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT transaction_id, transaction_date, amount_original, bank_reference FROM financial_records WHERE financial_source='FUENTE_A' LIMIT 5;"
```

**Fuente B — Operaciones del sistema:**

```powershell
docker compose exec db psql -U postgres -d ai_financial_agent -c "SELECT transaction_id, transaction_date, amount_original, bank_reference, bank_name FROM financial_records WHERE financial_source='FUENTE_B' LIMIT 5;"
```

---

## 🩺 Problemas frecuentes

| Problema | Solución |
|---|---|
| `git stash list` sale vacío | No hay nada pendiente; continúa con el siguiente paso. |
| Los CSV desaparecen al cambiar de rama | Es normal; recupéralos con el comando del **Paso 4**. |
| Faltan tablas en PostgreSQL | Ejecuta `docker compose up -d backend` y revisa los logs. |
| `db` o `backend` no aparecen en `docker compose ps` | Ejecuta `docker compose up -d db backend`. |

---

## 👥 Equipo

Proyecto **S1226_EQUIPO_5** — No Country.
