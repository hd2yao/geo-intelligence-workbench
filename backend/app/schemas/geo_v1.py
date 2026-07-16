from typing import Literal

from pydantic import BaseModel, Field, field_validator


class RecommendationStatusUpdate(BaseModel):
    status: Literal["todo", "in_progress", "done"]


class ConnectorSecretRefUpdate(BaseModel):
    secret_ref: str = Field(min_length=5, max_length=300)

    @field_validator("secret_ref")
    @classmethod
    def validate_secret_ref(cls, value: str) -> str:
        if not value.startswith(("env:", "vault:")):
            raise ValueError("Secret Ref 必须使用 env: 或 vault: 前缀")
        return value
