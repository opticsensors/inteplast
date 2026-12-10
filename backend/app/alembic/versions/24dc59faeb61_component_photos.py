"""Separate component photos while preserving the original piece galleries."""
from alembic import op
import sqlalchemy as sa

revision = "24dc59faeb61"
down_revision = "af30d541ac18"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("attachmentphoto", sa.Column("component", sa.String(24), nullable=False, server_default=""))
    old = next(c["name"] for c in sa.inspect(op.get_bind()).get_unique_constraints("attachmentphoto")
               if c["column_names"] == ["part_id", "kind", "position"])
    op.drop_constraint(old, "attachmentphoto", type_="unique")
    op.create_unique_constraint("uq_gallery_component_position", "attachmentphoto", ["part_id", "kind", "component", "position"])


def downgrade():
    if op.get_bind().execute(sa.text("select count(*) from attachmentphoto where component <> ''")).scalar():
        raise RuntimeError("Archive component photos before downgrading.")
    op.drop_constraint("uq_gallery_component_position", "attachmentphoto", type_="unique")
    op.drop_column("attachmentphoto", "component")
    op.create_unique_constraint("uq_gallery_part_position", "attachmentphoto", ["part_id", "kind", "position"])
