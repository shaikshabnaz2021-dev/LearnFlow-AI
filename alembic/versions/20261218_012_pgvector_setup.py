"""012_pgvector_setup

Revision ID: 012_pgvector_setup
Revises: 011_indexes
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '012_pgvector_setup'
down_revision = '011_indexes'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Alter embeddings.embedding column to proper pgvector type
    # Note: In 001_initial_schema we created it as ARRAY(Float) for compatibility
    # Now we convert to vector(1536)
    op.execute("ALTER TABLE embeddings ALTER COLUMN embedding TYPE vector(1536) USING embedding::vector")

    # Create HNSW index for cosine similarity search
    op.execute("""
        CREATE INDEX idx_embeddings_hnsw ON embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # Ensure embedding_versions has active version (idempotent)
    op.execute("""
        UPDATE embedding_versions
        SET is_active = true, activated_at = now()
        WHERE version = 1
    """)

    # Verify pgvector extension is available
    op.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")


def downgrade() -> None:
    # Drop HNSW index
    op.execute('DROP INDEX IF EXISTS idx_embeddings_hnsw')

    # Revert embedding column to ARRAY(Float)
    op.execute("ALTER TABLE embeddings ALTER COLUMN embedding TYPE float[] USING embedding::float[]")

    # Reset embedding_versions
    op.execute("UPDATE embedding_versions SET is_active = false, activated_at = NULL")

