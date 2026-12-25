from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.antistrat import antistrat_report
from valscout.api.dependencies import get_db
from valscout.api.schemas import ScoutFilter

router = APIRouter(prefix="/antistrat", tags=["antistrat"])


@router.post("")
def antistrat(filters: ScoutFilter, connection: Any = Depends(get_db)) -> dict[str, Any]:
    return antistrat_report(connection, filters)
