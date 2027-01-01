"""017_add_ollama_embedding_version

Revision ID: 017_add_ollama_embedding_version
Revises: 20261231_016_users_rls_policy
Create Date: 2027-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '017_add_ollama_embedding_version'
down_revision = '20261231_016_users_rls_policy'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Insert Ollama embedding version (nomic-embed-text, 768 dimensions)
    # This is additive - doesn't change existing embeddings
    op.execute("""
        INSERT INTO embedding_versions (model_id, dimension, distance_metric, hnsw_params, is_active, activated_at)
        VALUES ('nomic-embed-text', 768, 'cosine', '{"m": 16, "ef_construction": 64}', true, now())
        ON CONFLICT DO NOTHING
    """)
    
    # Ensure OpenAI text-embedding-3-small version exists (1536 dimensions)
    op.execute("""
        INSERT INTO embedding_versions (model_id, dimension, distance_metric, hnsw_params, is_active, activated_at)
        VALUES ('text-embedding-3-small', 1536, 'cosine', '{"m": 16, "ef_construction": 64}', false, NULL)
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    # Remove the added embedding versions
    op.execute("DELETE FROM embedding_versions WHERE model_id IN ('nomic-embed-text', 'text-embedding-3-small')")
