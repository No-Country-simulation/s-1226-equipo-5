# Nexo — Conciliación inteligente

MVP frontend para el equipo de operaciones de una fintech B2B enfocada en pymes ferreteras de LATAM. Nexo centraliza movimientos, sugiere coincidencias y ayuda a resolver excepciones de conciliación.

## Ejecutar localmente

```bash
npm install
npm run dev
```

Abre [http://localhost:3000](http://localhost:3000).

## Registro y recuperación

Las cuentas nuevas se guardan en `.local-data/` con contraseñas cifradas mediante hash y se crean con el rol de usuario. Para habilitar los correos de recuperación, configura `RESEND_API_KEY`, `NEXO_RESET_FROM` (remitente verificado en Resend) y `NEXO_APP_URL` (por ejemplo, `http://localhost:3000` en desarrollo) en `.env.local`. Los enlaces vencen después de 30 minutos y se pueden usar una sola vez. El almacenamiento local está pensado para ejecutar el MVP en una sola instancia.

## Incluye

- Dashboard operativo con métricas y alertas.
- Bandeja de conciliación con búsqueda y filtros.
- Detalle de movimiento y coincidencia sugerida por IA.
- Vistas de movimientos, comercios y reportes.
- Asistente contextual Clara.
- Diseño responsive para escritorio, tablet y móvil.
