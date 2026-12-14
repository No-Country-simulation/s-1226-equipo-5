# AI Financial Agent · Generador de Datos Sintéticos

Utilidad en Python para generar conjuntos de datos ficticios pero realistas que simulan los registros contables de un sistema interno y el extracto de un banco. Estos datos sirven como insumo de desarrollo y pruebas para el backend del proyecto **AI Financial Agent**, sin exponer información financiera real.

---

## Tabla de contenido

- [Descripción general](#descripción-general)
- [Archivos generados](#archivos-generados)
- [Stack tecnológico](#stack-tecnológico)
- [Requisitos previos](#requisitos-previos)
- [Instalación y configuración](#instalación-y-configuración)
- [Ejecución](#ejecución)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Esquema de datos](#esquema-de-datos)
- [Visualización de los datasets](#visualización-de-los-datasets)
- [Solución de problemas](#solución-de-problemas)
- [Buenas prácticas](#buenas-prácticas)

---

## Descripción general

El script `generador_dataset.py` produce dos archivos CSV independientes:

1. **Operaciones del sistema**: registros contables internos (facturas, clientes, importes y estado de conciliación).
2. **Extracto bancario**: movimientos tal como los reportaría una entidad financiera.

Al ser datos sintéticos, son reproducibles, seguros de compartir en el equipo y adecuados para validar flujos de procesamiento, conciliación y análisis sobre el backend.

## Archivos generados

| Archivo                    | Registros | Descripción                                   |
| -------------------------- | :-------: | --------------------------------------------- |
| `operaciones_sistema.csv`  |    150    | Operaciones registradas en el sistema interno |
| `extracto_bancario.csv`    |    100    | Movimientos del extracto bancario             |

## Stack tecnológico

| Librería | Uso                                                          |
| -------- | ------------------------------------------------------------ |
| `pandas` | Manipulación de datos tabulares y exportación a CSV          |
| `numpy`  | Cálculos numéricos                                           |
| `faker`  | Generación de datos ficticios realistas (nombres, textos...) |

## Requisitos previos

- **Python 3** instalado y disponible en el `PATH`.
- **pip** (incluido con las instalaciones estándar de Python).
- Un editor o IDE a elección (IntelliJ IDEA, VS Code u otro).
- Terminal (PowerShell, CMD, Bash o Zsh).

Verifica la instalación:

```bash
python --version
pip --version
```

## Instalación y configuración

### 1. Crear la carpeta del proyecto

```bash
mkdir ai-financial-agent
cd ai-financial-agent
```

### 2. Crear y activar un entorno virtual

El entorno virtual aísla las dependencias del proyecto y evita conflictos con otros proyectos (equivalente conceptual a un classpath aislado en Java).

```bash
# Crear el entorno virtual (genera la carpeta "venv")
python -m venv venv
```

Activación según el sistema operativo:

```bash
# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

Al activarse correctamente, el prompt de la terminal mostrará `(venv)` al inicio de la línea.

Para salir del entorno virtual:

```bash
deactivate
```

### 3. Instalar dependencias

Con el entorno virtual activo:

```bash
pip install pandas numpy faker
```

Verifica la instalación:

```bash
pip list
```

> **Recomendación:** fija las versiones para garantizar reproducibilidad entre miembros del equipo.
>
> ```bash
> pip freeze > requirements.txt
> pip install -r requirements.txt
> ```

### 4. Agregar el script

Crea el archivo `generador_dataset.py` en la raíz del proyecto (desde IntelliJ IDEA, VS Code o el editor de tu preferencia) con el código del generador.

## Ejecución

Con el entorno virtual activo, desde la raíz del proyecto:

```bash
python generador_dataset.py
```

Verifica que se hayan generado los archivos:

```bash
# Windows
dir *.csv

# macOS / Linux
ls *.csv
```

## Estructura del proyecto

```text
ai-financial-agent/
├── venv/                       # Entorno virtual (no versionar)
├── generador_dataset.py        # Script generador de datos
├── operaciones_sistema.csv     # Salida: 150 registros
└── extracto_bancario.csv       # Salida: 100 registros
```

## Esquema de datos

### `operaciones_sistema.csv`

| Columna         | Descripción                              | Ejemplo                |
| --------------- | ---------------------------------------- | ---------------------- |
| `id_operacion`  | Identificador único de la operación      | `OP-00001`             |
| `fecha`         | Fecha de la operación (`AAAA-MM-DD`)     | `2026-09-23`           |
| `cliente`       | Nombre del cliente                       | `Alvarado-Laureano`    |
| `importe`       | Monto de la operación                    | `56554.20`             |
| `referencia`    | Referencia de factura                    | `FACT-0001`            |
| `descripcion`   | Concepto o detalle de la operación       | `Herramientas eléctricas` |
| `estado`        | Estado de conciliación                   | `CONCILIADA`           |

Ejemplo de registro:

```csv
id_operacion,fecha,cliente,importe,referencia,descripcion,estado
OP-00001,2026-09-23,Alvarado-Laureano,56554.20,FACT-0001,Herramientas eléctricas,CONCILIADA
```

### `extracto_bancario.csv`

Contiene 100 movimientos bancarios sintéticos. Consulta la cabecera del archivo generado para conocer el detalle de sus columnas.

## Visualización de los datasets

| Opción                       | Ideal para                                              |
| ---------------------------- | ------------------------------------------------------- |
| **VS Code**                  | Inspección rápida en texto plano desde el Explorer      |
| **VS Code + Rainbow CSV**    | Columnas diferenciadas por color y alineadas visualmente |
| **Microsoft Excel**          | Vista tabular completa (doble clic sobre el CSV)        |
| **Notepad++**                | Revisión del dato crudo (clic derecho → Abrir con)      |

Para instalar **Rainbow CSV** en VS Code: `Ctrl + Shift + X` → buscar `Rainbow CSV` → **Install**.

## Solución de problemas

| Síntoma                                         | Causa probable                          | Solución                                                       |
| ----------------------------------------------- | --------------------------------------- | -------------------------------------------------------------- |
| `python` no se reconoce como comando            | Python no está en el `PATH`             | Reinstalar Python marcando *Add Python to PATH*                |
| `ModuleNotFoundError: No module named 'faker'`  | Entorno virtual inactivo o sin dependencias | Activar `venv` y ejecutar `pip install pandas numpy faker` |
| `venv\Scripts\activate` bloqueado en PowerShell | Política de ejecución restringida       | Ejecutar `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Los CSV no aparecen tras la ejecución           | Script ejecutado desde otra carpeta     | Ejecutar el script desde la raíz del proyecto                  |

## Buenas prácticas

- Agrega `venv/` a tu `.gitignore` para no versionar el entorno virtual.
- Mantén un `requirements.txt` actualizado y versionado.
- Trata los CSV generados como artefactos reproducibles: puedes regenerarlos en cualquier momento ejecutando el script.
- Nunca mezcles estos datos sintéticos con datos financieros reales.
