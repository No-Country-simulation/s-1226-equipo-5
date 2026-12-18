# backend/app/services/auth_service.py
"""
Servicio de autenticación y gestión de identidades.

Centraliza la lógica de negocio del módulo de autenticación para que los
endpoints (routers) permanezcan delgados y solo se encarguen de traducir
HTTP ↔ servicio.

Responsabilidades:
- Login: validar credenciales y emitir un JWT.
- Registro: crear usuarios con contraseña hasheada y rol por defecto.
- Recuperación de contraseña: emitir tokens temporales de un solo uso.
- Restablecimiento de contraseña: validar el token y actualizar el hash.

Convención de retorno:
    Las funciones devuelven una tupla `(resultado, error)`:
    - Si la operación es exitosa: `(resultado, None)`.
    - Si falla: `(None, "mensaje de error")`.
    Esto permite que los endpoints decidan el código HTTP sin que el
    servicio conozca detalles de la capa de transporte.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password, create_access_token
from app.models.user import User
from app.models.password_reset import PasswordResetToken
from app.services.email_service import send_reset_email


def login(db: Session, email: str, password: str):
    """
    Autentica a un usuario mediante email y contraseña.

    Flujo:
        1. Busca al usuario por email.
        2. Verifica la contraseña contra el hash almacenado.
        3. Comprueba que la cuenta esté activa.
        4. Emite un JWT con el ID del usuario y su rol.
        5. Devuelve datos públicos del usuario y el token.

    Parámetros:
        db: sesión de SQLAlchemy inyectada por el router.
        email: correo ingresado por el usuario.
        password: contraseña en texto plano ingresada por el usuario.

    Retorna:
        (dict, None) con `access_token` y datos públicos del usuario si
        las credenciales son válidas.
        (None, str) con el motivo del fallo en caso contrario.

    Nota de seguridad:
        Se devuelve el mismo mensaje "Credenciales incorrectas" tanto si
        el email no existe como si la contraseña es incorrecta, evitando
        enumeración de usuarios.
    """
    # 1) Búsqueda del usuario por su identificador de negocio (email).
    user = db.query(User).filter(User.email == email).first()

    # 2) Validación conjunta de existencia y contraseña.
    #    `verify_password` compara en tiempo constante contra el hash bcrypt.
    if not user or not verify_password(password, user.password_hash):
        return None, "Credenciales incorrectas"

    # 3) Verificación del estado de la cuenta (soft-disable).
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
    token = create_access_token(str(user.id), role_str)

    # 6) Respuesta con datos públicos del usuario (sin hash de contraseña).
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


def register(db: Session, email: str, password: str, full_name: str):
    """
    Registra un nuevo usuario en el sistema.

    Flujo:
        1. Verifica que el email no esté ya registrado (unicidad).
        2. Hashea la contraseña con bcrypt antes de persistirla.
        3. Asigna el rol por defecto de menor privilegio.
        4. Persiste y refresca la instancia para obtener el ID generado.

    Parámetros:
        db: sesión de SQLAlchemy.
        email: correo del nuevo usuario.
        password: contraseña en texto plano (se hashea antes de guardar).
        full_name: nombre completo del usuario.

    Retorna:
        (User, None) con la instancia persistida si el registro fue exitoso.
        (None, str) con el motivo del fallo si el correo ya existe.

    Nota:
        El rol por defecto "Analista de operaciones" aplica el principio
        de menor privilegio; un administrador debe escalarlo explícitamente.
    """
    # 1) Control de unicidad del email (identificador de negocio).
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
    db.add(user)
    db.commit()
    db.refresh(user)

    return user, None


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

    Parámetros:
        db: sesión de SQLAlchemy.
        email: correo del usuario que solicita la recuperación.

    Seguridad:
        - `secrets.token_urlsafe(32)` produce ~256 bits de entropía,
          adecuado para tokens de recuperación.
        - Solo se persiste el hash del token; si la BD se compromete,
          el atacante no puede reconstruir el token original.
        - El silencio ante emails inexistentes evita revelar qué cuentas
          están registradas.
        - La expiración de 1 hora limita la ventana de exposición.
    """
    # 1) Búsqueda del usuario.
    user = db.query(User).filter(User.email == email).first()

    # 2) Retorno silencioso: no revelar si el correo existe o no.
    if not user:
        return

    # 3) Generación del token en texto plano (se enviará al usuario).
    raw_token = secrets.token_urlsafe(32)

    # 4) Hash SHA-256 del token para almacenamiento seguro.
    #    El usuario enviará el token original; el backend lo hashea y compara.
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    # 5) Creación del registro con expiración de 1 hora en UTC.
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
    print(f"[DEBUG] Generando reset para {email} -> {raw_token}")

    # 7) Envío del enlace con el token en texto plano.
    #    El frontend lo consumirá para invocar el endpoint de reset.
    send_reset_email(email, f"http://localhost:3000/reset?token={raw_token}")


def reset_password(db: Session, raw_token: str, new_password: str):
    """
    Completa el restablecimiento de contraseña con un token válido.

    Flujo:
        1. Hashea el token recibido para buscarlo en la BD.
        2. Valida simultáneamente: hash coincidente, no usado y no expirado.
        3. Si es válido, actualiza el hash de la contraseña del usuario.
        4. Marca el token como usado para impedir reutilización.
        5. Confirma la transacción.

    Parámetros:
        db: sesión de SQLAlchemy.
        raw_token: token en texto plano recibido desde el frontend.
        new_password: nueva contraseña en texto plano.

    Retorna:
        (True, None) si el restablecimiento fue exitoso.
        (False, str) con el motivo del fallo si el token es inválido.

    Seguridad:
        - El token es de un solo uso (`used == True` tras consumirse).
        - Se valida la expiración contra la hora actual en UTC.
        - La nueva contraseña se hashea antes de persistirla.
    """
    # 1) Hash del token recibido para comparar con el almacenado.
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    # 2) Búsqueda del token vigente:
    #    - Coincide con el hash almacenado.
    #    - No ha sido consumido previamente.
    #    - No ha expirado (expires_at > ahora en UTC).
    reset = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.used == False,
        PasswordResetToken.expires_at > datetime.now(timezone.utc),
    ).first()

    # 3) Si no hay token válido, se rechaza el restablecimiento.
    if not reset:
        return False, "Token inválido o expirado"

    # 4) Recuperación del usuario asociado al token.
    user = db.query(User).filter(User.id == reset.user_id).first()

    # 5) Actualización de la contraseña (hasheada) y consumo del token.
    user.password_hash = hash_password(new_password)
    reset.used = True

    # 6) Confirmación atómica de ambos cambios.
    db.commit()

    return True, None