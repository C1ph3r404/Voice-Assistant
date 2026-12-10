import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import call_router, chat_router, health_router
from app.services.ollama_service import ollama_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("voice_assistant")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Voice Assistant Backend...")
    logger.info(f"Target Ollama model: {settings.OLLAMA_MODEL}")
    logger.info(f"Ollama server URL: {settings.OLLAMA_BASE_URL}")
    
    # Check Ollama connectivity on startup
    ollama_ok, model_ok = await ollama_service.check_health()
    if ollama_ok:
        logger.info("Successfully connected to Ollama service.")
        if model_ok:
            logger.info(f"Target model '{settings.OLLAMA_MODEL}' is ready.")
        else:
            logger.warning(
                f"Model '{settings.OLLAMA_MODEL}' was not found in Ollama! "
                f"Make sure to pull it using: ollama pull {settings.OLLAMA_MODEL}"
            )
    else:
        logger.warning(f"Could not connect to Ollama at {settings.OLLAMA_BASE_URL}. Ensure Ollama is running.")
        
    yield
    logger.info("Voice Assistant Backend shutting down.")

app = FastAPI(
    title="Android Voice Assistant Backend",
    description="Real-time backend providing chat and duplex live phone call conversation via Ollama",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for Android client and testing interfaces
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(health_router)
app.include_router(chat_router)
app.include_router(call_router)

@app.get("/", tags=["Root"])
async def root():
    return {
        "service": "Android Voice Assistant Backend",
        "status": "online",
        "model": settings.OLLAMA_MODEL,
        "endpoints": {
            "health": "GET /api/health",
            "models": "GET /api/models",
            "chat": "POST /api/chat",
            "chat_stream": "POST /api/chat/stream",
            "live_call": "WS /ws/call"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=settings.DEBUG
    )
