from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.email import EmailAddress


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailAddress = Field(examples=["jane.doe@example.com"])
    # The upper bound keeps an attacker from making the server hash megabytes of input.
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - a scheme name, not a secret
    expires_in: int = Field(description="Access token lifetime in seconds.", examples=[600])
