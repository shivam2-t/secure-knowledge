from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.audit import log_call
from app.auth.api_key import generate_api_key, hash_api_key, lookup_api_key
from app.auth.models import ApiKey, AuditLog, Base


def make_db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_key_lookup_returns_bound_team_and_stores_only_hash():
    db = make_db()
    raw = generate_api_key()
    db.add(ApiKey(name="hr-app", key_hash=hash_api_key(raw), department="hr"))
    db.commit()

    found = lookup_api_key(raw, db)

    assert found.department == "hr"
    assert found.key_hash != raw
    assert lookup_api_key("wrong", db) is None
    assert lookup_api_key(None, db) is None


def test_inactive_key_rejected():
    db = make_db()
    raw = generate_api_key()
    db.add(ApiKey(
        name="old", key_hash=hash_api_key(raw),
        department="finance", is_active=0
    ))
    db.commit()

    assert lookup_api_key(raw, db) is None


def test_audit_log_records_fields_without_key():
    db = make_db()
    log_call(db, "hr", "search_knowledge", "leave policy?", "answered")

    row = db.query(AuditLog).one()
    assert (row.team, row.tool, row.outcome) == (
        "hr", "search_knowledge", "answered"
    )
    assert row.timestamp is not None
