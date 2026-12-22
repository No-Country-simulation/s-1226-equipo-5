# backend/app/core/security.py
"""
Módulo de seguridad centralizado.

Responsabilidades:
- Hashing y verificación de contraseñas mediante bcrypt (passlib).
- Generación y validación de tokens JWT firmados con la SECRET_KEY.
- Gestión de claims JWT estándar (sub, exp, iat) y personalizados (jti, role).
- Utilizado por los endpoints de autenticación y por las dependencias
  que protegen rutas privadas.

Arquitectura de seguridad:
- Contraseñas: hashing irreversible con bcrypt (salt automático por contraseña).
- Tokens JWT: firma simétrica HS256 con SECRET_KEY, expiración configurable.
- Revocación (RF-02): cada token incluye un claim `jti` (JWT ID único) que
  permite invalidarlo antes de su expiración natural mediante blacklist.

Dependencias externas:
- passlib[bcrypt]: hashing de contraseñas con algoritmo bcrypt.
- python-jose[cryptography]: firma y validación de tokens JWT.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# =============================================================================
# Configuración del contexto de hashing (bcrypt)
# =============================================================================
# - scheme "bcrypt": algoritmo robusto con salt automático por contraseña.
#   Cada hash generado incluye un salt único, por lo que dos contraseñas
#   iguales producen hashes distintos (protección contra rainbow tables).
# - deprecated="auto": permite migrar hashes antiguos si en el futuro se
#   añaden nuevos esquemas sin romper compatibilidad con credenciales existentes.
# - round: número de iteraciones de bcrypt (por defecto 12, ajustable según
#   requisitos de rendimiento/seguridad).
# =============================================================================
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Genera el hash seguro de una contraseña en texto plano.

    Se usa en el registro de usuarios y en cualquier proceso que necesite
    almacenar credenciales de forma irreversible. bcrypt incorpora un salt
    aleatorio, por lo que dos contraseñas iguales producen hashes distintos.

    Args:
        password: Contraseña en texto plano proporcionada por el usuario.

    Returns:
        Hash bcrypt de la contraseña (formato: $2b$12$<salt><hash>).

    Nota de seguridad:
        - El hash es irreversible: no se puede recuperar la contraseña original.
        - El salt está incluido en el hash, por lo que no requiere almacenamiento
          separado.
        - El tiempo de computación es intencionalmente alto (~100ms) para
          mitigar ataques de fuerza bruta.
    """
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """
    Compara una contraseña en texto plano contra su hash almacenado.

    Devuelve True si coinciden, False en caso contrario. La comparación la
    realiza passlib en tiempo constante para mitigar ataques de temporización
    (timing attacks), donde un atacante podría inferir información sobre el
    hash midiendo el tiempo de respuesta.

    Args:
        plain: Contraseña en texto plano proporcionada por el usuario (login).
        hashed: Hash bcrypt almacenado en la base de datos.

    Returns:
        True si la contraseña coincide con el hash, False en caso contrario.

    Uso:
        - Endpoint de login: verificar credenciales del usuario.
        - Cambio de contraseña: validar la contraseña actual antes de actualizar.

    Nota de seguridad:
        - La comparación en tiempo constante evita filtrar información sobre
          el hash mediante análisis de tiempo de respuesta.
        - Nunca almacenar ni loguear la contraseña en texto plano.
    """
    return pwd_context.verify(plain, hashed)


