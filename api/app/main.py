import logging

from fastapi import FastAPI

from app.api.infrastructure.cors import DynamicCORSMiddleware
from app.api.routes import router
from app.config import config

logging.basicConfig(level=logging.DEBUG if config["debug"] else logging.INFO)

app = FastAPI(title=config["app_name"], debug=config["debug"])

app.add_middleware(
    DynamicCORSMiddleware,
    static_origins=config.get("cors_origins", []),
)

app.include_router(router)
