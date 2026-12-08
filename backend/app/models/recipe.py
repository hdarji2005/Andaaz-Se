from enum import StrEnum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProcessingStatus(StrEnum):
    UPLOADING = "UPLOADING"
    UPLOADED = "UPLOADED"
    TRANSCRIBING = "TRANSCRIBING"
    TRANSCRIBED = "TRANSCRIBED"
    UNDERSTANDING = "UNDERSTANDING"
    READY = "READY"
    FAILED = "FAILED"


class Ingredient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    quantity: str | None = Field(default=None, max_length=80)
    unit: str | None = Field(default=None, max_length=40)
    status: Literal["explicit", "not_specified", "estimated"]
    original_phrase: str = Field(default="", max_length=240)

    @model_validator(mode="after")
    def quantity_status_consistent(self):
        if self.status == "not_specified" and (self.quantity is not None or self.unit is not None):
            raise ValueError("not_specified cannot include a normalized quantity or unit")
        if self.status == "estimated" and not self.original_phrase:
            raise ValueError("estimated values require the original phrase")
        return self


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step: int = Field(ge=1)
    instruction: str = Field(min_length=1, max_length=1200)
    time_minutes: int | None = Field(default=None, ge=0, le=1440)


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    source_language: Literal["gu-IN", "hi-IN"]
    servings: str | None = Field(default=None, max_length=80)
    prep_time_minutes: int | None = Field(default=None, ge=0, le=1440)
    cook_time_minutes: int | None = Field(default=None, ge=0, le=1440)
    ingredients: list[Ingredient] = Field(default_factory=list, max_length=100)
    steps: list[Step] = Field(default_factory=list, max_length=100)
    review_required: bool = True
    review_notes: list[str] = Field(default_factory=list, max_length=30)
    transcript: str = Field(default="", max_length=30000)


class UploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=180)
    content_type: str
    language: Literal["gu-IN", "hi-IN"]


class ProcessRequest(BaseModel):
    recipe_id: str = Field(min_length=1, max_length=80)
    language: Literal["gu-IN", "hi-IN"]


class RecipeUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    source_language: Literal["gu-IN", "hi-IN"]
    servings: str | None = None
    prep_time_minutes: int | None = Field(default=None, ge=0, le=1440)
    cook_time_minutes: int | None = Field(default=None, ge=0, le=1440)
    ingredients: list[Ingredient] = Field(max_length=100)
    steps: list[Step] = Field(max_length=100)
    review_required: bool = True
    review_notes: list[str] = Field(default_factory=list)
