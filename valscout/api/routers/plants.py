from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.plants import plant_profile
from valscout.api.dependencies import get_db
from valscout.api.schemas import ScoutFilter

router = APIRouter(prefix="/plants", tags=["plants"])


@router.post("/profile")
def profile(filters: ScoutFilter, connection: Any = Depends(get_db)) -> dict[str, Any]:
    return plant_profile(connection, filters)
