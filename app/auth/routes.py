
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from app.auth.dependencies import get_current_user
from sqlalchemy import or_

from app.database import get_db
from app.auth.models import User
from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    username: str
    email: EmailStr
    password: str
    department: str
    role: str = "employee"


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    if request.department.lower() not in {
        "hr", "finance", "engineering", "general"
    }:
        raise HTTPException(400, "Invalid department")

    if request.role not in {"employee", "manager", "admin"}:
        raise HTTPException(400, "Invalid role")

    if len(request.password) < 12:
        raise HTTPException(400, "Password must be at least 12 characters")

    existing_user = db.query(User).filter(
        (User.username == request.username) |
        (User.email == request.email)
    ).first()

    if existing_user:
        raise HTTPException(400, "Username or email already exists")

    user = User(
        username=request.username,
        email=request.email,
        hashed_password=hash_password(request.password),
        department=request.department.lower(),
        role=request.role
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "Employee registered successfully",
        "user_id": user.id,
        "username": user.username,
        "department": user.department,
        "role": user.role
    }



@router.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        or_(
            User.username == form_data.username,
            User.email == form_data.username
        )
    ).first()

    if not user or not verify_password(
        form_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )

    access_token = create_access_token({
        "sub": str(user.id)
    })

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


@router.get("/me")
def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    return {
        "username": current_user.username,
        "email": current_user.email,
        "department": current_user.department,
        "role": current_user.role
    }