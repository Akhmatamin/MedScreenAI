"""FastAPI application. Run: uv run uvicorn medscreen.api.main:app"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from medscreen.api.errors import register_error_handlers
from medscreen.api.routers import assistant, screening
from medscreen.config import Settings
from medscreen.container import Container


def create_app(container: Container | None = None) -> FastAPI:
    container = container or Container(Settings())

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        container.screening  # noqa: B018  loads the ML model
        container.retina.start()
        yield
        container.retina.stop()

    app = FastAPI(title="MedScreen AI", version="1.0.0", lifespan=lifespan,
                  description="Informational screening for diabetes and diabetic retinopathy. Not a diagnosis.")
    app.state.container = container
    register_error_handlers(app)
    app.include_router(screening.router, prefix="/api/v1")
    app.include_router(assistant.router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
