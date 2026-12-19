# AI Financial Agent — Frontend

Base Next.js con App Router, TypeScript, ESLint y Recharts para un MVP de conciliación de pagos orientado a pymes ferreteras de LATAM.

## Ejecutar localmente

Desde la raíz del repositorio, entra en `frontend/` antes de ejecutar los comandos de Next.js.

```bash
cd frontend
npm install
npm run dev
```

Abre [http://localhost:3000](http://localhost:3000).

Si la página no abre, ejecuta `npm run dev` desde la carpeta del proyecto y abre la URL que Next.js muestra bajo **Local**. Mantén esa terminal abierta mientras uses la aplicación.

## Estructura e integración del Sprint 1

- `src/app/` contiene las rutas, el layout y la pantalla de error.
- `src/components/` contiene la interfaz y los componentes reutilizables.
- `src/services/` contiene el cliente HTTP y el adaptador de autenticación.
- `src/types/` contiene los tipos compartidos.
- `public/` contiene los recursos estáticos.

Copia .env.example a .env.local si necesitas cambiar la configuración. NEXT_PUBLIC_API_URL indica el origen de FastAPI (por defecto http://localhost:8000). En local, abre el frontend en http://localhost:3000 para usar el origen que permite el backend. Reinicia Next.js tras cambiar estas variables.

La ruta / abre /login. El inicio de sesión, el registro y la recuperación usan los endpoints de /api/v1/auth. FastAPI asigna el rol de la cuenta y devuelve un token Bearer. El frontend conserva la sesión en la pesta?a para abrir /workspace y la elimina al cerrar sesión o al expirar. El enlace que envía el backend abre /reset para establecer una contraseña nueva.

Para revisar las pantallas sin FastAPI, entra en /demo, deja los campos vacíos y pulsa **Iniciar sesión**. NEXT_PUBLIC_DEMO_ACCESS=true permite abrir la demo desde /. En /workspace las operaciones y reportes siguen usando datos locales. La carga XLSX y la administración de equipo requieren endpoints habilitados con sus contratos públicos.

## Prototipo del MVP

La ruta `/demo` conserva las pantallas construidas anteriormente para validar el MVP con datos de prueba. Tiene una sesión independiente que se simula en el navegador. El registro y la recuperación de prueba viven bajo `/demo`.

- Dashboard operativo con métricas y alertas.
- Bandeja de conciliación con búsqueda y filtros.
- Detalle de movimiento y coincidencia sugerida por IA.
- Vistas de movimientos, comercios y reportes.
- Asistente contextual Clara.
- Diseño responsive para escritorio, tablet y móvil.

## Conciliación y reportes

En **Cargas y resultados**, importa un CSV o la primera hoja de un XLSX por cada fuente. La Fuente A contiene facturación y cuentas por cobrar. La Fuente B contiene movimientos bancarios y pagos. Usa los encabezados `id,factura,fecha,importe,moneda,cliente,referencia,estado`. Se aceptan fechas ISO o día/mes/año y monedas MXN, ARS y COP. La pantalla indica los estados admitidos y los errores por fila. Las tasas de prueba se expresan en MXN por unidad y se conservan con el lote.

El administrador financiero gestiona usuarios y puede corregir, aprobar o rechazar casos. El analista de operaciones puede procesar archivos, consultar casos y dejar observaciones. Usa **Indicadores** o **Reportes** para filtrar y exportar resultados en Excel o PDF. Los lotes y sus revisiones se conservan en el navegador por organización. La persistencia compartida en PostgreSQL y la autorización de decisiones en el backend quedan fuera de esta implementación local.

La revisión asistida muestra señales calculadas localmente. La integración con Gemini corresponde al backend y sus recomendaciones se mostrarán como información de solo lectura.
