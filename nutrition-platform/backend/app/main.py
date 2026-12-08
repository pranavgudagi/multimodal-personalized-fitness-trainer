import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.db import init_db
from app.api import health, users, workouts, nutrition, integration

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nutrition.main")

app = FastAPI(
    title="Nutrition Recommendation Module",
    description="Standalone nutrition service for PW26_GT05 — Multimodal Personalized Fitness Trainer.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    logger.info("Nutrition service started (env=%s, llm_provider=%s)", settings.app_env, settings.llm_provider)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Never leak stack traces / internals to the client; log server-side only.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal error — please try again."})


app.include_router(health.router)
app.include_router(users.router)
app.include_router(workouts.router)
app.include_router(nutrition.router)
app.include_router(integration.router)
