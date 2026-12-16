# Nexo — Conciliación inteligente

MVP frontend para el equipo de operaciones de una fintech B2B enfocada en pymes ferreteras de LATAM. Nexo centraliza movimientos, sugiere coincidencias y ayuda a resolver excepciones de conciliación.

## Ejecutar localmente

```bash
npm install
npm run dev
```

Abre [http://localhost:3000](http://localhost:3000).

Si la página no abre, ejecuta `npm run dev` desde la carpeta del proyecto y abre la URL que Next.js muestra bajo **Local**. Mantén esa terminal abierta mientras uses la aplicación.

## Registro y recuperación

El registro, la sesión y la gestión de usuarios son simulaciones en el navegador. Usa las cuentas de demostración y datos de prueba. La recuperación muestra un enlace de prueba en la misma pestaña. Conecta estas pantallas a la autenticación y al envío de correo del backend del equipo cuando esté disponible.

## Incluye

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
