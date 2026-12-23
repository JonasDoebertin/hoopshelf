from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

import hoopshelf

router = APIRouter(prefix="/api")


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str


@router.head("/health", include_in_schema=False)
@router.get("/health", operation_id="get_health", response_model=HealthOut)
def get_health() -> HealthOut:
    return HealthOut(status="ok", version=hoopshelf.__version__)
