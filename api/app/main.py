import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.infrastructure.cors import DynamicCORSMiddleware
from app.api.infrastructure.database import AuditDatabase, Database
from app.api.infrastructure.indexes import ensure_indexes
from app.api.routes import router
from app.config import config

logging.basicConfig(level=logging.DEBUG if config["debug"] else logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Retention TTLs are a compliance control, so a failure to install them is
    # fatal rather than a warning. Compose already gates the api container on a
    # healthy mongo, so this does not race startup.
    await ensure_indexes()
    yield
    Database.disconnect()
    AuditDatabase.disconnect()


app = FastAPI(title=config["app_name"], debug=config["debug"], lifespan=lifespan)

app.add_middleware(
    DynamicCORSMiddleware,
    static_origins=config.get("cors_origins", []),
)

app.include_router(router)
