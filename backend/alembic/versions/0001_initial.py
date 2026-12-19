"""Initial relational schema.

Revision ID: 0001
"""
from alembic import op
from app.core.database import Base
from app.users import models as users
from app.catalogue import models as catalogue
from app.auctions import models as auctions
from app.orders import models as orders
from app.cart import models as cart
from app.ai.embeddings import models as embeddings

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(op.get_bind())

def downgrade():
    Base.metadata.drop_all(op.get_bind())
