"""social_cybersecurity additions

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-13

Adds three fields derived from Carley 2020 (BEND framework and actor
typology):
  - events.corroboration_independent_count — distinct-named sources;
    distinguishes "two outlets ran this story" from "the same story
    republished across many platforms."
  - The BEND maneuver and ActorType enums live on JSON-nested fields
    (`narrative_links[*].bend_maneuver`, `actor_primary.actor_type`)
    so they require no column additions — the JSON columns simply
    accept the new keys.

Backfill: existing rows have `corroboration_independent_count =
corroboration_count` as the safest no-information assumption (treat
existing counts as if every source were independent). Re-ingestion
under v0.2+ can refine.
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "corroboration_independent_count",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    # Backfill: assume each existing row's sources were independent. This
    # is the safest no-information default; new ingest paths will set
    # the value correctly going forward.
    op.execute(
        "UPDATE events SET corroboration_independent_count = corroboration_count"
    )


def downgrade() -> None:
    op.drop_column("events", "corroboration_independent_count")
