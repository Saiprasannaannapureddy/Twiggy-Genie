
import json
import uuid

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.db_models import UserDB

from backend.app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    verify_access_token
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

security = HTTPBearer()


class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    address: Optional[str] = None
    diet: str = "non-veg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: float = Field(default=1000, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdateRequest(BaseModel):
    address: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0)


def user_to_dict(user: UserDB):
    return {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "password": user.password,
        "address": user.address,
        "diet": user.diet,
        "allergens": json.loads(user.allergens or "[]"),
        "default_budget": user.default_budget
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    token = credentials.credentials
    user_id = verify_access_token(token)

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user = db.query(UserDB).filter(
        UserDB.user_id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user_to_dict(user)


@router.post("/signup")
def signup(
    data: SignupRequest,
    db: Session = Depends(get_db)
):
    if data.diet.lower() not in ["veg", "non-veg", "jain"]:
        raise HTTPException(
            status_code=400,
            detail="Diet must be veg, non-veg or jain"
        )

    email = str(data.email).lower()

    existing_user = db.query(UserDB).filter(
        UserDB.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user_id = "user_" + uuid.uuid4().hex[:12]

    user = UserDB(
        user_id=user_id,
        name=data.name,
        email=email,
        password=hash_password(data.password),
        address=data.address,
        diet=data.diet.lower(),
        allergens=json.dumps(data.allergens),
        default_budget=data.default_budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "User registered successfully",
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email
    }


@router.post("/login")
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    email = str(data.email).lower()

    user = db.query(UserDB).filter(
        UserDB.email == email
    ).first()

    if not user or not verify_password(
        data.password,
        user.password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user.user_id)

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.user_id
    }


@router.get("/profile/{user_id}")
def get_profile(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another user's profile"
        )

    return {
        "user_id": current_user["user_id"],
        "name": current_user["name"],
        "email": current_user["email"],
        "address": current_user["address"],
        "diet": current_user["diet"],
        "allergens": current_user["allergens"],
        "default_budget": current_user["default_budget"]
    }


@router.put("/profile/{user_id}")
def update_profile(
    user_id: str,
    data: ProfileUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot update another user's profile"
        )

    user = db.query(UserDB).filter(
        UserDB.user_id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if data.diet is not None:
        if data.diet.lower() not in ["veg", "non-veg", "jain"]:
            raise HTTPException(
                status_code=400,
                detail="Diet must be veg, non-veg or jain"
            )
        user.diet = data.diet.lower()

    if data.address is not None:
        user.address = data.address

    if data.allergens is not None:
        user.allergens = json.dumps(data.allergens)

    if data.default_budget is not None:
        user.default_budget = data.default_budget

    db.commit()
    db.refresh(user)

    updated_user = user_to_dict(user)

    return {
        "message": "Profile updated successfully",
        "profile": {
            "user_id": updated_user["user_id"],
            "name": updated_user["name"],
            "email": updated_user["email"],
            "address": updated_user["address"],
            "diet": updated_user["diet"],
            "allergens": updated_user["allergens"],
            "default_budget": updated_user["default_budget"]
        }
    }
