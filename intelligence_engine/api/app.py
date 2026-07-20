"""FastAPI application factory for the Creative Intelligence Engine."""

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

def create_app() -> FastAPI:
    app = FastAPI(
        title="Creative Intelligence Engine",
        description=(
            "Transforms creative recipe JSON files into clustered strategic insights "
            "ready for the Creative Strategy Dashboard."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router, prefix="")
    return app

app = create_app()
