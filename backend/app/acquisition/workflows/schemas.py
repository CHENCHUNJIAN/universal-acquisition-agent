from typing import Any

from pydantic import BaseModel, Field


class WorkflowTemplate(BaseModel):
    template_id: str
    name: str
    description: str
    intent: str
    required_inputs: list[str] = Field(default_factory=list)
    default_scope: dict[str, Any] = Field(default_factory=dict)
    workflow_steps: list[dict[str, Any]] = Field(default_factory=list)
    output_defaults: list[str] = Field(default_factory=lambda: ["json", "markdown", "html"])
    enabled: bool = True
    source_reliability_policy: dict[str, Any] = Field(default_factory=dict)
    cost_policy: dict[str, Any] = Field(default_factory=dict)
