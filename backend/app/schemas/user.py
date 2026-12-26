# =============================================================================
# backend/app/schemas/user.py
# Esquemas Pydantic para la gestión de usuarios (CRUD) con validación RBAC
# =============================================================================
# Propósito:
#   Definir los contratos de entrada y salida de los endpoints de usuarios,
#   garantizando que los datos recibidos cumplan con las reglas de negocio
#   antes de llegar a la capa de servicio.
#
# Responsabilidades:
#   - `UserCreate`: validación de payload para crear usuarios nuevos.
#   - `UserUpdate`: validación de payload para actualización parcial (PATCH).
#   - `UserRead`: representación pública segura (sin password_hash).
#   - Validación de roles contra el catálogo oficial `RoleType` (RF-03).
#
# Beneficios de usar Pydantic aquí:
#   1. Validación automática de tipos y restricciones (email válido,
#      longitud mínima de contraseña, campos obligatorios).
#   2. Rechazo temprano de payloads mal formados con HTTP 422 antes de
#      llegar a la lógica de negocio.
#   3. Documentación automática en OpenAPI/Swagger.
#   4. Protección de campos sensibles (password_hash nunca se expone).
#
# Validación de roles (RF-03):
#   - Los esquemas `UserCreate` y `UserUpdate` validan que el rol enviado
#     corresponda a un valor oficial del Enum `RoleType`.
#   - Esto previene que se asignen roles inventados o mal escritos
#     (ej: "admin" en lugar de "Administrador financiero").
#   - Pydantic retorna HTTP 422 con mensaje descriptivo si el rol es inválido.
# =============================================================================

from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

# Importación del catálogo oficial de roles (fuente única de verdad).
# Se usa para validar que los roles enviados en los payloads sean legítimos.
from app.models.user import RoleType


# =============================================================================
# UserCreate — Payload para crear un nuevo usuario
# =============================================================================

class UserCreate(BaseModel):
    """
    Payload de entrada para crear un usuario desde el panel administrativo.

    Campos:
        email: Correo electrónico único; validado como EmailStr (RFC 5322).
        password: Contraseña en texto plano; el servicio de autenticación
                  se encarga de hashearla con bcrypt antes de almacenarla.
                  Nunca se expone en respuestas ni logs.
        full_name: Nombre completo del usuario para presentación y auditoría.
        role: Rol asignado al usuario; debe ser un valor oficial de `RoleType`.
              Por defecto: "Analista de operaciones" (principio de menor
              privilegio, RF-03).

    Validaciones automáticas:
        - Email con formato válido (EmailStr).
        - Rol debe existir en el catálogo oficial (field_validator).
        - Campos obligatorios: email, password, full_name.

    Ejemplo de payload válido:
        {
            "email": "nuevo@ejemplo.com",
            "password": "Secret123",
            "full_name": "Nuevo Usuario",
            "role": "Analista de operaciones"
        }

    Respuesta HTTP 422 si el rol es inválido:
        {
            "detail": [
                {
                    "type": "value_error",
                    "loc": ["body", "role"],
                    "msg": "Rol no válido. Use 'Administrador financiero' o 'Analista de operaciones'."
                }
            ]
        }
    """

    email: EmailStr = Field(
        ...,
        description="Correo electrónico único del usuario.",
        examples=["usuario@ejemplo.com"],
    )

    password: str = Field(
        ...,
        min_length=6,
        description="Contraseña en texto plano (mínimo 6 caracteres). Se hashea con bcrypt antes de persistir.",
        examples=["Secret123"],
    )

    full_name: str = Field(
        ...,
        min_length=1,
        description="Nombre completo del usuario.",
        examples=["Juan Pérez"],
    )

    role: str = Field(
        default="Analista de operaciones",
        description="Rol asignado al usuario. Debe ser un valor oficial de RoleType.",
        examples=["Analista de operaciones", "Administrador financiero"],
    )

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        """
        Valida que el rol enviado corresponda a un valor oficial de RoleType.

        Esta validación previene que se asignen roles inventados o mal escritos,
        garantizando la integridad del sistema de control de acceso (RF-03).

        Args:
            v: Valor del rol enviado en el payload.

        Returns:
            El mismo valor si es válido.

        Raises:
            ValueError: Si el rol no existe en el catálogo oficial.

        Ejemplo de uso:
            UserCreate(email="test@test.com", password="123456", full_name="Test", role="admin")
            → ValueError: "Rol no válido. Use 'Administrador financiero' o 'Analista de operaciones'."
        """
        # Verificar si el valor corresponde a algún miembro del Enum.
        # Se comparan los valores (no los nombres) porque en la BD se almacenan
        # los strings legibles ("Administrador financiero"), no los identificadores.
        valid_roles = {role.value for role in RoleType}

        if v not in valid_roles:
            raise ValueError(
                f"Rol no válido: '{v}'. "
                f"Use uno de los roles oficiales: {', '.join(valid_roles)}."
            )

        return v


