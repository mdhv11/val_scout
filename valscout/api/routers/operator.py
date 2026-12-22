from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.operator import operator_profile
from valscout.api.dependencies import get_db
from valscout.api.schemas import OperatorFilter

router = APIRouter(prefix="/operator", tags=["operator"])


@router.post("/profile")
def profile(filters: OperatorFilter, connection: Any = Depends(get_db)) -> dict[str, Any]:
    return operator_profile(connection, filters)
