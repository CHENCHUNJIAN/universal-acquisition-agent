from fastapi import APIRouter

from app.acquisition.workflows.templates import AI_INDUSTRY_PACK, list_workflow_templates

router = APIRouter(tags=["workflows"])


@router.get("/workflow-templates")
def workflow_templates() -> list[dict]:
    return [template.model_dump() for template in list_workflow_templates()]


@router.get("/domain-packs/ai-industry")
def ai_industry_pack() -> dict:
    return AI_INDUSTRY_PACK
