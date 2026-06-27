from uuid import uuid4

from app.acquisition.decision.engine import decision_engine
from app.acquisition.schemas import SUPPORTED_INTENTS, TaskRecord, TaskSubmitRequest, utc_now
from app.acquisition.service import acquisition_service
from app.acquisition.workflows.intent_router import task_request_from_product_request
from app.acquisition.workflows.templates import get_workflow_template


class WorkflowEngine:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}

    async def submit(self, request: TaskSubmitRequest) -> TaskRecord:
        task_id = uuid4().hex
        if request.intent not in SUPPORTED_INTENTS:
            task = TaskRecord(
                task_id=task_id,
                intent=request.intent,
                target=request.target,
                status="failed",
                message="Unsupported intent.",
                request=request,
                errors=[f"Unsupported intent: {request.intent}"],
            )
            self._tasks[task_id] = task
            return task
        template = get_workflow_template(request.intent)
        decision_trace = decision_engine.decide_for_task(request)
        selected_providers = [candidate.provider_id for candidate in decision_trace.candidate_sources if candidate.selected]
        preferred_provider_chain = [*selected_providers, *decision_trace.fallback_plan]
        excluded = request.excluded_data_sources
        acquisition_request = task_request_from_product_request(
            request,
            preferred_providers=preferred_provider_chain or request.preferred_data_sources,
            excluded_providers=excluded,
            fallback_enabled=bool(decision_trace.fallback_plan),
        )
        acquisition_request.metadata["decision_trace"] = decision_trace.model_dump()
        response = await acquisition_service.acquire(acquisition_request)
        if response.status == "completed":
            status = "completed"
            message = "Task completed."
        elif response.errors:
            status = "setup_required"
            message = response.errors[0]
        else:
            status = "failed"
            message = "Task did not produce acquisition results."
        task = TaskRecord(
            task_id=task_id,
            intent=request.intent,
            target=request.target,
            status=status,
            message=message,
            request=request,
            run_id=response.run_id,
            result=response,
            decision_trace=decision_trace.model_dump(),
            errors=response.errors,
            updated_at=utc_now(),
        )
        if template:
            task.result = response
        self._tasks[task_id] = task
        return task

    def list_tasks(self) -> list[TaskRecord]:
        return sorted(self._tasks.values(), key=lambda task: task.created_at, reverse=True)

    def get_task(self, task_id: str) -> TaskRecord:
        if task_id not in self._tasks:
            raise KeyError(task_id)
        return self._tasks[task_id]


workflow_engine = WorkflowEngine()
