from dataclasses import dataclass
from uuid import uuid4

from app.acquisition.decision.engine import decision_engine
from app.acquisition.output.service import export_service
from app.acquisition.schemas import (
    AcquisitionItem,
    AcquisitionRequest,
    AcquisitionResponse,
    ExecutionTraceEntry,
    RunRecord,
    TaskSubmitRequest,
)
from app.acquisition.service import acquisition_service
from app.acquisition.storage import storage_service
from app.acquisition.workflows.intent_router import task_request_from_product_request


@dataclass(frozen=True)
class CapabilityStep:
    capability_id: str
    task_type: str
    preferred_providers: list[str]
    required: bool = True
    requires_url: bool = False


COMPANY_RESEARCH_STEPS = [
    CapabilityStep("search", "web_search", ["tavily"], required=True),
    CapabilityStep("official_filing", "company_filings", ["sec_edgar"], required=True),
    CapabilityStep("financial_snapshot", "financial_data", ["alpha_vantage"], required=True),
    CapabilityStep("crawl_url", "web_crawl", ["crawl4ai"], required=False, requires_url=True),
]


class CapabilityRuntime:
    async def run_company_research(
        self,
        request: TaskSubmitRequest,
        *,
        task_id: str,
        task_created_at: str,
    ) -> tuple[AcquisitionResponse, dict]:
        execution_trace: list[ExecutionTraceEntry] = []
        errors: list[str] = []
        items: list[AcquisitionItem] = []
        outputs: list[dict] = []
        selected_provider_id: str | None = None
        capability_decisions: list[dict] = []

        for step in COMPANY_RESEARCH_STEPS:
            if step.requires_url and not request.urls:
                execution_trace.append(
                    ExecutionTraceEntry(
                        provider_id=step.capability_id,
                        status="skipped",
                        reason="Optional capability skipped because no URL was provided.",
                        capability_id=step.capability_id,
                        capability_status="skipped",
                        capability_items_count=0,
                        capability_required=step.required,
                        capability_or_task_type=step.task_type,
                    )
                )
                continue

            decision_trace = decision_engine.decide_for_task_type(
                request,
                step.task_type,
                workflow_id=f"company_research.{step.capability_id}",
                preferred_sources=step.preferred_providers,
            )
            capability_decisions.append(
                {
                    "capability_id": step.capability_id,
                    "required": step.required,
                    "task_type": step.task_type,
                    "decision_trace": decision_trace.model_dump(),
                }
            )
            selected = [candidate.provider_id for candidate in decision_trace.candidate_sources if candidate.selected]
            preferred_chain = [*selected, *decision_trace.fallback_plan]
            acquisition_request = self._request_for_capability(
                request,
                step,
                preferred_chain or step.preferred_providers,
                decision_trace.model_dump(),
                task_id,
                task_created_at,
            )
            response = await acquisition_service.acquire(acquisition_request)
            capability_error = response.errors[0] if response.errors else None
            capability_status = response.status
            self._mark_trace_entries(
                response.execution_trace,
                step,
                capability_status,
                len(response.items),
                capability_error,
            )
            execution_trace.extend(response.execution_trace)
            errors.extend(response.errors)
            if response.items:
                items.extend(response.items)
                if selected_provider_id is None:
                    selected_provider_id = response.provider_id

            if step.required and response.status not in {"completed", "empty"}:
                # V1 records required-capability failure clearly but preserves the old Product API
                # compatibility posture: a successful search can still make the whole task completed.
                continue
            if not step.required and response.status not in {"completed", "empty", "setup_required", "failed", "error_unknown"}:
                continue

        merged_items = self._dedupe_items(items)
        run_id = uuid4().hex
        combined_request = task_request_from_product_request(
            request,
            preferred_providers=[],
            excluded_providers=request.excluded_data_sources,
            fallback_enabled=True,
        )
        combined_request.task_type = "company_research"
        combined_request.metadata.update(
            {
                "task_id": task_id,
                "intent": request.intent,
                "target": request.target,
                "task_created_at": task_created_at,
                "capability_runtime": True,
                "capability_id": "company_research",
                "capability_decisions": capability_decisions,
            }
        )
        status = "completed" if merged_items else self._failure_status(execution_trace)
        run = RunRecord(
            run_id=run_id,
            provider_id=selected_provider_id,
            task_type="company_research",
            status=status,
            items=merged_items,
            outputs=[],
            errors=errors,
            execution_trace=execution_trace,
            request=combined_request,
        )
        outputs = [record.model_dump() for record in export_service.export(run, request.output_formats)]
        run.outputs = outputs
        storage_service.save_run(run)
        response = AcquisitionResponse(**run.model_dump(exclude={"request"}))
        decision_trace = {
            "selected_policy": request.decision_policy or "balanced",
            "intent": request.intent,
            "selected_workflow": "company_research",
            "candidate_sources": [],
            "fallback_plan": [],
            "warnings": [],
            "capability_runtime": True,
            "capabilities": capability_decisions,
        }
        return response, decision_trace

    def _request_for_capability(
        self,
        request: TaskSubmitRequest,
        step: CapabilityStep,
        preferred_providers: list[str],
        decision_trace: dict,
        task_id: str,
        task_created_at: str,
    ) -> AcquisitionRequest:
        acquisition_request = AcquisitionRequest(
            task_type=step.task_type,
            query=request.target or " ".join(request.keywords),
            keywords=request.keywords,
            urls=request.urls if step.task_type == "web_crawl" else [],
            max_results=request.limit or request.scope.limit,
            date_from=request.scope.date_from,
            date_to=request.scope.date_to,
            language=request.scope.language,
            region=request.scope.region,
            symbols=[request.target] if step.task_type == "financial_data" and request.target else [],
            company_names=[request.target] if request.target else [],
            preferred_providers=preferred_providers,
            excluded_providers=request.excluded_data_sources,
            fallback_enabled=bool(decision_trace.get("fallback_plan")),
            output_formats=[],
            metadata={
                "task_id": task_id,
                "intent": request.intent,
                "target": request.target,
                "task_created_at": task_created_at,
                "requested_preferred_data_sources": preferred_providers,
                "decision_trace": decision_trace,
                "capability_runtime": True,
                "capability_id": step.capability_id,
                "capability_required": step.required,
            },
        )
        return acquisition_request

    def _mark_trace_entries(
        self,
        entries: list[ExecutionTraceEntry],
        step: CapabilityStep,
        capability_status: str,
        item_count: int,
        capability_error: str | None,
    ) -> None:
        for entry in entries:
            entry.capability_id = step.capability_id
            entry.capability_status = capability_status
            entry.capability_items_count = item_count
            entry.capability_required = step.required
            entry.capability_error = capability_error
            entry.diagnostics.update(
                {
                    "capability_id": step.capability_id,
                    "capability_status": capability_status,
                    "capability_items_count": item_count,
                    "capability_required": step.required,
                    "capability_error": capability_error,
                }
            )

    def _dedupe_items(self, items: list[AcquisitionItem]) -> list[AcquisitionItem]:
        seen: set[str] = set()
        unique: list[AcquisitionItem] = []
        for item in items:
            key = item.original_url or item.url or item.item_id
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def _failure_status(self, execution_trace: list[ExecutionTraceEntry]) -> str:
        required_entries = [entry for entry in execution_trace if entry.capability_required]
        if required_entries and all(entry.status == "setup_required" for entry in required_entries):
            return "setup_required"
        if any(entry.status == "error_unknown" for entry in required_entries):
            return "error_unknown"
        return "failed"


capability_runtime = CapabilityRuntime()
