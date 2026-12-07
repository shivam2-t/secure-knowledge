import os
import tempfile

# Tests use a throwaway vector store, never the real chroma_db.
os.environ["VECTOR_DB_PATH"] = tempfile.mkdtemp(prefix="ska_test_")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret")
