"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Projects table
    op.create_table(
        'projects',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(32), nullable=False, server_default='created'),
        sa.Column('requirements', SQLiteJSON(), nullable=True),
        sa.Column('architecture', SQLiteJSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_projects_status', 'projects', ['status'])

    # Agents table
    op.create_table(
        'agents',
        sa.Column('id', sa.String(64), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('role', sa.String(255), nullable=False),
        sa.Column('capabilities', SQLiteJSON(), nullable=False),
        sa.Column('preferred_model_route', sa.String(128), nullable=True),
        sa.Column('fallback_models', SQLiteJSON(), nullable=True),
        sa.Column('system_instructions', sa.Text(), nullable=True),
        sa.Column('required_tools', SQLiteJSON(), nullable=True),
        sa.Column('input_schema', SQLiteJSON(), nullable=True),
        sa.Column('output_schema', SQLiteJSON(), nullable=True),
        sa.Column('permissions', SQLiteJSON(), nullable=True),
        sa.Column('task_type', sa.String(64), nullable=True),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Models table
    op.create_table(
        'models',
        sa.Column('id', sa.String(128), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('provider', sa.String(64), nullable=False),
        sa.Column('capabilities', SQLiteJSON(), nullable=False),
        sa.Column('max_tokens', sa.Integer(), nullable=True),
        sa.Column('context_window', sa.Integer(), nullable=True),
        sa.Column('supports_streaming', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('supports_structured_output', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('supports_tools', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Model routes table
    op.create_table(
        'model_routes',
        sa.Column('id', sa.String(64), nullable=False),
        sa.Column('agent_id', sa.String(64), nullable=False),
        sa.Column('model_id', sa.String(128), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('is_fallback', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['agent_id'], ['agents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('agent_id', 'model_id', name='uq_agent_model'),
    )
    op.create_index('ix_model_routes_agent_priority', 'model_routes', ['agent_id', 'priority'])

    # Model health table
    op.create_table(
        'model_health',
        sa.Column('model_id', sa.String(128), nullable=False),
        sa.Column('success_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failure_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('consecutive_failures', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('timeout_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('average_latency', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('recent_latency', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('last_success', sa.DateTime(), nullable=True),
        sa.Column('last_failure', sa.DateTime(), nullable=True),
        sa.Column('cooldown_until', sa.DateTime(), nullable=True),
        sa.Column('availability', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('sample_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('status', sa.String(32), nullable=False, server_default='healthy'),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('model_id'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_model_health_status', 'model_health', ['status'])

    # Model observations table
    op.create_table(
        'model_observations',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('model_id', sa.String(128), nullable=False),
        sa.Column('agent_id', sa.String(64), nullable=True),
        sa.Column('task_id', sa.String(36), nullable=True),
        sa.Column('success', sa.Boolean(), nullable=False),
        sa.Column('latency_ms', sa.Float(), nullable=True),
        sa.Column('error_type', sa.String(64), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('tokens_used', sa.Integer(), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('is_benchmark', sa.Boolean(), nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_model_observations_model_timestamp', 'model_observations', ['model_id', 'timestamp'])
    op.create_index('ix_model_observations_agent_model', 'model_observations', ['agent_id', 'model_id'])

    # Model scores table
    op.create_table(
        'model_scores',
        sa.Column('model_id', sa.String(128), nullable=False),
        sa.Column('agent_id', sa.String(64), nullable=False),
        sa.Column('reliability_score', sa.Float(), nullable=False, server_default='0.5'),
        sa.Column('latency_score', sa.Float(), nullable=False, server_default='0.5'),
        sa.Column('confidence_score', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('composite_score', sa.Float(), nullable=False, server_default='0.5'),
        sa.Column('sample_size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_calculated', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('model_id', 'agent_id'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_model_scores_composite', 'model_scores', ['composite_score'])

    # Tasks table
    op.create_table(
        'tasks',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('agent_id', sa.String(64), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('status', sa.String(32), nullable=False, server_default='pending'),
        sa.Column('input_data', SQLiteJSON(), nullable=True),
        sa.Column('output_data', SQLiteJSON(), nullable=True),
        sa.Column('assigned_model', sa.String(128), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('max_retries', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['agent_id'], ['agents.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_tasks_project_status', 'tasks', ['project_id', 'status'])
    op.create_index('ix_tasks_agent_status', 'tasks', ['agent_id', 'status'])

    # Task dependencies table
    op.create_table(
        'task_dependencies',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('task_id', sa.String(36), nullable=False),
        sa.Column('depends_on_id', sa.String(36), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['depends_on_id'], ['tasks.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('task_id', 'depends_on_id', name='uq_task_dependency'),
    )
    op.create_index('ix_task_dependencies_depends_on', 'task_dependencies', ['depends_on_id'])

    # Events table
    op.create_table(
        'events',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('event_type', sa.String(64), nullable=False),
        sa.Column('payload', SQLiteJSON(), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_events_project_timestamp', 'events', ['project_id', 'timestamp'])
    op.create_index('ix_events_type', 'events', ['event_type'])

    # Project memory table
    op.create_table(
        'project_memory',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('key', sa.String(255), nullable=False),
        sa.Column('value', SQLiteJSON(), nullable=False),
        sa.Column('category', sa.String(64), nullable=True),
        sa.Column('importance', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('project_id', 'key', name='uq_project_memory_key'),
    )
    op.create_index('ix_project_memory_category', 'project_memory', ['project_id', 'category'])

    # Agent memory table
    op.create_table(
        'agent_memory',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('agent_id', sa.String(64), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('key', sa.String(255), nullable=False),
        sa.Column('value', SQLiteJSON(), nullable=False),
        sa.Column('category', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['agent_id'], ['agents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('agent_id', 'project_id', 'key', name='uq_agent_memory_key'),
    )
    op.create_index('ix_agent_memory_agent_project', 'agent_memory', ['agent_id', 'project_id'])

    # Artifacts table
    op.create_table(
        'artifacts',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('task_id', sa.String(36), nullable=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('type', sa.String(64), nullable=False),
        sa.Column('path', sa.String(512), nullable=False),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('metadata', SQLiteJSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], ondelete='SET NULL'),
    )
    op.create_index('ix_artifacts_project_type', 'artifacts', ['project_id', 'type'])

    # Checkpoints table
    op.create_table(
        'checkpoints',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('project_id', sa.String(36), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('state', SQLiteJSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_checkpoints_project', 'checkpoints', ['project_id'])


def downgrade() -> None:
    op.drop_index('ix_checkpoints_project', table_name='checkpoints')
    op.drop_table('checkpoints')

    op.drop_index('ix_artifacts_project_type', table_name='artifacts')
    op.drop_table('artifacts')

    op.drop_index('ix_agent_memory_agent_project', table_name='agent_memory')
    op.drop_table('agent_memory')

    op.drop_index('ix_project_memory_category', table_name='project_memory')
    op.drop_table('project_memory')

    op.drop_index('ix_events_type', table_name='events')
    op.drop_index('ix_events_project_timestamp', table_name='events')
    op.drop_table('events')

    op.drop_index('ix_task_dependencies_depends_on', table_name='task_dependencies')
    op.drop_table('task_dependencies')

    op.drop_index('ix_tasks_agent_status', table_name='tasks')
    op.drop_index('ix_tasks_project_status', table_name='tasks')
    op.drop_table('tasks')

    op.drop_index('ix_model_scores_composite', table_name='model_scores')
    op.drop_table('model_scores')

    op.drop_index('ix_model_observations_agent_model', table_name='model_observations')
    op.drop_index('ix_model_observations_model_timestamp', table_name='model_observations')
    op.drop_table('model_observations')

    op.drop_index('ix_model_health_status', table_name='model_health')
    op.drop_table('model_health')

    op.drop_index('ix_model_routes_agent_priority', table_name='model_routes')
    op.drop_table('model_routes')

    op.drop_table('models')

    op.drop_table('agents')

    op.drop_index('ix_projects_status', table_name='projects')
    op.drop_table('projects')