"""Live demo server. Start it with: python demo/app.py"""

import argparse
from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import DEMO, MAX_CHARS, Engine, QueryError


class Search(BaseModel):
    # Slightly above the real limit, so clean_query can give the friendly message.
    query: str = Field(max_length=MAX_CHARS * 4)


def create_app(engine=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = engine or Engine.load()
        app.state.engine.run("warm up the models")
        yield

    app = FastAPI(title="Conditional Hybrid Retrieval demo", lifespan=lifespan)

    @app.get("/mode.json")
    def mode():
        return {"live": True}

    # A plain function, so FastAPI runs it outside the event loop.
    @app.post("/api/search")
    def search(body: Search, request: Request):
        engine = request.app.state.engine
        try:
            return engine.present(engine.run(body.query))
        except QueryError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    app.mount("/final_results", StaticFiles(directory=DEMO.parent / "final_results"))
    app.mount("/", StaticFiles(directory=DEMO / "web", html=True))
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 inside a container")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print("Loading. The first start downloads the models and data, about 600 MB.")
    uvicorn.run(create_app(), host=args.host, port=args.port)
