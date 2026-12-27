from fastapi import APIRouter, Request

from app.core.config import Settings
from app.schemas.auth import DevRoleHint, HealthResponse
from app.services.account_provider import AccountProvider

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    settings: Settings = request.app.state.settings
    provider: AccountProvider = request.app.state.account_provider
    hints = (
        [DevRoleHint(**item) for item in provider.list_dev_hints()]
        if settings.APP_ENV == "dev"
        else []
    )
    return HealthResponse(
        status="ok",
        app_env=settings.APP_ENV,
        auth_provider=settings.auth_provider_name,
        dev_role_hints=hints,
    )
