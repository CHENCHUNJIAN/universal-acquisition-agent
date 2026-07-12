from uuid import uuid4

from app.acquisition.capabilities.runtime import capability_runtime
from app.acquisition.decision.engine import decision_engine
from app.acquisition.schemas import SUPPORTED_INTENTS, TaskRecord, TaskSubmitRequest, utc_now
from app.acquisition.service import acquisition_service
from app.acquisition.storage import storage_service
from app.acquisition.workflows.intent_router import task_request_from_product_request
from app.acquisition.workflows.templates import get_workflow_template
from app.core.config import settings


class WorkflowEngine:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}

    async def submit(self, request: TaskSubmitRequest) -> TaskRecord:
        task_id = uuid4().hex
        task_created_at = utc_now()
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
        if settings.capability_runtime_enabled and request.intent == "research_ai_company":
            response, decision_trace_payload = await capability_runtime.run_company_research(
                request,
                task_id=task_id,
                task_created_at=task_created_at,
            )
            task_updated_at = utc_now()
            self._update_run_task_timestamp(response.run_id, task_updated_at)
            status, message = self._status_and_message(response)
            task = TaskRecord(
                task_id=task_id,
                intent=request.intent,
                target=request.target,
                status=status,
                message=message,
                request=request,
                run_id=response.run_id,
                result=response,
                decision_trace=decision_trace_payload,
                errors=response.errors,
                created_at=task_created_at,
                updated_at=task_updated_at,
            )
            self._tasks[task_id] = task
            return task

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
        acquisition_request.metadata.update(
            {
                "task_id": task_id,
                "intent": request.intent,
                "target": request.target,
                "task_created_at": task_created_at,
                "task_updated_at": task_created_at,
                "requested_preferred_data_sources": request.preferred_data_sources,
                "decision_trace": decision_trace.model_dump(),
            }
        )
        response = await acquisition_service.acquire(acquisition_request)
        task_updated_at = utc_now()
        self._update_run_task_timestamp(response.run_id, task_updated_at)
        status, message = self._status_and_message(response)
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
            created_at=task_created_at,
            updated_at=task_updated_at,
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

    def _is_setup_required_response(self, errors: list[str]) -> bool:
        setup_states = (
            "NOT_INSTALLED",
            "INSTALLED",
            "CONFIGURATION_REQUIRED",
            "API_KEY_REQUIRED",
            "AUTHENTICATION_FAILED",
            "HEALTH_CHECK_FAILED",
            "BROWSER_RUNTIME_REQUIRED",
            "QUOTA_EXCEEDED",
            "RATE_LIMITED",
            "VALIDATION_EXPIRED",
            "OVER_QUOTA",
        )
        return any(error.startswith("Provider:") and f"Status: {state}" in error for error in errors for state in setup_states)

    def _status_and_message(self, response) -> tuple[str, str]:
        if response.status == "completed":
            return "completed", "Task completed."
        if response.status == "setup_required":
            return "setup_required", response.errors[0] if response.errors else "Provider setup is required."
        if response.status == "error_unknown":
            return "error_unknown", response.errors[0] if response.errors else "Task failed with an unexpected provider execution error."
        if response.errors and self._is_setup_required_response(response.errors):
            return "setup_required", response.errors[0]
        if response.errors:
            return "failed", response.errors[0]
        return "failed", "Task did not produce acquisition results."

    def _update_run_task_timestamp(self, run_id: str, task_updated_at: str) -> None:
        try:
            run = storage_service.get_run(run_id)
        except KeyError:
            return
        run.request.metadata["task_updated_at"] = task_updated_at
        storage_service.save_run(run)


workflow_engine = WorkflowEngine()
