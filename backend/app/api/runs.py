from fastapi import APIRouter, HTTPException

from app.acquisition.storage import storage_service

router = APIRouter(tags=["runs"])


@router.get("/runs")
def list_runs() -> list[dict]:
    return [storage_service.run_payload(run) for run in storage_service.list_runs()]


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    try:
        return storage_service.run_payload(storage_service.get_run(run_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run not found") from exc


@router.get("/runs/{run_id}/items")
def get_run_items(run_id: str) -> list[dict]:
    try:
        return [item.model_dump() for item in storage_service.get_run(run_id).items]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run not found") from exc
