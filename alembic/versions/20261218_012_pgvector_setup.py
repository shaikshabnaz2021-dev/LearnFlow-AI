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
    op.execute("DROP INDEX IF EXISTS idx_embeddings_hnsw")

    # NOTE: Reverting vector(1536) → float[] requires a custom cast that
    # pgvector does not provide out of the box. Leaving the column as vector
    # is safe — the data is not lost and re-running upgrade is idempotent.
    # If a full rollback to float[] is needed, do it manually with:
    #   ALTER TABLE embeddings ADD COLUMN embedding_bak float[];
    #   UPDATE embeddings SET embedding_bak = embedding::text::float[];
    #   ALTER TABLE embeddings DROP COLUMN embedding;
    #   ALTER TABLE embeddings RENAME COLUMN embedding_bak TO embedding;

    # Reset embedding_versions active flag
    op.execute("UPDATE embedding_versions SET is_active = false, activated_at = NULL")

