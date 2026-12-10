from app.routers.health import router as health_router
from app.routers.chat import router as chat_router
from app.routers.call import router as call_router

__all__ = ["health_router", "chat_router", "call_router"]
