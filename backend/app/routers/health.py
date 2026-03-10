from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user

router = APIRouter(tags=["health"], dependencies=[Depends(get_current_user)])


@router.get("/health")
async def health_check() -> dict:
    return {"status": "ok", "service": "personalsearch"}
