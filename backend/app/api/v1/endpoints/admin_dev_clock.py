from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.core.config import Settings, get_settings
from app.core.dependencies import require_super_admin
from app.core.dev_clock import get_dev_clock_status, set_simulated_now
from app.models.admin import Admin
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/admin/dev-clock", tags=["Admin Dev Clock"])


class DevClockUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulated_ist: datetime | None = None
    reset: bool = False


@router.get("", response_model=ApiResponse[dict])
def read_dev_clock(
    _admin: Annotated[Admin, Depends(require_super_admin)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[dict]:
    return ApiResponse(
        success=True,
        message="Dev clock status retrieved.",
        data=get_dev_clock_status(settings),
    )


@router.post("", response_model=ApiResponse[dict])
def update_dev_clock(
    payload: DevClockUpdateRequest,
    _admin: Annotated[Admin, Depends(require_super_admin)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[dict]:
    target = None if payload.reset else payload.simulated_ist
    data = set_simulated_now(target_dt=target, settings=settings)
    msg = (
        "Dev clock reset to authoritative server time."
        if not data["active"]
        else f"Dev clock simulation active at {data['effective_now_ist']}."
    )
    return ApiResponse(success=True, message=msg, data=data)
