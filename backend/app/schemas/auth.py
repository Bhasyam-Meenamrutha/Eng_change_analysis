from typing import List, Literal

from pydantic import BaseModel, Field

from app.core.roles import Role


class DevRoleHint(BaseModel):
    username: str
    role_label: str


class HealthResponse(BaseModel):
    status: str = "ok"
    app_env: Literal["dev", "development"]
    auth_provider: Literal["env_dev", "secret_manager"]
    dev_role_hints: List[DevRoleHint] = Field(default_factory=list)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UserProfile(BaseModel):
    username: str
    role: Role
    display_name: str
    role_label: str
    landing_route: str
    permissions: List[str]


class LoginResponse(BaseModel):
    user: UserProfile
    app_env: Literal["dev", "development"]
    expires_at: str


class AuthMeResponse(BaseModel):
    user: UserProfile
    app_env: Literal["dev", "development"]
