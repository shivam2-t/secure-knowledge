
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.graph import run_agent
from app.audit import log_call
from app.auth.api_key import get_api_key_principal
from app.auth.dependencies import get_current_user
from app.auth.models import ApiKey, User
from app.database import get_db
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


ask_router = APIRouter(tags=["Ask"])


@ask_router.post("/ask")
def ask(
    request: AskRequest,
    api_key: ApiKey = Depends(get_api_key_principal),
    db: Session = Depends(get_db)
):
    # The team comes from the API key record only.
    team = api_key.department

    try:
        result = run_agent(
            question=request.question,
            search_fn=lambda query: secure_search(
                query=query, user=api_key, top_k=5
            )
        )
    except Exception:
        log_call(db, team, "ask", request.question, "error")
        raise HTTPException(
            status_code=500,
            detail="Unable to process the question"
        )

    log_call(db, team, "ask", request.question, result["outcome"])

    return result