def create_access_token(
    subject: str,
    role: str,
    expires_minutes: int = 30,
) -> str:
    """
    Crea un JWT firmado que identifica al usuario y su rol.

    Claims incluidos en el token:
        - sub (subject): identificador del usuario (ID o email), estándar JWT.
        - role: rol del usuario para autorización basada en roles (RBAC).
        - exp (expiration): fecha de expiración en UTC, validada automáticamente
          por la librería jose al decodificar.
        - iat (issued at): fecha de emisión del token en UTC.
        - jti (JWT ID): identificador único del token (UUID4), necesario para
          implementar la blacklist de revocación (RF-02: cierre de sesión).

    Args:
        subject: Identificador del usuario (normalmente su ID como string o email),
                 que se guarda en el claim estándar "sub".
        role: Rol del usuario (p. ej. "ADMIN_FINANCIERO", "ANALISTA_OPERACIONES"),
              usado por las dependencias de autorización para restringir accesos.
        expires_minutes: Tiempo de vida del token en minutos (por defecto 30).
                         Configurado vía settings.ACCESS_TOKEN_EXPIRE_MINUTES.

    Returns:
        Token JWT firmado en formato compacto (header.payload.signature).

    Nota de seguridad:
        - El token se firma con settings.SECRET_KEY y settings.ALGORITHM (HS256).
        - La SECRET_KEY debe ser única por entorno y nunca subirse al repositorio.
        - El claim `jti` permite invalidar tokens específicos antes de su
          expiración natural (implementación de logout real en esquema stateless).
        - El claim `exp` es validado automáticamente por jose; tokens expirados
          son rechazados sin necesidad de verificación explícita.

    Ejemplo de payload decodificado:
        {
            "sub": "1",
            "role": "ADMIN_FINANCIERO",
            "exp": 1703260800,
            "iat": 1703259000,
            "jti": "550e8400-e29b-41d4-a716-446655440000"
        }
    """
    # Fecha/hora de emisión y expiración en UTC (recomendado para JWT).
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes)

    # Generar JWT ID único para este token (necesario para blacklist de revocación).
    # UUID4 garantiza unicidad sin coordinación centralizada.
    jti = str(uuid.uuid4())

    # Payload con los claims estándar (sub, exp, iat) y personalizados (role, jti).
    payload = {
        "sub": subject,
        "role": role,
        "exp": expire,
        "iat": now,
        "jti": jti,
    }

    # Firma y serializa el token en formato compacto (header.payload.signature).
    # El header incluye el algoritmo (HS256) y el tipo (JWT) automáticamente.
    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def decode_token(token: str) -> Optional[dict]:
    """
    Decodifica y valida un JWT recibido del cliente (versión tolerante a errores).

    Verifica:
        - Firma correcta con SECRET_KEY y el algoritmo configurado (HS256).
        - Integridad del token (no manipulado).
        - Expiración ("exp") y, si aplica, claims de tiempo estándar.

    Args:
        token: Token JWT en formato compacto (header.payload.signature).

    Returns:
        Diccionario con los claims del token si es válido, o None si es inválido,
        está expirado o mal formado.

    Nota de diseño:
        - Devolver None (en lugar de lanzar excepción) permite a las dependencias
          de autenticación (get_current_user) responder con un 401 controlado
          sin filtrar detalles internos del error.
        - Esta función es usada por `deps.py` para validar tokens en cada petición.

    Uso:
        - Dependencia `get_current_user` en `deps.py`.
        - Cualquier endpoint que necesite validar un token sin fallar ruidosamente.
    """
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except JWTError:
        # Token inválido, expirado o con firma incorrecta.
        # Se retorna None para que el caller maneje el error de forma controlada.
        return None


def decode_access_token(token: str) -> dict:
    """
    Decodifica y valida un JWT, retornando el payload completo o lanzando excepción.

    A diferencia de `decode_token`, esta función lanza `JWTError` si el token
    es inválido, permitiendo al caller manejar el error explícitamente.

    Args:
        token: Token JWT en formato compacto (header.payload.signature).

    Returns:
        Diccionario con los claims del token (sub, role, exp, iat, jti).

    Raises:
        JWTError: Si el token está malformado, expirado o la firma es inválida.

    Nota de diseño:
        - Esta función es usada por el endpoint de logout para obtener el `jti`
          y `exp` del token antes de revocarlo.
        - Lanzar excepción permite diferenciar entre "token inválido" y "token
          válido pero revocado" en la lógica de negocio.

    Uso:
        - Endpoint `POST /api/v1/auth/logout` para extraer claims antes de revocar.
        - Cualquier escenario donde se necesite el payload completo y manejar
          errores de forma explícita.

    Ejemplo de uso:
        try:
            payload = decode_access_token(token)
            jti = payload["jti"]
            exp = payload["exp"]
        except JWTError:
            raise HTTPException(status_code=401, detail="Token inválido")
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        return payload
    except JWTError as e:
        # Propagar el error para que el caller lo maneje explícitamente.
        # Esto permite diferenciar entre "token inválido" y otros casos.
        raise e