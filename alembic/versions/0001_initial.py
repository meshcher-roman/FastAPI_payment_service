import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Enum types
    op.execute("CREATE TYPE paymentstatus AS ENUM ('pending', 'succeeded', 'failed')")
    op.execute("CREATE TYPE webhookstatus AS ENUM ('pending', 'delivered', 'failed')")
    op.execute("CREATE TYPE outboxstatus AS ENUM ('pending', 'processed')")

    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "pending",
                "succeeded",
                "failed",
                name="paymentstatus",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(), nullable=False),
        sa.Column("webhook_url", sa.String(), nullable=False),
        sa.Column(
            "webhook_status",
            postgresql.ENUM(
                "pending",
                "delivered",
                "failed",
                name="webhookstatus",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_payments_idempotency_key"),
        "payments",
        ["idempotency_key"],
        unique=True,
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(
                "pending", "processed", name="outboxstatus", create_type=False
            ),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_outbox_events_status"), "outbox_events", ["status"], unique=False
    )
    op.execute(
        "CREATE FUNCTION notify_outbox() RETURNS trigger AS $$BEGIN PERFORM pg_notify('outbox_new', ''); RETURN NEW; END;$$ LANGUAGE plpgsql;"
    )
    op.execute(
        "CREATE TRIGGER outbox_notify AFTER INSERT ON outbox_events FOR EACH ROW EXECUTE PROCEDURE notify_outbox();"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS outbox_notify ON outbox_events;")
    op.execute("DROP FUNCTION IF EXISTS notify_outbox();")
    op.drop_index(op.f("ix_outbox_events_status"), table_name="outbox_events")
    op.drop_table("outbox_events")
    op.drop_index(op.f("ix_payments_idempotency_key"), table_name="payments")
    op.drop_table("payments")
    op.execute("DROP TYPE outboxstatus")
    op.execute("DROP TYPE webhookstatus")
    op.execute("DROP TYPE paymentstatus")
