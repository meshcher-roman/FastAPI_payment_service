from fastapi import FastAPI

from app.api.endpoints import router as payments_router

app = FastAPI(
    title="Async Payment Processing API",
    description="Микросервис для асинхронной обработки платежей с использованием паттерна Outbox.",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.include_router(payments_router, prefix="/api/v1", tags=["Payments"])


@app.get("/health", tags=["System"])
async def health_check():
    """Эндпоинт для проверок жизнеспособности (liveness probe) в Docker/K8s"""
    return {"status": "ok"}
