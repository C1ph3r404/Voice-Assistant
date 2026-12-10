from typing import List
from fastapi import APIRouter
from app.config import settings
from app.models.schemas import HealthResponse, ModelInfo
from app.services.ollama_service import ollama_service

router = APIRouter(prefix="/api", tags=["Health & Models"])

@router.get("/health", response_model=HealthResponse)
async def get_health():
    """
    Check system health, Ollama availability, and model status.
    """
    ollama_ok, model_ok = await ollama_service.check_health()
    status = "healthy" if (ollama_ok and model_ok) else "degraded"
    
    return HealthResponse(
        status=status,
        ollama_connected=ollama_ok,
        target_model_available=model_ok,
        model=settings.OLLAMA_MODEL,
    )

@router.get("/models", response_model=List[ModelInfo])
async def list_models():
    """
    List models currently installed in Ollama.
    """
    return await ollama_service.list_models()
