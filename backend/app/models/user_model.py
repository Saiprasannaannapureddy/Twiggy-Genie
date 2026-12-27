
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List


class UserProfile(BaseModel):
    user_id: str
    name: str
    email: EmailStr
    password: str
    address: Optional[str] = None
    diet: str = "non-veg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: float = 1000
