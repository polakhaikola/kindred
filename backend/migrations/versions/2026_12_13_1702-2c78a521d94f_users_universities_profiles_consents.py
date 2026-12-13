"""users, universities, profiles, consents (day 6)

Revision ID: 2c78a521d94f
Revises:
Create Date: 2026-12-13 17:02:28.405347

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "2c78a521d94f"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUM_TYPES = ("consent_purpose", "user_status", "user_role")


def upgrade() -> None:
    """Upgrade schema."""
    # citext: case-insensitive unique emails. vector: pgvector, for embeddings later.
    # Created here (not only by the Docker init script) so managed Postgres gets them too.
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "universities",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email_domain", sa.Text(), nullable=False),
        sa.Column("city", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "email_domain = lower(email_domain)",
            name=op.f("ck_universities_email_domain_lowercase"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_universities")),
        sa.UniqueConstraint("email_domain", name=op.f("uq_universities_email_domain")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("university_id", sa.Uuid(), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "role",
            sa.Enum("student", "moderator", "admin", name="user_role"),
            server_default="student",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("active", "suspended", "deleted", name="user_status"),
            server_default="active",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["university_id"],
            ["universities.id"],
            name=op.f("fk_users_university_id_universities"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_university_id"), "users", ["university_id"], unique=False)
    op.create_table(
        "consents",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "purpose",
            sa.Enum("core", "llm_onboarding", "dating", "analytics", name="consent_purpose"),
            nullable=False,
        ),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column(
            "confirmed_18_plus", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "purpose <> 'core' OR confirmed_18_plus", name=op.f("ck_consents_core_requires_18_plus")
        ),
        sa.CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= granted_at",
            name=op.f("ck_consents_withdrawn_after_granted"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_consents_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consents")),
    )
    op.create_index(op.f("ix_consents_user_id"), "consents", ["user_id"], unique=False)
    op.create_index(
        "uq_consents_active_user_purpose",
        "consents",
        ["user_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )
    op.create_table(
        "profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("photo_key", sa.Text(), nullable=True),
        sa.Column("photo_blur_key", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("big5_o", sa.SmallInteger(), nullable=True),
        sa.Column("big5_c", sa.SmallInteger(), nullable=True),
        sa.Column("big5_e", sa.SmallInteger(), nullable=True),
        sa.Column("big5_a", sa.SmallInteger(), nullable=True),
        sa.Column("big5_n", sa.SmallInteger(), nullable=True),
        sa.Column("department", sa.Text(), nullable=True),
        sa.Column("year_of_study", sa.SmallInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("big5_a BETWEEN 4 AND 20", name=op.f("ck_profiles_big5_a_range")),
        sa.CheckConstraint("big5_c BETWEEN 4 AND 20", name=op.f("ck_profiles_big5_c_range")),
        sa.CheckConstraint("big5_e BETWEEN 4 AND 20", name=op.f("ck_profiles_big5_e_range")),
        sa.CheckConstraint("big5_n BETWEEN 4 AND 20", name=op.f("ck_profiles_big5_n_range")),
        sa.CheckConstraint("big5_o BETWEEN 4 AND 20", name=op.f("ck_profiles_big5_o_range")),
        sa.CheckConstraint("year_of_study >= 1", name=op.f("ck_profiles_year_of_study_positive")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_profiles_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_profiles")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("profiles")
    op.drop_index(
        "uq_consents_active_user_purpose",
        table_name="consents",
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )
    op.drop_index(op.f("ix_consents_user_id"), table_name="consents")
    op.drop_table("consents")
    op.drop_index(op.f("ix_users_university_id"), table_name="users")
    op.drop_table("users")
    op.drop_table("universities")
    # drop_table leaves Postgres enum types behind; remove them so "base" is truly empty.
    for name in ENUM_TYPES:
        op.execute(f"DROP TYPE IF EXISTS {name}")
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute("DROP EXTENSION IF EXISTS citext")
