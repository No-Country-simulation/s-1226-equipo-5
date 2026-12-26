# backend/app/services/email_service.py
"""
Servicio de envío de correos electrónicos.

Responsabilidades:
- Centralizar la lógica de envío de correos transaccionales (recuperación
  de contraseña).
- Enviar correos reales vía SMTP (STARTTLS) usando credenciales cargadas
  desde variables de entorno (`settings`), sin hardcodear secretos.
- Mantener un modo desarrollo seguro y visible: si no hay credenciales SMTP
  configuradas, imprime/registra el enlace en los logs en lugar de fallar.

Consideraciones de producción:
    - Usar una contraseña de aplicación (Gmail) o credenciales de un
      proveedor transaccional (SendGrid, Mailgun, AWS SES).
    - El enlace con el token debe viajar por TLS (STARTTLS) y no quedar
      expuesto en logs accesibles a terceros.
    - Opcionalmente, ejecutar el envío como BackgroundTask de FastAPI
      para no bloquear la respuesta HTTP del endpoint.
"""

import logging
import smtplib
from email.message import EmailMessage

# Instancia de configuración global (lee variables del .env / entorno).
from app.core.config import settings

# =============================================================================
# Configuración de logging a nivel de módulo
# =============================================================================
# `basicConfig(level=INFO)` garantiza que los mensajes emitidos con
# logger.info(...) se muestren en stdout/stderr (visibles con `docker logs`),
# aunque Uvicorn no haya configurado el root logger para INFO.
logging.basicConfig(level=logging.INFO)

# Logger del módulo: permite identificar el origen de los mensajes en los
# logs de la aplicación (útil para filtrar y diagnosticar en producción).
logger = logging.getLogger(__name__)


def send_reset_email(email: str, reset_link: str) -> None:
    """
    Envía el correo de recuperación de contraseña al destinatario indicado.

    Parámetros:
        email: dirección de correo del destinatario (usuario solicitante).
        reset_link: URL completa con el token de restablecimiento que el
                    usuario debe abrir para definir una nueva contraseña.

    Comportamiento:
        - Si `SMTP_USER` o `SMTP_PASSWORD` están vacíos (modo desarrollo),
          registra e imprime el enlace con prefijo `[DEV EMAIL]` y retorna.
        - Si están configurados, construye un `EmailMessage` y lo envía
          mediante `smtplib.SMTP` con STARTTLS (puerto 587 típicamente).

    Seguridad:
        - Usa STARTTLS para cifrar la conexión con el servidor SMTP.
        - Las credenciales se leen desde `settings` (variables de entorno),
          nunca desde el código fuente.
        - El token del enlace tiene vigencia corta controlada por
          `PasswordResetToken.expires_at` (1 hora por defecto).
    """
    # -------------------------------------------------------------------------
    # 1) Modo desarrollo: sin credenciales SMTP -> registrar/imprimir enlace.
    #    Se usa tanto `print` como `logger.info` para garantizar visibilidad
    #    en la consola de Docker aunque el logger no esté bien configurado.
    # -------------------------------------------------------------------------
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        mensaje_dev = (
            f"[DEV EMAIL] Para: {email} | Enlace de recuperación: {reset_link}"
        )
        # Visible siempre en stdout (docker logs)
        print(mensaje_dev)
        # Registro estructurado para filtros/archivos de log
        logger.info(mensaje_dev)
        return

    # -------------------------------------------------------------------------
    # 2) Construcción del mensaje de correo (EmailMessage).
    #    - Subject: asunto claro para el usuario.
    #    - From: remitente efectivo (SMTP_FROM o SMTP_USER).
    #    - To: destinatario solicitante.
    #    - Body: instrucciones y enlace de recuperación.
    # -------------------------------------------------------------------------
    msg = EmailMessage()
    msg["Subject"] = "Recuperación de contraseña - AI Financial Agent"
    msg["From"] = settings.SMTP_FROM_EFFECTIVE
    msg["To"] = email
    msg.set_content(
        f"Hola,\n\n"
        f"Recibimos una solicitud para restablecer tu contraseña.\n"
        f"Abre este enlace para continuar (válido por 1 hora):\n\n"
        f"{reset_link}\n\n"
        f"Si no solicitaste este cambio, ignora este correo.\n"
    )

    # -------------------------------------------------------------------------
    # 3) Envío real vía SMTP con STARTTLS.
    #    - smtplib.SMTP(host, port): conexión al servidor SMTP.
    #    - starttls(): negocia cifrado TLS antes de autenticar.
    #    - login(): autenticación con usuario y contraseña de aplicación.
    #    - send_message(): envía el mensaje construido.
    # -------------------------------------------------------------------------
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)

        mensaje_ok = f"[EMAIL SENT] Correo de recuperación enviado a {email}"
        print(mensaje_ok)
        logger.info(mensaje_ok)

    except Exception as exc:
        # Registra e imprime el error sin exponer credenciales en el log.
        mensaje_err = (
            f"[EMAIL ERROR] No se pudo enviar el correo a {email}: {exc}"
        )
        print(mensaje_err)
        logger.error(mensaje_err)
        raise