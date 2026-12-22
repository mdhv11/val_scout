from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.utility import utility_heatmap
from valscout.api.dependencies import get_db
from valscout.api.schemas import ScoutFilter, UtilityResponse

router = APIRouter(prefix="/utility", tags=["utility"])


@router.post("/heatmap", response_model=UtilityResponse)
def heatmap(filters: ScoutFilter, connection: Any = Depends(get_db)) -> dict[str, Any]:
    return utility_heatmap(connection, filters)