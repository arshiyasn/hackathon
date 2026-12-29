"""Multi-region platform upgrade: municipalities, wards, permissions, region requests, priority history, sequences

Revision ID: f4b9c1d2e8a0
Revises: e36a82a1c3a9
Create Date: 2026-12-29 19:55:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f4b9c1d2e8a0'
down_revision = 'e36a82a1c3a9'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    # 1. Create municipalities
    op.create_table(
        'municipalities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('slug', sa.String(length=160), nullable=False),
        sa.Column('code', sa.String(length=16), nullable=False),
        sa.Column('municipality_type', sa.String(length=40), nullable=False, server_default='municipality'),
        sa.Column('country', sa.String(length=100), nullable=False),
        sa.Column('state', sa.String(length=120), nullable=False),
        sa.Column('district', sa.String(length=120), nullable=False),
        sa.Column('city', sa.String(length=120), nullable=False),
        sa.Column('center_lat', sa.Float(), nullable=False),
        sa.Column('center_lng', sa.Float(), nullable=False),
        sa.Column('radius_km', sa.Float(), nullable=False, server_default='15.0'),
        sa.Column('min_lat', sa.Float(), nullable=True),
        sa.Column('max_lat', sa.Float(), nullable=True),
        sa.Column('min_lng', sa.Float(), nullable=True),
        sa.Column('max_lng', sa.Float(), nullable=True),
        sa.Column('boundary_geojson', sa.JSON(), nullable=True),
        sa.Column('hierarchy_labels', sa.JSON(), nullable=True),
        sa.Column('sla_config', sa.JSON(), nullable=True),
        sa.Column('postal_codes', sa.JSON(), nullable=True),
        sa.Column('contact_email', sa.String(length=160), nullable=True),
        sa.Column('contact_phone', sa.String(length=30), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('municipalities', schema=None) as batch_op:
        batch_op.create_index('ix_municipalities_slug', ['slug'], unique=True)
        batch_op.create_index('ix_municipalities_code', ['code'], unique=True)
        batch_op.create_index('ix_municipalities_country', ['country'], unique=False)
        batch_op.create_index('ix_municipalities_state', ['state'], unique=False)
        batch_op.create_index('ix_municipalities_district', ['district'], unique=False)
        batch_op.create_index('ix_municipalities_city', ['city'], unique=False)
        batch_op.create_index('ix_municipalities_is_active', ['is_active'], unique=False)

    # 2. Create region_wards
    op.create_table(
        'region_wards',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('municipality_id', sa.Integer(), nullable=False),
        sa.Column('parent_ward_id', sa.Integer(), nullable=True),
        sa.Column('name', sa.String(length=140), nullable=False),
        sa.Column('code', sa.String(length=32), nullable=True),
        sa.Column('zone_type', sa.String(length=32), nullable=False, server_default='ward'),
        sa.Column('center_lat', sa.Float(), nullable=True),
        sa.Column('center_lng', sa.Float(), nullable=True),
        sa.Column('radius_km', sa.Float(), nullable=True),
        sa.Column('boundary_geojson', sa.JSON(), nullable=True),
        sa.Column('postal_codes', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['municipality_id'], ['municipalities.id'], name='fk_region_wards_municipality_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_ward_id'], ['region_wards.id'], name='fk_region_wards_parent_id', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('municipality_id', 'name', name='uq_region_ward_municipality_name'),
    )
    with op.batch_alter_table('region_wards', schema=None) as batch_op:
        batch_op.create_index('ix_region_wards_municipality_id', ['municipality_id'], unique=False)
        batch_op.create_index('ix_region_wards_parent_ward_id', ['parent_ward_id'], unique=False)
        batch_op.create_index('ix_region_wards_is_active', ['is_active'], unique=False)

    # 3. Create admin_region_permissions
    op.create_table(
        'admin_region_permissions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('admin_user_id', sa.Integer(), nullable=False),
        sa.Column('municipality_id', sa.Integer(), nullable=False),
        sa.Column('ward_id', sa.Integer(), nullable=True),
        sa.Column('permission_level', sa.String(length=32), nullable=False, server_default='full'),
        sa.Column('assigned_by_user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['admin_user_id'], ['users.id'], name='fk_admin_region_perm_admin_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['municipality_id'], ['municipalities.id'], name='fk_admin_region_perm_municipality_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['ward_id'], ['region_wards.id'], name='fk_admin_region_perm_ward_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['assigned_by_user_id'], ['users.id'], name='fk_admin_region_perm_assigner_id', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('admin_user_id', 'municipality_id', 'ward_id', name='uq_admin_region_perm'),
    )
    with op.batch_alter_table('admin_region_permissions', schema=None) as batch_op:
        batch_op.create_index('ix_admin_region_permissions_admin_user_id', ['admin_user_id'], unique=False)
        batch_op.create_index('ix_admin_region_permissions_municipality_id', ['municipality_id'], unique=False)
        batch_op.create_index('ix_admin_region_permissions_ward_id', ['ward_id'], unique=False)

    # 4. Create region_change_requests
    op.create_table(
        'region_change_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('old_municipality_id', sa.Integer(), nullable=True),
        sa.Column('old_ward_id', sa.Integer(), nullable=True),
        sa.Column('old_country', sa.String(length=100), nullable=True),
        sa.Column('old_state', sa.String(length=120), nullable=True),
        sa.Column('old_district', sa.String(length=120), nullable=True),
        sa.Column('old_city', sa.String(length=120), nullable=True),
        sa.Column('old_ward_name', sa.String(length=140), nullable=True),
        sa.Column('old_address', sa.String(length=300), nullable=True),
        sa.Column('old_postal_code', sa.String(length=30), nullable=True),
        sa.Column('new_municipality_id', sa.Integer(), nullable=False),
        sa.Column('new_ward_id', sa.Integer(), nullable=True),
        sa.Column('new_country', sa.String(length=100), nullable=False),
        sa.Column('new_state', sa.String(length=120), nullable=False),
        sa.Column('new_district', sa.String(length=120), nullable=False),
        sa.Column('new_city', sa.String(length=120), nullable=False),
        sa.Column('new_ward_name', sa.String(length=140), nullable=True),
        sa.Column('new_locality', sa.String(length=140), nullable=True),
        sa.Column('new_address', sa.String(length=300), nullable=False),
        sa.Column('new_postal_code', sa.String(length=30), nullable=False),
        sa.Column('new_latitude', sa.Float(), nullable=True),
        sa.Column('new_longitude', sa.Float(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('verification_note', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False, server_default='pending'),
        sa.Column('reviewed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('review_note', sa.Text(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_region_change_user_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['old_municipality_id'], ['municipalities.id'], name='fk_region_change_old_muni_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['old_ward_id'], ['region_wards.id'], name='fk_region_change_old_ward_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['new_municipality_id'], ['municipalities.id'], name='fk_region_change_new_muni_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['new_ward_id'], ['region_wards.id'], name='fk_region_change_new_ward_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reviewed_by_user_id'], ['users.id'], name='fk_region_change_reviewer_id', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('region_change_requests', schema=None) as batch_op:
        batch_op.create_index('ix_region_change_requests_user_id', ['user_id'], unique=False)
        batch_op.create_index('ix_region_change_requests_new_municipality_id', ['new_municipality_id'], unique=False)
        batch_op.create_index('ix_region_change_requests_status', ['status'], unique=False)
        batch_op.create_index('ix_region_change_requests_created_at', ['created_at'], unique=False)

    # 5. Create priority_history
    op.create_table(
        'priority_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('complaint_id', sa.Integer(), nullable=False),
        sa.Column('previous_priority', sa.String(length=24), nullable=True),
        sa.Column('updated_priority', sa.String(length=24), nullable=False),
        sa.Column('ai_recommended_priority', sa.String(length=24), nullable=True),
        sa.Column('source', sa.String(length=32), nullable=False, server_default='admin_override'),
        sa.Column('changed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('reason', sa.String(length=600), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['complaint_id'], ['complaints.id'], name='fk_priority_history_complaint_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['changed_by_user_id'], ['users.id'], name='fk_priority_history_user_id', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('priority_history', schema=None) as batch_op:
        batch_op.create_index('ix_priority_history_complaint_id', ['complaint_id'], unique=False)
        batch_op.create_index('ix_priority_history_created_at', ['created_at'], unique=False)

    # 6. Create complaint_sequences
    op.create_table(
        'complaint_sequences',
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('last_value', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('year'),
    )

    # 7. Alter users table
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('municipality_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('ward_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('country', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('state', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('district', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('city', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('ward_name', sa.String(length=140), nullable=True))
        batch_op.add_column(sa.Column('locality', sa.String(length=140), nullable=True))
        batch_op.add_column(sa.Column('residential_address', sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column('postal_code', sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column('home_latitude', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('home_longitude', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('region_verified', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('region_verified_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('is_available', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column('last_login_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('failed_login_attempts', sa.Integer(), nullable=False, server_default=sa.text('0')))
        batch_op.add_column(sa.Column('locked_until', sa.DateTime(), nullable=True))
        batch_op.create_index('ix_users_municipality_id', ['municipality_id'], unique=False)
        batch_op.create_index('ix_users_ward_id', ['ward_id'], unique=False)
        batch_op.create_foreign_key('fk_users_municipality_id', 'municipalities', ['municipality_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_users_ward_id', 'region_wards', ['ward_id'], ['id'], ondelete='SET NULL')
        if dialect == 'sqlite':
            batch_op.alter_column(
                'role',
                existing_type=sa.String(length=7),
                type_=sa.Enum('citizen', 'officer', 'admin', 'super_admin', name='user_roles', native_enum=False),
                existing_nullable=False,
            )
        else:
            batch_op.alter_column(
                'role',
                existing_type=sa.String(length=20),
                type_=sa.String(length=20),
                existing_nullable=False,
            )

    if dialect != 'sqlite':
        insp = sa.inspect(bind)
        for ck in insp.get_check_constraints('users'):
            ck_name = ck.get('name')
            ck_sql = (ck.get('sqltext') or '').lower()
            if ck_name and 'role' in ck_sql:
                op.drop_constraint(ck_name, 'users', type_='check')
        op.create_check_constraint(
            'user_roles',
            'users',
            "role IN ('citizen', 'officer', 'admin', 'super_admin')",
        )

    # 8. Alter departments table (multi-region non-unique name/slug across municipalities)
    if dialect == 'sqlite':
        # Recreate departments cleanly without global UNIQUE(name) / UNIQUE(slug)
        op.execute('PRAGMA foreign_keys=OFF')
        op.execute(
            '''
            CREATE TABLE departments_new (
                id INTEGER NOT NULL PRIMARY KEY,
                municipality_id INTEGER,
                name VARCHAR(120) NOT NULL,
                slug VARCHAR(120) NOT NULL,
                description VARCHAR(500),
                contact_email VARCHAR(160),
                contact_phone VARCHAR(30),
                is_active BOOLEAN NOT NULL DEFAULT 1,
                created_at DATETIME NOT NULL,
                CONSTRAINT fk_departments_municipality_id FOREIGN KEY(municipality_id) REFERENCES municipalities (id) ON DELETE SET NULL
            )
            '''
        )
        op.execute(
            '''
            INSERT INTO departments_new (id, municipality_id, name, slug, description, contact_email, contact_phone, is_active, created_at)
            SELECT id, NULL, name, slug, description, contact_email, contact_phone, is_active, created_at FROM departments
            '''
        )
        op.execute('DROP TABLE departments')
        op.execute('ALTER TABLE departments_new RENAME TO departments')
        op.execute('CREATE INDEX ix_departments_municipality_id ON departments (municipality_id)')
        op.execute('CREATE INDEX ix_departments_slug ON departments (slug)')
        op.execute('PRAGMA foreign_keys=ON')
    else:
        insp = sa.inspect(bind)
        for uq in insp.get_unique_constraints('departments'):
            uq_name = uq.get('name')
            cols = set(uq.get('column_names') or [])
            if uq_name and ('name' in cols or 'slug' in cols):
                op.drop_constraint(uq_name, 'departments', type_='unique')
        for idx in insp.get_indexes('departments'):
            if idx.get('name') == 'ix_departments_slug' and idx.get('unique'):
                op.drop_index('ix_departments_slug', table_name='departments')
        existing_idx_names = {i.get('name') for i in sa.inspect(bind).get_indexes('departments')}
        with op.batch_alter_table('departments', schema=None) as batch_op:
            batch_op.add_column(sa.Column('municipality_id', sa.Integer(), nullable=True))
            if 'ix_departments_municipality_id' not in existing_idx_names:
                batch_op.create_index('ix_departments_municipality_id', ['municipality_id'], unique=False)
            if 'ix_departments_slug' not in existing_idx_names:
                batch_op.create_index('ix_departments_slug', ['slug'], unique=False)
            batch_op.create_foreign_key('fk_departments_municipality_id', 'municipalities', ['municipality_id'], ['id'], ondelete='SET NULL')

    # 9. Alter complaints table
    with op.batch_alter_table('complaints', schema=None) as batch_op:
        batch_op.add_column(sa.Column('municipality_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('ward_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('country', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('state', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('district', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('city', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('locality', sa.String(length=140), nullable=True))
        batch_op.add_column(sa.Column('postal_code', sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column('citizen_priority', sa.String(length=24), nullable=True))
        batch_op.add_column(sa.Column('ai_recommended_priority', sa.String(length=24), nullable=True))
        batch_op.add_column(sa.Column('final_priority_approved', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('priority_approved_by_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('priority_approved_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('location_validated', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column('location_validation_method', sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column('first_response_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('expected_resolution_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('queue_score', sa.Float(), nullable=False, server_default=sa.text('0')))
        batch_op.add_column(sa.Column('reassignment_requested', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('reassignment_request_reason', sa.String(length=500), nullable=True))
        batch_op.create_index('ix_complaints_municipality_id', ['municipality_id'], unique=False)
        batch_op.create_index('ix_complaints_ward_id', ['ward_id'], unique=False)
        batch_op.create_foreign_key('fk_complaints_municipality_id', 'municipalities', ['municipality_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_complaints_ward_id', 'region_wards', ['ward_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_complaints_priority_approved_by', 'users', ['priority_approved_by_id'], ['id'], ondelete='SET NULL')

    # 10. Alter feedback table (support nullable complaint_id + general feedback + admin responses)
    if dialect == 'sqlite':
        op.execute('PRAGMA foreign_keys=OFF')
        op.execute(
            '''
            CREATE TABLE feedback_new (
                id INTEGER NOT NULL PRIMARY KEY,
                complaint_id INTEGER,
                municipality_id INTEGER,
                department_id INTEGER,
                citizen_id INTEGER NOT NULL,
                category VARCHAR(48) NOT NULL DEFAULT 'complaint_resolution',
                rating INTEGER NOT NULL,
                is_resolved_confirmed BOOLEAN NOT NULL DEFAULT 1,
                comment TEXT,
                status VARCHAR(24) NOT NULL DEFAULT 'open',
                admin_response TEXT,
                responded_by_user_id INTEGER,
                responded_at DATETIME,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                CONSTRAINT fk_feedback_complaint_id FOREIGN KEY(complaint_id) REFERENCES complaints (id) ON DELETE CASCADE,
                CONSTRAINT fk_feedback_municipality_id FOREIGN KEY(municipality_id) REFERENCES municipalities (id) ON DELETE SET NULL,
                CONSTRAINT fk_feedback_department_id FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL,
                CONSTRAINT fk_feedback_citizen_id FOREIGN KEY(citizen_id) REFERENCES users (id) ON DELETE CASCADE,
                CONSTRAINT fk_feedback_responded_by_id FOREIGN KEY(responded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
            )
            '''
        )
        op.execute(
            '''
            INSERT INTO feedback_new (
                id, complaint_id, municipality_id, department_id, citizen_id,
                category, rating, is_resolved_confirmed, comment, status,
                admin_response, responded_by_user_id, responded_at, created_at, updated_at
            )
            SELECT
                id, complaint_id, NULL, NULL, citizen_id,
                'complaint_resolution', rating, is_resolved_confirmed, comment, 'open',
                NULL, NULL, NULL, created_at, updated_at
            FROM feedback
            '''
        )
        op.execute('DROP TABLE feedback')
        op.execute('ALTER TABLE feedback_new RENAME TO feedback')
        op.execute('CREATE INDEX ix_feedback_complaint_id ON feedback (complaint_id)')
        op.execute('CREATE INDEX ix_feedback_municipality_id ON feedback (municipality_id)')
        op.execute('CREATE INDEX ix_feedback_department_id ON feedback (department_id)')
        op.execute('CREATE INDEX ix_feedback_citizen_id ON feedback (citizen_id)')
        op.execute('CREATE INDEX ix_feedback_category ON feedback (category)')
        op.execute('CREATE INDEX ix_feedback_status ON feedback (status)')
        op.execute('PRAGMA foreign_keys=ON')
    else:
        with op.batch_alter_table('feedback', schema=None) as batch_op:
            batch_op.alter_column('complaint_id', existing_type=sa.Integer(), nullable=True)
            batch_op.add_column(sa.Column('municipality_id', sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column('department_id', sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column('category', sa.String(length=48), nullable=False, server_default='complaint_resolution'))
            batch_op.add_column(sa.Column('status', sa.String(length=24), nullable=False, server_default='open'))
            batch_op.add_column(sa.Column('admin_response', sa.Text(), nullable=True))
            batch_op.add_column(sa.Column('responded_by_user_id', sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column('responded_at', sa.DateTime(), nullable=True))
            batch_op.create_index('ix_feedback_municipality_id', ['municipality_id'], unique=False)
            batch_op.create_index('ix_feedback_department_id', ['department_id'], unique=False)
            batch_op.create_index('ix_feedback_category', ['category'], unique=False)
            batch_op.create_index('ix_feedback_status', ['status'], unique=False)
            batch_op.create_foreign_key('fk_feedback_municipality_id', 'municipalities', ['municipality_id'], ['id'], ondelete='SET NULL')
            batch_op.create_foreign_key('fk_feedback_department_id', 'departments', ['department_id'], ['id'], ondelete='SET NULL')
            batch_op.create_foreign_key('fk_feedback_responded_by_id', 'users', ['responded_by_user_id'], ['id'], ondelete='SET NULL')


def downgrade():
    op.drop_table('complaint_sequences')
    op.drop_table('priority_history')
    op.drop_table('region_change_requests')
    op.drop_table('admin_region_permissions')
    op.drop_table('region_wards')
    op.drop_table('municipalities')
