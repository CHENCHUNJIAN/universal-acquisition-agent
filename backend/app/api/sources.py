from fastapi import APIRouter, HTTPException

from app.acquisition.sources import configure_source, get_source, list_sources, test_source

router = APIRouter(tags=["sources"])


@router.get("/sources")
def sources() -> list[dict]:
    return [source.model_dump() for source in list_sources()]


@router.get("/sources/{source_id}")
def source(source_id: str) -> dict:
    try:
        return get_source(source_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Source not found") from exc


@router.post("/sources/{source_id}/configure")
def configure(source_id: str, payload: dict) -> dict:
    try:
        return configure_source(source_id, payload).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Source not found") from exc


@router.post("/sources/{source_id}/test")
async def test(source_id: str) -> dict:
    try:
        return await test_source(source_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Source not found") from exc
