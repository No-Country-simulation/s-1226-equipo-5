"""add revoked_tokens table for logout (RF-02)

Revision ID: a1b2c3d4e5f6
Revises: b0553b0235d8
Create Date: 2026-12-22 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import func

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'b0553b0235d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Crea la tabla `revoked_tokens` para almacenar tokens JWT revocados.

    Esta tabla permite implementar el cierre de sesión real (RF-02) al
    invalidar tokens antes de su expiración natural.

    Índices:
        - `jti`: UNIQUE, para búsqueda O(1) al validar tokens.
        - `user_id`: Para auditoría y consultas por usuario.
        - `expires_at`: Para limpieza eficiente de registros expirados.
    """
    op.create_table(
        'revoked_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('jti', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), server_default=func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_revoked_tokens_id'), 'revoked_tokens', ['id'], unique=False)
    op.create_index(op.f('ix_revoked_tokens_jti'), 'revoked_tokens', ['jti'], unique=True)
    op.create_index(op.f('ix_revoked_tokens_user_id'), 'revoked_tokens', ['user_id'], unique=False)


def downgrade() -> None:
    """
    Elimina la tabla `revoked_tokens` y sus índices.

    Advertencia: Esto eliminará todos los registros de tokens revocados.
    Los tokens que estaban en la blacklist volverán a ser válidos hasta
    que expiren naturalmente.
    """
    op.drop_index(op.f('ix_revoked_tokens_user_id'), table_name='revoked_tokens')
    op.drop_index(op.f('ix_revoked_tokens_jti'), table_name='revoked_tokens')
    op.drop_index(op.f('ix_revoked_tokens_id'), table_name='revoked_tokens')
    op.drop_table('revoked_tokens')