"""Usage: python -m scripts.create_api_key <name> <department>"""
import sys

from app.auth.api_key import generate_api_key, hash_api_key
from app.auth.models import ApiKey
from app.database import SessionLocal, create_tables
from app.retrieval.secure_retriever import VALID_DEPARTMENTS


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)

    name, department = sys.argv[1], sys.argv[2].lower()

    if department not in VALID_DEPARTMENTS:
        raise SystemExit(f"Department must be one of {sorted(VALID_DEPARTMENTS)}")

    create_tables()
    raw_key = generate_api_key()

    with SessionLocal() as db:
        db.add(ApiKey(
            name=name,
            key_hash=hash_api_key(raw_key),
            department=department
        ))
        db.commit()

    print("Store this key now; it cannot be shown again:")
    print(raw_key)


if __name__ == "__main__":
    main()
