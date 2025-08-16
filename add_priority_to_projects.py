"""Add priority field to projects table

Revision ID: add_priority_001
Revises: 
Create Date: 2024-01-01 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

def upgrade():
    op.add_column('projects', sa.Column('priority', sa.String(20), nullable=True, default='normal'))
    
    # Ustaw domyślną wartość dla istniejących rekordów
    op.execute("UPDATE projects SET priority = 'normal' WHERE priority IS NULL")

def downgrade():
    op.drop_column('projects', 'priority')