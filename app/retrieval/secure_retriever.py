
from functools import lru_cache

from app.auth.models import User
from app.retrieval.vector_store import VectorStore


VALID_DEPARTMENTS = {
    "general",
    "hr",
    "finance",
    "engineering"
}


@lru_cache(maxsize=1)
def get_vector_store():
    """Reuse one persistent vector store instance."""
    return VectorStore()


def get_allowed_departments(user: User) -> list[str]:
    """
    Derive document permissions from the authenticated database user.
    Employees cannot supply or override these permissions.
    """

    department = (user.department or "").strip().lower()

    if department not in VALID_DEPARTMENTS:
        raise PermissionError("Invalid employee department")

    if department == "general":
        return ["general"]

    return [department, "general"]


def secure_search(
    query: str,
    user: User,
    top_k: int = 5
):
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    allowed_departments = get_allowed_departments(user)

    vector_store = get_vector_store()

    return vector_store.search_documents(
        query=query,
        allowed_departments=allowed_departments,
        top_k=top_k
    )
