# AI Financial Agent · Frontend

Aplicación web para cargar registros financieros, revisar conciliaciones y consultar indicadores por organización. Usa Next.js con App Router, React y TypeScript. ExcelJS lee y exporta hojas de cálculo, Recharts dibuja los gráficos y jsPDF genera los reportes PDF.

## 1. Ejecutar el proyecto

Desde la raíz del repositorio, con Node.js 20.9 o superior y npm:

```bash
cd frontend
npm ci
npm run dev
```

Abre [localhost:3000/login](http://localhost:3000/login) e inicia sesión con una cuenta activa de FastAPI.

Para probar la autenticación, inicia FastAPI y PostgreSQL según la configuración del repositorio y usa una cuenta activa de esa base de datos. Abre el frontend desde el origen permitido en CORS, normalmente `http://localhost:3000`. Si Next.js elige otro puerto, inclúyelo en la configuración de CORS del backend.

| Variable pública | Valor predeterminado | Uso |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Origen de FastAPI. Las rutas de autenticación ya incluyen `/api/v1`. |
| `NEXT_PUBLIC_XLSX_UPLOAD_PATH` | Vacía | Ruta relativa de carga Excel, por ejemplo `/uploads/xlsx` una vez publicada y protegida por FastAPI. |

Copia `.env.example` a `.env.local` para personalizar estos valores. Las variables `NEXT_PUBLIC_*` quedan visibles en el cliente. Reinicia el servidor de desarrollo o recompila para aplicar cambios.

## 2. Estructura

| Ubicación | Responsabilidad |
| --- | --- |
| `src/app/` | Rutas, redirección inicial, layout global y pantalla de error. |
| `src/components/dashboard.tsx` | Login, navegación operativa, organizaciones, notificaciones, configuración, equipo y panel de Clara. |
| `src/components/account-form.tsx`, `demo-auth.ts` | Formularios de cuenta y flujos simulados de la demo. |
| `src/components/source-upload.tsx`, `reconciliation-workspace.tsx` | Selección y validación por fuente, historial de cargas, bandeja y revisión de casos. |
| `src/components/reconciliation.ts`, `financial-files.ts` | Modelo de registros, lectura, validación, conciliación local y exportaciones. |
| `src/components/activity-summary.tsx`, `activity-summary-data.ts`, `operation-reports.tsx` | Indicadores, periodos, gráficos, filtros y detalle de reportes. |
| `src/components/clara-answers.ts` | Respuestas que Clara calcula sobre los lotes locales. |
| `src/components/regional.tsx`, `translations.ts`, `time-zones.ts` | Selector de idioma, etiquetas, reloj y zonas horarias. |
| `src/components/login-extras.tsx`, `financial-logo.tsx`, `public/` | Carrusel, pie de página, identidad visual, retrato de Clara e iconos sociales. |
| `src/services/`, `src/types/` | Cliente HTTP, adaptadores de autenticación y cargas y tipos de sesión. |
| `src/app/globals.css`, `src/components/*.css` | Estilos globales y estilos de cada módulo. |

## 3. Rutas y autenticación

| Ruta | Comportamiento |
| --- | --- |
| `/` | Redirige a `/login`. |
| `/login` | Autenticación por correo y contraseña. |
| `/registro`, `/recuperar`, `/reset?token=…` | Registro y recuperación con FastAPI. |
| `/workspace` | Área protegida en el cliente. Valida la sesión con FastAPI antes de mostrar el dashboard. |
| `/demo` y rutas antiguas bajo ese prefijo | Redirigen a `/login`. |

| Método y ruta | Contrato |
| --- | --- |
| `POST /api/v1/auth/login` | JSON con `email` y `password`. Devuelve `access_token`, `token_type` y `user`. |
| `GET /api/v1/users/me` | Bearer. Devuelve identidad activa, nombre y rol vigentes. |
| `POST /api/v1/auth/logout` | Bearer. Solicita revocar el token vigente. |
| `POST /api/v1/auth/register` | JSON con `email`, `password` y `full_name`. |
| `POST /api/v1/auth/forgot-password` | JSON con `email`. FastAPI devuelve un mensaje genérico y gestiona el correo. |
| `POST /api/v1/auth/reset-password` | JSON con `token` y `new_password`. |

El cliente conserva la sesión en `sessionStorage` durante la pestaña y usa la fecha de expiración del token para volver a `/login`. Si FastAPI rechaza el acceso al perfil con `401` o `403`, el cliente descarta la sesión. Al cerrar sesión elimina el token local y avisa si la API no confirma la revocación.

| Acción | Administrador financiero | Analista de operaciones |
| --- | --- | --- |
| Cargar, conciliar, consultar reportes y registrar observaciones | Sí | Sí |
| Editar la configuración de la organización | Sí | — |
| Corregir, aprobar o rechazar casos locales | Sí | — |
| Gestionar equipo desde la interfaz | Pendiente de integración | — |

La autorización de las peticiones protegidas corresponde a FastAPI. Consulta la [documentación de RBAC](../README.md) para las dependencias del backend.

## 4. Cargas por fuente e historial

En **Cargas y resultados → Carga**, selecciona el archivo y pulsa **Validar y cargar**. Si el XLSX tiene varias hojas, selecciona la que contiene los registros y pulsa el botón de nuevo. El flujo admite CSV separado por comas o punto y coma, y Excel `.xlsx`. El límite local es de 2 MB y 2.000 registros por archivo. Para Excel se admiten hasta 100 columnas.

```csv
id_transaccion,factura,fecha,importe,moneda,cliente,referencia,estado
TX-01,F-001,2026-12-23,120.00,MXN,CLI-01,REF-001,PAGADO
```

Las ocho columnas deben estar presentes. En **Fuente A** (facturación y cuentas por cobrar), la referencia bancaria puede quedar vacía. En **Fuente B** (movimientos bancarios y pagos), pueden quedar vacíos la factura y el cliente. Usa fechas ISO o día/mes/año, importes positivos y monedas MXN, ARS o COP. La pantalla lista los estados admitidos.

Los errores de estructura se muestran en la tarjeta de cada fuente. Los errores de contenido aparecen con el número de fila. **Ejecutar conciliación** se habilita cuando ambas fuentes tienen archivos válidos. **Historial** guarda el archivo, la hoja cuando corresponde, la fuente, el usuario, la fecha, el destino y el resultado del intento.

En una sesión de FastAPI, una ruta XLSX configurada habilita **Validar y enviar a la API**. El cliente envía `multipart/form-data` con `file`, `source_type` (`SOURCE_A` o `SOURCE_B`) y `sheet_name` cuando corresponde, con autorización Bearer. Interpreta el estado, errores y disponibilidad para conciliar de la respuesta. En la versión actual el router XLSX todavía no está registrado. CSV, el historial compartido y la persistencia en PostgreSQL requieren sus contratos HTTP.

## 5. Navegación y datos

- **Resumen** muestra transacciones procesadas, porcentaje conciliado, discrepancias, pendientes, duplicados y pagos parciales. Filtra por fecha de referencia y período, moneda, estado e ID de cliente. Los filtros actualizan los indicadores, los gráficos Recharts y la muestra de casos.
- **Reportes** agrega el año, desglose por operación, filtros y exportaciones locales XLSX/PDF. Para probar ambos formatos, procesa dos archivos válidos en **Cargas y resultados** y después abre **Reportes**.
- **Conciliación** muestra importes originales, diferencia en la misma moneda y motivo del motor. El detalle permite consultar originales y registrar revisiones según el rol. El panel de discrepancia identifica las señales del motor local y requiere revisión humana. **Cargas y resultados** reúne la importación, los resultados y los historiales.
- **Movimientos**, **Comercios** y **Fuentes de conciliación** presentan información del prototipo. Las organizaciones y preferencias se guardan en este navegador.
- **Clara** consulta lotes locales y responde sobre pagos, facturas pendientes y conciliaciones. El análisis con Gemini está pendiente de integración.
- El selector regional ofrece `es-419`, `es-ES`, `en-US`, `en-GB`, `pt-BR` y `pt-PT`. El reloj y los formatos usan zonas IANA e `Intl`. Las etiquetas sin traducción disponible conservan el original.
- Los lotes y su historial local se separan por organización y cuenta. El repositorio documenta por separado las [reglas del dominio de conciliación del backend](../docs/reconciliation-rules.md).

## 6. Verificación y compilación

```bash
npm run lint
npx --no-install tsc --noEmit
npm run build
npm run start
```

| Escenario | Resultado esperado |
| --- | --- |
| Abrir `/workspace` sin sesión | Redirección a `/login`. |
| Entrar con una cuenta activa y cerrar sesión | Se muestra el rol confirmado en `/me` y se solicita la revocación del token. |
| Entrar como analista | Las acciones de corrección, decisión y configuración quedan restringidas. |
| Cargar un CSV sin la columna `moneda` | Error de estructura e intento visible en Historial. |
| Cargar XLSX con varias hojas y una fila incompleta | El selector permite elegir hoja y se muestra la fila inválida antes de conciliar. |
| Procesar dos fuentes válidas | Resultados, indicadores y reportes se actualizan con el lote local. |

La compilación descarga las fuentes configuradas con `next/font`. Ejecuta `npm run start` después de compilar y revisa la URL que Next.js imprime si el puerto predeterminado está ocupado.

## 7. Despliegue en Vercel

El `vercel.json` de la raíz define Next.js y FastAPI como servicios del mismo proyecto. Importa o vincula el repositorio desde la raíz. Las rutas `/api/` y `/health` llegan a FastAPI y la interfaz usa el mismo dominio. Puedes configurar `NEXT_PUBLIC_API_URL=/` explícitamente en Vercel.

Configura `DATABASE_URL` con una conexión externa de PostgreSQL y `SECRET_KEY` con una clave de al menos 32 caracteres en las variables privadas del proyecto. Conserva la base existente si quieres conservar sus cuentas. Define `FRONTEND_URL` con el dominio público y configura SMTP para enviar enlaces de recuperación. Revisa las migraciones de Alembic del backend antes de conectar una base existente a otro entorno.

Antes de promover el despliegue, revisa `/health`, abre `/login` e inicia sesión con una cuenta de prueba de ese entorno. Comprueba el perfil y el cierre de sesión.
