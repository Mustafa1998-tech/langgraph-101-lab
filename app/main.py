"""Application entry point.

Run the API on Windows with::

    .venv\\Scripts\\python.exe -m uvicorn app.main:app --reload

or directly with::

    .venv\\Scripts\\python.exe -m app.main
"""

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.shared.logging_config import configure_logging

# .env is optional; nothing breaks when the file is absent.
load_dotenv()
configure_logging()


def create_app() -> FastAPI:
    """Application factory -- useful for tests and for ASGI servers."""

    app = FastAPI(
        title="LangGraph 101 Lab",
        version="1.0.0",
        description=(
            "Educational stateful workflows built with LangGraph: "
            "authentication and question answering (with optional local Ollama)."
        ),
    )
    # The Vite dev server runs on 5173; only the local frontend may call the API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
