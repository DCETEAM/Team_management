import logging
from sqlalchemy import inspect, text


def ensure_task_client_meeting_column(db):
    """Add is_client_meeting to tasks on existing DBs."""
    try:
        insp = inspect(db.engine)
        if "tasks" not in insp.get_table_names():
            return
        cols = {c["name"] for c in insp.get_columns("tasks")}
        if "is_client_meeting" in cols:
            return
        db.session.execute(
            text(
                "ALTER TABLE tasks ADD COLUMN is_client_meeting BOOLEAN NOT NULL DEFAULT 0"
            )
        )
        db.session.commit()
        logging.info("Patched tasks.is_client_meeting column")
    except Exception as e:
        db.session.rollback()
        logging.warning("tasks schema patch skipped: %s", e)