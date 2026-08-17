"""Free-mode prediction and Telegram tables.

Revision ID: 0002_free_tg
Revises: 0001_phase1
Create Date: 2026-08-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_free_tg"
down_revision: str | None = "0001_phase1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id"), nullable=True),
        sa.Column("game_id", sa.String(64), nullable=False),
        sa.Column("polymarket_market_id", sa.String(64), nullable=False),
        sa.Column("family", sa.String(64), nullable=False),
        sa.Column("selection_label", sa.String(255), nullable=False),
        sa.Column("selected_outcome", sa.String(64), nullable=False),
        sa.Column("line", sa.Numeric(10, 3), nullable=True),
        sa.Column("model_probability", sa.Numeric(12, 6), nullable=False),
        sa.Column("market_probability", sa.Numeric(12, 6), nullable=False),
        sa.Column("edge", sa.Numeric(12, 6), nullable=False),
        sa.Column("confidence", sa.Numeric(4, 1), nullable=False),
        sa.Column("models_json", sa.JSON(), nullable=True),
        sa.Column("confidence_json", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="published"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("won", sa.Boolean(), nullable=True),
        sa.Column("home_score", sa.Integer(), nullable=True),
        sa.Column("away_score", sa.Integer(), nullable=True),
        sa.Column("settlement_source", sa.String(64), nullable=True),
        sa.UniqueConstraint("game_id", name="uq_recommendations_game_id"),
    )
    op.create_index("ix_recommendations_game_id", "recommendations", ["game_id"])
    op.create_index(
        "ix_recommendations_market_id", "recommendations", ["polymarket_market_id"]
    )

    op.create_table(
        "telegram_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "recommendation_id",
            sa.Integer(),
            sa.ForeignKey("recommendations.id"),
            nullable=False,
        ),
        sa.Column("chat_id", sa.String(64), nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False, server_default="prediction"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_edited_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_telegram_messages_recommendation_id",
        "telegram_messages",
        ["recommendation_id"],
    )


def downgrade() -> None:
    op.drop_table("telegram_messages")
    op.drop_table("recommendations")
