"""Dashboard and ingestion-run endpoints."""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends

from app.db import read_snapshot
from app.deps import get_pool, get_today
from app.schemas.common import error_responses
from app.schemas.dashboard import Dashboard, IngestionRun
from app.services import dashboard as service

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=Dashboard, summary="Library statistics, computed from the database",
            responses=error_responses())
def dashboard(pool=Depends(get_pool), today: date = Depends(get_today)):
    with read_snapshot(pool) as conn:
        return service.dashboard(conn, today)


@router.get("/ingestion/runs", response_model=List[IngestionRun], tags=["ingestion"],
            summary="Summary of each books.csv ingestion run",
            description="Counts only. The full log, with every warning and review record, is exported with "
                        "python -m app.ingestion.export_log (see the README).",
            responses=error_responses())
def ingestion_runs(pool=Depends(get_pool)):
    with read_snapshot(pool) as conn:
        return service.ingestion_runs(conn)
