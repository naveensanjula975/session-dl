"""
Shared models for session-dl package.
"""
from pydantic import BaseModel, HttpUrl


class Category(BaseModel):
    """Category model shared across course models."""
    id: str
    name: str


class Tutor(BaseModel):
    """Tutor model shared across course models."""
    id: str
    name: str
    bio: str
    description: str
    avatar_url: HttpUrl


__all__ = ["Category", "Tutor"]