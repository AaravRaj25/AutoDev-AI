"""Aggregates all API v1 routers under a single APIRouter."""
from fastapi import APIRouter

from app.api.v1.agents_router import router as agents_router
from app.api.v1.auth_router import router as auth_router
from app.api.v1.chat_router import router as chat_router
from app.api.v1.memory_router import router as memory_router
from app.api.v1.repositories_router import router as repositories_router
from app.api.v1.tasks_router import router as tasks_router
from app.api.v1.workflows_router import router as workflows_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(repositories_router)
api_router.include_router(tasks_router)
api_router.include_router(chat_router)
api_router.include_router(memory_router)
api_router.include_router(agents_router)
api_router.include_router(workflows_router)
