import logging

from sqlalchemy.orm import Session

from app.auth.models import AuditLog

logger = logging.getLogger("audit")

MAX_QUERY_LENGTH = 500


def log_call(
    db: Session,
    team: str,
    tool: str,
    query: str,
    outcome: str
) -> None:
    """
    Record one call. Never pass raw API keys or retrieved document
    content here: only the team, tool, the user's query and an outcome
    label such as "answered", "refused" or "error".
    """
    entry = AuditLog(
        team=team,
        tool=tool,
        query=(query or "")[:MAX_QUERY_LENGTH],
        outcome=outcome
    )

    db.add(entry)
    db.commit()

    logger.info(
        "team=%s tool=%s outcome=%s", team, tool, outcome
    )
