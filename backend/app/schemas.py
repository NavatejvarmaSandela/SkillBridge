from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    role: str = "student"

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    headline: str = ""
    bio: str = ""
    skills: str = ""
    model_config = ConfigDict(from_attributes=True)

class ProjectIn(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=20)
    category: str = "Development"
    budget: float = Field(gt=0)
    deadline: str = ""

class ProposalIn(BaseModel):
    cover_letter: str = Field(min_length=20)
    bid: float = Field(gt=0)

class GigIn(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=20)
    category: str = "Design"
    price: float = Field(gt=0)
