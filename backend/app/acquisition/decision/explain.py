from app.acquisition.decision.schemas import DecisionTrace


def summarize_decision(trace: DecisionTrace) -> dict:
    selected = [candidate for candidate in trace.candidate_sources if candidate.selected]
    return {
        "selected_policy": trace.selected_policy,
        "selected_workflow": trace.selected_workflow,
        "selected_sources": [candidate.provider_id for candidate in selected],
        "why": [
            f"{candidate.provider_id}: {', '.join(candidate.reasons)}"
            for candidate in selected
        ],
        "fallback_plan": trace.fallback_plan,
        "warnings": trace.warnings,
    }
