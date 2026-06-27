from fastapi import APIRouter, HTTPException

from app.acquisition.schemas import TaskRecord, TaskSubmitRequest
from app.acquisition.workflows.engine import workflow_engine

router = APIRouter()


@router.post("/submit", response_model=TaskRecord)
async def submit_task(request: TaskSubmitRequest) -> TaskRecord:
    return await workflow_engine.submit(request)


@router.get("")
def list_tasks() -> list[dict]:
    return [task.model_dump() for task in workflow_engine.list_tasks()]


@router.get("/{task_id}")
def get_task(task_id: str) -> dict:
    try:
        return workflow_engine.get_task(task_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@router.get("/{task_id}/result")
def get_task_result(task_id: str) -> dict:
    try:
        task = workflow_engine.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc
    if not task.result:
        raise HTTPException(status_code=404, detail="Task result not found")
    return task.result.model_dump()
