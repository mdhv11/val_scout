from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.selfscout import selfscout_report
from valscout.api.dependencies import get_db
from valscout.api.schemas import ScoutFilter

router = APIRouter(prefix="/selfscout", tags=["selfscout"])


@router.post("")
def selfscout(filters: ScoutFilter, connection: Any = Depends(get_db)) -> dict[str, Any]:
    return selfscout_report(connection, filters)
