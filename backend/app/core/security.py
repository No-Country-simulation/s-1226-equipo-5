# backend/app/core/security.py
"""
Módulo de seguridad centralizado.

Responsabilidades:
- Hashing y verificación de contraseñas mediante bcrypt (passlib).
- Generación y validación de tokens JWT firmados con la SECRET_KEY.
- Utilizado por los endpoints de autenticación y por las dependencias
  que protegen rutas privadas.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import settings

# ---------------------------------------------------------------------------
# Configuración del contexto de hashing.
# - scheme "bcrypt": algoritmo robusto con salt automático por contraseña.
# - deprecated="auto": permite migrar hashes antiguos si en el futuro se
#   añaden nuevos esquemas sin romper compatibilidad.
# ---------------------------------------------------------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Genera el hash seguro de una contraseña en texto plano.

    Se usa en el registro de usuarios y en cualquier proceso que necesite
    almacenar credenciales de forma irreversible. bcrypt incorpora un salt
    aleatorio, por lo que dos contraseñas iguales producen hashes distintos.
    """
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """
    Compara una contraseña en texto plano contra su hash almacenado.

    Devuelve True si coinciden, False en caso contrario. La comparación la
    realiza passlib en tiempo constante para mitigar ataques de temporización.
    Se usa en el endpoint de login.
    """
    return pwd_context.verify(plain, hashed)


def create_access_token(
    subject: str,
    role: str,
    expires_minutes: int = 30
) -> str:
    """
    Crea un JWT firmado que identifica al usuario y su rol.

    Parámetros:
        subject: identificador del usuario (normalmente su ID o email),
                 que se guarda en el claim estándar "sub".
        role: rol del usuario (p. ej. "admin", "user"), usado por las
              dependencias de autorización para restringir accesos.
        expires_minutes: tiempo de vida del token en minutos (por defecto 30).

    El claim "exp" se calcula en UTC y es validado automáticamente por la
    librería jose al decodificar, rechazando tokens expirados.
    El token se firma con settings.SECRET_KEY y settings.ALGORITHM.
    """
    # Fecha/hora de expiración en UTC (recomendado para JWT).
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)

    # Payload con los claims: sujeto, rol y expiración.
    payload = {"sub": subject, "role": role, "exp": expire}

    # Firma y serializa el token en formato compacto (header.payload.signature).
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """
    Decodifica y valida un JWT recibido del cliente.

    Verifica:
        - Firma correcta con SECRET_KEY y el algoritmo configurado.
        - Integridad del token (no manipulado).
        - Expiración ("exp") y, si aplica, claims de tiempo estándar.

    Devuelve el payload como diccionario si el token es válido, o None si
    es inválido, está expirado o mal formado. Devolver None (en lugar de
    lanzar excepción) permite a las dependencias de autenticación responder
    con un 401 controlado sin filtrar detalles internos del error.
    """
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        # Token inválido, expirado o con firma incorrecta.
        return None