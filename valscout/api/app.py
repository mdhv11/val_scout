from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from valscout.api.routers.antistrat import router as antistrat_router
from valscout.api.routers.meta import router as meta_router
from valscout.api.routers.operator import router as operator_router
from valscout.api.routers.plants import router as plants_router
from valscout.api.routers.selfscout import router as selfscout_router
from valscout.api.routers.utility import router as utility_router

app = FastAPI(title="VAL Scout API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(meta_router, prefix="/api")
app.include_router(utility_router, prefix="/api")
app.include_router(operator_router, prefix="/api")
app.include_router(plants_router, prefix="/api")
app.include_router(antistrat_router, prefix="/api")
app.include_router(selfscout_router, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}