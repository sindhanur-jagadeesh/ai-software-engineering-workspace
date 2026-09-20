from fastapi import APIRouter

from app.services.project_service import ProjectService


router = APIRouter()

project_service = ProjectService()


@router.get("/api-test")
def api_test():
    return project_service.get_test_message()