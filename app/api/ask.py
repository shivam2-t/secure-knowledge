
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.retrieval.secure_retriever import secure_search

router = APIRouter(
    prefix="/api",
    tags=["Secure Document Retrieval"]
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@router.post("/search")
def search_documents(
    request: AskRequest,
    current_user: User = Depends(get_current_user)
):
    try:
        results = secure_search(
            query=request.question,
            user=current_user,
            top_k=5
        )

        return {
            "username": current_user.username,
            "department": current_user.department,
            "results_count": len(results),
            "results": results
        }

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc)
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
