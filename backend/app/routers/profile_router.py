
import sqlite3
import hashlib
import secrets

from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(
    prefix="/users",
    tags=["User Profiles"]
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATABASE_PATH = PROJECT_ROOT / "twiggy_users.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            city TEXT NOT NULL,
            address TEXT NOT NULL,
            diet TEXT NOT NULL,
            allergens TEXT NOT NULL,
            default_budget INTEGER NOT NULL
        )
    """)

    connection.commit()
    connection.close()


initialize_database()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000
    ).hex()


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)
    city: str
    address: str
    diet: str
    allergens: list[str] = []
    default_budget: int = Field(default=500, gt=0)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdate(BaseModel):
    name: str | None = None
    city: str | None = None
    address: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, gt=0)


@router.post("/signup")
def signup(data: SignupRequest):

    if data.diet.lower() not in ["veg", "non-veg", "jain"]:
        raise HTTPException(
            status_code=400,
            detail="Diet must be veg, non-veg or jain"
        )

    salt = secrets.token_hex(16)
    password_hash = hash_password(data.password, salt)

    user_id = secrets.token_hex(8)

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO users (
                user_id, name, email, password_hash, salt,
                city, address, diet, allergens, default_budget
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            data.name,
            data.email.lower(),
            password_hash,
            salt,
            data.city,
            data.address,
            data.diet.lower(),
            ",".join(data.allergens),
            data.default_budget
        ))

        connection.commit()

    except sqlite3.IntegrityError:
        connection.close()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    connection.close()

    return {
        "message": "Account created successfully",
        "user_id": user_id,
        "name": data.name,
        "email": data.email.lower()
    }


@router.post("/login")
def login(data: LoginRequest):

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE email = ?",
        (data.email.lower(),)
    ).fetchone()

    connection.close()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    entered_hash = hash_password(
        data.password,
        user["salt"]
    )

    if not secrets.compare_digest(
        entered_hash,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "message": "Login successful",
        "user_id": user["user_id"],
        "name": user["name"]
    }


@router.get("/{user_id}/profile")
def get_profile(user_id: str):

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    connection.close()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "user_id": user["user_id"],
        "name": user["name"],
        "email": user["email"],
        "city": user["city"],
        "address": user["address"],
        "diet": user["diet"],
        "allergens": [
            item for item in user["allergens"].split(",") if item
        ],
        "default_budget": user["default_budget"]
    }


@router.put("/{user_id}/profile")
def update_profile(user_id: str, data: ProfileUpdate):

    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No profile updates provided"
        )

    if "diet" in updates:
        if updates["diet"].lower() not in [
            "veg", "non-veg", "jain"
        ]:
            raise HTTPException(
                status_code=400,
                detail="Diet must be veg, non-veg or jain"
            )
        updates["diet"] = updates["diet"].lower()

    if "allergens" in updates:
        updates["allergens"] = ",".join(updates["allergens"])

    allowed_fields = {
        "name", "city", "address",
        "diet", "allergens", "default_budget"
    }

    fields = [
        field for field in updates
        if field in allowed_fields
    ]

    connection = get_connection()

    user = connection.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    if not user:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    query = ", ".join(
        f"{field} = ?" for field in fields
    )

    values = [updates[field] for field in fields]
    values.append(user_id)

    connection.execute(
        f"UPDATE users SET {query} WHERE user_id = ?",
        values
    )

    connection.commit()
    connection.close()

    return {
        "message": "Profile updated successfully",
        "user_id": user_id
    }
s