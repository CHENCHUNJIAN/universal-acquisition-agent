from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.acquisition.output.service import export_service
from app.acquisition.schemas import ExportRequest
from app.acquisition.storage import storage_service

router = APIRouter(tags=["outputs"])


@router.post("/outputs/export")
def export_outputs(request: ExportRequest) -> list[dict]:
    try:
        run = storage_service.get_run(request.run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run not found") from exc
    records = export_service.export(run, request.formats, request.title)
    run.outputs.extend(record.model_dump() for record in records)
    storage_service.save_run(run)
    return [record.model_dump() for record in records]


@router.get("/outputs")
def list_outputs() -> list[dict]:
    return storage_service.list_outputs()


@router.get("/outputs/{output_id}")
def get_output(output_id: str):
    for output in storage_service.list_outputs():
        if output.get("output_id") == output_id:
            path = Path(output["file_path"])
            if not path.exists():
                raise HTTPException(status_code=404, detail="Output file not found")
            return FileResponse(path)
    raise HTTPException(status_code=404, detail="Output not found")
