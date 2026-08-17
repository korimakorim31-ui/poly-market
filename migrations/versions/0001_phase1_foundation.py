"""Phase 1-2 foundation tables.

Revision ID: 0001_phase1
Revises:
Create Date: 2026-08-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_phase1"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "competitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sport_code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("primary_tag_id", sa.String(32), nullable=True),
        sa.Column("series_id", sa.String(32), nullable=True),
        sa.Column("tags", sa.Text(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("sport_code"),
    )
    op.create_index("ix_competitions_sport_code", "competitions", ["sport_code"])

    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("provider_team_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("abbreviation", sa.String(32), nullable=True),
        sa.Column("league", sa.String(64), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "provider_team_id", name="uq_teams_provider_id"),
    )
    op.create_index("ix_teams_provider_team_id", "teams", ["provider_team_id"])

    op.create_table(
        "matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("game_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("slug", sa.String(512), nullable=True),
        sa.Column("competition_id", sa.Integer(), sa.ForeignKey("competitions.id"), nullable=True),
        sa.Column("home_team_id", sa.Integer(), sa.ForeignKey("teams.id"), nullable=True),
        sa.Column("away_team_id", sa.Integer(), sa.ForeignKey("teams.id"), nullable=True),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("slug_date", sa.Date(), nullable=True),
        sa.Column("identity_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(32), nullable=False, server_default="discovered"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("game_id"),
    )
    op.create_index("ix_matches_game_id", "matches", ["game_id"])

    op.create_table(
        "provider_health",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("latency_ms", sa.Numeric(12, 3), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider"),
    )

    op.create_table(
        "polymarket_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("polymarket_event_id", sa.String(64), nullable=False),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id"), nullable=True),
        sa.Column("slug", sa.String(512), nullable=True),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("event_role", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("game_id", sa.String(64), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=True),
        sa.Column("closed", sa.Boolean(), nullable=True),
        sa.Column("volume", sa.Numeric(20, 8), nullable=True),
        sa.Column("liquidity", sa.Numeric(20, 8), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("polymarket_event_id"),
    )
    op.create_index("ix_polymarket_events_event_id", "polymarket_events", ["polymarket_event_id"])
    op.create_index("ix_polymarket_events_match_id", "polymarket_events", ["match_id"])
    op.create_index("ix_polymarket_events_game_id", "polymarket_events", ["game_id"])

    op.create_table(
        "polymarket_markets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("polymarket_market_id", sa.String(64), nullable=False),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("polymarket_events.id"), nullable=True),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id"), nullable=True),
        sa.Column("condition_id", sa.String(128), nullable=True),
        sa.Column("slug", sa.String(512), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("sports_market_type", sa.String(128), nullable=True),
        sa.Column("family", sa.String(64), nullable=False),
        sa.Column("line", sa.Numeric(10, 3), nullable=True),
        sa.Column("group_item_title", sa.String(255), nullable=True),
        sa.Column("outcomes_json", sa.JSON(), nullable=True),
        sa.Column("accepting_orders", sa.Boolean(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=True),
        sa.Column("closed", sa.Boolean(), nullable=True),
        sa.Column("volume", sa.Numeric(20, 8), nullable=True),
        sa.Column("liquidity", sa.Numeric(20, 8), nullable=True),
        sa.Column("spread", sa.Numeric(12, 6), nullable=True),
        sa.Column("data_complete", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("polymarket_market_id"),
    )
    op.create_index("ix_polymarket_markets_market_id", "polymarket_markets", ["polymarket_market_id"])
    op.create_index("ix_polymarket_markets_event_id", "polymarket_markets", ["event_id"])
    op.create_index("ix_polymarket_markets_match_id", "polymarket_markets", ["match_id"])

    op.create_table(
        "polymarket_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("market_id", sa.Integer(), sa.ForeignKey("polymarket_markets.id"), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(32), nullable=False, server_default="gamma"),
        sa.Column("best_bid", sa.Numeric(12, 6), nullable=True),
        sa.Column("best_ask", sa.Numeric(12, 6), nullable=True),
        sa.Column("last_trade_price", sa.Numeric(12, 6), nullable=True),
        sa.Column("spread", sa.Numeric(12, 6), nullable=True),
        sa.Column("volume", sa.Numeric(20, 8), nullable=True),
        sa.Column("liquidity", sa.Numeric(20, 8), nullable=True),
        sa.Column("outcome_prices_json", sa.JSON(), nullable=True),
    )
    op.create_index("ix_polymarket_prices_market_id", "polymarket_prices", ["market_id"])
    op.create_index("ix_polymarket_prices_collected_at", "polymarket_prices", ["collected_at"])

    op.create_table(
        "polymarket_orderbooks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("market_id", sa.Integer(), sa.ForeignKey("polymarket_markets.id"), nullable=False),
        sa.Column("token_id", sa.String(128), nullable=False),
        sa.Column("outcome_name", sa.String(128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("condition_id", sa.String(128), nullable=True),
        sa.Column("best_bid", sa.Numeric(12, 6), nullable=True),
        sa.Column("best_ask", sa.Numeric(12, 6), nullable=True),
        sa.Column("spread", sa.Numeric(12, 6), nullable=True),
        sa.Column("bid_depth", sa.Numeric(20, 8), nullable=True),
        sa.Column("ask_depth", sa.Numeric(20, 8), nullable=True),
        sa.Column("last_trade_price", sa.Numeric(12, 6), nullable=True),
        sa.Column("tick_size", sa.Numeric(12, 6), nullable=True),
        sa.Column("min_order_size", sa.Numeric(20, 8), nullable=True),
        sa.Column("book_hash", sa.String(128), nullable=True),
        sa.Column("bids_json", sa.JSON(), nullable=True),
        sa.Column("asks_json", sa.JSON(), nullable=True),
    )
    op.create_index("ix_polymarket_orderbooks_market_id", "polymarket_orderbooks", ["market_id"])
    op.create_index("ix_polymarket_orderbooks_token_id", "polymarket_orderbooks", ["token_id"])
    op.create_index("ix_polymarket_orderbooks_collected_at", "polymarket_orderbooks", ["collected_at"])


def downgrade() -> None:
    op.drop_table("polymarket_orderbooks")
    op.drop_table("polymarket_prices")
    op.drop_table("polymarket_markets")
    op.drop_table("polymarket_events")
    op.drop_table("provider_health")
    op.drop_table("matches")
    op.drop_table("teams")
    op.drop_table("competitions")
