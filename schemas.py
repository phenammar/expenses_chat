"""Pydantic schemas used for model output and saved expense validation."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Expense(BaseModel):
    # Keep numeric bounds out of the generated JSON Schema; Gemini rejects
    # JSON Schema's exclusiveMinimum keyword. Enforce positivity locally.
    amount: float = Field(description="Exact positive amount explicitly supported by the message or receipt")
    category: Literal["fuel", "parking", "spare_parts", "meals", "other"]
    description: str = Field(min_length=1, max_length=300)
    merchant: str | None = None
    expense_date: date | None = None


class ExtractionResult(BaseModel):
    expenses: list[Expense] = Field(default_factory=list)
    clarification_needed: bool = False
    clarification_question: str | None = None
    summary: str = Field(min_length=1)
