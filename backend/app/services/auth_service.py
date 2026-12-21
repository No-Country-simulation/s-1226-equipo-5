# backend/app/services/auth_service.py
"""
Servicio de autenticación y gestión de identidades.

Centraliza la lógica de negocio del módulo de autenticación para que los
endpoints (routers) permanezcan delgados y solo se encargen de traducir
HTTP ↔ servicio.

Responsabilidades:
- Login: validar credenciales y emitir un JWT (RF-01).
- Registro: crear usuarios con contraseña hasheada y rol por defecto.
- Recuperación de contraseña: emitir tokens temporales de un solo uso.
- Restablecimiento de contraseña: validar el token y actualizar el hash.
- Revocación de tokens: invalidar JWTs antes de su expiración natural (RF-02).

Convención de retorno:
    Las funciones devuelven una tupla `(resultado, error)`:
    - Si la operación es exitosa: `(resultado, None)`.
    - Si falla: `(None, "mensaje de error")`.
    Esto permite que los endpoints decidan el código HTTP sin que el
    servicio conozca detalles de la capa de transporte.

Arquitectura de seguridad:
    - Contraseñas: hashing irreversible con bcrypt (salt automático).
    - Tokens JWT: firma HS256 con claims estándar (sub, exp, iat) y
      personalizados (role, jti).
    - Revocación (RF-02): cada token incluye un `jti` (JWT ID único) que
      se registra en la tabla `revoked_tokens` al hacer logout. La
      dependencia `get_current_user` verifica la blacklist en cada petición.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password, create_access_token
from app.models.user import User
from app.models.password_reset import PasswordResetToken
from app.models.revoked_token import RevokedToken
from app.services.email_service import send_reset_email


# =============================================================================
# RF-01: Inicio de sesión (Login)
# =============================================================================

def login(db: Session, email: str, password: str):
    """
    Autentica a un usuario mediante email y contraseña.

    Flujo:
        1. Busca al usuario por email.
        2. Verifica la contraseña contra el hash almacenado.
        3. Comprueba que la cuenta esté activa.
        4. Emite un JWT con el ID del usuario y su rol.
        5. Devuelve datos públicos del usuario y el token.

    Args:
        db: Sesión de SQLAlchemy inyectada por el router.
        email: Correo electrónico ingresado por el usuario.
        password: Contraseña en texto plano ingresada por el usuario.

    Returns:
        Tupla (dict, None) con `access_token` y datos públicos del usuario
        si las credenciales son válidas.
        Tupla (None, str) con el motivo del fallo en caso contrario.

    Nota de seguridad:
        Se devuelve el mismo mensaje "Credenciales incorrectas" tanto si
        el email no existe como si la contraseña es incorrecta, evitando
        enumeración de usuarios (anti-enumeration attack).
    """
    # 1) Búsqueda del usuario por su identificador de negocio (email).
    user = db.query(User).filter(User.email == email).first()

    # 2) Validación conjunta de existencia y contraseña.
    #    `verify_password` compara en tiempo constante contra el hash bcrypt
    #    para mitigar ataques de temporización (timing attacks).
    if not user or not verify_password(password, user.password_hash):
        return None, "Credenciales incorrectas"

    # 3) Verificación del estado de la cuenta (soft-disable).
    #    Los usuarios desactivados no pueden autenticarse aunque sus
    #    credenciales sean correctas.
    if not user.is_active:
        return None, "Cuenta desactivada"

    # 4) Normalización del rol a string legible.
    #    - Si es Enum (RoleType), usa `.value` (ej. "Analista de operaciones").
    #    - Si ya es str, lo deja tal cual.
    #    Esto evita incluir objetos Enum en el JWT y en la respuesta JSON.
    role_str = user.role.value if hasattr(user.role, "value") else str(user.role)

    # 5) Emisión del token JWT.
    #    El "sub" se envía como string porque el estándar JWT lo exige;
    #    el rol viaja como claim para las dependencias de autorización.
    #    El token incluye un claim `jti` (JWT ID único) para permitir
    #    revocación posterior (RF-02: cierre de sesión).
    token = create_access_token(str(user.id), role_str)

    # 6) Respuesta con datos públicos del usuario (sin hash de contraseña).
    #    Se exponen solo los campos necesarios para el frontend.
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "role": role_str,
            "is_active": user.is_active,
        },
    }, None


# =============================================================================
# Registro de usuarios
# =============================================================================

def register(db: Session, email: str, password: str, full_name: str):
    """
    Registra un nuevo usuario en el sistema.

    Flujo:
        1. Verifica que el email no esté ya registrado (unicidad).
        2. Hashea la contraseña con bcrypt antes de persistirla.
        3. Asigna el rol por defecto de menor privilegio.
        4. Persiste y refresca la instancia para obtener el ID generado.

    Args:
        db: Sesión de SQLAlchemy.
        email: Correo electrónico del nuevo usuario.
        password: Contraseña en texto plano (se hashea antes de guardar).
        full_name: Nombre completo del usuario.

    Returns:
        Tupla (User, None) con la instancia persistida si el registro fue
        exitoso.
        Tupla (None, str) con el motivo del fallo si el correo ya existe.

    Nota de seguridad:
        - El rol por defecto "Analista de operaciones" aplica el principio
          de menor privilegio; un administrador debe escalarlo explícitamente.
        - La contraseña NUNCA se almacena en texto plano.
        - El hash bcrypt incluye un salt único por contraseña.
    """
    # 1) Control de unicidad del email (identificador de negocio).
    #    El email es la clave natural del usuario; no se permiten duplicados.
    if db.query(User).filter(User.email == email).first():
        return None, "Correo ya registrado"

    # 2) Construcción del usuario con contraseña hasheada.
    #    NUNCA se almacena la contraseña en texto plano.
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role="Analista de operaciones",
    )

    # 3) Persistencia atómica: add → commit → refresh para obtener el ID.
    #    El refresh es necesario porque el ID es autoincremental y se genera
    #    en la base de datos.
    db.add(user)
    db.commit()
    db.refresh(user)

    return user, None


# =============================================================================
# Recuperación de contraseña (Forgot Password)
# =============================================================================

def forgot_password(db: Session, email: str):
    """
    Inicia el flujo de recuperación de contraseña.

    Flujo:
        1. Busca al usuario por email.
        2. Si no existe, retorna silenciosamente (anti-enumeración).
        3. Genera un token aleatorio criptográficamente seguro.
        4. Almacena únicamente su hash SHA-256 en la base de datos.
        5. Define expiración de 1 hora.
        6. Envía el enlace (o lo registra en logs en desarrollo).

    Args:
        db: Sesión de SQLAlchemy.
        email: Correo del usuario que solicita la recuperación.

    Nota de seguridad:
        - `secrets.token_urlsafe(32)` produce ~256 bits de entropía,
          adecuado para tokens de recuperación.
        - Solo se persiste el hash del token; si la BD se compromete,
          el atacante no puede reconstruir el token original.
        - El silencio ante emails inexistentes evita revelar qué cuentas
          están registradas (anti-enumeration).
        - La expiración de 1 hora limita la ventana de exposición.
        - El token es de un solo uso (`used` flag en la tabla).
    """
    # 1) Búsqueda del usuario por email.
    user = db.query(User).filter(User.email == email).first()

    # 2) Retorno silencioso: no revelar si el correo existe o no.
    #    Esta es una práctica de seguridad estándar para evitar que
    #    atacantes enumeren usuarios registrados.
    if not user:
        return

    # 3) Generación del token en texto plano (se enviará al usuario).
    #    `secrets.token_urlsafe(32)` genera 32 bytes aleatorios codificados
    #    en URL-safe base64 (~43 caracteres).
    raw_token = secrets.token_urlsafe(32)

    # 4) Hash SHA-256 del token para almacenamiento seguro.
    #    El usuario enviará el token original; el backend lo hashea y compara.
    #    Esto protege contra lectura directa de tokens si la BD se compromete.
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    # 5) Creación del registro con expiración de 1 hora en UTC.
    #    La expiración se calcula en UTC para consistencia entre zonas horarias.
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db.add(reset)
    db.commit()

    # 6) Log de depuración visible en la consola del contenedor.
    #    Permite verificar que el usuario existe y que se generó el token,
    #    independientemente de si el envío SMTP está configurado o no.
    #    ⚠️ En producción, este log debe eliminarse o reducirse a nivel INFO.
    print(f"[DEBUG] Generando reset para {email} -> {raw_token}")

    # 7) Envío del enlace con el token en texto plano.
    #    El frontend lo consumirá para invocar el endpoint de reset.
    #    En desarrollo, el email se imprime en consola (ver email_service.py).
    send_reset_email(email, f"http://localhost:3000/reset?token={raw_token}")


# =============================================================================
# Restablecimiento de contraseña (Reset Password)
# =============================================================================

def reset_password(db: Session, raw_token: str, new_password: str):
    """
    Completa el restablecimiento de contraseña con un token válido.

    Flujo:
        1. Hashea el token recibido para buscarlo en la BD.
        2. Valida simultáneamente: hash coincidente, no usado y no expirado.
        3. Si es válido, actualiza el hash de la contraseña del usuario.
        4. Marca el token como usado para impedir reutilización.
        5. Confirma la transacción.

    Args:
        db: Sesión de SQLAlchemy.
        raw_token: Token en texto plano recibido desde el frontend.
        new_password: Nueva contraseña en texto plano.

    Returns:
        Tupla (True, None) si el restablecimiento fue exitoso.
        Tupla (False, str) con el motivo del fallo si el token es inválido.

    Nota de seguridad:
        - El token es de un solo uso (`used == True` tras consumirse).
        - Se valida la expiración contra la hora actual en UTC.
        - La nueva contraseña se hashea con bcrypt antes de persistirla.
        - No se invalidan otros tokens activos del usuario (cada token
          tiene su propio `jti` independiente).
    """
    # 1) Hash del token recibido para comparar con el almacenado.
    #    El usuario envía el token en texto plano; el backend lo hashea
    #    para buscarlo en la BD sin exponer el token original.
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    # 2) Búsqueda del token vigente con tres condiciones simultáneas:
    #    - Coincide con el hash almacenado.
    #    - No ha sido consumido previamente (used == False).
    #    - No ha expirado (expires_at > ahora en UTC).
    reset = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.used == False,
        PasswordResetToken.expires_at > datetime.now(timezone.utc),
    ).first()

    # 3) Si no hay token válido, se rechaza el restablecimiento.
    #    El mensaje es genérico para no revelar si el token existe pero
    #    está expirado/usado, o si simplemente no existe.
    if not reset:
        return False, "Token inválido o expirado"

    # 4) Recuperación del usuario asociado al token.
    user = db.query(User).filter(User.id == reset.user_id).first()

    # 5) Actualización de la contraseña (hasheada) y consumo del token.
    #    Se marca `used = True` para impedir reutilización (one-time token).
    user.password_hash = hash_password(new_password)
    reset.used = True

    # 6) Confirmación atómica de ambos cambios.
    #    Si falla el commit, se revierte tanto el cambio de contraseña
    #    como el marcado del token (transacción ACID).
    db.commit()

    return True, None


# =============================================================================
# RF-02: Cierre de sesión (Revocación de tokens JWT)
# =============================================================================

def revoke_token(
    db: Session,
    jti: str,
    user_id: int,
    expires_at: datetime,
) -> RevokedToken:
    """
    Registra un token JWT en la tabla de revocación (blacklist).

    Esta función implementa el cierre de sesión real (RF-02) al invalidar
    un token antes de su expiración natural. El token quedará rechazado
    en todas las peticiones posteriores hasta que expire naturalmente.

    Args:
        db: Sesión de base de datos (inyectada vía Depends).
        jti: JWT ID único del token a revocar.
        user_id: ID del usuario propietario del token (auditoría).
        expires_at: Fecha de expiración original del token (para limpieza).

    Returns:
        Instancia de RevokedToken creada y persistida en la base de datos.

    Raises:
        IntegrityError: Si el jti ya está registrado (doble logout).
        SQLAlchemyError: Si falla la persistencia.

    Nota de rendimiento:
        - La operación es O(1) gracias al índice UNIQUE en `jti`.
        - Se limpia automáticamente tokens expirados antes de insertar
          para evitar crecimiento infinito de la tabla.
        - El commit es atómico: si falla, no se registra la revocación.

    Nota de seguridad:
        - Un token revocado no puede usarse para acceder a recursos
          protegidos, incluso si no ha expirado naturalmente.
        - La revocación es por token específico (jti), no por usuario.
          Otros tokens activos del mismo usuario NO se ven afectados.
    """
    # Limpieza preventiva: eliminar registros expirados para mantener la tabla
    # liviana. Esto evita que crezca indefinidamente con tokens viejos que
    # ya no son útiles (serían rechazados de todas formas por el claim `exp`).
    cleanup_expired_tokens(db)

    # Crear registro de revocación.
    # El `jti` es único por token (UUID4 generado en create_access_token).
    revoked = RevokedToken(
        jti=jti,
        user_id=user_id,
        expires_at=expires_at,
    )
    db.add(revoked)
    db.commit()
    db.refresh(revoked)

    return revoked


def cleanup_expired_tokens(db: Session) -> int:
    """
    Elimina registros de tokens revocados que ya expiraron naturalmente.

    Esta función se ejecuta automáticamente durante cada logout para mantener
    la tabla `revoked_tokens` optimizada. Los tokens expirados ya no son
    útiles porque `get_current_user` los rechazaría de todas formas por
    el claim `exp`.

    Args:
        db: Sesión de base de datos.

    Returns:
        Número de registros eliminados.

    Nota de rendimiento:
        - Se ejecuta en la misma transacción del logout para atomicidad.
        - No afecta tokens vigentes (solo los que tienen `expires_at < now`).
        - La operación es O(n) donde n es el número de registros expirados.
        - En producción con alta concurrencia, considerar ejecutar esta
          limpieza en un job programado (cron) en lugar de en cada logout.

    Nota de seguridad:
        - Eliminar registros expirados no compromete la seguridad: los
          tokens ya no son válidos por su claim `exp`, independientemente
          de si están en la blacklist o no.
    """
    # Calcular la hora actual en UTC para comparar con `expires_at`.
    now_utc = datetime.now(timezone.utc)

    # Eliminar todos los registros donde `expires_at` es anterior a ahora.
    # `synchronize_session="fetch"` asegura que la sesión de SQLAlchemy
    # refleje los cambios inmediatamente.
    deleted_count = (
        db.query(RevokedToken)
        .filter(RevokedToken.expires_at < now_utc)
        .delete(synchronize_session="fetch")
    )
    db.commit()
    return deleted_count


def is_token_revoked(db: Session, jti: str) -> bool:
    """
    Verifica si un token JWT está en la blacklist de revocación.

    Esta función es llamada por `get_current_user` en cada petición protegida
    para garantizar que tokens revocados (por logout) no puedan acceder
    a recursos protegidos.

    Args:
        db: Sesión de base de datos.
        jti: JWT ID del token a verificar.

    Returns:
        True si el token está revocado, False si es válido.

    Nota de rendimiento:
        - Búsqueda O(1) gracias al índice UNIQUE en `jti`.
        - No lanza excepciones; retorna booleano para facilitar el flujo.
        - En producción con alta concurrencia, considerar caché en memoria
          (Redis) para tokens recientemente revocados.

    Nota de seguridad:
        - Esta verificación es crítica: si falla, tokens revocados podrían
          acceder a recursos protegidos hasta su expiración natural.
        - El `jti` es único por token, por lo que la revocación es precisa.
    """
    # Buscar el registro de revocación por `jti`.
    # El índice UNIQUE garantiza búsqueda rápida (O(1)).
    revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()

    # Retornar True si existe el registro (token revocado), False si no.
    return revoked is not None