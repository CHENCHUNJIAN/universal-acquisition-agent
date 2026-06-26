from fastapi import APIRouter

from app.acquisition.fake_service import fake_acquisition_service
from app.acquisition.schemas import AcquisitionRequest, AcquisitionResponse

router = APIRouter(tags=["developer"])


@router.post("/developer/testing/fake-providers/acquire", response_model=AcquisitionResponse)
async def fake_acquire(request: AcquisitionRequest) -> AcquisitionResponse:
    return await fake_acquisition_service.acquire(request)
