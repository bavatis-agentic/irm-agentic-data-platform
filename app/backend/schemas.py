from typing import Literal

from pydantic import BaseModel, Field


class DecisionRequest(BaseModel):
    change_ids: list[int] = Field(min_length=1, max_length=100)
    approve: bool
    reviewer: str = Field(min_length=1, max_length=120)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1200)
    embedder: Literal["bge", "lsa"] = "lsa"
