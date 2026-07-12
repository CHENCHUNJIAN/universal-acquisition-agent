import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute, APIRouter

from app.api import acquisition, browser, decision, developer, health, outputs, providers, quota, runs, sources, storage, workflows
from app.api.tasks import router as tasks_router
from app.core.config import settings
from app.core.encoding import configure_utf8
from app.core.logging import configure_logging

configure_utf8()
configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Universal Information Acquisition Platform",
    version="0.2.0",
    description="Capability-oriented information acquisition platform with real-first provider orchestration.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def register_api_router(router: APIRouter, prefix: str = "", tags: list[str] | None = None) -> None:
    for route in router.routes:
        if not isinstance(route, APIRoute):
            continue
        path = f"{prefix}{route.path}"
        route_tags = [*(tags or []), *route.tags]
        app.add_api_route(
            path,
            route.endpoint,
            methods=list(route.methods or []),
            response_model=route.response_model,
            status_code=route.status_code,
            tags=route_tags or None,
            dependencies=route.dependencies,
            summary=route.summary,
            description=route.description,
            response_description=route.response_description,
            responses=route.responses,
            deprecated=route.deprecated,
            operation_id=route.operation_id,
            response_class=route.response_class,
            name=route.name,
            include_in_schema=route.include_in_schema,
        )


register_api_router(health.router)
register_api_router(providers.router, prefix="/api")
register_api_router(acquisition.router, prefix="/api")
register_api_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
register_api_router(workflows.router, prefix="/api")
register_api_router(decision.router, prefix="/api")
register_api_router(sources.router, prefix="/api")
register_api_router(quota.router, prefix="/api")
register_api_router(browser.router, prefix="/api")
register_api_router(developer.router, prefix="/api")
register_api_router(runs.router, prefix="/api")
register_api_router(outputs.router, prefix="/api")
register_api_router(storage.router, prefix="/api")


def registered_route_paths() -> list[str]:
    return sorted({route.path for route in app.routes if hasattr(route, "path")})


def is_development_mode() -> bool:
    return settings.app_env.lower() in {"local", "dev", "development"}


if is_development_mode():
    @app.get("/debug/routes", tags=["debug"])
    def debug_routes() -> dict:
        return {"routes": registered_route_paths()}


@app.on_event("startup")
async def log_registered_routes() -> None:
    logger.info("UIAP storage root: %s", settings.storage_root)
    if is_development_mode():
        logger.info("Registered routes: %s", ", ".join(registered_route_paths()))
