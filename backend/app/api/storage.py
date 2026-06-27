from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.acquisition.schemas import StoragePolicy
from app.acquisition.storage import storage_service

router = APIRouter(tags=["storage"])


@router.get("/storage/raw/{item_id}")
def get_raw(item_id: str):
    try:
        return FileResponse(storage_service.resolve_item_file("raw", item_id, ".json"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Raw file not found") from exc


@router.get("/storage/html/{item_id}")
def get_html(item_id: str):
    try:
        return FileResponse(storage_service.resolve_item_file("normalized", item_id, ".html"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="HTML file not found") from exc


@router.get("/storage/markdown/{item_id}")
def get_markdown(item_id: str):
    try:
        return FileResponse(storage_service.resolve_item_file("normalized", item_id, ".md"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Markdown file not found") from exc


@router.get("/storage/screenshot/{item_id}")
def get_screenshot(item_id: str):
    try:
        return FileResponse(storage_service.resolve_item_file("screenshots", item_id, ".png"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Screenshot not found") from exc


@router.get("/storage/policy")
def get_storage_policy() -> dict:
    return storage_service.get_policy().model_dump()


@router.put("/storage/policy")
def put_storage_policy(policy: StoragePolicy) -> dict:
    return storage_service.save_policy(policy).model_dump()


@router.post("/storage/cleanup")
def cleanup_storage() -> dict:
    return storage_service.cleanup()
