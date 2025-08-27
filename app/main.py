from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.chat import router as chat_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.staff import router as staff_router
from app.api.v1.voice_upload import router as voice_upload_router
from app.api.v1.voice_websocket import router as voice_ws_router
from app.config.settings import settings
import uvicorn
import logging
import sys

# Configure logging to ensure it works with uvicorn
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

# Set specific loggers
logger = logging.getLogger(__name__)
logger.info("Starting Hotel Concierge API...")

app = FastAPI(
    title="Hotel Concierge API",
    description="AI-powered hotel concierge service",
    version="1.0.0"
)

@app.on_event("startup")
async def startup_event():
    """Startup event to log system readiness and pre-initialize components"""
    # Pre-initialize the agent executor for better performance
    from app.agents.conci_agent import get_concierge_agent
    get_concierge_agent()  # This will cache the executor
    
    logger.info("🚀 Hotel Concierge API startup complete!")
    logger.info("⏱️  Performance timing system is ACTIVE")
    logger.info("📊 Detailed timing logs will be shown for each request")
    logger.info("🔧 Tool execution times will be tracked")
    logger.info("⚡ Async optimizations are ENABLED")
    logger.info("─" * 60)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this based on your needs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(chat_router, prefix="/api/v1")
app.include_router(tickets_router, prefix="/api/v1")
app.include_router(staff_router, prefix="/api/v1")
app.include_router(voice_upload_router, prefix="/api/v1")
app.include_router(voice_ws_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {"message": "Hotel Concierge API is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    ) 