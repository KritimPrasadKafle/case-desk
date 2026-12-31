"""Every module's routes, mounted under one versioned prefix. A breaking
change to the API later ships as /api/v2 beside this one."""

from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.cases.router import router as cases_router
from app.modules.documents.router import router as documents_router
from app.modules.students.router import router as students_router
from app.modules.users.router import router as users_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(students_router)
api_router.include_router(cases_router)
api_router.include_router(documents_router)
