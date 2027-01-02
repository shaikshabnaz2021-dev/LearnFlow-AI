"""020_embeddings_768

Additive 768-dim storage for nomic-embed-text. Existing embeddings (vector(1536))
rows/index remain untouched for rollback.
"""
from alembic import op

revision = "020_embeddings_768"
down_revision = "019_local_dev_auth_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE TABLE IF NOT EXISTS embeddings_768 ("
        "id uuid PRIMARY KEY DEFAULT gen_random_uuid(), "
        "chunk_id uuid NOT NULL UNIQUE REFERENCES source_chunks(id) ON DELETE CASCADE, "
        "embedding vector(768) NOT NULL, "
        "model_id text NOT NULL, "
        "dimension integer NOT NULL CHECK (dimension = 768), "
        "created_at timestamptz NOT NULL DEFAULT now()"
        ")"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_embeddings_768_model ON embeddings_768 (model_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_embeddings_768_hnsw ON embeddings_768 "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS embeddings_768")
