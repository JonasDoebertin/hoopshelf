import os

from fastapi import FastAPI

from hoopshelf.api import health
from hoopshelf.config import Config, load_config


def create_app(config: Config) -> FastAPI:
    app = FastAPI(title="Hoopshelf")
    app.state.config = config
    app.include_router(health.router)
    return app


def create_default_app() -> FastAPI:
    return create_app(load_config(os.environ))
