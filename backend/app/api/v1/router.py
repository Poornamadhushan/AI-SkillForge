"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import admin, ai, auth, health, skills, system, workspace

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(workspace.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(skills.router)
