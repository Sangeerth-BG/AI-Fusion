from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(StrictModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class PasswordChange(StrictModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserCreate(StrictModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr = Field(max_length=254)
    full_name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=12, max_length=128)
    role_ids: list[UUID] = Field(min_length=1, max_length=3)


class UserUpdate(StrictModel):
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    role_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=3)


class ModelStatus(StrictModel):
    is_active: bool


class AlertStatus(StrictModel):
    status: Literal["Open", "Investigating", "Resolved", "False Positive"]
    assigned_to: UUID | None = None


class PredictionInput(StrictModel):
    model_id: UUID
    features: dict[str, Any]
    dataset_name: Literal["cicids2017", "unsw_nb15", "synthetic_demo"]

    @field_validator("features")
    @classmethod
    def bounded_features(cls, value):
        if not value or len(value) > 200:
            raise ValueError("Provide between 1 and 200 features")
        return value


class RoleUpdate(StrictModel):
    description: str = Field(max_length=1000)
    permissions: list[str] = Field(max_length=20)
