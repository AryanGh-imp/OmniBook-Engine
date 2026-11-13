"""Authentication requests and safe responses."""

from typing import Literal

from pydantic import Field, SecretStr

from .common import DTO, Identifier


class Login(DTO):
    tenant_id: Identifier
    username: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=1, max_length=256)


class AccessToken(DTO):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class Identity(DTO):
    tenant_id: Identifier
    user_id: Identifier
    roles: list[str]


class RoleCommand(DTO):
    role_code: Literal["ADMIN", "RECEPTIONIST", "PROVIDER", "CUSTOMER"]
