# backend/app/schemas/user.py
"""
Esquemas Pydantic para la gestión de usuarios (CRUD).

Definen los contratos de entrada y salida de los endpoints de usuarios:
- `UserCreate`: creación de un nuevo usuario.
- `UserUpdate`: actualización parcial de campos editables.
- `UserRead`: representación pública del usuario devuelta al cliente.

El uso de estos esquemas evita exponer directamente el modelo ORM y
protege campos sensibles (como el hash de la contraseña) al serializar.
"""

from pydantic import BaseModel, EmailStr
from typing import Optional


class UserCreate(BaseModel):
    """
    Payload de entrada para crear un usuario.

    Campos:
        email: correo electrónico único; validado como EmailStr.
        password: contraseña en texto plano; el servicio de autenticación
                  se encarga de hashearla antes de almacenarla.
        full_name: nombre completo del usuario.
        role: rol asignado al usuario; por defecto "Analista de operaciones".
              Este valor controla los permisos evaluados por `require_role`.
    """
    email: EmailStr
    password: str
    full_name: str
    role: str = "Analista de operaciones"


class UserUpdate(BaseModel):
    """
    Payload para actualización parcial de un usuario.

    Todos los campos son opcionales (`None` por defecto), lo que permite
    enviar solo los que se desean modificar (patrón PATCH). El backend debe
    aplicar únicamente los campos presentes y no nulos.

    Campos:
        full_name: nuevo nombre completo del usuario.
        role: nuevo rol asignado; debe validarse contra los roles permitidos
              en la lógica de negocio antes de persistir.
    """
    full_name: Optional[str] = None
    role: Optional[str] = None


class UserRead(BaseModel):
    """
    Representación pública de un usuario devuelta por la API.

    Incluye solo campos seguros/no sensibles. No expone `password` ni el
    hash almacenado en la base de datos.

    Campos:
        id: identificador único del usuario.
        email: correo electrónico.
        full_name: nombre completo.
        role: rol actual del usuario (usado para autorización en el frontend
              y en las dependencias de permisos del backend).
        is_active: indica si la cuenta está habilitada; los usuarios
                   inactivos son rechazados por `get_current_user`.

    Configuración:
        `from_attributes = True` (antes `orm_mode`) permite construir este
        esquema directamente desde una instancia del modelo SQLAlchemy,
        habilitando `UserRead.model_validate(user_orm)` o el retorno directo
        desde un endpoint FastAPI.
    """
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


    class Config:
        # Permite leer atributos desde objetos ORM (SQLAlchemy) en lugar
        # de exigir un diccionario.
        from_attributes = True