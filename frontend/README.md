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

Copia `.env.example` a `.env.local` para conectar FastAPI. `NEXT_PUBLIC_API_URL` es una URL pública. Configura `NEXT_PUBLIC_AUTH_LOGIN_PATH` y `NEXT_PUBLIC_AUTH_SESSION_PATH` cuando BE1 confirme las rutas y el contrato. El adaptador provisional envía `{ email, password }` por JSON, espera que FastAPI establezca la cookie de sesión y consulta el estado de sesión antes de continuar. El backend debe permitir solicitudes con credenciales desde el origen del frontend si son distintos. Confirma el formato, el mecanismo de sesión y CORS con BE1 antes de habilitar el acceso. Mantén claves y credenciales privadas fuera de las variables `NEXT_PUBLIC_*`.

Mientras BE1 prepara la autenticación, la ruta `/` abre la pantalla de acceso de `/demo`. Deja el correo y la contraseña vacíos y pulsa **Iniciar sesión** para abrir el perfil administrador de prueba. Cuando esté lista la integración, configura `NEXT_PUBLIC_DEMO_ACCESS=false` para que `/` vuelva a dirigir a `/login` (RF-01). Reinicia Next.js tras cambiar la configuración. `/workspace` comprueba la sesión y sirve de base para los módulos posteriores. Ejecuta `npm run lint` y `npm run build` para verificar los cambios.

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
