# backend/test_db.py
# PASO 18: Prueba rápida de conexión + CRUD mínimo sobre la tabla users
# Valida que la BD 'ai_financial_agent' y los modelos SQLAlchemy estén operativos
# antes de cargar el dataset de prueba (extracto_bancario.csv / operaciones_sistema.csv)

from app.core.database import SessionLocal
from app.models import User, RoleType


def test_connection():
    db = SessionLocal()
    try:
        # 1) Crear usuario de prueba (idempotente: no duplica si ya existe)
        email = "admin@fintech.com"
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                hashed_password="hashed123",
                full_name="Admin Financiero",
                role=RoleType.ADMIN_FINANCIERO,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"✅ Usuario creado con ID: {user.id}")
        else:
            print(f"♻️ Usuario ya existía con ID: {user.id}")

        # 2) Consultar
        users = db.query(User).all()
        print(f"✅ Total de usuarios en BD: {len(users)}")
        for u in users:
            print(f"   - {u.id} | {u.email} | {u.role}")

    except Exception as e:
        db.rollback()
        # Imprime el error REAL (evita el UnicodeDecodeError enmascarado)
        print(f"❌ ERROR de conexión/modelo: {type(e).__name__}: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    test_connection()