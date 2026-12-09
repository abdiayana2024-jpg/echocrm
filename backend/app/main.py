from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routes import auth, contacts, dashboard, followups, voice


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="EchoCRM API",
        description="Voice-to-Action Personal CRM — Full-stack open-source REST API",
        version="1.0.0",
        lifespan=lifespan,
    )

    origins = (
        ["*"]
        if settings.cors_origins.strip() == "*"
        else [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(voice.router)
    app.include_router(contacts.router)
    app.include_router(followups.router)
    app.include_router(dashboard.router)

    @app.get("/health", tags=["system"])
    def health():
        return {
            "status": "ok",
            "service": "echocrm-api",
            "version": "1.0.0",
            "ai_provider": "openai" if settings.openai_api_key else "local_nlp",
        }

    return app


app = create_app()
