
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    department = Column(String(50), nullable=False)
    role = Column(String(50), default="employee")
    is_active = Column(Integer, default=1)


class ApiKey(Base):
    """
    Only a SHA-256 hash of the key is stored; the raw key is shown once
    at creation time. department is the team the key is bound to.
    """

    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    key_hash = Column(String(64), unique=True, index=True, nullable=False)
    department = Column(String(50), nullable=False)
    is_active = Column(Integer, default=1)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    team = Column(String(50), nullable=False)
    tool = Column(String(50), nullable=False)
    query = Column(String(500), nullable=False)
    outcome = Column(String(50), nullable=False)
