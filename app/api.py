from __future__ import annotations

from fastapi import APIRouter

from app.libs.example import greet


def build_router() -> APIRouter:
    """The JSON API routes, mounted by the framework under the prefix declared in app/main.py."""
    router = APIRouter()

    @router.get("/example")
    async def example(name: str = "world") -> dict[str, str]:
        return {"message": greet(name)}

    return router
