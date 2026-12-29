"""Add SLA acknowledgement, 5-stage escalation tracking, and structured notifications.

Revision ID: a7c3e9f1b2d4
Revises: f4b9c1d2e8a0
Create Date: 2026-12-29 23:35:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "a7c3e9f1b2d4"
down_revision = "f4b9c1d2e8a0"
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column_name in {c["name"] for c in insp.get_columns(table_name)}


def _has_index(table_name: str, index_name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return index_name in {i["name"] for i in insp.get_indexes(table_name)}


def upgrade():
    with op.batch_alter_table("complaints", schema=None) as batch_op:
        if not _has_column("complaints", "assigned_at"):
            batch_op.add_column(sa.Column("assigned_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "acknowledged_at"):
            batch_op.add_column(sa.Column("acknowledged_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "acknowledged_by_id"):
            batch_op.add_column(sa.Column("acknowledged_by_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                "fk_complaints_acknowledged_by",
                "users",
                ["acknowledged_by_id"],
                ["id"],
                ondelete="SET NULL",
            )
        if not _has_column("complaints", "work_started_at"):
            batch_op.add_column(sa.Column("work_started_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "sla_status"):
            batch_op.add_column(
                sa.Column(
                    "sla_status",
                    sa.String(length=40),
                    nullable=False,
                    server_default="on_track",
                )
            )
        if not _has_column("complaints", "delay_reason"):
            batch_op.add_column(sa.Column("delay_reason", sa.Text(), nullable=True))
        if not _has_column("complaints", "ack_reminder_sent_at"):
            batch_op.add_column(sa.Column("ack_reminder_sent_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "ack_escalated_at"):
            batch_op.add_column(sa.Column("ack_escalated_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "approaching_alert_sent_at"):
            batch_op.add_column(sa.Column("approaching_alert_sent_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "breach_alert_sent_at"):
            batch_op.add_column(sa.Column("breach_alert_sent_at", sa.DateTime(), nullable=True))
        if not _has_column("complaints", "last_reminder_sent_at"):
            batch_op.add_column(sa.Column("last_reminder_sent_at", sa.DateTime(), nullable=True))

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        for col in ("assigned_at", "acknowledged_at", "sla_status"):
            idx = f"ix_complaints_{col}"
            if not _has_index("complaints", idx):
                batch_op.create_index(idx, [col], unique=False)

    with op.batch_alter_table("notifications", schema=None) as batch_op:
        if not _has_column("notifications", "alert_level"):
            batch_op.add_column(sa.Column("alert_level", sa.String(length=24), nullable=True))
        if not _has_column("notifications", "action_required"):
            batch_op.add_column(sa.Column("action_required", sa.String(length=255), nullable=True))
        if not _has_column("notifications", "responsible_name"):
            batch_op.add_column(sa.Column("responsible_name", sa.String(length=160), nullable=True))
        if not _has_column("notifications", "deadline_at"):
            batch_op.add_column(sa.Column("deadline_at", sa.DateTime(), nullable=True))

    with op.batch_alter_table("complaint_escalations", schema=None) as batch_op:
        if not _has_column("complaint_escalations", "stage"):
            batch_op.add_column(sa.Column("stage", sa.String(length=40), nullable=True))
        if not _has_column("complaint_escalations", "alert_key"):
            batch_op.add_column(sa.Column("alert_key", sa.String(length=120), nullable=True))

    with op.batch_alter_table("complaint_escalations", schema=None) as batch_op:
        for col in ("stage", "alert_key"):
            idx = f"ix_complaint_escalations_{col}"
            if not _has_index("complaint_escalations", idx):
                batch_op.create_index(idx, [col], unique=False)


def downgrade():
    with op.batch_alter_table("complaint_escalations", schema=None) as batch_op:
        for col in ("alert_key", "stage"):
            idx = f"ix_complaint_escalations_{col}"
            if _has_index("complaint_escalations", idx):
                batch_op.drop_index(idx)
            if _has_column("complaint_escalations", col):
                batch_op.drop_column(col)

    with op.batch_alter_table("notifications", schema=None) as batch_op:
        for col in ("deadline_at", "responsible_name", "action_required", "alert_level"):
            if _has_column("notifications", col):
                batch_op.drop_column(col)

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        for col in ("sla_status", "acknowledged_at", "assigned_at"):
            idx = f"ix_complaints_{col}"
            if _has_index("complaints", idx):
                batch_op.drop_index(idx)
        for col in (
            "last_reminder_sent_at",
            "breach_alert_sent_at",
            "approaching_alert_sent_at",
            "ack_escalated_at",
            "ack_reminder_sent_at",
            "delay_reason",
            "sla_status",
            "work_started_at",
            "acknowledged_by_id",
            "acknowledged_at",
            "assigned_at",
        ):
            if _has_column("complaints", col):
                batch_op.drop_column(col)