# =============================================================================
# UserUpdate — Payload para actualización parcial (PATCH)
# =============================================================================

class UserUpdate(BaseModel):
    """
    Payload para actualización parcial de un usuario (patrón PATCH).

    Todos los campos son opcionales (`None` por defecto), lo que permite
    enviar solo los que se desean modificar. El backend debe aplicar
    únicamente los campos presentes y no nulos.

    Campos:
        full_name: Nuevo nombre completo del usuario (opcional).
        role: Nuevo rol asignado (opcional). Si se envía, debe ser un valor
              oficial de `RoleType` (validación automática).

    Validaciones automáticas:
        - Si se envía `role`, debe existir en el catálogo oficial.
        - Campos nulos o ausentes no se aplican (patrón PATCH).

    Ejemplo de payload válido (solo cambiar rol):
        {
            "role": "Administrador financiero"
        }

    Ejemplo de payload válido (solo cambiar nombre):
        {
            "full_name": "Nuevo Nombre"
        }

    Respuesta HTTP 422 si el rol es inválido:
        {
            "detail": [
                {
                    "type": "value_error",
                    "loc": ["body", "role"],
                    "msg": "Rol no válido. Use 'Administrador financiero' o 'Analista de operaciones'."
                }
            ]
        }
    """

    full_name: Optional[str] = Field(
        default=None,
        description="Nuevo nombre completo del usuario (opcional).",
        examples=["Nuevo Nombre"],
    )

    role: Optional[str] = Field(
        default=None,
        description="Nuevo rol asignado (opcional). Debe ser un valor oficial de RoleType.",
        examples=["Administrador financiero"],
    )

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: Optional[str]) -> Optional[str]:
        """
        Valida que el rol enviado (si no es None) corresponda a un valor oficial.

        Args:
            v: Valor del rol enviado en el payload (puede ser None).

        Returns:
            El mismo valor si es válido o None si no se envió.

        Raises:
            ValueError: Si el rol no existe en el catálogo oficial.

        Nota:
            - Si `v` es None, se retorna None sin validar (campo opcional).
            - Si `v` tiene valor, se valida contra `RoleType`.
        """
        # Si el campo no se envió (None), no validar.
        if v is None:
            return v

        # Validar contra los valores oficiales del Enum.
        valid_roles = {role.value for role in RoleType}

        if v not in valid_roles:
            raise ValueError(
                f"Rol no válido: '{v}'. "
                f"Use uno de los roles oficiales: {', '.join(valid_roles)}."
            )

        return v


# =============================================================================
# UserRead — Representación pública del usuario (respuesta API)
# =============================================================================

class UserRead(BaseModel):
    """
    Representación pública de un usuario devuelta por la API.

    Incluye solo campos seguros/no sensibles. **Nunca expone** `password`
    ni `password_hash`, protegiendo las credenciales del usuario.

    Campos:
        id: Identificador único del usuario (PK).
        email: Correo electrónico (identificador de negocio).
        full_name: Nombre completo para presentación.
        role: Rol actual del usuario (usado para autorización en el frontend
              y en las dependencias de permisos del backend).
        is_active: Indica si la cuenta está habilitada. Los usuarios
                   inactivos son rechazados por `get_current_user`.

    Configuración:
        `from_attributes = True` (antes `orm_mode`) permite construir este
        esquema directamente desde una instancia del modelo SQLAlchemy,
        habilitando `UserRead.model_validate(user_orm)` o el retorno directo
        desde un endpoint FastAPI sin serialización manual.

    Ejemplo de respuesta:
        {
            "id": 1,
            "email": "admin@ejemplo.com",
            "full_name": "Administrador Financiero",
            "role": "Administrador financiero",
            "is_active": true
        }
    """

    id: int = Field(
        ...,
        description="Identificador único del usuario.",
        examples=[1],
    )

    email: str = Field(
        ...,
        description="Correo electrónico del usuario.",
        examples=["admin@ejemplo.com"],
    )

    full_name: str = Field(
        ...,
        description="Nombre completo del usuario.",
        examples=["Administrador Financiero"],
    )

    role: str = Field(
        ...,
        description="Rol actual del usuario (usado para autorización).",
        examples=["Administrador financiero"],
    )

    is_active: bool = Field(
        ...,
        description="Indica si la cuenta está habilitada.",
        examples=[True],
    )


    class Config:
        """
        Configuración de serialización para Pydantic v1/v2.

        `from_attributes = True` permite construir este esquema directamente
        desde objetos ORM (SQLAlchemy) en lugar de exigir un diccionario.
        Esto habilita el retorno directo desde endpoints FastAPI:

            @router.get("/users/{user_id}", response_model=UserRead)
            def get_user(user_id: int, db: Session = Depends(get_db)):
                return db.query(User).filter(User.id == user_id).first()
        """
        from_attributes = True