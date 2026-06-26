from fastapi import APIRouter, HTTPException

from app.acquisition.schemas import AcquisitionRequest, AcquisitionResponse, TASK_TYPES
from app.acquisition.service import acquisition_service

router = APIRouter(tags=["acquisition"])


@router.post("/acquire", response_model=AcquisitionResponse)
async def acquire(request: AcquisitionRequest) -> AcquisitionResponse:
    if request.task_type not in TASK_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported task type")
    try:
        return await acquisition_service.acquire(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
