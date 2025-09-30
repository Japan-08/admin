"""Initial migration for RAGSuite Crawl subsystem

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create crawl_targets table
    op.create_table('crawl_targets',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('base_url', sa.String(length=2048), nullable=False),
        sa.Column('depth', sa.Integer(), nullable=False),
        sa.Column('cadence', sa.Enum('hourly', 'daily', 'weekly', name='crawl_cadence'), nullable=False),
        sa.Column('respect_robots', sa.Boolean(), nullable=True),
        sa.Column('use_sitemap', sa.Boolean(), nullable=True),
        sa.Column('headless_mode', sa.Enum('on', 'off', 'auto', name='crawl_headless_mode'), nullable=True),
        sa.Column('allowlist_patterns', sa.JSON(), nullable=True),
        sa.Column('denylist_patterns', sa.JSON(), nullable=True),
        sa.Column('content_types', sa.JSON(), nullable=True),
        sa.Column('language_detection', sa.Boolean(), nullable=True),
        sa.Column('dedup_enabled', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('user_agent', sa.String(length=500), nullable=True),
        sa.Column('timeout_seconds', sa.Integer(), nullable=True),
        sa.Column('max_pages', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_crawl_targets_id'), 'crawl_targets', ['id'], unique=False)
    op.create_index(op.f('ix_crawl_targets_name'), 'crawl_targets', ['name'], unique=False)
    op.create_index(op.f('ix_crawl_targets_base_url'), 'crawl_targets', ['base_url'], unique=False)

    # Create crawl_jobs table
    op.create_table('crawl_jobs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('target_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('pending', 'running', 'completed', 'failed', 'cancelled', name='crawl_job_status'), nullable=True),
        sa.Column('pages_fetched', sa.Integer(), nullable=True),
        sa.Column('pages_processed', sa.Integer(), nullable=True),
        sa.Column('pages_failed', sa.Integer(), nullable=True),
        sa.Column('errors_count', sa.Integer(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('job_config', sa.JSON(), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('error_details', sa.JSON(), nullable=True),
        sa.Column('pages_per_minute', sa.Integer(), nullable=True),
        sa.Column('total_duration_seconds', sa.Integer(), nullable=True),
        sa.Column('is_incremental', sa.Boolean(), nullable=True),
        sa.Column('previous_job_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_crawl_jobs_id'), 'crawl_jobs', ['id'], unique=False)
    op.create_index(op.f('ix_crawl_jobs_target_id'), 'crawl_jobs', ['target_id'], unique=False)

    # Create crawl_pages table
    op.create_table('crawl_pages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.Integer(), nullable=False),
        sa.Column('url', sa.String(length=2048), nullable=False),
        sa.Column('title', sa.String(length=1000), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('content_hash', sa.String(length=64), nullable=True),
        sa.Column('status_code', sa.Integer(), nullable=True),
        sa.Column('content_type', sa.String(length=100), nullable=True),
        sa.Column('content_length', sa.Integer(), nullable=True),
        sa.Column('language', sa.String(length=10), nullable=True),
        sa.Column('fetch_time', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('processing_time_ms', sa.Integer(), nullable=True),
        sa.Column('internal_links', sa.JSON(), nullable=True),
        sa.Column('external_links', sa.JSON(), nullable=True),
        sa.Column('is_new', sa.Boolean(), nullable=True),
        sa.Column('is_updated', sa.Boolean(), nullable=True),
        sa.Column('previous_hash', sa.String(length=64), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_crawl_pages_id'), 'crawl_pages', ['id'], unique=False)
    op.create_index(op.f('ix_crawl_pages_job_id'), 'crawl_pages', ['job_id'], unique=False)
    op.create_index(op.f('ix_crawl_pages_url'), 'crawl_pages', ['url'], unique=False)
    op.create_index(op.f('ix_crawl_pages_content_hash'), 'crawl_pages', ['content_hash'], unique=False)


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index(op.f('ix_crawl_pages_content_hash'), table_name='crawl_pages')
    op.drop_index(op.f('ix_crawl_pages_url'), table_name='crawl_pages')
    op.drop_index(op.f('ix_crawl_pages_job_id'), table_name='crawl_pages')
    op.drop_index(op.f('ix_crawl_pages_id'), table_name='crawl_pages')
    op.drop_table('crawl_pages')
    
    op.drop_index(op.f('ix_crawl_jobs_target_id'), table_name='crawl_jobs')
    op.drop_index(op.f('ix_crawl_jobs_id'), table_name='crawl_jobs')
    op.drop_table('crawl_jobs')
    
    op.drop_index(op.f('ix_crawl_targets_base_url'), table_name='crawl_targets')
    op.drop_index(op.f('ix_crawl_targets_name'), table_name='crawl_targets')
    op.drop_index(op.f('ix_crawl_targets_id'), table_name='crawl_targets')
    op.drop_table('crawl_targets')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS crawl_cadence')
    op.execute('DROP TYPE IF EXISTS crawl_headless_mode')
    op.execute('DROP TYPE IF EXISTS crawl_job_status')
